"""Scoped offline replay; serialized CAD metadata is not a new native/OCC check."""
import argparse
import hashlib
import json
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path, PureWindowsPath

from placement import ROOT, evaluate, intent_check, solve
from run_experiment import DIGEST, MODEL, OPTIONS, verify_pipeline


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def located(base, relative):
    relative = PureWindowsPath(relative)
    require(not relative.drive and not relative.root and ".." not in relative.parts,
            "Inventory paths must be relative and remain inside the bundle")
    path = base.joinpath(*relative.parts).resolve()
    require(path.is_relative_to(base.resolve()), "Inventory path escapes the bundle")
    return path


def verify_inventory(base, entries):
    require(bool(entries), "An empty evidence inventory cannot be verified")
    for relative, entry in entries.items():
        path = located(base, relative)
        require(path.is_file(), f"Missing required evidence: {relative}")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"],
                f"Evidence hash mismatch: {relative}")


def native_metadata(path):
    with zipfile.ZipFile(path) as archive:
        require(archive.testzip() is None, "Corrupt representative FCStd archive")
        document = ET.fromstring(archive.read("Document.xml"))
    properties = document.find(".//ObjectData/Object[@name='TrialMetadata']/Properties")
    require(properties is not None, "Missing serialized native trial metadata")
    return {p.attrib["name"]: p.find("String").attrib["value"]
            for p in properties if p.find("String") is not None}


def verify_representative(root=ROOT):
    inventory = read(root/"curated_manifest.json")
    require(inventory["scope"] == "Curated repository slice, not the full historical bundle",
            "Unexpected curated inventory scope")
    verify_inventory(root.parent, inventory["files"])
    historical = read(root/"historical_manifest.json")
    for entry in inventory["files"].values():
        if entry["source_path"] not in (None, "solver_trial\\manifest.json"):
            require(entry["source_sha256"] == historical[entry["source_path"]],
                    "Curated source provenance differs from historical inventory")

    folder = root/"evidence"/"confirm"/"555"
    intent, layout = read(folder/"intent.json"), read(folder/"layout.json")
    placement = read(folder/"placement.json")
    check, choices = evaluate(layout), intent_check(layout, intent)
    require(check["feasible"] and all(choices.values()), "Representative geometry/intent rejected")
    require(placement["intent"] == intent and placement["layout"] == layout,
            "Recorded placement differs from representative inputs")
    require(check == placement["check"] == read(folder/"check.json"),
            "Recorded screen results differ from current representative screen")
    require(choices == placement["intent_checks"] == read(folder/"intent_checks.json"),
            "Recorded intent checks differ from current checks")
    result = read(folder/"result.json")
    require(result["seed"] == 555 and result["screen_pass"] and result["raw_intent_valid"],
            "Recorded confirmation result is inconsistent")
    require(solve(intent)["layout"] == layout, "Deterministic representative replay mismatch")

    name = "confirm_555"
    renders = root/"renders"
    require(read(renders/(name+".layout.json")) == layout, "Drawing layout differs from source")
    require(read(renders/(name+".check.json")) == check, "Drawing screen differs from source")
    geometry = read(renders/(name+".geometry.json"))
    require(geometry["intent"] == intent and geometry["intent_checks"] == choices,
            "Recorded native geometry intent differs")
    require(geometry["native_reopened"] and geometry["native_provenance_reopened"]
            and geometry["individual_solids_valid"]
            and all(o["sampled_wall_void_clear"] for o in geometry["door_void_checks"]),
            "Recorded representative native checks failed")
    metadata = native_metadata(renders/(name+".FCStd"))
    require(json.loads(metadata["RawLayout"]) == layout
            and json.loads(metadata["DesignIntent"]) == intent,
            "Serialized native layout/intent differs from source")
    old_solver_hash = read(root/"pipeline_freeze.json")["sha256"]["placement.py"]
    require(metadata["SolverSHA256"] == placement["solver_sha256"] == old_solver_hash,
            "Recorded native solver hash differs from historical freeze")
    require(metadata["Source"].startswith("Local Ollama design intent"),
            "Representative must retain historical local-intent provenance")
    records = {}
    for file in ("cad_verification.json", "occ_verification.json", "pdf_verification.json"):
        matching = [o for o in read(renders/file) if o["name"] == name]
        require(len(matching) == 1,
                f"Missing or duplicated historical representative metadata: {file}")
        records[file] = matching[0]
    cad, occ, pdf = (records[file] for file in
                     ("cad_verification.json", "occ_verification.json", "pdf_verification.json"))
    require(cad["intent"] == intent and cad["native_provenance_reopened"]
            and cad["individual_solids_valid"], "Historical CAD record differs")
    require(occ["native_reopened"] and not occ["occ_body_wall_clashes"]
            and len(occ["front_volume_probes"]) == len(layout["items"])
            and all(o["front_probe_overlap_mm3"] <= .01 for o in occ["front_volume_probes"]),
            "Historical OCC record rejected")
    require(pdf["pdf_pages"] == 1 and pdf["actual_pdf_text_checked"] and pdf["actual_pdf_rendered"],
            "Historical PDF record rejected")
    return dict(scope="confirm_555 only: integrity, recorded relationships and deterministic replay",
                historical_source=metadata["Source"], historical_solver_sha256=old_solver_hash,
                full_bundle_verified=False, native_reopened_now=False,
                pdf_rendered_now=False, inference_replayed=False)


