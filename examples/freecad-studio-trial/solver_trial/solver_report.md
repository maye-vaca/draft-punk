# Studio placement solver and local-AI design choice

22December2026. **Implemented: deterministic geometry placement plus a
constrained local-AI design-choice pipeline.** The first three independent
local-model intents each produced a complete plan passing the unchanged
geometry/route screen and all hard intent choices: **3/3 exploratory passes**,
with3 distinct intents and3 distinct geometries.

**Frozen fresh-seed confirmation is complete:5/5 passed.** Combined with the
exploratory phase, all8 independent local intents produced8 distinct passing
geometries and actual editable FreeCAD/PDF/PNG artifacts. The five fresh seeds
used exactly the same frozen prompt/solver/checker with no retries or tuning.
The backend was used only in two explicitly granted windows and promptly
released. This is encouraging exploratory repeatability, not statistical
qualification or proof of professionally usable apartments.

## What changed

The former coordinate-generation pipeline produced0/3 one-shot and0/3
staged/repair passes. Here the local model makes **design choices**, while a
deterministic solver makes **every millimeter placement**. This changes the
task/prompt/algorithm and candidate space; it is not an isolated causal
comparison or proof that the local model learned geometry.

The local model chooses bathroom corner, a different bed-center quadrant,
kitchen exterior wall, two window walls, and a candidate-ranking priority.
Hard choices are retained or the attempt fails. No complete layout, reference
coordinates or previous output is sent. Priorities rank candidate order, not
globally optimized daylight/privacy metrics.

`placement.py` implements dependency-free finite-domain backtracking with
pairwise body/front constraints, static wall/opening/swing exclusion, forward
domain propagation and monotonic sampled-route pruning. Bath envelopes are
selected at the requested corner from2600x2800,2800x2600 or2800x2800mm outside.
The first successful envelope in all12 qualification/local results is2600x2800,
giving a generous2400x2600 clear bath (6.24m2 clear,7.28m2 outer bath).
The overall apartment remains6000x8000mm outside.

Entry is on the south with searched offsets/hinges; bath doors face inward to
the apartment. Most item candidates are perimeter-anchored with200mm offset
steps plus exact endpoints; tables also use a400mm interior grid. Kitchen's
long back is on the selected wall with front inward. Candidate ordering is
deterministic. Full acceptance still requires the unchanged prior
`guardrail_trial/checker.py`, plus separate hard-intent checks.

There is **no fallback** to the earlier finished apartment, manual reference,
cloud inference, arbitrary model-generated code or assistant hand-placement.
No new package, model or runtime was installed. This is bounded
first-feasible search, not a complete solver or a globally optimal apartment
designer. A failed search would not prove the intent impossible.

## Qualification and freeze

Ten focused tests passed before real inference. They cover complete screen
acceptance, deterministic replay, geometry changes with changed design intent,
all four bathroom corners, invalid/untrusted intent rejection, explicit budget
failure, body/front/wall conflicts, blocked routes and no-retry/no-fallback
orchestration. The four saved qualification designs use **manual intent**:
all4 pass and have native/PDF evidence, but are never counted as local-model
successes. Their drawings say NOT LOCAL AI OUTPUT.

An initial offline solver version reached120 full checks without success.
Adding monotonic partial-route pruning made the first qualification input
solve; its development failure/output is retained in
`qualification_result.json` and intermediate output in
`qualification_result_route.json`. Kitchen-back orientation/entry-distance
ranking were then tightened before final qualification/freeze. These are
pre-inference development changes, not post-result tuning.

`pipeline_freeze.json` hashes the solver, exact brief, orchestrator, protocol,
tests and unchanged prior checker/export helpers. Those hashes still match.
The solver/brief/checks were not adjusted after seeing model choices.
Later changes were export/provenance/reporting only, including explicitly
labeling model rationale as unverified. Every saved result replays to the same
coordinates under the frozen solver, excluding elapsed timing.

Limits per solve:60000 nodes,120 full-check candidates,45s plus a bounded
in-flight primitive. Actual exploratory solves used0.656/0.609/0.750s;
fresh confirmation solves0.610..0.859s,10..19 nodes and one full-check
candidate each.
The four offline manual cases used0.594..0.922s,10..14 search nodes and one
full-check candidate each. These timings are observations, not benchmarks.

