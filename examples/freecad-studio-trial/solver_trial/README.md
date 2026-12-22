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

## Limits

This is first-feasible finite-domain search: three corner-bath envelope sizes,
selected south-entry offsets, perimeter-aligned furniture and a coarse table
grid. Default budgets are 60000 search nodes, 120 full checks and 45 seconds
of elapsed-time checks; they do not prove infeasibility or global optimality.
Time-limited runs can stop at different points on different machines.

Acceptance uses the unchanged checker and separate intent checks. Solver and
checker share geometric primitives, so they are not independent correctness
proofs. The 600 mm disk/100 mm grid circulation screen remains approximate.
A pass is not evidence of code compliance, accessibility, daylight, privacy
or a fully furnished, comfortable design. Inference runners, raw requests,
experiment freezes/results and native CAD/export pipelines are not included
in this slice.
