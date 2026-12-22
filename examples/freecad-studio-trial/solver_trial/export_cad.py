"""Reuse approved FreeCAD builder, then persist explicit local-intent/solver provenance."""
import FreeCAD as App
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent/"guardrail_trial"))
import build_cad
from placement import evaluate, intent_check

def export(phase, folder, output):
    build_cad.OUT = output
    placement = json.loads((folder/"placement.json").read_text())
    data = placement["layout"]
    intent = json.loads((folder/"intent.json").read_text())
    check = json.loads((folder/"check.json").read_text())
    choices = json.loads((folder/"intent_checks.json").read_text())
    if not (check["feasible"] and all(choices.values()) and evaluate(data)["feasible"]
            and all(intent_check(data, intent).values())):
        raise ValueError("Representative input must pass the screen and intent checks")
    name = phase+"_"+folder.name
    geometry = build_cad.build(name, data, 3, None, "FINAL_SCREEN_PASS")
    path = output/(name+".FCStd")
    doc = App.openDocument(str(path))
    source = ("Replayed manual offline qualification intent" if phase == "qualification"
              else "Replayed recorded local Ollama design intent")
    doc.TrialMetadata.Source = source+"; deterministic finite-domain geometry placement"
    doc.TrialMetadata.addProperty("App::PropertyString", "DesignIntent")
    doc.TrialMetadata.DesignIntent = json.dumps(intent)
    doc.TrialMetadata.addProperty("App::PropertyString", "SolverSHA256")
    doc.TrialMetadata.SolverSHA256 = placement["solver_sha256"]
    doc.Label = "Studio "+name+" - "+source+" + deterministic placement"
    doc.save()
    App.closeDocument(doc.Name)
    doc = App.openDocument(str(path))
    assert json.loads(doc.TrialMetadata.DesignIntent) == intent
    assert json.loads(doc.TrialMetadata.RawLayout) == data
    assert "deterministic" in doc.TrialMetadata.Source
    assert doc.TrialMetadata.SolverSHA256 == placement["solver_sha256"]
    App.closeDocument(doc.Name)
    geometry.update(intent=intent, intent_checks=choices, source=source+" + deterministic placement",
                    native_provenance_reopened=True)
    (output/(name+".geometry.json")).write_text(json.dumps(geometry))
    return {k: v for k, v in geometry.items() if k != "groups"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Regenerate only the recorded confirm_555 representative")
    parser.add_argument("--output", type=Path, required=True, help="New directory outside this example")
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(ROOT.parent):
        raise ValueError("Choose an output directory outside the preserved trial example")
    args.output.mkdir(parents=True, exist_ok=False)
    result = export("confirm", ROOT/"evidence"/"confirm"/"555", args.output)
    summary = dict(scope="Regenerated confirm_555 only; not full historical replay", records=[result])
    (args.output/"cad_verification.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
