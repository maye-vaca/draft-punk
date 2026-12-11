"""Sourced, bounded requirement checks; never an overall code approval."""

from copy import deepcopy
from datetime import date
import operator

from .shared.revision import canonical, identifier, text


OPERATORS = {"<": operator.lt, "<=": operator.le, "==": operator.eq,
             ">=": operator.ge, ">": operator.gt}


def validate(requirements):
    from .pdf_revision import fields, finite, require

    require(isinstance(requirements, list), "Requirements must be a list")
    seen = set()
    for item in requirements:
        fields(item, ("id", "kind", "description", "mandatory", "source",
                      "applicability", "check"))
        identifier(item["id"], "Requirement")
        require(item["id"] not in seen, "Duplicate requirement ID")
        seen.add(item["id"])
        require(item["kind"] in ("code", "client", "existing", "manufacturer"),
                "Unsupported requirement kind")
        text(item["description"], "Requirement description")
        require(type(item["mandatory"]) is bool, "Requirement mandatory must be boolean")
        require(item["kind"] != "code" or item["mandatory"],
                "Code requirements cannot be treated as preferences")
        source = item["source"]
        keys = ("reference",)
        if item["kind"] == "code":
            keys += ("jurisdiction", "edition", "amendments", "section", "accessed")
        fields(source, keys)
        for key in keys:
            text(source[key], f"Requirement source {key}")
        if item["kind"] == "code":
            try:
                date.fromisoformat(source["accessed"])
            except ValueError as error:
                raise ValueError("Code source accessed must be an ISO date") from error
        applicability = item["applicability"]
        fields(applicability, ("status", "evidence"))
        require(applicability["status"] in ("applicable", "unknown", "not_applicable"),
                "Unsupported applicability")
        text(applicability["evidence"], "Applicability evidence")
        check = item["check"]
        require(isinstance(check, dict), "Requirement check must be an object")
        if check.get("kind") == "numeric":
            fields(check, ("kind", "fact", "unit", "operator", "value"))
            identifier(check["fact"], "Checked fact")
            text(check["unit"], "Checked unit")
            require(isinstance(check["operator"], str) and check["operator"] in OPERATORS,
                    "Unsupported comparison operator")
            finite(check["value"])
        else:
            fields(check, ("kind", "result", "evidence", "basis_sha256"))
            require(check["kind"] == "review" and
                    check["result"] in ("satisfied", "violated", "unknown"),
                    "Review checks require an explicit result")
            text(check["evidence"], "Review evidence")
            require(check["basis_sha256"] is None or
                    isinstance(check["basis_sha256"], str) and
                    len(check["basis_sha256"]) == 64 and
                    all(c in "0123456789abcdef" for c in check["basis_sha256"]),
                    "Review basis must be a brief-input SHA256 or null")
    return requirements


def basis(brief):
    from .review2d import hash_bytes

    return hash_bytes(canonical({key: value for key, value in brief.items()
                                if key not in ("requirements", "workspace_context")}).encode("utf-8"))


def compatible(previous, current):
    """Definitions stay frozen; a fresh review attestation can replace a stale one."""
    old, new = deepcopy(previous), deepcopy(current)
    if old["check"]["kind"] == new["check"]["kind"] == "review":
        old["check"] = new["check"] = {"kind": "review"}
    return old == new


def bind_edit(brief, proposal):
    from .review2d import hash_bytes

    if "requirements" in brief or "requirements" in proposal:
        brief["edit_sha256"] = hash_bytes(canonical({
            key: value for key, value in proposal.items()
            if key not in ("requirements", "workspace_context")}).encode("utf-8"))
    return brief


def evaluate(requirements, brief):
    validate(requirements)
    results = []
    for item in requirements:
        status, reason = "unknown", item["applicability"]["evidence"]
        applicability, check = item["applicability"]["status"], item["check"]
        if applicability == "not_applicable":
            status = "not_applicable"
        elif applicability == "applicable":
            if check["kind"] == "numeric":
                fact = brief["dimensions"].get(check["fact"])
                if fact is None:
                    reason = "Required fact is missing"
                elif fact["unit"] != check["unit"]:
                    reason = "Fact unit differs; no implicit conversion"
                elif fact["status"] not in ("measured", "confirmed"):
                    reason = "Assumed or estimated facts cannot satisfy a requirement"
                else:
                    passed = OPERATORS[check["operator"]](fact["value"], check["value"])
                    status = "satisfied" if passed else "violated"
                    reason = f'{fact["value"]} {fact["unit"]} {check["operator"]} {check["value"]} {check["unit"]}'
            elif check["basis_sha256"] != basis(brief):
                reason = "Review is missing or stale for these brief inputs"
            else:
                status, reason = check["result"], check["evidence"]
        results.append({"id": item["id"], "mandatory": item["mandatory"],
                        "status": status, "reason": reason,
                        "method": check["kind"], "source": deepcopy(item["source"])})
    blockers = [item["id"] for item in results if item["mandatory"] and
                item["status"] not in ("satisfied", "not_applicable")]
    return {"status": "blocked" if blockers else "passed-declared-requirements",
            "results": results, "blockers": blockers,
            "scope": "Supplied sources and declared checks only; applicability is supplied, "
                     "not independently verified. Not overall code or professional approval."}


def advance(brief, proposed=None):
    """Keep adopted requirements on every child, including ordinary CLI revisions."""
    from .pdf_revision import require

    current = brief.get("requirements", [])
    if proposed is not None:
        validate(proposed)
        previous = {item["id"]: item for item in current}
        supplied = {item["id"]: item for item in proposed}
        require(all(name in supplied and compatible(item, supplied[name])
                    for name, item in previous.items()),
                "Adopted requirements are immutable; use a new project for changed requirements")
        brief["requirements"] = deepcopy(proposed)
    if "requirements" in brief:
        result = evaluate(brief["requirements"], brief)
        require(not result["blockers"],
                "Unresolved or violated mandatory requirements: " + ", ".join(result["blockers"]))
    return brief