## Actual local inference

Direct existing Ollama **0.40.23** at
`http://127.0.0.1:11434/api/generate`; existing **qwen3.8:27b**, Q4_K_M,
digest
`aaee06c39dcf2437cde036998d960e1fc1494b8191be7cc9657d01e509097813`.
OpenCode was not used. Runtime/version/tags are captured in
`explore/runtime_before.json`; requests and raw responses are retained per seed.

Same independent prompt on seeds111/222/333, temp0.6,top_p0.9,top_k20,
think=false,num_ctx4096,num_thread4. Output cap500, lower than the previous
2400-coordinate cap because this contract is a short intent object. Each call
used373 prompt tokens, with99/89/119 generated tokens: **307 total**.
All ended normally at `stop`; no invalid JSON, repairs, transport errors or
truncation. Total active exploration46.391s including placement; first
inference30.953s included cold model loading, next4.610/8.578s.

| Seed | Bath | Bed quadrant | Kitchen | Window walls | Priority | Full screen + hard intent |
|---|---|---|---|---|---|---|
| 111 | NE | SW | E | E,S | sleep_privacy | pass |
| 222 | NW | SE | E | E,W | open_center | pass |
| 333 | NE | SW | S | E,N | open_center | pass |

### Frozen confirmation

| Fresh seed | Bath | Bed quadrant | Kitchen | Window walls | Priority | Full screen + hard intent |
|---|---|---|---|---|---|---|
| 444 | NW | SE | S | N,E | open_center | pass |
| 555 | NW | SE | E | S,E | kitchen_daylight | pass |
| 666 | NE | SW | S | W,N | sleep_privacy | pass |
| 777 | NE | SW | N | N,E | open_center | pass |
| 888 | NW | SE | S | E,W | sleep_privacy | pass |

Confirmation used565 output tokens and53.921 active seconds. Combined totals:
**8 calls,872 output tokens,100.312 active seconds** including placement,
within the declared8-call/4000-token/600s limits. Each request still used373
prompt tokens, one response per seed; no failed, repaired, retried or
budget-prevented attempt. First request in each phase includes cold loading.
The offline export/review/shared-backend wait between phases is excluded from
active experiment time as declared before inference.

These are meaningful geometric differences. Diversity counts exclude `reason`
prose and window-ID/list-order-only changes. Final counts are8 distinct
intents and8 distinct layouts. Hard design choices all survived placement.
All eight local choices put baths in the northern half and beds in opposite
southern quadrants: the sample is not diverse across every permitted corner.
The four manual examples demonstrate other supported corner/priority inputs,
not broader local-model diversity.

The AI's prose is **not validated design evidence**. For example, seed111
claims southwest maximizes distance from a south entry; seed333 claims a
south-wall kitchen maximizes light without south glazing. Cross-ventilation,
acoustic privacy and morning-light claims require facts/analysis we do not
have. Fresh seed888 also invents a plumbing-stack justification without any
site/plumbing facts. Raw text remains intact; drawings visibly label it UNVERIFIED MODEL
RATIONALE, rather than silently correcting or endorsing it.

## Actual native models and visual review

Reused the approved session-local official FreeCAD26.3.0 x86-64 build20261203,
commit `bdfd04f951df2520c80ef7229a83e37b1d89d4a2`. No Qt/global PATH changes.
The existing native authoring helper creates walls, real window/door voids,
required objects, arcs/fronts and annotations from solver data.

All12 models (4 manual qualification +8 local intent) were saved, closed and
reopened using **actual FreeCAD Python API**. Each has58 native objects,
valid individual solids, exact source item coordinates and persisted
intent/source/solver-hash metadata. Both doors in each model passed9 sampled
wall-void probes (24 sets,216 probes). `verify_native.py` independently reopened all12 and checked
actual OCC positive-volume intersections: **no item-item, item-wall, or
working-front/item-wall clashes**. It does not import the checker for those
volume probes. Final route checking still uses the shared sampled screen.

