"""Immutable PDF markup with checked source, lineage and protected rendering."""

import argparse
from hashlib import sha256
from html import escape
from importlib.metadata import version
from io import BytesIO
import json
import math
from pathlib import Path
import shutil
import tempfile

from PIL import Image, ImageChops, ImageDraw
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.errors import PdfReadError
import pypdfium2 as pdfium
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from . import VERSION
from . import coordination, review2d, requirements
from .shared.revision import (
    advance_revision, canonical, identifier, make_snapshot,
    require_modeling_ready, validate_snapshot,
)

DPI = 300
BORDER_PX = 2
TILE_PX = 1024
PREVIEW_DPI = 72
MAX_RENDER_PIXELS = 200_000_000
DEPS = ("pypdf", "pypdfium2", "reportlab", "Pillow")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def dereference(value):
    return value.get_object() if hasattr(value, "get_object") else value


def write_json(path, data):
    Path(path).write_text(canonical(data) + "\n", encoding="utf-8")


def load_json(path):
    def duplicates(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"Duplicate JSON key: {key}")
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=duplicates)


def fields(data, required, optional=()):
    require(isinstance(data, dict) and set(required) <= data.keys()
            and data.keys() <= set(required) | set(optional),
            f"Expected fields {required}; optional {optional}")


def finite(value):
    require(type(value) in (int, float) and math.isfinite(value),
            "Coordinates and dimensions must be finite numbers")
    return float(value)


def point(value):
    require(isinstance(value, list) and len(value) == 2, "Expected a 2D point")
    return tuple(finite(item) for item in value)


def rectangle(value):
    require(isinstance(value, list) and len(value) == 4, "Expected [x0,y0,x1,y1]")
    x0, y0, x1, y1 = map(finite, value)
    require(x0 < x1 and y0 < y1, "Rectangle must have positive extents")
    return x0, y0, x1, y1


def contains(outer, inner):
    return (outer[0] <= inner[0] and outer[1] <= inner[1]
            and outer[2] >= inner[2] and outer[3] >= inner[3])


