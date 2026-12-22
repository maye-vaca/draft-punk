# Deterministic placement and intent contract

This offline example separates bounded design choices from geometric placement.
`placement.py`, `test_placement.py` and `qualification_intent.json` retain their
original session content with only CRLF-to-LF normalization. This focused
contract is distilled from the original design brief and design-choice plan;
it does not import their experiment results or orchestration.

## Intent input

Supply exactly one JSON object with these six keys; extra keys, coordinates
and executable code are not supported:

| Key | Accepted value |
|---|---|
| `bath_corner` | `SW`, `SE`, `NW` or `NE` |
| `sleep_corner` | A different corner from the same four values |
| `kitchen_side` | `S`, `N`, `W` or `E` |
| `window_sides` | An ordered list of exactly two distinct sides |
| `priority` | `open_center`, `sleep_privacy` or `kitchen_daylight` |
| `reason` | A string of 1 through 500 characters |

Coordinates are millimetres, east/north from the southwest origin. The fixed
outside footprint is 6000 x 8000, with 200 mm exterior walls. The bathroom has
a complete 100 mm wall ring; exact program sizes and geometric screening rules
come from the existing sibling `..\guardrail_trial\checker.py`.

The solver assigns all coordinates. Hard choices are the bathroom corner,
bed-center quadrant, kitchen on the selected exterior wall with its front
inward, and windows on the selected walls in the requested order. Quadrants
split at x=3000 and y=4000; points on a split belong to the east/north half.
`intent_check` separately checks that the returned layout retains these choices.
The solver does not silently substitute different choices to find a pass.

Priorities affect candidate ordering, not acceptance or proven optimality:
`open_center` generally favors perimeter placement, `sleep_privacy` ranks
beds farther from the selected south-entry position, and `kitchen_daylight`
ranks kitchens nearer the selected window centers. Tables favor proximity to
the fixed point (3000, 4300). `reason` is carried into the layout's rationale
as unverified text, not a requirement, evidence or geometry.

## Running offline

From the repository root with Python 3.10+ and only its standard library:

```powershell
python -B -m unittest discover -s .\examples\freecad-studio-trial\solver_trial -p test_placement.py -v
```

The tests load the adjacent `qualification_intent.json`, a manually specified
qualification fixture, not model inference. They cover complete accepted
placement, repeatability, changed intents across all four bath corners,
invalid intents, budget failure, collisions and sampled-route pruning. No
model service, network, FreeCAD or third-party dependency is needed. Retain the
sibling checker folder; it is imported rather than copied again. Do not use
Python's `-O` option because the checker uses assertions for schema validation.

For a separate manual run, choose an authorized output path outside this
source folder (an existing file at that path will be overwritten):

```powershell
python -B .\examples\freecad-studio-trial\solver_trial\placement.py .\examples\freecad-studio-trial\solver_trial\qualification_intent.json C:\authorized\placement-result.json
```

The JSON result contains `intent`, `layout`, `check`, `intent_checks`, `stats`
and `solver_sha256`. A found layout reports `stats.stop` as `screen_pass`;
failure has a null layout/check and reports `search_exhausted` or
`bounded_search_limit`. Inspect the result, not just the CLI exit status:
the unchanged CLI also exits normally for a search that finds no layout.
The solver hash reflects the LF-normalized source in this checkout, not the
original session's source bytes.

## Local-intent runner and offline pipeline verification

The migrated `run_experiment.py` keeps the historical single-response intent
validation, bounded placement, evidence recording and no-retry behavior.
`design_brief.txt` is the original constrained prompt, normalized to LF.
The runner reuses the adjacent placement module and sibling checker.

Run the mocked runner tests together with the placement tests, then verify the
repository fingerprint without contacting any model service:

```powershell
python -B -m unittest discover -s .\examples\freecad-studio-trial\solver_trial -p "test_*.py" -v
python -B .\examples\freecad-studio-trial\solver_trial\run_experiment.py verify
```

The runner tests inject fake transport/placement functions. They check invalid
intent, transport failure, failed placement without a reference fallback, and
offline fingerprint enforcement. They are not inference trials.

### Historical freeze versus this checkout

`protocol.md` and `pipeline_freeze.json` retain their historical content with
only CRLF-to-LF normalization. The protocol describes the original experiment,
including native/export/review requirements, not new results from this checkout.
The JSON's recorded hashes, epoch, model digest and settings are unchanged.
Those source hashes were computed before LF normalization and repository
adaptation. They do not authenticate the migrated source tree, and this subset
does not include the historical native/export dependencies or raw evidence.

`current_tree_freeze.json` is a separate operational fingerprint for this
repository slice, explicitly **not inference evidence**. It covers the
migrated runner, solver, prompt, historical protocol, solver/runner tests,
sibling checker, historical-freeze file bytes and configured model/settings.
It excludes omitted native/export scripts. The runner now checks this
fingerprint before either offline verification or a live phase; it never
rewrites the historical freeze or silently creates/replaces a fingerprint.
The test and runner changes are repository-compatibility changes, not merely
line-ending normalization, and invalidate historical runner/test hashes.
Any deliberate pipeline change needs a separately reviewed fingerprint update;
a verification failure must not be bypassed to claim historical replay.

The [curated evidence guide](EVIDENCE.md) documents the representative
confirm_555 model/plan, scoped offline replay and optional native-regeneration
tools. `verify_evidence.py` now defaults to that representative; its explicit
full-bundle mode requires the separate original 211-file extraction. Neither
mode claims a new native reopen, PDF rendering or inference run.

### Live phases are explicit, not part of offline verification

The CLI also retains `explore` and `confirm`. **Do not run either as a test**:
they contact the configured loopback Ollama service and create phase folders
and raw evidence beside the source. They require separate authorization and
shared-service coordination. The endpoint remains `http://127.0.0.1:11434`;
the model is `qwen3.8:27b` with the exact digest in the historical freeze.
There is no model installation, cloud fallback or automatic retry.

Exploration uses seeds 111/222/333; confirmation uses 444/555/666/777/888.
The retained settings and budgets are documented in the historical protocol:
4000 accumulated output tokens, 600 seconds accumulated active phase time,
120-second request timeout and the existing per-solve budgets. Readiness calls
and an in-flight request/primitive can exceed nominal phase time limits.
Confirmation additionally requires an exploratory summary, native-reopen
evidence and accepted visual-review names. Those artifacts are not included
here, so confirmation is not runnable from this subset alone. Existing phase
folders are not overwritten. No new live run or historical success is claimed.

## Placement limits

This is first-feasible finite-domain search: three corner-bath envelope sizes,
selected south-entry offsets, perimeter-aligned furniture and a coarse table
grid. Default budgets are 60000 search nodes, 120 full checks and 45 seconds
of elapsed-time checks; they do not prove infeasibility or global optimality.
Time-limited runs can stop at different points on different machines.

Acceptance uses the unchanged checker and separate intent checks. Solver and
checker share geometric primitives, so they are not independent correctness
proofs. The 600 mm disk/100 mm grid circulation screen remains approximate.
A pass is not evidence of code compliance, accessibility, daylight, privacy
or a fully furnished, comfortable design. Raw requests and most native models
remain external; historical result summaries and a representative native/export
slice are described separately in the evidence guide.
