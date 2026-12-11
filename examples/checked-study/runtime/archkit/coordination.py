"""Declared view/fact bindings for generated annotations, not PDF interpretation."""

from string import Formatter

from .shared.revision import identifier


def checked(contract, brief, intake):
    from .pdf_revision import fields, require, rectangle, contains, operation_bounds, finite

    fields(contract, ("schema_version", "views", "bindings", "source"))
    require(type(contract["schema_version"]) is int and contract["schema_version"] == 1,
            "Unsupported coordination contract")
    require(isinstance(contract["source"], str) and contract["source"].strip(),
            "Coordination contract requires a source")
    views = contract["views"]
    require(isinstance(views, dict) and views, "Declare coordinated views")
    for name, view in views.items():
        identifier(name, "View")
        fields(view, ("page", "rect_pt", "scale", "font", "size_pt"))
        require(type(view["page"]) is int and 1 <= view["page"] <= intake["page_count"],
                "Invalid coordinated view page")
        page = intake["pages"][view["page"] - 1]
        require(contains([0, 0, page["width_pt"], page["height_pt"]],
                         rectangle(view["rect_pt"])), "Coordinated view lies outside page")
        fields(view["scale"], ("denominator", "source"))
        denominator = view["scale"]["denominator"]
        require(denominator == "NTS" or
                type(denominator) in (int, float) and finite(denominator) > 0,
                "View scale must be NTS or a positive paper-to-model denominator")
        require(isinstance(view["scale"]["source"], str) and view["scale"]["source"].strip(),
                "View scale requires a source; it is not inferred from PDF coordinates")
        require(view["font"] == "Helvetica", "Only the qualified Helvetica markup font is supported")
        require(4 <= finite(view["size_pt"]) <= 48, "Invalid coordinated font size")
    bindings = contract["bindings"]
    require(isinstance(bindings, list) and bindings, "Declare at least one fact/view binding")
    names, pairs, operations = set(), set(), []
    for binding in bindings:
        fields(binding, ("id", "view", "fact", "at", "template"))
        identifier(binding["id"], "Binding")
        require(binding["id"] not in names, "Duplicate annotation binding")
        names.add(binding["id"])
        require(binding["view"] in views and binding["fact"] in brief["dimensions"],
                "Binding references an unknown view or current fact")
        view = views[binding["view"]]
        template = binding["template"]
        require(isinstance(template, str), "Annotation template must be text")
        parsed = list(Formatter().parse(template))
        require(sorted(field for _, field, _, _ in parsed if field is not None)
                == ["unit", "value"] and
                all(not spec and not conversion for _, _, spec, conversion in parsed),
                "Annotation template must use {value} and {unit} exactly once, without formatting")
        fact = brief["dimensions"][binding["fact"]]
        text = template.format(value=str(fact["value"]), unit=fact["unit"])
        operation = {"kind": "text", "at": binding["at"], "text": text,
                     "size_pt": view["size_pt"]}
        bounds = operation_bounds(operation)
        require(contains(view["rect_pt"], bounds), "Bound annotation exceeds its declared view")
        operations.append({"id": binding["id"], "view": binding["view"],
                           "fact": binding["fact"], "page": view["page"],
                           "bounds": bounds, "operation": operation})
        pairs.add((binding["fact"], binding["view"]))
    expected = {(fact, view) for fact, dependencies in brief["revision"]["dependencies"].items()
                for view in dependencies}
    require(pairs == expected,
            "Cross-view dependency graph must bind every declared fact/view pair exactly")
    require(len(pairs) == len(bindings), "Duplicate fact/view annotation binding")
    from .pdf_revision import intersects
    for index, operation in enumerate(operations):
        require(not any(operation["page"] == other["page"] and
                        intersects(operation["bounds"], other["bounds"])
                        for other in operations[:index]), "Coordinated annotation extents overlap")
    return operations


def validate_delta(contract, before, after, intake, proposal):
    from .pdf_revision import require, contains

    if contract is None:
        require(not proposal.get("view_settings"),
                "View settings require an explicit coordination contract")
        return []
    old = {item["id"]: item for item in checked(contract, before, intake)}
    new = checked(contract, after, intake)
    if "view_settings" in proposal:
        require(proposal["view_settings"] == contract["views"],
                "Font/scale/view settings changed; explicit contract migration is required")
    changed = []
    for item in new:
        prior = old[item["id"]]
        if (item["operation"] != prior["operation"] or
                proposal["parent_id"] == before["revision"]["id"] and
                before["revision"]["parent_id"] is None):
            changed.append(item)
            for bounds in (item["bounds"], prior["bounds"]):
                require(any(target["page"] == item["page"] and
                            any(contains(box, bounds) for box in target["allowed_rects_pt"])
                            for target in proposal["targets"]),
                        f"Changed fact requires a change mask in dependent view {item['view']}")
    validate_manual(contract, new, [proposal])
    return changed


def validate_manual(contract, annotations, proposals):
    from .pdf_revision import require, contains, intersects, operation_bounds

    for proposal in proposals:
        for target in proposal["targets"]:
            for operation in target["operations"]:
                bounds = operation_bounds(operation)
                for item in annotations:
                    require(target["page"] != item["page"] or not intersects(bounds, item["bounds"]),
                            "Manual markup overlaps a generated fact annotation")
                for view in contract["views"].values():
                    if target["page"] == view["page"] and intersects(bounds, view["rect_pt"]):
                        require(contains(view["rect_pt"], bounds),
                                "Manual markup crosses a coordinated view boundary")
                        if operation["kind"] == "text":
                            require(operation["size_pt"] == view["size_pt"],
                                    "Markup font size differs from the declared view style")


def overlay(contract, brief, intake):
    if contract is None:
        return []
    return [{"targets": [{"page": item["page"], "operations": [item["operation"]]}
                         for item in checked(contract, brief, intake)]}]


def measurements(contract, brief, intake):
    if contract is None:
        return {"status": "not-declared",
                "limitations": "No automated cross-view claim without a declared dependency contract"}
    operations = checked(contract, brief, intake)
    return {"status": "passed-declared-bindings", "views": contract["views"],
            "annotations": [{"id": item["id"], "view": item["view"], "fact": item["fact"],
                             "text": item["operation"]["text"]}
                            for item in operations],
            "limitations": "Checks generated annotation dependencies only; does not parse or certify source notes"}