def intersects(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def environment():
    root = Path(__file__).parent.parent
    return {
        "version": VERSION,
        "dependencies": {name: version(name) for name in DEPS},
        "runtime_sha256": {
            path.relative_to(root).as_posix(): digest(path)
            for path in sorted(root.rglob("*"))
            if path.is_file() and path.suffix in (".py", ".html")
        },
        "verification": {"dpi": DPI, "tile_px": TILE_PX, "preview_dpi": PREVIEW_DPI,
                         "mask_border_px": BORDER_PX,
                         "outside_mask_tolerance": 0},
    }


def reader(path):
    result = PdfReader(path, strict=True)
    require(not result.is_encrypted, "Encrypted PDFs are not supported")
    require(not result.get_fields(), "PDF form fields/signatures are not supported")
    root = result.trailer["/Root"]
    require(not any(key in root for key in
                    ("/Perms", "/AcroForm", "/OCProperties", "/OpenAction", "/AA")),
            "Signed, layered, interactive or form PDFs require a qualified adapter")
    require("/JavaScript" not in dereference(root.get("/Names", {})),
            "PDF JavaScript is not supported")
    return result


def page_info(page, index):
    media = list(map(float, page.mediabox))
    crop = list(map(float, page.cropbox))
    unit = finite(float(page.get("/UserUnit", 1)))
    rotation = int(page.rotation)
    require(unit == 1 and rotation == 0,
            "This alpha supports UserUnit=1 and unrotated PDF pages only")
    require(contains(media, crop), "CropBox must be inside MediaBox")
    width, height = crop[2] - crop[0], crop[3] - crop[1]
    require(width > 0 and height > 0, "Invalid PDF page size")
    require(math.ceil(width * (DPI / 72)) * math.ceil(height * (DPI / 72))
            <= MAX_RENDER_PIXELS, "Page exceeds the qualified render pixel limit")
    resources = dereference(page.get("/Resources", {}))
    fonts = dereference(resources.get("/Font", {}))
    text = page.extract_text() or ""
    images = len(page.images)
    content = page.get_contents()
    operators = {operator for _, operator in content.operations} if content else set()
    has_paths = bool(operators & {b"m", b"l", b"c", b"re", b"S", b"f", b"f*"})
    kind = "mixed" if images and (text or has_paths) else (
        "raster" if images else "vector" if text or has_paths else "empty")
    return {
        "page": index, "media_box_pt": media, "crop_box_pt": crop,
        "width_pt": width, "height_pt": height, "rotation": rotation,
        "user_unit": unit, "content_kind": kind,
        "fonts": sorted(str(value.get_object().get("/BaseFont", "unknown"))
                        for value in fonts.values()),
        "text_characters": len(text), "image_count": images,
        "annotation_count": len(dereference(page.get("/Annots", []))),
    }


def intake(path):
    path = Path(path)
    require(path.is_file() and path.read_bytes()[:5] == b"%PDF-",
            "Input must be a complete readable PDF, regardless of filename extension")
    pdf = reader(path)
    return {"schema_version": 1, "source_sha256": digest(path),
            "page_count": len(pdf.pages),
            "pages": [page_info(page, i + 1) for i, page in enumerate(pdf.pages)],
            "mode": "additive-markup-only",
            "limits": [
                "No deletion, white-out, redaction or semantic CAD editing",
                "No structural, electrical, envelope or construction approval",
                "Raster text/OCR does not establish dimensional truth",
            ]}


def project_path(root, relative):
    root = Path(root).resolve()
    path = (root / relative).resolve()
    require(path.is_relative_to(root) and path != root,
            "Project path must remain inside the project")
    return path


def runtime_command(root):
    return root / "runtime" / "drawing_revision.py"


def initialize(source, destination, brief, coordination_contract=None):
    destination = Path(destination).resolve()
    source = Path(source).resolve()
    require(not destination.exists(), "Destination already exists; choose a new project")
    inspected = intake(source)
    snapshot = make_snapshot(brief)
    require(snapshot is not None, "A tracked sourced brief is required")
    require("deliverable" in brief, "A sourced immediate-deliverable contract is required")
    require(snapshot["brief"]["revision"]["parent_id"] is None,
            "Initialize with a new root revision, not an existing history")
    requirements.validate(brief.get("requirements", []))
    if coordination_contract is not None:
        coordination.checked(coordination_contract, brief, inspected)
    # Unresolved strategy decisions may be recorded at intake, but block publication.
    destination.mkdir(parents=True)
    shutil.copyfile(source, destination / "source.pdf")
    shutil.copytree(Path(__file__).parent, destination / "runtime" / "archkit",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copyfile(Path(__file__).parent.parent / "drawing_revision.py",
                    runtime_command(destination))
    write_json(destination / "project.json", {
        "schema_version": 1, "mode": "additive-markup-only",
        "source_sha256": inspected["source_sha256"], "intake": inspected,
        "baseline": snapshot, "environment": environment(),
        "coordination": coordination_contract,
    })
    (destination / "revisions").mkdir()
    return {"project": str(destination), "baseline": snapshot["identity"]["id"],
            "status": "intake-only", "command": str(runtime_command(destination))}


def read_project(root):
    root = Path(root).resolve()
    data = load_json(root / "project.json")
    fields(data, ("schema_version", "mode", "source_sha256", "intake",
                  "baseline", "environment"), ("coordination",))
    require(data["schema_version"] == 1 and data["mode"] == "additive-markup-only",
            "Unsupported project schema or mode")
    validate_snapshot(data["baseline"])
    require(digest(root / "source.pdf") == data["source_sha256"],
            "Authoritative source PDF changed")
    require(data["intake"] == intake(root / "source.pdf"), "Source intake is stale")
    require(data["environment"] == environment(),
            "Runtime/dependency environment changed; qualify migration explicitly")
    if data.get("coordination") is not None:
        coordination.checked(data["coordination"], data["baseline"]["brief"], data["intake"])
    return root, data


def operation_bounds(operation):
    require(isinstance(operation, dict), "Operation must be an object")
    kind = operation.get("kind")
    if kind == "text":
        fields(operation, ("kind", "at", "text", "size_pt"))
        x, y = point(operation["at"])
        text = operation["text"]
        require(isinstance(text, str) and text.strip() and
                all(32 <= ord(char) <= 126 for char in text),
                "Markup text must be printable ASCII; font substitution is not supported")
        size = finite(operation["size_pt"])
        require(4 <= size <= 48, "Text size must be 4-48 paper points")
        width = pdfmetrics.stringWidth(text, "Helvetica", size)
        # Conservative font extent, including descenders and raster edge coverage.
        return (x - size / 4, y - size / 3, x + width + size / 4, y + size)
    if kind == "line":
        fields(operation, ("kind", "start", "end", "width_pt"))
        a, b = point(operation["start"]), point(operation["end"])
        require(a != b, "Line must have nonzero length")
        width = finite(operation["width_pt"])
        require(0.1 <= width <= 5, "Line width must be 0.1-5 paper points")
        pad = width / 2 + 0.5
        return min(a[0], b[0]) - pad, min(a[1], b[1]) - pad, \
            max(a[0], b[0]) + pad, max(a[1], b[1]) + pad
    if kind == "rectangle":
        fields(operation, ("kind", "rect_pt", "width_pt"))
        box = rectangle(operation["rect_pt"])
        width = finite(operation["width_pt"])
        require(0.1 <= width <= 5, "Line width must be 0.1-5 paper points")
        pad = width / 2 + 0.5
        return box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
    raise ValueError("Only additive text, line and unfilled rectangle markup is supported")


def validate_proposal(proposal, data, parent_snapshot):
    fields(proposal, ("schema_version", "revision_id", "parent_id", "source_sha256",
                      "delta", "targets"), ("updates", "preserve", "brief_updates", "view_settings",
                                            "requirements", "workspace_context"))
    require(type(proposal["schema_version"]) is int and proposal["schema_version"] == 1,
            "Unsupported proposal schema")
    identifier(proposal["revision_id"], "Revision")
    require(proposal["source_sha256"] == data["source_sha256"],
            "Proposal identifies a different source")
    require(proposal["parent_id"] == parent_snapshot["identity"]["id"],
            "Proposal parent does not match the selected revision")
    require(isinstance(proposal["targets"], list) and proposal["targets"],
            "At least one explicit markup target is required")
    used = set()
    for target in proposal["targets"]:
        fields(target, ("id", "page", "detail", "reason", "allowed_rects_pt",
                        "protected_rects_pt", "operations"))
        identifier(target["id"], "Target")
        require(target["id"] not in used, "Target IDs must be unique")
        used.add(target["id"])
        require(type(target["page"]) is int and
                1 <= target["page"] <= data["intake"]["page_count"], "Invalid target page")
        require(all(isinstance(target[key], str) and target[key].strip()
                    for key in ("detail", "reason")), "Detail identity and reason are required")
        page = data["intake"]["pages"][target["page"] - 1]
        frame = [0, 0, page["width_pt"], page["height_pt"]]
        require(isinstance(target["allowed_rects_pt"], list) and target["allowed_rects_pt"],
                "Explicit allowed rectangles are required")
        require(isinstance(target["protected_rects_pt"], list), "Protected regions must be a list")
        allowed = [rectangle(item) for item in target["allowed_rects_pt"]]
        protected = [rectangle(item) for item in target["protected_rects_pt"]]
        for box in allowed + protected:
            require(contains(frame, box), "Region extends outside the displayed CropBox")
        for box in allowed:
            pad = BORDER_PX * 72 / DPI
            expanded = (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad)
            for fixed in protected:
                require(not intersects(expanded, fixed),
                        "Allowed change mask intersects a protected region")
        require(isinstance(target["operations"], list),
                "Each target requires a markup operations list")
        for operation in target["operations"]:
            bounds = operation_bounds(operation)
            require(any(contains(box, bounds) for box in allowed),
                    "Markup including stroke/font extents must fit an allowed rectangle")
    # Protect regions across targets too, not only within each target.
    for target in proposal["targets"]:
        for other in proposal["targets"]:
            if target["page"] != other["page"]:
                continue
            for box in target["allowed_rects_pt"]:
                pad = BORDER_PX * 72 / DPI
                expanded = (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad)
                require(not any(intersects(expanded, fixed)
                                for fixed in other["protected_rects_pt"]),
                        "Change mask intersects another target's protected region")
    next_brief = advance_revision(
        parent_snapshot["brief"], proposal["revision_id"], proposal["delta"],
        updates=proposal.get("updates"), preserve=proposal.get("preserve", ()),
        brief_updates=proposal.get("brief_updates"))
    requirements.bind_edit(next_brief, proposal)
    requirements.advance(next_brief, proposal.get("requirements"))
    if "workspace_context" in proposal:
        from .workbench import validate_context
        validate_context(proposal["workspace_context"], data, parent_snapshot, proposal)
    require_modeling_ready(next_brief)
    changed_bindings = coordination.validate_delta(
        data.get("coordination"), parent_snapshot["brief"], next_brief, data["intake"], proposal)
    for target in proposal["targets"]:
        require(target["operations"] or any(
            item["page"] == target["page"] and
            any(contains(box, item["bounds"]) for box in target["allowed_rects_pt"])
            for item in changed_bindings),
            "Each target requires markup or a changed bound annotation")
    return make_snapshot(next_brief)


def saved_chain(root, data, revision_id):
    baseline = data["baseline"]
    identifier(revision_id, "Revision")
    if revision_id == baseline["identity"]["id"]:
        return [], baseline, None
    chain, seen = [], set()
    current = revision_id
    while current != baseline["identity"]["id"]:
        require(current not in seen, "Revision history has a cycle")
        seen.add(current)
        folder = project_path(root, f"revisions/{current}")
        report = load_json(folder / "verification.json")
        fields(report, ("schema_version", "status", "source_sha256", "environment",
                        "proposal_sha256", "parent_report_sha256", "snapshot",
                        "checks", "files_sha256", "coordination_sha256"))
        require(report["schema_version"] == 1 and report["status"] == "checked-pending-review",
                "Unsupported or unchecked revision report")
        require(report["source_sha256"] == data["source_sha256"] and
                report["environment"] == environment(), "Revision source/environment is stale")
        require(report["coordination_sha256"] == review2d.hash_bytes(
            canonical(data.get("coordination")).encode("utf-8")),
            "Coordination font/scale/dependency contract changed")
        validate_snapshot(report["snapshot"])
        require(report["snapshot"]["identity"]["id"] == current,
                "Revision folder and identity differ")
        require(digest(folder / "proposal.json") == report["proposal_sha256"],
                "Saved proposal changed")
        expected = {"drawing.pdf", "review.html"}
        if data.get("coordination") is not None:
            expected.add("review-state.json")
        expected |= {f"{kind}-{page}.png" for kind in ("before", "after")
                     for page in range(1, data["intake"]["page_count"] + 1)}
        require(set(report["files_sha256"]) == expected,
                "Revision must hash the complete expected output set")
        for relative, expected_hash in report["files_sha256"].items():
            require(digest(project_path(folder, relative)) == expected_hash,
                    f"Revision artifact changed: {relative}")
        proposal = load_json(folder / "proposal.json")
        require(proposal["revision_id"] == current, "Proposal revision does not match folder")
        chain.append((proposal, report, folder))
        current = report["snapshot"]["identity"]["parent_id"]
        identifier(current, "Parent revision")
    chain.reverse()
    parent, parent_hash = baseline, None
    for proposal, report, folder in chain:
        require(report["parent_report_sha256"] == parent_hash, "Stale parent report binding")
        expected_snapshot = validate_proposal(proposal, data, parent)
        require(expected_snapshot == report["snapshot"], "Revision brief does not match its proposal")
        parent, parent_hash = report["snapshot"], digest(folder / "verification.json")
    return [entry[0] for entry in chain], parent, parent_hash


def compose(source, proposals, output):
    writer = PdfWriter(clone_from=reader(source))
    for proposal in proposals:
        by_page = {}
        for target in proposal["targets"]:
            by_page.setdefault(target["page"], []).extend(target["operations"])
        for index, operations in by_page.items():
            page = writer.pages[index - 1]
            crop = list(map(float, page.cropbox))
            buf = BytesIO()
            drawing = canvas.Canvas(buf, pagesize=(crop[2] - crop[0], crop[3] - crop[1]),
                                    invariant=1, pageCompression=1)
            drawing.setStrokeColorRGB(0.75, 0.05, 0.05)
            drawing.setFillColorRGB(0.75, 0.05, 0.05)
            for op in operations:
                if op["kind"] == "text":
                    drawing.setFont("Helvetica", op["size_pt"])
                    drawing.drawString(*op["at"], op["text"])
                elif op["kind"] == "line":
                    drawing.setLineWidth(op["width_pt"])
                    drawing.line(*op["start"], *op["end"])
                else:
                    drawing.setLineWidth(op["width_pt"])
                    x0, y0, x1, y1 = op["rect_pt"]
                    drawing.rect(x0, y0, x1 - x0, y1 - y0, fill=0, stroke=1)
            drawing.showPage()
            drawing.save()
            overlay = PdfReader(buf).pages[0]
            page.merge_transformed_page(
                overlay, Transformation().translate(crop[0], crop[1]), expand=False)
    with Path(output).open("wb") as stream:
        writer.write(stream)


def render_image(page, scale, crop=(0, 0, 0, 0)):
    bitmap = page.render(scale=scale, crop=crop, may_draw_forms=False, draw_annots=True)
    try:
        return bitmap.to_pil().convert("RGB")
    finally:
        bitmap.close()


def tile_crop(width, height, x, y, tile_width, tile_height):
    # PDFium rounds crop pixels upward. A quarter-pixel interior value avoids
    # floating-point ceil drift while keeping the exact global pixel transform.
    return tuple((pixels - 0.25) * 72 / DPI if pixels else 0
                 for pixels in (x, height - y - tile_height, width - x - tile_width, y))


def page_boxes(path):
    pdf = reader(path)
    return [[list(map(float, getattr(page, attr))) for attr in
             ("mediabox", "cropbox", "trimbox", "bleedbox", "artbox")]
            + [page.rotation, page.get("/UserUnit", 1)]
            for page in pdf.pages]


def compare(before, after, targets, output):
    require(page_boxes(before) == page_boxes(after),
            "Page count/order, physical boxes, rotation or UserUnit changed")
    checks = []
    with pdfium.PdfDocument(before) as prior, pdfium.PdfDocument(after) as pending:
        for offset in range(len(pending)):
            old_page, new_page = prior[offset], pending[offset]
            try:
                require(old_page.get_size() == new_page.get_size(),
                        "Rendered page dimensions changed")
                index = offset + 1
                scale = DPI / 72
                paper_width, paper_height = new_page.get_size()
                width, height = math.ceil(paper_width * scale), math.ceil(paper_height * scale)
                page_targets = [item for item in targets if item["page"] == index]
                seen = {item["id"]: False for item in page_targets}
                changed_count, tile_count = 0, 0
                for y in range(0, height, TILE_PX):
                    for x in range(0, width, TILE_PX):
                        tw, th = min(TILE_PX, width - x), min(TILE_PX, height - y)
                        crop = tile_crop(width, height, x, y, tw, th)
                        old = render_image(old_page, scale, crop)
                        new = render_image(new_page, scale, crop)
                        require(old.size == new.size == (tw, th), "Tile dimensions changed")
                        mask = Image.new("L", old.size, 0)
                        draw = ImageDraw.Draw(mask)
                        for item in page_targets:
                            for x0, y0, x1, y1 in item["allowed_rects_pt"]:
                                draw.rectangle((
                                    math.floor(x0 * scale) - BORDER_PX - x,
                                    math.floor((paper_height - y1) * scale) - BORDER_PX - y,
                                    math.ceil(x1 * scale) + BORDER_PX - x,
                                    math.ceil((paper_height - y0) * scale) + BORDER_PX - y), fill=255)
                        channels = ImageChops.difference(old, new).split()
                        changed = ImageChops.lighter(
                            ImageChops.lighter(channels[0], channels[1]),
                            channels[2]).point(lambda value: 255 if value else 0)
                        outside = ImageChops.multiply(changed, ImageChops.invert(mask))
                        require(outside.getbbox() is None,
                                f"Page {index}: pixels changed outside the declared mask")
                        changed_count += changed.histogram()[255]
                        tile_count += 1
                        for item in page_targets:
                            if seen[item["id"]]:
                                continue
                            region = Image.new("L", old.size, 0)
                            region_draw = ImageDraw.Draw(region)
                            for x0, y0, x1, y1 in item["allowed_rects_pt"]:
                                region_draw.rectangle((
                                    math.floor(x0 * scale) - x,
                                    math.floor((paper_height - y1) * scale) - y,
                                    math.ceil(x1 * scale) - x,
                                    math.ceil((paper_height - y0) * scale) - y), fill=255)
                            seen[item["id"]] = ImageChops.multiply(changed, region).getbbox() is not None
                for target, visible in seen.items():
                    require(visible, f"Target {target}: markup produced no visible change")
                render_image(old_page, PREVIEW_DPI / 72).save(output / f"before-{index}.png")
                render_image(new_page, PREVIEW_DPI / 72).save(output / f"after-{index}.png")
                checks.append({"page": index, "outside_mask_changed_pixels": 0,
                               "changed_pixels": changed_count, "tiles_checked": tile_count,
                               "render_size_px": [width, height],
                               "target_ids": [item["id"] for item in page_targets]})
            finally:
                old_page.close()
                new_page.close()
    return {"dpi": DPI, "tile_px": TILE_PX, "preview_dpi": PREVIEW_DPI,
            "mask_border_px": BORDER_PX, "pages": checks,
            "physical_page_settings_preserved": True,
            "requested_markup_visible": True,
            "limitations": "Visual additive markup only; no semantic/engineering approval"}


def write_review(output, snapshot, checks):
    brief = snapshot["brief"]
    rows = "".join(
        f'<section><h2>Page {page["page"]}</h2><div class="pair">'
        f'<figure><figcaption>Prior reference</figcaption><img src="before-{page["page"]}.png"></figure>'
        f'<figure><figcaption>Pending markup</figcaption><img src="after-{page["page"]}.png"></figure>'
        '</div></section>' for page in checks["pages"])
    notes = "".join(f"<li>{escape(note)}</li>"
                    for note in brief["revision"]["open_decisions"])
    html = (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>Draft-punk | Markup comparison</title>'
        '<style>body{font:16px system-ui;margin:24px;background:#eee;color:#222}'
        '.pair{display:flex;gap:12px}figure{margin:0;width:50%}img{width:100%;background:white}'
        'figcaption{font-weight:bold}aside{background:#fff4cc;padding:16px}</style>'
        f'<h1>{escape(brief["name"])} / {escape(snapshot["identity"]["id"])}</h1>'
        '<aside><strong>Checked, pending human review. NOT FOR CONSTRUCTION.</strong>'
        '<p>This static comparison does not Apply changes, authorize a native write, '
        'or record user approval.</p></aside>'
        f'<p>{escape(brief["revision"]["delta"])}</p>'
        f'<p>Next deliverable: {escape(brief["deliverable"]["target"])}</p>'
        f'<h2>Unresolved coordination</h2><ul>{notes}</ul>'
        '<p>300-DPI tiled verification; 72-DPI display previews. Zero changed pixels '
        'outside predeclared masks plus a fixed '
        'two-pixel border. Markup is additive: underlying text and geometry remain.</p>'
        f'<p><a href="drawing.pdf">Open candidate PDF</a></p>{rows}</html>')
    (output / "review.html").write_text(html, encoding="utf-8")


def build(root, data, proposal, chain, snapshot, output):
    output = Path(output)
    require(not output.exists(), "Output already exists; choose a new destination")
    if data.get("coordination") is not None:
        coordination.validate_manual(
            data["coordination"],
            coordination.checked(data["coordination"], snapshot["brief"], data["intake"]),
            chain + [proposal])
    output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="archkit-prior-") as temp:
        before = Path(temp) / "prior.pdf"
        contract = data.get("coordination")
        parent = data["baseline"]
        for prior in chain:
            parent = validate_proposal(prior, data, parent)
        if chain:
            compose(root / "source.pdf", chain + coordination.overlay(
                contract, parent["brief"], data["intake"]), before)
        else:
            shutil.copyfile(root / "source.pdf", before)
        compose(root / "source.pdf", chain + [proposal] + coordination.overlay(
            contract, snapshot["brief"], data["intake"]), output / "drawing.pdf")
        checks = compare(before, output / "drawing.pdf", proposal["targets"], output)
        checks["coordination"] = coordination.measurements(contract, snapshot["brief"], data["intake"])
        if "requirements" in snapshot["brief"]:
            checks["requirements"] = requirements.evaluate(
                snapshot["brief"]["requirements"], snapshot["brief"])
        if contract is not None:
            parent_hash = (review2d.read_packet(
                root / "revisions" / proposal["parent_id"] / "review-state.json")[0]["sha256"]
                           if chain else None)
            review2d.write(output, data, snapshot, parent, before, checks, parent_hash,
                           proposal["targets"])
        else:
            write_review(output, snapshot, checks)
    return checks


def revise(project, proposal):
    require(isinstance(proposal, dict), "Proposal must be a JSON object")
    root, data = read_project(project)
    identifier(proposal.get("parent_id"), "Parent")
    chain, parent, parent_hash = saved_chain(root, data, proposal["parent_id"])
    snapshot = validate_proposal(proposal, data, parent)
    output = project_path(root, f"revisions/{proposal['revision_id']}")
    require(not output.exists(), "Revision already exists; never overwrite a revision")
    checks = build(root, data, proposal, chain, snapshot, output)
    write_json(output / "proposal.json", proposal)
    report = {
        "schema_version": 1, "status": "checked-pending-review",
        "source_sha256": data["source_sha256"], "environment": environment(),
        "proposal_sha256": digest(output / "proposal.json"),
        "parent_report_sha256": parent_hash, "snapshot": snapshot, "checks": checks,
        "coordination_sha256": review2d.hash_bytes(
            canonical(data.get("coordination")).encode("utf-8")),
        "files_sha256": {path.name: digest(path) for path in sorted(output.iterdir())
                         if path.name != "proposal.json"},
    }
    write_json(output / "verification.json", report)
    return {"status": report["status"], "revision": snapshot["identity"]["id"],
            "review_page": str(output / "review.html"), "pdf": str(output / "drawing.pdf")}


def verify(project, revision_id, output=None, include_packet=False):
    root, data = read_project(project)
    chain, snapshot, _ = saved_chain(root, data, revision_id)
    require(chain, "Baseline is intake-only; choose a generated revision")
    folder = project_path(root, f"revisions/{revision_id}")
    report = load_json(folder / "verification.json")
    def regenerate(destination):
        checks = build(root, data, chain[-1], chain[:-1], snapshot, destination)
        require(checks == report["checks"], "Recorded measurements do not match regeneration")
        for relative, expected in report["files_sha256"].items():
            require(digest(destination / relative) == expected,
                    f"Regenerated artifact differs: {relative}")
    if output is not None:
        output = Path(output).resolve()
        require(not output.is_relative_to(root / "revisions")
                and not (root / "revisions").is_relative_to(output),
                "Regeneration cannot write inside or contain the revision store")
        regenerate(output)
    else:
        with tempfile.TemporaryDirectory(prefix="archkit-verify-") as temp:
            regenerate(Path(temp) / "regenerated")
    result = {"status": "verified-pending-review", "revision": revision_id,
              "review_page": str(folder / "review.html"),
              "regenerated_output": str(output) if output else None}
    if include_packet:
        require(data.get("coordination") is not None,
                "Checked staged handoff requires a declared coordination contract")
        result = {**result, **review2d.handoff(root, revision_id)}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("intake")
    inspect.add_argument("source", type=Path)
    init = commands.add_parser("init")
    init.add_argument("source", type=Path)
    init.add_argument("destination", type=Path)
    init.add_argument("--brief", type=Path, required=True)
    init.add_argument("--coordination", type=Path)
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
            result = initialize(args.source, args.destination, load_json(args.brief),
                                load_json(args.coordination) if args.coordination else None)
        elif args.command == "revise":
            result = revise(args.project, load_json(args.proposal))
        else:
            result = verify(args.project, args.revision, args.output, args.include_packet)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, PdfReadError, pdfium.PdfiumError) as error:
        parser.exit(1, f"Drawing operation failed: {error}\n"
                    "Existing accepted inputs are unchanged. A failed candidate directory "
                    "may remain; inspect it and use a new revision ID.\n")


if __name__ == "__main__":
    main()
