"""Offline evidence, constraints and option promotion for checked drawing projects."""

import argparse
from contextlib import contextmanager
from copy import deepcopy
from io import BytesIO
import base64
import json
import os
from pathlib import Path
import tempfile

from . import pdf_revision as pdf
from . import requirements, pdf_evidence
from .review2d import hash_bytes
from .shared import checkpoint
from .shared.revision import advance_revision, canonical, identifier, make_snapshot, text


MAX_BUNDLE_BYTES = 4_000_000
LISTS = ("evidence", "facts", "issues", "requirements", "scopes", "studies")


def hashed(value):
    return hash_bytes(canonical(value).encode("utf-8"))


def project(path, revision=None):
    path = Path(path).resolve()
    mode = pdf.load_json(path / "project.json").get("mode")
    if mode == "bounded-nts-svg":
        from . import svg_revision as adapter
    else:
        adapter = pdf
    root, data = adapter.read_project(path)
    revision = revision or data["baseline"]["identity"]["id"]
    _, parent, _ = adapter.saved_chain(root, data, revision)
    return root, data, parent, adapter


def empty_state(parent):
    return {key: deepcopy(parent["brief"].get("requirements", [])) if key == "requirements"
            else [] for key in LISTS}


@contextmanager
def locked(root):
    store = root / "workspace"
    store.mkdir(exist_ok=True)
    lock = store / "write.lock"
    try:
        stream = lock.open("x", encoding="utf-8")
    except FileExistsError as error:
        raise ValueError("Workspace is locked. Inspect write.lock and any interrupted operation "
                         "before explicitly removing that exact lock file.") from error
    try:
        with stream:
            stream.write(str(os.getpid()))
            stream.flush()
            os.fsync(stream.fileno())
        yield store
    finally:
        lock.unlink()


