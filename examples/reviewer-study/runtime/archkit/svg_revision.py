"""Bounded NTS SVG concepts using shared revision, PDF checks and offline review."""

import argparse
from copy import deepcopy
import json
import math
from pathlib import Path
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from . import pdf_revision as pdf
from . import review2d
from .shared.revision import (
    advance_revision, canonical, identifier, make_snapshot,
    require_modeling_ready, validate_snapshot,
)

NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
SHAPES = {
    "rect": {"x", "y", "width", "height"},
    "line": {"x1", "y1", "x2", "y2"},
    "polygon": {"points"},
    "polyline": {"points"},
    "text": {"x", "y"},
}
PAINT = {"fill", "stroke", "stroke-width", "font-family", "font-size"}
EDITABLE = set().union(*SHAPES.values()) | {"stroke-width"}
FONTS = {"Helvetica", "Courier", "Times-Roman"}


def tag(node):
    pdf.require(node.tag.startswith("{" + NS + "}"), "Only SVG namespace elements are supported")
    return node.tag.split("}", 1)[1]


def number(value):
    pdf.require(isinstance(value, str) and re.fullmatch(
        r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", value) is not None,
        "SVG geometry requires explicit finite unitless numbers")
    return pdf.finite(float(value))


def points(value):
    values = [number(item) for item in re.split(r"[\s,]+", value.strip())]
    pdf.require(len(values) >= 4 and len(values) % 2 == 0, "Invalid SVG points")
    return list(zip(values[::2], values[1::2]))


def parse(content):
    pdf.require(isinstance(content, bytes) and len(content) <= 2_000_000,
                "SVG must be at most 2 MB")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("SVG must use UTF-8 encoding") from error
    pdf.require("<!" not in text and re.search(r"<\?(?!xml\s)", text) is None,
                "SVG declarations, entities, comments and processing instructions are unsupported")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        raise ValueError(f"Invalid SVG: {error}") from error
    pdf.require(tag(root) == "svg" and set(root.attrib) == {"width", "height", "viewBox"},
                "SVG root requires only width, height and viewBox")
    dimensions = []
    for key in ("width", "height"):
        pdf.require(root.attrib[key].endswith("pt"), "SVG physical dimensions must use pt")
        dimensions.append(number(root.attrib[key][:-2]))
    width, height = dimensions
    pdf.require(width > 0 and height > 0 and
                math.ceil(width * pdf.DPI / 72) * math.ceil(height * pdf.DPI / 72)
                <= pdf.MAX_RENDER_PIXELS, "SVG frame exceeds supported render bounds")
    frame = [number(item) for item in root.attrib["viewBox"].split()]
    pdf.require(frame == [0, 0, width, height],
                "SVG viewBox must be 0 0 width height: one SVG unit equals one paper point")
    index = {}
    for node in list(root.iter())[1:]:
        kind = tag(node)
        pdf.require(kind in SHAPES or kind == "g",
                    f"Unsupported SVG element: {kind}; no CSS, refs, paths or transforms")
        allowed = {"id"} | PAINT | SHAPES.get(kind, set())
        pdf.require(set(node.attrib) <= allowed and "id" in node.attrib,
                    "SVG elements need unique IDs and supported attributes only")
        name = node.attrib["id"]
        identifier(name, "SVG element")
        pdf.require(name not in index, "SVG element IDs must be unique")
        index[name] = node
        pdf.require(len(index) <= 10_000, "SVG exceeds the supported element count")
        pdf.require(kind == "g" or not list(node), "Only SVG groups may contain elements")
        pdf.require(not (node.tail or "").strip(), "Text outside an SVG text element is unsupported")
        if kind == "text":
            pdf.require(isinstance(node.text, str) and node.text.strip() and
                        all(32 <= ord(char) <= 126 for char in node.text),
                        "SVG text must be printable ASCII")
        else:
            pdf.require(not (node.text or "").strip(), "Only SVG text elements contain text")
        pdf.require(SHAPES.get(kind, set()) <= node.attrib.keys(), "SVG geometry is incomplete")
        for key, value in node.attrib.items():
            if key in {"fill", "stroke"}:
                pdf.require(value == "none" or re.fullmatch(r"#[a-fA-F0-9]{6}", value),
                            "SVG colors must be #RRGGBB or none")
            elif key == "font-family":
                pdf.require(value in FONTS, "SVG font is not a supported PDF base font")
            elif key == "points":
                coordinates = points(value)
                pdf.require(kind != "polygon" or len(coordinates) >= 3, "Polygon needs three points")
            elif key != "id":
                numeric = number(value)
                if key in {"width", "height", "stroke-width", "font-size"}:
                    pdf.require(numeric > 0, f"SVG {key} must be positive")
    pdf.require(not (root.text or "").strip(), "Root text must be in SVG text elements")
    labels = " ".join(node.text or "" for node in index.values() if tag(node) == "text")
    pdf.require("NTS" in labels and "NOT FOR CONSTRUCTION" in labels,
                "Concept SVG must visibly label NTS and NOT FOR CONSTRUCTION")
    return root, index, dimensions


def serialized(root):
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def render(content, destination):
    root, _, (width, height) = parse(content)
    drawing = canvas.Canvas(str(destination), pagesize=(width, height),
                            invariant=1, pageCompression=1)
    visible_labels = []

    def paint(node, inherited):
        state = {**inherited, **{k: v for k, v in node.attrib.items() if k in PAINT}}
        kind = tag(node)
        drawing.saveState()
        fill, stroke = state["fill"] != "none", state["stroke"] != "none"
        if fill:
            drawing.setFillColor(HexColor(state["fill"]))
        if stroke:
            drawing.setStrokeColor(HexColor(state["stroke"]))
        drawing.setLineWidth(number(state["stroke-width"]))
        attrs = node.attrib
        bounds = None
        if kind == "rect":
            x, y, w, h = (number(attrs[key]) for key in ("x", "y", "width", "height"))
            bounds = [x, y, x + w, y + h]
            drawing.rect(number(attrs["x"]), height - number(attrs["y"]) - number(attrs["height"]),
                         number(attrs["width"]), number(attrs["height"]), stroke=stroke, fill=fill)
        elif kind == "line" or kind in {"polygon", "polyline"}:
            vertices = ([(number(attrs["x1"]), number(attrs["y1"])),
                         (number(attrs["x2"]), number(attrs["y2"]))]
                        if kind == "line" else points(attrs["points"]))
            bounds = [min(x for x, _ in vertices), min(y for _, y in vertices),
                      max(x for x, _ in vertices), max(y for _, y in vertices)]
            path = drawing.beginPath()
            path.moveTo(vertices[0][0], height - vertices[0][1])
            for x, y in vertices[1:]:
                path.lineTo(x, height - y)
            if kind == "polygon":
                path.close()
            drawing.drawPath(path, stroke=stroke, fill=fill and kind != "line")
        elif kind == "text":
            pdf.require(not stroke, "Stroked SVG text is unsupported")
            size = number(state["font-size"])
            x, y = number(attrs["x"]), number(attrs["y"])
            bounds = [x - size / 4, y - size,
                      x + pdfmetrics.stringWidth(node.text, state["font-family"], size) + size / 4,
                      y + size / 3]
            drawing.setFont(state["font-family"], size)
            if fill:
                drawing.drawString(number(attrs["x"]), height - number(attrs["y"]), node.text)
                if size >= 8 and state["fill"] != "#ffffff":
                    visible_labels.append(node.text)
        if bounds is not None:
            pad = (number(state["stroke-width"]) *
                   (5 if kind in {"polygon", "polyline"} else 0.5)) if stroke else 0
            bounds = [bounds[0] - pad, bounds[1] - pad, bounds[2] + pad, bounds[3] + pad]
            pdf.require(pdf.contains([0, 0, width, height], bounds),
                        f"SVG {attrs['id']} including stroke/text extents exceeds the sheet")
        for child in node:
            paint(child, state)
        drawing.restoreState()

    paint(root, {"fill": "#000000", "stroke": "none", "stroke-width": "1",
                 "font-family": "Helvetica", "font-size": "12"})
    pdf.require("NTS" in " ".join(visible_labels) and
                "NOT FOR CONSTRUCTION" in " ".join(visible_labels),
                "SVG needs visible in-frame NTS and NOT FOR CONSTRUCTION labels of at least 8 pt")
    drawing.showPage()
    drawing.save()


def intake(source):
    content = Path(source).read_bytes()
    _, index, dimensions = parse(content)
    return {"schema_version": 1, "source_sha256": pdf.digest(source),
            "mode": "bounded-nts-svg", "paper_size_pt": dimensions,
            "element_ids": sorted(index),
            "limits": ["One NTS concept sheet only; not arbitrary SVG/HTML or native CAD",
                       "No paths, references, CSS, transforms, external assets or engineering approval"]}


def checked_contract(contract, brief, content):
    root, index, (width, height) = parse(content)
    pdf.fields(contract, ("schema_version", "source", "targets", "bindings"))
    pdf.require(type(contract["schema_version"]) is int and contract["schema_version"] == 1 and
                isinstance(contract["source"], str) and contract["source"].strip(),
                "A sourced SVG contract is required")
    targets = contract["targets"]
    pdf.require(isinstance(targets, dict) and targets, "Declare editable SVG targets at intake")
    owners = {}
    for name, target in targets.items():
        identifier(name, "SVG target")
        pdf.require(name in index, "SVG target must identify an existing stable element")
        pdf.fields(target, ("allowed_rects_svg", "protected_rects_svg",
                            "attributes", "append", "text"))
        pdf.require(isinstance(target["attributes"], list) and
                    len(set(target["attributes"])) == len(target["attributes"]) and
                    set(target["attributes"]) <= EDITABLE,
                    "SVG edit attributes must be geometry or stroke-width; fonts/paint/frame stay fixed")
        pdf.require(type(target["append"]) is bool and type(target["text"]) is bool and
                    (not target["append"] or tag(index[name]) == "g"), "Invalid SVG target permissions")
        pdf.require(isinstance(target["allowed_rects_svg"], list) and target["allowed_rects_svg"] and
                    isinstance(target["protected_rects_svg"], list), "Declare immutable SVG masks")
        for box in target["allowed_rects_svg"] + target["protected_rects_svg"]:
            pdf.require(pdf.contains([0, 0, width, height], pdf.rectangle(box)),
                        "SVG mask exceeds the sheet")
        for node in index[name].iter():
            element = node.attrib["id"]
            pdf.require(element not in owners, "Editable SVG target subtrees must not overlap")
            owners[element] = name
    for target in targets.values():
        for box in target["allowed_rects_svg"]:
            pad = pdf.BORDER_PX * 72 / pdf.DPI
            expanded = [box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad]
            pdf.require(not any(pdf.intersects(expanded, fixed)
                                for other in targets.values()
                                for fixed in other["protected_rects_svg"]),
                        "SVG allowed mask intersects a protected region")
    pdf.require(isinstance(contract["bindings"], list), "SVG bindings must be a list")
    seen, pairs, ids = set(), set(), set()
    for binding in contract["bindings"]:
        pdf.fields(binding, ("id", "view", "fact", "unit", "element", "attribute"),
                   ("factor", "offset", "template"))
        identifier(binding["id"], "Binding")
        pdf.require(binding["id"] not in ids, "Duplicate SVG binding ID")
        ids.add(binding["id"])
        view, fact = binding["view"], binding["fact"]
        pdf.require(view in targets and fact in brief["dimensions"] and
                    view in brief["revision"]["dependencies"].get(fact, []),
                    "SVG bindings must name a declared fact/view dependency")
        pdf.require(owners.get(binding["element"]) == view, "SVG binding element is outside its view")
        node, attribute = index[binding["element"]], binding["attribute"]
        pdf.require((binding["element"], attribute) not in seen, "Duplicate SVG element/attribute binding")
        seen.add((binding["element"], attribute))
        pdf.require(brief["dimensions"][fact]["unit"] == binding["unit"], "SVG binding fact unit changed")
        if attribute == "text":
            pdf.fields(binding, ("id", "view", "fact", "unit", "element", "attribute", "template"))
            template = binding["template"]
            pdf.require(tag(node) == "text" and targets[view]["text"] and
                        isinstance(template, str) and "{value}" in template and "{unit}" in template and
                        "{" not in template.replace("{value}", "").replace("{unit}", "") and
                        "}" not in template.replace("{value}", "").replace("{unit}", ""),
                        "SVG bound text must use {value} and {unit} without formatting")
        else:
            pdf.fields(binding, ("id", "view", "fact", "unit", "element", "attribute", "factor", "offset"))
            pdf.require(attribute in targets[view]["attributes"] and attribute in node.attrib and
                        attribute != "points", "SVG numeric binding requires an allowed numeric attribute")
            pdf.require(pdf.finite(binding["factor"]) != 0, "SVG binding factor must be nonzero")
            pdf.finite(binding["offset"])
        pairs.add((fact, view))
    expected = {(fact, view) for fact, views in brief["revision"]["dependencies"].items() for view in views}
    pdf.require(pairs == expected, "Bind every declared fact/view dependency")
    return root, index, owners


def binding_value(binding, brief):
    fact = brief["dimensions"][binding["fact"]]
    if binding["attribute"] == "text":
        return binding["template"].replace("{value}", str(fact["value"])).replace("{unit}", fact["unit"])
    return format(pdf.finite(fact["value"] * binding["factor"] + binding["offset"]), ".12g")


def measurements(contract, brief, content):
    _, index, _ = checked_contract(contract, brief, content)
    results = []
    for binding in contract["bindings"]:
        node, attribute = index[binding["element"]], binding["attribute"]
        expected = binding_value(binding, brief)
        actual = node.text if attribute == "text" else node.attrib[attribute]
        pdf.require(actual == expected if attribute == "text" else
                    math.isclose(number(actual), number(expected), abs_tol=1e-8, rel_tol=0),
                    f"SVG binding {binding['id']} does not match sourced fact")
        results.append({"id": binding["id"], "view": binding["view"],
                        "element": binding["element"], "attribute": attribute, "value": expected})
    return {"status": "passed-declared-bindings", "bindings": results,
            "limits": "Declared SVG facts only; NTS proportions, not engineering or arbitrary notes"}


def initialize(source, destination, brief, contract):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    pdf.require(not destination.exists(), "Destination already exists; choose a new project")
    inspected, content = intake(source), source.read_bytes()
    snapshot = make_snapshot(brief)
    pdf.requirements.validate(brief.get("requirements", []))
    pdf.require(snapshot is not None and "deliverable" in brief and
                snapshot["identity"]["parent_id"] is None, "A new tracked sourced brief is required")
    measurements(contract, brief, content)
    with tempfile.TemporaryDirectory(prefix="archkit-svg-intake-") as directory:
        rendered = Path(directory) / "baseline.pdf"
        render(content, rendered)
        baseline_intake = pdf.intake(rendered)
        destination.mkdir(parents=True)
        shutil.copyfile(source, destination / "source.svg")
        shutil.copyfile(rendered, destination / "baseline.pdf")
    shutil.copytree(Path(__file__).parent, destination / "runtime" / "archkit",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copyfile(Path(__file__).parent.parent / "drawing_revision.py", pdf.runtime_command(destination))
    pdf.write_json(destination / "project.json", {
        "schema_version": 1, "mode": "bounded-nts-svg",
        "source_sha256": inspected["source_sha256"], "svg_intake": inspected,
        "baseline_pdf_sha256": pdf.digest(destination / "baseline.pdf"),
        "intake": baseline_intake, "baseline": snapshot,
        "environment": pdf.environment(), "coordination": contract,
    })
    (destination / "revisions").mkdir()
    return {"project": str(destination), "status": "intake-only",
            "baseline": snapshot["identity"]["id"]}


def read_project(project):
    root = Path(project).resolve()
    data = pdf.load_json(root / "project.json")
    pdf.fields(data, ("schema_version", "mode", "source_sha256", "svg_intake",
                      "baseline_pdf_sha256", "intake", "baseline", "environment", "coordination"))
    pdf.require(data["schema_version"] == 1 and data["mode"] == "bounded-nts-svg",
                "Unsupported SVG project mode")
    validate_snapshot(data["baseline"])
    pdf.require(data["environment"] == pdf.environment(), "SVG runtime/dependency environment changed")
    pdf.require(intake(root / "source.svg") == data["svg_intake"] and
                pdf.digest(root / "source.svg") == data["source_sha256"], "Authoritative SVG source changed")
    pdf.require(pdf.digest(root / "baseline.pdf") == data["baseline_pdf_sha256"] and
                pdf.intake(root / "baseline.pdf") == data["intake"], "Rendered SVG baseline changed")
    with tempfile.TemporaryDirectory(prefix="archkit-svg-baseline-") as directory:
        rendered = Path(directory) / "baseline.pdf"
        render((root / "source.svg").read_bytes(), rendered)
        pdf.require(pdf.digest(rendered) == data["baseline_pdf_sha256"], "SVG baseline render is stale")
    measurements(data["coordination"], data["baseline"]["brief"], (root / "source.svg").read_bytes())
    return root, data


def apply_proposal(content, data, parent, proposal):
    pdf.fields(proposal, ("schema_version", "revision_id", "parent_id", "source_sha256",
                          "delta", "targets"), ("updates", "preserve", "brief_updates",
                                               "requirements", "workspace_context"))
    identifier(proposal["revision_id"], "Revision")
    pdf.require(type(proposal["schema_version"]) is int and proposal["schema_version"] == 1 and
                proposal["source_sha256"] == data["source_sha256"],
                "SVG proposal schema/source mismatch")
    pdf.require(proposal["parent_id"] == parent["identity"]["id"], "SVG proposal has a stale parent")
    next_brief = advance_revision(parent["brief"], proposal["revision_id"], proposal["delta"],
                                  updates=proposal.get("updates"), preserve=proposal.get("preserve", ()),
                                  brief_updates=proposal.get("brief_updates"))
    pdf.requirements.bind_edit(next_brief, proposal)
    pdf.requirements.advance(next_brief, proposal.get("requirements"))
    if "workspace_context" in proposal:
        from .workbench import validate_context
        validate_context(proposal["workspace_context"], data, parent, proposal)
    require_modeling_ready(next_brief)
    contract = data["coordination"]
    root, index, owners = checked_contract(contract, next_brief, content)
    pdf.require(isinstance(proposal["targets"], list) and proposal["targets"], "SVG proposal needs targets")
    selected, masks = set(), []
    bound = {(item["element"], item["attribute"]) for item in contract["bindings"]}
    original = deepcopy(index)
    for target in proposal["targets"]:
        pdf.fields(target, ("id", "detail", "reason", "operations"))
        name = target["id"]
        pdf.require(name in contract["targets"] and name not in selected, "Unknown/duplicate SVG target")
        pdf.require(all(isinstance(target[key], str) and target[key].strip() for key in ("detail", "reason")),
                    "SVG target identity and reason required")
        selected.add(name)
        settings = contract["targets"][name]
        pdf.require(isinstance(target["operations"], list), "SVG operations must be a list")
        for operation in target["operations"]:
            kind = operation.get("kind") if isinstance(operation, dict) else None
            if kind == "set":
                pdf.fields(operation, ("kind", "element", "attributes"))
                element, attributes = operation["element"], operation["attributes"]
                pdf.require(owners.get(element) == name and isinstance(attributes, dict) and attributes and
                            set(attributes) <= set(settings["attributes"]) and
                            all(isinstance(value, str) for value in attributes.values()),
                            "SVG edit is outside target permissions")
                pdf.require(not any((element, key) in bound for key in attributes),
                            "Manual SVG edit conflicts with a fact binding")
                pdf.require(set(attributes) <= index[element].attrib.keys(),
                            "SVG set changes existing attributes only")
                index[element].attrib.update(attributes)
            elif kind == "text":
                pdf.fields(operation, ("kind", "element", "text"))
                element = operation["element"]
                pdf.require(owners.get(element) == name and settings["text"] and
                            tag(index[element]) == "text" and (element, "text") not in bound and
                            isinstance(operation["text"], str),
                            "SVG text edit is outside permissions or conflicts with a fact binding")
                index[element].text = operation["text"]
            elif kind == "append":
                pdf.fields(operation, ("kind", "svg"))
                pdf.require(settings["append"] and isinstance(operation["svg"], str) and
                            "<!" not in operation["svg"] and "<?" not in operation["svg"],
                            "SVG append requires an authorized group without declarations")
                try:
                    node = ET.fromstring(operation["svg"])
                except ET.ParseError as error:
                    raise ValueError(f"Invalid appended SVG: {error}") from error
                pdf.require(tag(node) in SHAPES and not list(node), "Append a single SVG primitive only")
                index[name].append(node)
            else:
                raise ValueError("SVG operations support set, text or append only")
        height = data["svg_intake"]["paper_size_pt"][1]
        flip = lambda box: [box[0], height - box[3], box[2], height - box[1]]
        masks.append({"id": name, "page": 1, "detail": target["detail"], "reason": target["reason"],
                      "allowed_rects_pt": [flip(box) for box in settings["allowed_rects_svg"]],
                      "protected_rects_pt": [flip(box) for box in settings["protected_rects_svg"]]})
    for binding in contract["bindings"]:
        if binding["view"] in selected:
            node, attribute = index[binding["element"]], binding["attribute"]
            value = binding_value(binding, next_brief)
            if attribute == "text":
                node.text = value
            else:
                node.attrib[attribute] = value
    result = serialized(root)
    _, updated, _ = parse(result)
    def identity(node):
        return (node.tag, node.attrib, node.text, node.tail,
                [child.attrib["id"] for child in node])
    for element, node in original.items():
        if owners.get(element) not in selected:
            pdf.require(identity(node) == identity(updated[element]),
                        f"Protected SVG element changed: {element}")
    checks = measurements(contract, next_brief, result)
    return result, make_snapshot(next_brief), masks, checks


def saved_chain(root, data, revision_id):
    identifier(revision_id, "Revision")
    chain, seen, current = [], set(), revision_id
    while current != data["baseline"]["identity"]["id"]:
        pdf.require(current not in seen, "SVG revision history has a cycle")
        seen.add(current)
        folder = pdf.project_path(root, f"revisions/{current}")
        report = pdf.load_json(folder / "verification.json")
        pdf.fields(report, ("schema_version", "status", "source_sha256", "environment",
                            "proposal_sha256", "parent_report_sha256", "snapshot",
                            "checks", "files_sha256", "coordination_sha256"))
        pdf.require(report["schema_version"] == 1 and report["status"] == "checked-pending-review" and
                    report["source_sha256"] == data["source_sha256"] and
                    report["environment"] == pdf.environment(), "Stale SVG source/environment/report")
        pdf.require(report["coordination_sha256"] == review2d.hash_bytes(
            canonical(data["coordination"]).encode("utf-8")), "SVG target/binding contract changed")
        validate_snapshot(report["snapshot"])
        pdf.require(report["snapshot"]["identity"]["id"] == current, "SVG revision folder identity differs")
        pdf.require(pdf.digest(folder / "proposal.json") == report["proposal_sha256"],
                    "Saved SVG proposal changed")
        pdf.require(set(report["files_sha256"]) == {
            "drawing.svg", "drawing.pdf", "before-1.png", "after-1.png", "review-state.json", "review.html"},
            "SVG revision must hash the complete expected output set")
        for relative, expected in report["files_sha256"].items():
            pdf.require(pdf.digest(pdf.project_path(folder, relative)) == expected,
                        f"SVG revision artifact changed: {relative}")
        chain.append((pdf.load_json(folder / "proposal.json"), report, folder))
        current = report["snapshot"]["identity"]["parent_id"]
        identifier(current, "Parent")
    parent, parent_hash = data["baseline"], None
    content = (root / "source.svg").read_bytes()
    for proposal, report, folder in reversed(chain):
        pdf.require(report["parent_report_sha256"] == parent_hash, "Stale SVG parent report binding")
        content, snapshot, _, _ = apply_proposal(content, data, parent, proposal)
        pdf.require(snapshot == report["snapshot"] and
                    content == (folder / "drawing.svg").read_bytes(), "SVG proposal replay differs")
        parent, parent_hash = snapshot, pdf.digest(folder / "verification.json")
    return content, parent, parent_hash


def build(root, data, proposal, before_content, parent, output):
    content, snapshot, masks, semantic = apply_proposal(before_content, data, parent, proposal)
    output = Path(output)
    pdf.require(not output.exists(), "Output exists; never overwrite a SVG candidate")
    output.mkdir(parents=True)
    (output / "drawing.svg").write_bytes(content)
    with tempfile.TemporaryDirectory(prefix="archkit-svg-before-") as directory:
        before = Path(directory) / "before.pdf"
        render(before_content, before)
        render(content, output / "drawing.pdf")
        checks = pdf.compare(before, output / "drawing.pdf", masks, output)
        checks["coordination"] = semantic
        if "requirements" in snapshot["brief"]:
            checks["requirements"] = pdf.requirements.evaluate(
                snapshot["brief"]["requirements"], snapshot["brief"])
        checks["svg"] = {"protected_element_inventory": "unchanged",
                         "source_sha256": data["source_sha256"],
                         "candidate_sha256": pdf.digest(output / "drawing.svg"),
                         "target_ids": [target["id"] for target in proposal["targets"]]}
        parent_packet = (None if parent["identity"]["parent_id"] is None else review2d.read_packet(
            root / "revisions" / parent["identity"]["id"] / "review-state.json")[0]["sha256"])
        review2d.write(output, data, snapshot, parent, before, checks, parent_packet, masks)
    return snapshot, checks


def revise(project, proposal):
    root, data = read_project(project)
    before_content, parent, parent_hash = saved_chain(root, data, proposal.get("parent_id"))
    identifier(proposal.get("revision_id"), "Revision")
    output = pdf.project_path(root, f"revisions/{proposal['revision_id']}")
    snapshot, checks = build(root, data, proposal, before_content, parent, output)
    pdf.write_json(output / "proposal.json", proposal)
    pdf.write_json(output / "verification.json", {
        "schema_version": 1, "status": "checked-pending-review",
        "source_sha256": data["source_sha256"], "environment": pdf.environment(),
        "proposal_sha256": pdf.digest(output / "proposal.json"),
        "parent_report_sha256": parent_hash, "snapshot": snapshot, "checks": checks,
        "coordination_sha256": review2d.hash_bytes(canonical(data["coordination"]).encode("utf-8")),
        "files_sha256": {path.name: pdf.digest(path) for path in sorted(output.iterdir())
                         if path.name != "proposal.json"},
    })
    return {"status": "checked-pending-review", "revision": snapshot["identity"]["id"],
            "review_page": str(output / "review.html"), "svg": str(output / "drawing.svg")}


def verify(project, revision_id, output=None, include_packet=False):
    root, data = read_project(project)
    saved_chain(root, data, revision_id)
    pdf.require(revision_id != data["baseline"]["identity"]["id"], "Baseline is intake-only")
    folder = pdf.project_path(root, f"revisions/{revision_id}")
    proposal = pdf.load_json(folder / "proposal.json")
    report = pdf.load_json(folder / "verification.json")
    before, parent, _ = saved_chain(root, data, proposal["parent_id"])

    def regenerate(destination):
        snapshot, checks = build(root, data, proposal, before, parent, destination)
        pdf.require(snapshot == report["snapshot"] and checks == report["checks"],
                    "SVG regenerated measurements differ")
        for relative, expected in report["files_sha256"].items():
            pdf.require(pdf.digest(destination / relative) == expected,
                        f"SVG regenerated artifact differs: {relative}")
    if output is not None:
        output = Path(output).resolve()
        pdf.require(not output.is_relative_to(root / "revisions") and
                    not (root / "revisions").is_relative_to(output),
                    "SVG regeneration cannot write inside or contain the revision store")
        regenerate(output)
    else:
        with tempfile.TemporaryDirectory(prefix="archkit-svg-verify-") as directory:
            regenerate(Path(directory) / "regenerated")
    result = {"status": "verified-pending-review", "revision": revision_id,
              "review_page": str(folder / "review.html"),
              "regenerated_output": str(output) if output else None}
    return {**result, **review2d.handoff(root, revision_id)} if include_packet else result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("intake")
    inspect.add_argument("source", type=Path)
    init = commands.add_parser("init")
    init.add_argument("source", type=Path)
    init.add_argument("destination", type=Path)
    init.add_argument("--brief", type=Path, required=True)
    init.add_argument("--contract", type=Path, required=True)
    edit = commands.add_parser("revise")
    edit.add_argument("project", type=Path)
    edit.add_argument("--proposal", type=Path, required=True)
    check = commands.add_parser("verify")
    check.add_argument("project", type=Path)
    check.add_argument("--revision", required=True)
    check.add_argument("--output", type=Path)
    check.add_argument("--include-packet", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "intake":
            result = intake(args.source)
        elif args.command == "init":
            result = initialize(args.source, args.destination, pdf.load_json(args.brief),
                                pdf.load_json(args.contract))
        elif args.command == "revise":
            result = revise(args.project, pdf.load_json(args.proposal))
        else:
            result = verify(args.project, args.revision, args.output, args.include_packet)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError) as error:
        parser.exit(1, f"SVG operation failed: {error}\n"
                    "Source/earlier revisions are unchanged. Retain any failed candidate; use a new ID.\n")
