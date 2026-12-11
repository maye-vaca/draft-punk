"""Portable 2D packet adapter using shared revision identities and pending Apply semantics."""

import base64
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image

from .shared.revision import canonical, validate_snapshot


def hash_bytes(value):
    return sha256(value).hexdigest()


def page_descriptor(page, output, prefix):
    from .pdf_revision import digest

    path = output / f"{prefix}-{page['page']}.png"
    with Image.open(path) as image:
        size = list(image.size)
    return {"page": page["page"], "crop_box_pt": page["crop_box_pt"],
            "media_box_pt": page["media_box_pt"], "preview_size_px": size,
            "image_sha256": digest(path),
            "png_base64": base64.b64encode(path.read_bytes()).decode("ascii")}


def descriptor(snapshot, pdf_path, intake, output, prefix):
    from .pdf_revision import digest

    result = {
        "snapshot": snapshot, "brief_json": canonical(snapshot["brief"]),
        "pdf_sha256": digest(pdf_path),
        "pages": [page_descriptor(page, output, prefix) for page in intake["pages"]],
    }
    if "requirements" in snapshot["brief"]:
        from .requirements import evaluate
        result["requirement_checks"] = evaluate(snapshot["brief"]["requirements"], snapshot["brief"])
    return result


def read_packet(path):
    from .pdf_revision import load_json, require, fields

    packet = load_json(path)
    fields(packet, ("schema_version", "payload", "sha256"))
    require(packet["schema_version"] == 1 and isinstance(packet["payload"], str) and
            hash_bytes(packet["payload"].encode("utf-8")) == packet["sha256"],
            "2D packet payload hash mismatch")
    data = json.loads(packet["payload"])
    fields(data, ("schema_version", "kind", "context", "parent_packet_sha256",
                  "parent", "candidate", "checks"), ("changes",))
    require(data["schema_version"] == 1 and data["kind"] == "architecture.2d-review",
            "Unsupported 2D review packet")
    for entry in (data["parent"], data["candidate"]):
        validate_snapshot(entry["snapshot"])
        require(entry["brief_json"] == canonical(entry["snapshot"]["brief"]),
                "Packet brief identity mismatch")
        for page in entry["pages"]:
            require(hash_bytes(base64.b64decode(page["png_base64"], validate=True))
                    == page["image_sha256"], "Packet page image changed")
    parent = data["parent"]["snapshot"]["identity"]
    require(data["candidate"]["snapshot"]["identity"]["parent_id"] == parent["id"],
            "Review packet must compare a direct parent")
    return packet, data


def write(output, data, snapshot, parent, before_pdf, checks, parent_packet_sha256, changes=()):
    from .pdf_revision import write_json

    context = {
        "source_sha256": data["source_sha256"],
        "baseline_identity": data["baseline"]["identity"],
        "environment": data["environment"],
        "coordination_sha256": hash_bytes(canonical(data.get("coordination")).encode("utf-8")),
    }
    if data["mode"] == "bounded-nts-svg":
        context.update({"source_format": "bounded-nts-svg",
                        "rendered_baseline_sha256": data["baseline_pdf_sha256"]})
    content = {
        "schema_version": 1, "kind": "architecture.2d-review", "context": context,
        "parent_packet_sha256": parent_packet_sha256,
        "parent": descriptor(parent, before_pdf, data["intake"], output, "before"),
        "candidate": descriptor(snapshot, output / "drawing.pdf", data["intake"], output, "after"),
        "checks": checks,
        "changes": [{key: target[key] for key in
                     ("id", "page", "detail", "reason", "allowed_rects_pt")}
                    for target in changes],
    }
    payload = canonical(content)
    packet = {"schema_version": 1, "payload": payload, "sha256": hash_bytes(payload.encode("utf-8"))}
    write_json(output / "review-state.json", packet)
    script_json = json.dumps(packet).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    (output / "review.html").write_text(template.replace("__PACKET__", script_json), encoding="utf-8")


def handoff(root, revision_id):
    from .pdf_revision import digest, load_json

    folder = root / "revisions" / revision_id
    packet, data = read_packet(folder / "review-state.json")
    report = load_json(folder / "verification.json")
    packet_json = canonical(packet)
    return {
        "event": "architecture.2d_handoff", "status": "verified-pending-human-apply",
        "revision": data["candidate"]["snapshot"]["identity"],
        "source_sha256": data["context"]["source_sha256"],
        "verification_report_sha256": digest(folder / "verification.json"),
        "review_packet_json": packet_json,
        "review_packet_sha256": hash_bytes(packet_json.encode("utf-8")),
        "coordination_status": report["checks"]["coordination"]["status"],
        "authorization": "Offline review only; not professional approval or live document write",
    }
