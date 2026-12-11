"""Whole-record three-way reconciliation, never drawing or requirement approval."""

from copy import deepcopy
from pathlib import Path

from . import pdf_revision as pdf
from . import workbench as work
from .shared.revision import canonical


def snapshots(root):
    # Caller validates the continuous history with read_head while holding its lock.
    return [pdf.load_json(path) for path in sorted((root / "workspace").glob("snapshot-*.json"))]


def check_bundle(bundle):
    pdf.require(len(canonical(bundle).encode("utf-8")) <= work.MAX_BUNDLE_BYTES,
                "Workspace bundle exceeds size limit")
    pdf.fields(bundle, ("schema_version", "kind", "source_sha256", "base",
                        "expected_head_sha256", "state"))
    pdf.require(type(bundle["schema_version"]) is int and bundle["schema_version"] == 1 and
                bundle["kind"] == "draft-punk.workspace-edit", "Unsupported workspace bundle")


def combine(base, current, incoming, choices=None):
    """Keep related fields atomic: an answer/status/resolution is one conflict."""
    choices = choices or {}
    merged, conflicts, changes = {}, [], []
    for collection in work.LISTS:
        old, ours, theirs = ({item["id"]: item for item in state[collection]}
                             for state in (base, current, incoming))
        merged[collection] = []
        # Preserve current order; append new reviewer records in their supplied order.
        ids = list(dict.fromkeys([*ours, *theirs, *old]))
        for name in ids:
            before, local, response = old.get(name), ours.get(name), theirs.get(name)
            if local == response or response == before:
                selected = local
            elif local == before:
                selected = response
            else:
                conflict = {"collection": collection, "id": name, "base": before,
                            "current": local, "incoming": response,
                            "choice": choices.get((collection, name))}
                conflicts.append(deepcopy(conflict))
                selected = response if conflict["choice"] == "incoming" else local
            if selected is not None:
                merged[collection].append(deepcopy(selected))
            if selected != local:
                changes.append({"collection": collection, "id": name,
                                "action": "remove" if selected is None else
                                "add" if local is None else "update"})
    return merged, conflicts, changes


def inspect(root, data, head, bundle):
    check_bundle(bundle)
    pdf.require(bundle["source_sha256"] == data["source_sha256"], "Wrong source response")
    history = snapshots(root)
    response_hash = work.hashed(bundle)
    integrated = any(entry.get("response_sha256") == response_hash for entry in history)
    if integrated:
        return {"schema_version": 1, "kind": "draft-punk.workspace-merge",
                "status": "already-integrated", "source_sha256": data["source_sha256"],
                "expected_head_sha256": work.hashed(head), "bundle_sha256": response_hash,
                "bundle": deepcopy(bundle), "conflicts": [], "changes": [],
                "rechecks": [], "unconfirmed_facts": [], "study_status": [], "validation_errors": []}
    pdf.require(bundle["base"] == head["base"],
                "Response targets a different drawing revision; retain it for manual re-anchoring")
    base = next((entry for entry in history if work.hashed(entry) ==
                 bundle["expected_head_sha256"]), None)
    pdf.require(base is not None and base["base"] == bundle["base"],
                "Response base is not a known snapshot of this drawing revision")
    _, _, parent, _ = work.project(root, head["base"]["id"])
    work.validate_state(bundle["state"], data, parent)
    base_issues = {item["id"] for item in base["state"]["issues"]}
    pdf.require(base_issues <= {item["id"] for item in bundle["state"]["issues"]},
                "Retain existing issues in reviewer responses; resolve rather than delete")
    state, conflicts, changes = combine(base["state"], head["state"], bundle["state"])
    return describe(data, parent, head, bundle, state, conflicts, changes)