PDF wall lines are sections from the reopened model at z1200; other lines
are native projected edges. Existing ReportLab prints A3 1:50 PDFs and
existing PDFium renders the actual PDFs to PNG. All12 PDFs have one page
with checked overall dimensions/labels. This is model-derived export, not
an independent hand drawing or proven native TechDraw workflow.
New native files were not visually opened in the FreeCAD GUI.

All four qualification and all eight local PDFs were visually read
individually. They have coherent enclosure/access and legible overall/bath
dimensions/front labels. **Practical shortcomings remain**: fridges can be
far from kitchens, some wardrobes occupy a non-veto window band (manual2
and local222/666; fridge/window buffer in444), sofa/table relationships are not optimized, and the large
bath can consume useful studio area. Furniture/fixtures are boxes; no dining
chairs, detailed sink/cooktop/products, MEP, structural, site, egress/daylight
or professional accessibility/code review is included.

The existing600mm-diameter/100mm-grid route checks are vetoing trial guardrails,
not continuous-path proofs. The600mm storage/window buffer remains a
non-veto preference, unchanged. Geometry success is not a claim that every
plan is comfortable, buildable, safe for occupation or code-approved.

## Files and reproduction

All paths below are relative to `files/solver_trial` in this session:

| File | Content |
|---|---|
| `placement.py` | Deterministic bounded placement solver |
| `design_brief.txt`, `local_ai_design_plan.md` | Exact local-AI contract and responsibility/review plan |
| `protocol.md`, `pipeline_freeze.json` | Predeclared caps/settings/freeze |
| `explore/111`, `explore/222`, `explore/333` | Every original request/response/intent/placement/check |
| `confirm/444` through `confirm/888` | Five fresh independent raw attempts, unchanged frozen pipeline |
| `qualification/manual_1` through `manual_4` | Explicitly manual offline evidence |
| `renders/explore_111.FCStd` (also222/333) | Editable native local-intent/solver plans |
| `renders/confirm_444.FCStd` (also555/666/777/888) | Editable fresh-seed confirmation plans |
| `renders/explore_*.pdf`, `.png` | Readable actual-model drawings/previews |
| `solver_plans.png`, `qualification_plans.png` | Separately labeled comparison sheets |
| `results.csv`, `results.json` | Exact counts/choices/durations/diversity |
| `renders/cad_verification.json`, `occ_verification.json`, `pdf_verification.json` | Native/physical/export evidence |
| `visual_review.json` | Reviewed images, practical observations and limits |
| `solver_package.zip`, `manifest.json` | Scripts, raw evidence, native files and SHA256 integrity manifest |

The ZIP includes two sibling folders: `solver_trial` and the3 unchanged
dependency files in `guardrail_trial`. A clean separate extraction passed
all10 packaged tests and replayed all12 layouts/evidence, not just the original
working scripts (`package_reproduction.json`). From the extracted `solver_trial`
folder:

```powershell
python -m unittest -v test_placement test_experiment
python verify_evidence.py
python placement.py qualification_intent.json my_result.json
```

Placement and offline checks use standard Python only. Existing Pillow,
ReportLab and PDFium are needed for drawing/package helpers. Use the approved
FreeCAD bundled Python for `export_cad.py` and `verify_native.py`; then system
Python for `draw_plans.py`. FreeCAD binaries/model weights are not bundled.
The standalone script refuses invalid intent and reports bounded failure
instead of substituting a known plan.

Do not rerun inference over preserved `explore` or `confirm` output. `run_experiment.py`
refuses overwriting raw attempts. A future authorized new experiment needs
a fresh output copy and live shared-backend coordination. The completed
five-seed confirmation used seeds444/555/666/777/888, one response each and
no repair, only after actual exploratory native reopen/visual review and
explicitly available shared-model windows.

Original `studio_apartment.FCStd` remains unchanged, verified SHA256:
`4b08651ce1bcdd84dedf57826dcb64f71348861d01acc92f78de74e7c67ed9f5`.
Earlier trials and their raw failures were not modified. No repository
changes, new installation, service restart/unload or cloud layout call.

**Conclusion:** the authorized bounded experiment is complete. Deterministic
placement removed the coordinate-conflict failure mode on these8 intents,
but geometry-screen success is not a practical-design quality score.
Practical kitchen/furniture/daylight objectives would be a separately
versioned refinement, not a hidden change to this frozen screen. No further
inference is running.
