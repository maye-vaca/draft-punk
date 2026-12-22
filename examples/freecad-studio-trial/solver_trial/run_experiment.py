"""Single-response local intent, frozen deterministic placement, explicit failures."""
import argparse
import hashlib
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from placement import OLD, ROOT, evaluate, intent_check, solve, validate_intent

ENDPOINT = "http://127.0.0.1:11434"
MODEL = "qwen3.8:27b"
DIGEST = "aaee06c39dcf2437cde036998d960e1fc1494b8191be7cc9657d01e509097813"
OPTIONS = dict(temperature=0.6, top_p=0.9, top_k=20, num_ctx=4096,
               num_predict=500, num_thread=4)
FROZEN = ("placement.py", "design_brief.txt", "run_experiment.py",
          "protocol.md", "test_placement.py", "test_experiment.py")


def dump(path, value):
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def hashes():
    result = {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in FROZEN}
    result["previous/checker.py"] = hashlib.sha256((OLD/"checker.py").read_bytes()).hexdigest()
    return result


def pipeline_fingerprint():
    return dict(schema_version=1, purpose="Repository compatibility snapshot; not inference evidence",
                sha256=hashes(),
                historical_freeze_sha256=hashlib.sha256((ROOT/"pipeline_freeze.json").read_bytes()).hexdigest(),
                model=MODEL, digest=DIGEST, endpoint=ENDPOINT, options=OPTIONS)


def verify_pipeline():
    freeze_path = ROOT/"current_tree_freeze.json"
    if not freeze_path.is_file():
        raise RuntimeError("Missing repository fingerprint: current_tree_freeze.json; no inference started")
    if json.loads(freeze_path.read_text(encoding="utf-8")) != pipeline_fingerprint():
        raise RuntimeError("Repository pipeline fingerprint changed; refusing")


def transport(payload):
    req = urllib.request.Request(ENDPOINT+"/api/generate", json.dumps(payload).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as response:
        return response.read()


def ready():
    snapshots = {}
    for name in ("version", "tags", "ps"):
        with urllib.request.urlopen(ENDPOINT+"/api/"+name, timeout=5) as response:
            snapshots[name] = json.load(response)
    if not any(o["name"] == MODEL and o["digest"] == DIGEST for o in snapshots["tags"]["models"]):
        raise RuntimeError("Existing requested model/digest unavailable; no install or fallback allowed")
    return snapshots


def attempt(folder, seed, prompt, send=transport, place=solve):
    folder.mkdir()
    payload = dict(model=MODEL, prompt=prompt, format="json", stream=False, think=False,
                   options=dict(OPTIONS, seed=seed))
    dump(folder/"request.json", payload)
    result = dict(seed=seed, status="started", raw_intent_valid=False, screen_pass=False,
                  output_tokens=0, inference_seconds=0)
    started = time.monotonic()
    try:
        body = send(payload)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        failure = dict(error=repr(exc))
        if isinstance(exc, urllib.error.HTTPError):
            failure["body"] = exc.read().decode(errors="replace")
        dump(folder/"transport_failure.json", failure)
        result["status"] = "transport_failure_no_retry"
    else:
        (folder/"response.json").write_bytes(body)
        try:
            response = json.loads(body)
            raw = response["response"]
            if not isinstance(raw, str):
                raise ValueError("Non-text response")
            (folder/"raw.txt").write_text(raw, encoding="utf-8")
            result.update(output_tokens=response.get("eval_count", 0),
                          prompt_tokens=response.get("prompt_eval_count"),
                          done_reason=response.get("done_reason"))
            intent = json.loads(raw)
            dump(folder/"intent.json", intent)
            validate_intent(intent)
            if response.get("done_reason") != "stop":
                raise ValueError("Model did not complete normally")
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            result.update(status="invalid_intent_no_retry", error=str(exc))
        else:
            result["raw_intent_valid"] = True
            result["inference_seconds"] = round(time.monotonic()-started, 3)
            placement = place(intent)
            dump(folder/"placement.json", placement)
            if placement["layout"] is None:
                result.update(status="placement_failed_no_reinterpretation",
                              solver_stop=placement["stats"]["stop"])
            else:
                check = evaluate(placement["layout"])
                choices = intent_check(placement["layout"], intent)
                dump(folder/"layout.json", placement["layout"])
                dump(folder/"check.json", check)
                dump(folder/"intent_checks.json", choices)
                result["screen_pass"] = check["feasible"] and all(choices.values())
                result["status"] = "screen_pass" if result["screen_pass"] else "independent_screen_rejected"
            result["solver_seconds"] = placement["stats"]["elapsed_seconds"]
    if not result["inference_seconds"]:
        result["inference_seconds"] = round(time.monotonic()-started, 3)
    dump(folder/"result.json", result)
    return result


def run(phase):
    verify_pipeline()
    if phase == "verify":
        print("Current repository pipeline fingerprint verified offline; no inference executed.")
        return
    previous = json.loads((ROOT/"explore"/"summary.json").read_text()) if phase == "confirm" else None
    if previous:
        visual = json.loads((ROOT/"visual_review.json").read_text())
        native = json.loads((ROOT/"renders"/"cad_verification.json").read_text())
        reviewed = set(visual["accepted_names"])
        eligible = any(o["name"].startswith("explore_") and o["native_reopened"]
                       and o["name"] in reviewed for o in native)
        if not previous["screen_passes"] or not eligible:
            raise RuntimeError("No screened+native-reopened+visually reviewed improvement; confirmation blocked")
    phase_root = ROOT/phase
    phase_root.mkdir()
    snapshot = ready()
    dump(phase_root/"runtime_before.json", snapshot)
    prompt = (ROOT/"design_brief.txt").read_text()
    started = time.monotonic()
    used = previous["output_tokens"] if previous else 0
    elapsed_before = previous["active_wall_seconds"] if previous else 0
    results = []
    for seed in ((111, 222, 333) if phase == "explore" else (444, 555, 666, 777, 888)):
        if used >= 4000 or elapsed_before+time.monotonic()-started >= 600:
            results.append(dict(seed=seed, status="budget_prevented_call", screen_pass=False,
                                raw_intent_valid=False, output_tokens=0))
        else:
            result = attempt(phase_root/str(seed), seed, prompt)
            results.append(result)
            used += result["output_tokens"]
            print(phase, seed, result, flush=True)
        dump(phase_root/"partial_results.json", results)
    summary = dict(results=results, screen_passes=sum(r["screen_pass"] for r in results),
                   raw_intent_valid=sum(r["raw_intent_valid"] for r in results),
                   output_tokens=sum(r["output_tokens"] for r in results),
                   active_wall_seconds=round(time.monotonic()-started, 3))
    dump(phase_root/"summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("verify", "explore", "confirm"))
    run(parser.parse_args().phase)