def describe(data, parent, head, bundle, state, conflicts, changes):
    before = deepcopy(state)
    work.prepare_import(head["state"], state)
    errors = []
    try:
        work.validate_state(state, data, parent)
    except ValueError as error:
        errors.append(str(error))
    rechecks = [item["id"] for item in state["issues"] if item["status"] == "needs_recheck" and
                next((old["status"] for old in before["issues"] if old["id"] == item["id"]), None)
                != "needs_recheck"]
    unconfirmed = [item["id"] for item in state["facts"] if item["disposition"] == "proposed" and
                   next((old["disposition"] for old in before["facts"]
                         if old["id"] == item["id"]), None) == "confirmed"]
    basis = work.state_basis(data["source_sha256"], head["base"], state)
    return {"schema_version": 1, "kind": "draft-punk.workspace-merge",
            "status": "conflicts" if conflicts else "invalid" if errors else "ready",
            "source_sha256": data["source_sha256"], "expected_head_sha256": work.hashed(head),
            "bundle_sha256": work.hashed(bundle), "bundle": deepcopy(bundle),
            "conflicts": conflicts, "changes": changes, "rechecks": rechecks,
            "unconfirmed_facts": unconfirmed,
            "study_status": [{"id": item["id"], "status": "current" if
                              item["basis_sha256"] == basis else "stale"}
                             for item in state["studies"]],
            "validation_errors": errors}


def preview(path, bundle):
    root, data, _, _ = work.project(path)
    with work.locked(root):
        head = work.read_head(root, data)
        return inspect(root, data, head, bundle)


def commit(path, report, expected):
    pdf.require(len(canonical(report).encode("utf-8")) <= work.MAX_BUNDLE_BYTES * 4,
                "Merge report exceeds size limit")
    pdf.fields(report, ("schema_version", "kind", "status", "source_sha256",
                        "expected_head_sha256", "bundle_sha256", "bundle", "conflicts",
                        "changes", "rechecks", "unconfirmed_facts", "study_status",
                        "validation_errors"))
    pdf.require(isinstance(report["conflicts"], list), "Merge conflicts must be a list")
    root, data, _, _ = work.project(path)
    with work.locked(root) as store:
        head = work.read_head(root, data)
        pdf.require(expected == work.hashed(head) == report["expected_head_sha256"],
                    "Workspace changed; generate a new merge preview and review its conflicts")
        fresh = inspect(root, data, head, report["bundle"])
        choices = {}
        submitted = deepcopy(report)
        for conflict in submitted["conflicts"]:
            pdf.fields(conflict, ("collection", "id", "base", "current", "incoming", "choice"))
            pdf.require(isinstance(conflict["collection"], str) and
                        isinstance(conflict["id"], str), "Invalid conflict identity")
            key = conflict["collection"], conflict["id"]
            pdf.require(key not in choices, "Duplicate conflict decision")
            pdf.require(conflict["choice"] in ("current", "incoming"),
                        "Choose current or incoming for every conflict")
            choices[key] = conflict["choice"]
            conflict["choice"] = None
        pdf.require(canonical(submitted) == canonical(fresh),
                    "Merge context or conflict details changed; generate a fresh preview")
        if fresh["status"] == "already-integrated":
            return {"status": "unchanged", "head_sha256": work.hashed(head)}
        history = snapshots(root)
        base = next(entry for entry in history if work.hashed(entry) ==
                    report["bundle"]["expected_head_sha256"])
        state, _, _ = combine(base["state"], head["state"], report["bundle"]["state"], choices)
        work.prepare_import(head["state"], state)
        _, _, parent, _ = work.project(root, head["base"]["id"])
        work.validate_state(state, data, parent)
        result = work.publish(store, data, parent, state, head,
                              response_sha256=fresh["bundle_sha256"])
        return {"status": "merged", "head_sha256": work.hashed(result),
                "sequence": result["sequence"],
                "scope": "Collaboration snapshot only; no drawing changes or Apply"}


def render(report, output):
    content = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    encoded = canonical(report).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    with Path(output).open("x", encoding="utf-8") as stream:
        stream.write(content.replace("__MERGE__", encoded))
