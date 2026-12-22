"""Read historical totals without replacing them with counts from a curated subset."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def summarize(root=ROOT):
    recorded = json.loads((root/"results.json").read_text(encoding="utf-8"))
    rows = recorded["attempts"]
    local = [r for r in rows if r["local_model"]]
    manual = [r for r in rows if not r["local_model"]]
    totals = dict(local_calls=len(local),
                  local_screen_passes=sum(r["screen_pass"] for r in local),
                  manual_qualification_passes=sum(r["screen_pass"] for r in manual))
    if any(recorded[key] != value for key, value in totals.items()):
        raise ValueError("Historical summary totals differ from its recorded rows")
    return dict(scope="Historical recorded totals, not full evidence revalidation",
                recorded_totals=totals, representative_included="confirm_555",
                raw_requests_included=False, native_reopened_now=False)


if __name__ == "__main__":
    print(json.dumps(summarize(), indent=2))