def atomic_json(path, value):
    """Publish complete immutable bytes only; a failed write leaves no numbered head."""
    pdf.require(not path.exists(), "Snapshot already exists")
    descriptor, temporary = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
    temporary = Path(temporary)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(canonical(value) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.rename(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def anchor(value, data):
    pdf.fields(value, ("page", "rect_pt", "frame"), ("element",))
    pdf.require(type(value["page"]) is int and
                1 <= value["page"] <= data["intake"]["page_count"], "Invalid anchor page")
    svg = data["mode"] == "bounded-nts-svg"
    pdf.require(value["frame"] == ("svg-top-left-pt" if svg else "crop-lower-left-pt"),
                "Anchor coordinate frame differs from source")
    page = data["intake"]["pages"][value["page"] - 1]
    pdf.require(pdf.contains([0, 0, page["width_pt"], page["height_pt"]],
                             pdf.rectangle(value["rect_pt"])), "Anchor is outside sheet")
    if "element" in value:
        pdf.require(svg, "Element anchors require bounded SVG")
        # Element ownership is established by the frozen target contract.
        pdf.require(value["element"] in data["svg_intake"]["element_ids"],
                    "Element anchor must name an original stable SVG element")


def unique(items, label):
    pdf.require(isinstance(items, list), f"{label} must be a list")
    ids = set()
    for item in items:
        pdf.require(isinstance(item, dict), f"{label} entry must be an object")
        identifier(item.get("id"), label)
        pdf.require(item["id"] not in ids, f"Duplicate {label} ID")
        ids.add(item["id"])
    return ids


def state_basis(source, base, state):
    return hashed({"source_sha256": source, "base": base,
                   "state": {key: value for key, value in state.items() if key != "studies"}})


def validate_state(state, data, parent):
    pdf.fields(state, LISTS)
    for key in LISTS:
        unique(state[key], key)
    requirements.validate(state["requirements"])
    adopted = {item["id"]: item for item in parent["brief"].get("requirements", [])}
    supplied = {item["id"]: item for item in state["requirements"]}
    pdf.require(all(name in supplied and requirements.compatible(item, supplied[name])
                    for name, item in adopted.items()),
                "Cannot remove or change adopted requirements")
    evidence_ids = set()
    for item in state["evidence"]:
        pdf.fields(item, ("id", "anchor", "excerpt", "source", "method"))
        anchor(item["anchor"], data)
        for key in ("excerpt", "source"):
            text(item[key], f"Evidence {key}")
        pdf.require(item["method"] in ("manual", "pdf-text"), "Unsupported extraction method")
        evidence_ids.add(item["id"])
    for item in state["facts"]:
        pdf.fields(item, ("id", "fact", "evidence", "disposition"))
        from .shared.revision import fact
        fact(item["fact"], "Proposed fact")
        pdf.require(item["disposition"] in ("proposed", "confirmed", "rejected"),
                    "Unsupported fact disposition")
        pdf.require(isinstance(item["evidence"], list) and item["evidence"] and
                    all(isinstance(name, str) for name in item["evidence"]) and
                    set(item["evidence"]) <= evidence_ids, "Fact needs current evidence")
        pdf.require(item["disposition"] != "confirmed" or
                    item["fact"]["status"] in ("confirmed", "measured"),
                    "Confirmed proposal needs measured/confirmed fact status")
    for item in state["issues"]:
        pdf.fields(item, ("id", "anchor", "question", "status", "blocking", "response",
                          "resolution", "dependencies"))
        anchor(item["anchor"], data)
        text(item["question"], "Issue question")
        pdf.require(item["status"] in ("open", "answered", "resolved", "needs_recheck"),
                    "Unsupported issue status")
        pdf.require(type(item["blocking"]) is bool, "Issue blocking must be boolean")
        pdf.require(isinstance(item["response"], str) and isinstance(item["resolution"], str),
                    "Issue response/resolution must be text")
        pdf.require(isinstance(item["dependencies"], list) and
                    all(isinstance(name, str) and name in parent["brief"]["dimensions"]
                        for name in item["dependencies"]), "Unknown issue fact dependency")
        if item["status"] in ("answered", "resolved"):
            text(item["response"], "Answered issue response")
        if item["status"] == "resolved":
            text(item["resolution"], "Resolution evidence")
    for item in state["scopes"]:
        pdf.fields(item, ("id", "page", "allowed_rects_pt", "protected_rects_pt"))
        pdf.require(data["mode"] == "additive-markup-only", "SVG scopes are frozen in its contract")
        for key in ("allowed_rects_pt", "protected_rects_pt"):
            pdf.require(isinstance(item[key], list), "Scope rectangles must be a list")
            for rect in item[key]:
                anchor({"page": item["page"], "rect_pt": rect,
                        "frame": "crop-lower-left-pt"}, data)
        pdf.require(item["allowed_rects_pt"], "Declare an allowed change rectangle")
    for study in state["studies"]:
        pdf.fields(study, ("id", "basis_sha256", "checkpoint", "proposals"))
        checkpoint.render(study["checkpoint"])
        labels = [option["id"] for option in study["checkpoint"]["options"]]
        pdf.require(isinstance(study["proposals"], dict) and
                    set(study["proposals"]) == set(labels), "Picture every offered proposal")
        pdf.require(isinstance(study["basis_sha256"], str) and len(study["basis_sha256"]) == 64,
                    "Study requires a workspace basis hash")
        for candidate in study["proposals"].values():
            pdf.require(isinstance(candidate, dict) and
                        "workspace_context" not in candidate and "requirements" not in candidate,
                        "Study proposals inherit workspace context, not nested contexts")
    return state


def read_head(root, data):
    entries = sorted((root / "workspace").glob("snapshot-*.json"))
    previous = None
    for number, path in enumerate(entries, 1):
        pdf.require(path.name == f"snapshot-{number:06d}.json",
                    "Workspace snapshot chain has a missing or unexpected entry")
        entry = pdf.load_json(path)
        pdf.fields(entry, ("schema_version", "kind", "sequence", "parent_sha256",
                           "source_sha256", "base", "state"), ("response_sha256",))
        if "response_sha256" in entry:
            response = entry["response_sha256"]
            pdf.require(isinstance(response, str) and len(response) == 64 and
                        all(c in "0123456789abcdef" for c in response), "Invalid response hash")
        pdf.require(type(entry["schema_version"]) is int and entry["schema_version"] == 1 and
                    entry["kind"] == "draft-punk.workspace" and
                    entry["sequence"] == number and entry["parent_sha256"] ==
                    (hashed(previous) if previous else None) and
                    entry["source_sha256"] == data["source_sha256"],
                    "Workspace history/source hash mismatch")
        _, _, parent, _ = project(root, entry["base"]["id"])
        pdf.require(entry["base"] == parent["identity"], "Workspace revision identity changed")
        validate_state(entry["state"], data, parent)
        previous = entry
    pdf.require(previous is not None, "Initialize this project's workspace first")
    return previous


def publish(store, data, parent, state, previous=None, *, response_sha256=None):
    validate_state(state, data, parent)
    entry = {"schema_version": 1, "kind": "draft-punk.workspace",
             "sequence": previous["sequence"] + 1 if previous else 1,
             "parent_sha256": hashed(previous) if previous else None,
             "source_sha256": data["source_sha256"], "base": parent["identity"],
             "state": deepcopy(state)}
    if response_sha256 is not None:
        entry["response_sha256"] = response_sha256
    atomic_json(store / f"snapshot-{entry['sequence']:06d}.json", entry)
    return entry


def initialize(path, revision=None):
    root, data, parent, _ = project(path, revision)
    with locked(root) as store:
        pdf.require(not list(store.glob("snapshot-*.json")), "Workspace already exists")
        return publish(store, data, parent, empty_state(parent))


def export_bundle(entry):
    return {"schema_version": 1, "kind": "draft-punk.workspace-edit",
            "source_sha256": entry["source_sha256"], "base": entry["base"],
            "expected_head_sha256": hashed(entry), "state": deepcopy(entry["state"])}


def import_bundle(path, bundle):
    pdf.require(len(canonical(bundle).encode("utf-8")) <= MAX_BUNDLE_BYTES,
                "Workspace bundle exceeds size limit")
    pdf.fields(bundle, ("schema_version", "kind", "source_sha256", "base",
                        "expected_head_sha256", "state"))
    pdf.require(type(bundle["schema_version"]) is int and bundle["schema_version"] == 1 and
                bundle["kind"] == "draft-punk.workspace-edit", "Unsupported workspace bundle")
    root, data, _, _ = project(path)
    with locked(root) as store:
        head = read_head(root, data)
        pdf.require(bundle["source_sha256"] == data["source_sha256"], "Wrong source bundle")
        pdf.require(bundle["base"] == head["base"], "Stale base revision; retain bundle for reconciliation")
        if bundle["state"] == head["state"]:
            return {"status": "unchanged", "head_sha256": hashed(head)}
        pdf.require(bundle["expected_head_sha256"] == hashed(head),
                    "Concurrent/stale workspace edit; retain bundle and reconcile explicitly")
        _, _, parent, _ = project(root, head["base"]["id"])
        state = deepcopy(bundle["state"])
        validate_state(state, data, parent)
        prepare_import(head["state"], state)
        result = publish(store, data, parent, state, head)
        return {"status": "imported", "head_sha256": hashed(result),
                "sequence": result["sequence"]}


def prepare_import(previous, state):
    old_issues = {item["id"]: item for item in previous["issues"]}
    pdf.require(set(old_issues) <= {item["id"] for item in state["issues"]},
                "Retain existing issues; resolve them explicitly rather than deleting")
    old_evidence = {item["id"]: item for item in previous["evidence"]}
    new_evidence = {item["id"]: item for item in state["evidence"]}
    changed_evidence = {name for name in old_evidence if
                        old_evidence[name] != new_evidence.get(name)}
    for item in state["facts"]:
        if item["disposition"] == "confirmed" and changed_evidence.intersection(item["evidence"]):
            item["disposition"] = "proposed"
    changed = any(state[key] != previous[key]
                  for key in ("evidence", "facts", "requirements", "scopes"))
    for item in state["issues"]:
        old = old_issues.get(item["id"])
        changed_question = old is not None and any(old[key] != item[key] for key in
                                                   ("anchor", "question", "dependencies", "blocking"))
        if item["status"] == "resolved" and (changed or changed_question):
            item["status"] = "needs_recheck"


def validate_context(context, data, parent, proposal):
    pdf.fields(context, ("snapshot", "sha256", "selection"))
    entry = context["snapshot"]
    pdf.require(hashed(entry) == context["sha256"], "Frozen workspace hash mismatch")
    pdf.fields(entry, ("schema_version", "kind", "sequence", "parent_sha256",
                       "source_sha256", "base", "state"), ("response_sha256",))
    pdf.require(entry["schema_version"] == 1 and entry["kind"] == "draft-punk.workspace" and
                entry["source_sha256"] == data["source_sha256"] and
                entry["base"] == parent["identity"], "Frozen workspace source/base mismatch")
    validate_state(entry["state"], data, parent)
    pdf.require(proposal.get("requirements") == entry["state"]["requirements"],
                "Proposal requirements differ from frozen workspace")
    blocking = [item["id"] for item in entry["state"]["issues"]
                if item["blocking"] and item["status"] != "resolved"]
    pdf.require(not blocking, "Unresolved blocking issues: " + ", ".join(blocking))
    if context["selection"] is not None:
        selection = context["selection"]
        pdf.fields(selection, ("study", "option"))
        study = next((item for item in entry["state"]["studies"]
                      if item["id"] == selection["study"]), None)
        pdf.require(study is not None and selection["option"] in study["proposals"],
                    "Unknown pictured option")
        pdf.require(study["basis_sha256"] == state_basis(
            entry["source_sha256"], entry["base"], entry["state"]),
            "Study is stale; refresh alternatives before selection")
        expected = deepcopy(study["proposals"][selection["option"]])
        actual = {key: value for key, value in proposal.items()
                  if key not in ("requirements", "workspace_context")}
        pdf.require(expected == actual, "Selected option differs from promoted proposal")


def candidate(entry, proposal, selection=None):
    result = deepcopy(proposal)
    pdf.require("workspace_context" not in result and "requirements" not in result,
                "Submit an ordinary proposal; workspace context is attached by promotion")
    result["requirements"] = deepcopy(entry["state"]["requirements"])
    result["workspace_context"] = {"snapshot": deepcopy(entry), "sha256": hashed(entry),
                                   "selection": selection}
    return result


def impact(path, entry, proposal, selection=None):
    root, data, parent, adapter = project(path, entry["base"]["id"])
    proposed = candidate(entry, proposal, selection)
    blockers, targets, binding_changes = [], [], []
    next_brief = advance_revision(parent["brief"], proposed["revision_id"], proposed["delta"],
                                  updates=proposed.get("updates"), preserve=proposed.get("preserve", ()),
                                  brief_updates=proposed.get("brief_updates"))
    requirements.bind_edit(next_brief, proposed)
    evaluation = requirements.evaluate(entry["state"]["requirements"], next_brief)
    try:
        if adapter is pdf:
            chain, _, _ = pdf.saved_chain(root, data, proposed["parent_id"])
            if data.get("coordination") is not None:
                before = {item["id"]: item for item in pdf.coordination.checked(
                    data["coordination"], parent["brief"], data["intake"])}
                after = pdf.coordination.checked(data["coordination"], next_brief, data["intake"])
                binding_changes = [{"id": item["id"], "view": item["view"], "page": item["page"],
                                    "before_bounds_pt": list(before[item["id"]]["bounds"]),
                                    "after_bounds_pt": list(item["bounds"])}
                                   for item in after if
                                   item["operation"] != before[item["id"]]["operation"] or
                                   parent["identity"]["parent_id"] is None]
            snapshot = pdf.validate_proposal(proposed, data, parent)
            annotations = pdf.coordination.checked(data["coordination"], snapshot["brief"], data["intake"]) \
                if data.get("coordination") is not None else []
            if data.get("coordination") is not None:
                pdf.coordination.validate_manual(data["coordination"], annotations, chain + [proposed])
            for target in proposed["targets"]:
                targets.append({key: target[key] for key in
                                ("id", "page", "detail", "reason", "allowed_rects_pt")})
        else:
            content, _, _ = adapter.saved_chain(root, data, proposed["parent_id"])
            binding_changes = [{"id": item["id"], "view": item["view"],
                                "element": item["element"], "attribute": item["attribute"],
                                "before": adapter.binding_value(item, parent["brief"]),
                                "after": adapter.binding_value(item, next_brief)}
                               for item in data["coordination"]["bindings"] if
                               adapter.binding_value(item, parent["brief"]) !=
                               adapter.binding_value(item, next_brief)]
            _, snapshot, masks, _ = adapter.apply_proposal(content, data, parent, proposed)
            targets = masks
    except ValueError as error:
        blockers.append(str(error))
    changed = [name for name, value in next_brief["dimensions"].items()
               if value != parent["brief"]["dimensions"].get(name)]
    return {"status": "blocked" if blockers else "ready-for-generation",
            "proposal_sha256": hashed(proposed), "base": parent["identity"],
            "changed_facts": changed, "affected_views": sorted({
                view for name in changed for view in next_brief["revision"]["dependencies"].get(name, [])}),
            "targets": targets, "binding_changes": binding_changes,
            "requirements": evaluation, "blockers": blockers,
            "review_basis_sha256": requirements.basis(next_brief),
            "scope": "Dry run only. No render/pixel verification or approval.",
            "not_checked": ["Original note semantics", "Undeclared dependencies",
                            "Structural and professional correctness"]}


def fact_proposal(path, entry, revision_id, updates, delta):
    _, data, parent, _ = project(path, entry["base"]["id"])
    identifier(revision_id, "New revision")
    text(delta, "Requested change")
    proposal = {"schema_version": 1, "revision_id": revision_id,
                "parent_id": entry["base"]["id"], "source_sha256": entry["source_sha256"],
                "delta": delta, "updates": deepcopy(updates), "targets": []}
    if data["mode"] == "bounded-nts-svg":
        names = {view for fact in updates for view in
                 parent["brief"]["revision"]["dependencies"].get(fact, [])}
        proposal["targets"] = [{"id": name, "detail": name, "reason": delta, "operations": []}
                               for name in sorted(names)]
    else:
        pdf.require(data.get("coordination") is not None,
                    "Fact editing needs declared PDF bindings; ordinary markup uses an explicit proposal")
        names = (set(data["coordination"]["views"]) if parent["identity"]["parent_id"] is None
                 else {view for fact in updates for view in
                       parent["brief"]["revision"]["dependencies"].get(fact, [])})
        scopes = {item["id"]: item for item in entry["state"]["scopes"]}
        for name in sorted(names):
            pdf.require(name in scopes, f"Declare an explicit change scope for view {name}")
            scope = scopes[name]
            pdf.require(scope["page"] == data["coordination"]["views"][name]["page"],
                        "Scope page differs from declared view")
            proposal["targets"].append({**deepcopy(scope), "detail": name, "reason": delta,
                                        "operations": []})
    return proposal


def promote(path, expected, proposal, selection=None):
    root, data, _, adapter = project(path)
    with locked(root) as store:
        head = read_head(root, data)
        pdf.require(hashed(head) == expected, "Workspace changed; preview the current head again")
        report = impact(root, head, proposal, selection)
        pdf.require(not report["blockers"], "Promotion blocked: " + "; ".join(report["blockers"]))
        proposed = candidate(head, proposal, selection)
        result = adapter.revise(root, proposed)
        entry = advance_workspace(store, root, data, head, proposal)
        return {**result, "workspace_head_sha256": hashed(entry),
                "scope": "Checked candidate only; human Apply remains separate"}


def advance_workspace(store, root, data, head, proposal):
    # This advances editing context, never the displayed/Applied review.
    _, _, parent, _ = project(root, proposal["revision_id"])
    state = deepcopy(head["state"])
    changed = set(proposal.get("updates", {}))
    for issue in state["issues"]:
        if issue["status"] == "resolved" and (
                not issue["dependencies"] or changed.intersection(issue["dependencies"]) or
                proposal.get("brief_updates")):
            issue["status"] = "needs_recheck"
    state["studies"] = []
    return publish(store, data, parent, state, head)


def recover(path, revision, expected):
    root, data, _, adapter = project(path)
    with locked(root) as store:
        head = read_head(root, data)
        pdf.require(hashed(head) == expected, "Workspace changed; inspect its current head")
        identifier(revision, "Recovery revision")
        proposal = pdf.load_json(root / "revisions" / revision / "proposal.json")
        frozen = proposal.get("workspace_context", {})
        pdf.require(frozen.get("snapshot") == head and frozen.get("sha256") == hashed(head),
                    "Candidate was not promoted from this exact workspace head")
        adapter.verify(root, revision)
        entry = advance_workspace(store, root, data, head, proposal)
        return {"status": "workspace-recovered", "head_sha256": hashed(entry),
                "scope": "Recovered checked editing context only; no Apply"}


def render(path, output):
    root, data, _, _ = project(path)
    with locked(root):
        entry = read_head(root, data)
    _, _, parent, _ = project(root, entry["base"]["id"])
    baseline = parent["identity"]["parent_id"] is None
    source = (root / ("baseline.pdf" if data["mode"] == "bounded-nts-svg" else "source.pdf")
              if baseline else root / "revisions" / entry["base"]["id"] / "drawing.pdf")
    pages = []
    document = pdf.pdfium.PdfDocument(str(source))
    try:
        for number, page_info in enumerate(data["intake"]["pages"]):
            page = document[number]
            try:
                image = pdf.render_image(page, 1)
                stream = BytesIO()
                image.save(stream, format="PNG")
                text_layer = (pdf_evidence.extract(page, page_info)
                              if data["mode"] == "additive-markup-only" else
                              {"status": "manual-only-svg", "items": [], "omitted_boxes": 0,
                               "message": "SVG evidence remains manual; PDF text extraction is unavailable."})
                pages.append({**page_info, "png_base64": base64.b64encode(stream.getvalue()).decode("ascii"),
                              "text_layer": text_layer})
            finally:
                page.close()
    finally:
        document.close()
    payload = {"bundle": export_bundle(entry), "head_sha256": hashed(entry),
               "brief": parent["brief"], "pages": pages, "mode": data["mode"],
               "coordination": data.get("coordination"),
               "basis_sha256": state_basis(entry["source_sha256"], entry["base"], entry["state"]),
               "review_basis_sha256": requirements.basis(parent["brief"])}
    content = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    encoded = canonical(payload).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    output = Path(output).resolve()
    pdf.require(not output.is_relative_to(root / "revisions") and
                not (root / "revisions").is_relative_to(output),
                "Workspace viewer cannot overwrite or contain the revision store")
    with output.open("x", encoding="utf-8") as stream:
        stream.write(content.replace("__WORKSPACE__", encoded))
    return {"status": "source-inspection-not-apply", "page": str(output),
            "head_sha256": hashed(entry)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "export", "import", "render", "preview", "promote", "study", "recover",
                 "reconcile", "merge"):
        command = commands.add_parser(name)
        command.add_argument("project", type=Path)
        if name == "init":
            command.add_argument("--revision")
        if name in ("import", "study", "reconcile", "merge"):
            command.add_argument("--input", type=Path, required=True)
        if name in ("render", "export", "study", "reconcile"):
            command.add_argument("--output", type=Path, required=True)
        if name in ("preview", "promote"):
            command.add_argument("--proposal", type=Path)
            command.add_argument("--study")
            command.add_argument("--option", choices=("A", "B", "C", "D"))
            command.add_argument("--revision")
            command.add_argument("--fact")
            command.add_argument("--value", type=float)
            command.add_argument("--unit")
            command.add_argument("--source")
            command.add_argument("--delta")
        if name in ("promote", "recover", "merge"):
            command.add_argument("--expected-head", required=True)
        if name == "reconcile":
            command.add_argument("--review-output", type=Path)
        if name == "recover":
            command.add_argument("--revision", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            result = initialize(args.project, args.revision)
        elif args.command == "import":
            pdf.require(args.input.stat().st_size <= MAX_BUNDLE_BYTES, "Bundle exceeds size limit")
            result = import_bundle(args.project, pdf.load_json(args.input))
        elif args.command == "render":
            result = render(args.project, args.output)
        elif args.command == "recover":
            result = recover(args.project, args.revision, args.expected_head)
        elif args.command in ("reconcile", "merge"):
            from . import workspace_merge
            limit = MAX_BUNDLE_BYTES if args.command == "reconcile" else MAX_BUNDLE_BYTES * 4
            pdf.require(args.input.stat().st_size <= limit, "Input exceeds size limit")
            incoming = pdf.load_json(args.input)
            if args.command == "merge":
                result = workspace_merge.commit(args.project, incoming, args.expected_head)
            else:
                result = workspace_merge.preview(args.project, incoming)
                with args.output.open("x", encoding="utf-8") as stream:
                    stream.write(canonical(result) + "\n")
                if args.review_output:
                    workspace_merge.render(result, args.review_output)
        else:
            root, data, _, _ = project(args.project)
            with locked(root):
                head = read_head(root, data)
            if args.command == "export":
                with args.output.open("x", encoding="utf-8") as stream:
                    stream.write(canonical(export_bundle(head)) + "\n")
                result = {"status": "exported", "head_sha256": hashed(head)}
            elif args.command == "study":
                study = pdf.load_json(args.input)
                study["basis_sha256"] = state_basis(head["source_sha256"], head["base"], head["state"])
                bundle = export_bundle(head)
                bundle["state"]["studies"].append(study)
                result = import_bundle(root, bundle)
                with args.output.open("x", encoding="utf-8") as stream:
                    stream.write(checkpoint.render(study["checkpoint"]))
            else:
                selection = None
                if args.study:
                    pdf.require(args.option is not None, "Choose a pictured option")
                    study = next((s for s in head["state"]["studies"] if s["id"] == args.study), None)
                    pdf.require(study is not None, "Unknown study")
                    proposal = study["proposals"][args.option]
                    selection = {"study": args.study, "option": args.option}
                elif args.proposal:
                    proposal = pdf.load_json(args.proposal)
                else:
                    pdf.require(all(value is not None for value in
                                    (args.revision, args.fact, args.value, args.unit,
                                     args.source, args.delta)),
                                "Supply --proposal, --study/--option or complete fact edit arguments")
                    proposal = fact_proposal(root, head, args.revision, {
                        args.fact: {"value": args.value, "unit": args.unit, "status": "confirmed",
                                    "source": args.source}}, args.delta)
                result = (impact(root, head, proposal, selection) if args.command == "preview"
                          else promote(root, args.expected_head, proposal, selection))
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f"Workspace operation failed: {error}\n"
                    "Keep rejected bundles. Inspect any completed candidate before retrying; "
                    "no real-work Apply or professional approval was performed.\n")