def verify_full_bundle(root):
    manifest_path = root/"manifest.json"
    require(manifest_path.is_file(),
            "Full bundle requires the original 211-file extraction, including solver_trial/manifest.json")
    manifest = read(manifest_path)
    require(manifest == read(ROOT/"historical_manifest.json"),
            "Full bundle inventory must match the preserved historical inventory")
    verify_inventory(root.parent, {name: dict(sha256=value) for name, value in manifest.items()})
    freeze = read(root/"pipeline_freeze.json")
    for name, expected in freeze["sha256"].items():
        path = root.parent/"guardrail_trial"/name.split("/", 1)[1] if name.startswith("previous/") else root/name
        require(hashlib.sha256(path.read_bytes()).hexdigest() == expected,
                f"Historical frozen source changed: {name}")
    counts = {}
    for phase in ("qualification", "explore", "confirm"):
        folders = sorted(p for p in (root/phase).iterdir() if p.is_dir())
        counts[phase] = 0
        for folder in folders:
            result = read(folder/"result.json")
            if phase != "qualification":
                request, response = read(folder/"request.json"), read(folder/"response.json")
                require(request["model"] == response["model"] == MODEL
                        and request["prompt"] == (root/"design_brief.txt").read_text()
                        and request["options"] == dict(OPTIONS, seed=int(folder.name))
                        and request["think"] is False and response["done_reason"] == "stop",
                        "Historical request/response/settings mismatch")
                require(json.loads(response["response"]) == read(folder/"intent.json"),
                        "Historical response and intent differ")
            if not result["screen_pass"]:
                continue
            layout, intent = read(folder/"layout.json"), read(folder/"intent.json")
            require(evaluate(layout)["feasible"] and all(intent_check(layout, intent).values())
                    and solve(intent)["layout"] == layout, "Historical layout replay mismatch")
            name = phase+"_"+folder.name
            require(read(root/"renders"/(name+".layout.json")) == layout,
                    "Historical drawing layout mismatch")
            geometry = read(root/"renders"/(name+".geometry.json"))
            require(geometry["native_reopened"] and geometry["native_provenance_reopened"]
                    and geometry["individual_solids_valid"] and geometry["intent"] == intent
                    and all(geometry["intent_checks"].values())
                    and all(o["sampled_wall_void_clear"] for o in geometry["door_void_checks"]),
                    "Historical native record rejected")
            counts[phase] += 1
    require(counts == {"qualification": 4, "explore": 3, "confirm": 5},
            "Full historical result counts differ")
    for file in ("cad_verification.json", "occ_verification.json", "pdf_verification.json"):
        require(len(read(root/"renders"/file)) == sum(counts.values()),
                "Full historical native/export metadata is incomplete")
    require(freeze["digest"] == DIGEST, "Historical model digest differs")
    return dict(scope="Full historical inventory and offline layout replay", counts=counts,
                native_reopened_now=False, pdf_rendered_now=False, inference_replayed=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full-bundle", type=Path, help="External original extraction's solver_trial folder")
    args = parser.parse_args()
    verify_pipeline()
    result = verify_full_bundle(args.full_bundle) if args.full_bundle else verify_representative()
    print(json.dumps(result, indent=2))
