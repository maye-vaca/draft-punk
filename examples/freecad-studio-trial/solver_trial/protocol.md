# Deterministic placement with local-AI design intent

Authorized directly by user22Dec2026. All artifacts are session-local; earlier
baselines/raw failures and frozen guardrail pipeline remain unchanged.

## Responsibilities

Local existing Ollama qwen3.8:27b chooses bath corner, different sleeping
quadrant, kitchen exterior wall, two window walls and candidate-ranking
priority. No coordinates/geometry or code from the model. The exact constrained
schema and non-solution prompt are `design_brief.txt`. Every hard intent choice
is checked after placement; no silent substitution.

`placement.py` uses no new solver package: deterministic bounded finite-domain
backtracking with analytic body/front/wall/landing/quarter-disk rejection,
forward domain propagation and monotonic sampled-route pruning. Bath envelopes
are2600x2800,2800x2600 or2800x2800 outside at selected corner. Entry is south,
searched offsets/hinges; bath doors face apartment interior. Most object
candidates are perimeter-anchored,200mm offset spacing plus exact endpoints;
tables additionally use an interior400mm grid. Window widths/offsets are searched
on the TWO AI-selected walls. These restrict the search space; failure is not
proof that the design intent is geometrically impossible.

Exact dimensions/required objects and final acceptance use unchanged
`guardrail_trial/checker.py`, SHA recorded before this experiment. Prior bath
minimums, working-front rules,900/800 doors and all other hard rules unchanged.
The600mm/100mm route screen remains a sampled vetoing guardrail, not continuous
path proof or building regulation.600mm tall-storage/window buffer remains
non-veto preference.

Each solve: <=60000 recursion nodes,120 full-check candidates,45s (one bounded
in-flight primitive can overshoot). Each full layout is accepted ONLY after
the unchanged full checker passes, plus all hard design-intent checks. No
coordinate fallback to the old manual reference, prior successful plan or a
pre-solved floor plan. No solver optimality/completeness claim. No automatic
repair/reinterpretation of local intent on failure.

## Qualification and freeze

Offline manual-intent inputs qualify successful complete placement, changed
design choices across four bath corners, determinism, invalid/untrusted intent,
body/front conflicts, blocked routes and exhausted budgets. Qualification
development failures are retained and excluded from local-AI counts.

After qualification and before real inference, hash solver, prompt, tests,
runner, this protocol and earlier checker. No tuning during exploratory or
confirmation runs. Export/report-only changes may be made transparently.

## Bounded local-only experiment

Direct existing native Ollama http://127.0.0.1:11434/api/generate, qwen3.8:27b,
same digest as previous trial; no OpenCode/cloud fallback or runtime/model
install. Sequential requests only after live readiness/shared-use coordination.
Settings: seeds111/222/333, temp0.6,top_p0.9,top_k20,think=false,
num_ctx4096,num_predict500,num_thread4. Same exact prompt independently each
time, no previous response/reference/solver feedback, ONE response per attempt.
Invalid JSON/schema, failed search or checker means failure, not retry.

Three exploratory attempts. Improvement gate: at least one complete native
layout passing all unchanged screen+intent checks (previous pipeline0/3).
Only then unchanged pipeline on five fresh seeds444/555/666/777/888.
Maximum8 real inference calls,4000 output tokens,600s inference-phase wall time,
120s request timeout (one in-flight allowance120s/500tokens). The600s cap is
accumulated active run wall time, including placement but excluding the
between-phase offline export/review pause. Solver time is also recorded
separately; total solver wall budget8x45s plus primitive allowance.
No new inference starts after phase cap. These are exploratory repeatability
results, NOT a matched isolated causal comparison/statistical qualification.

Count raw intent validity, placement/screen pass, actual native reopen/export
and practical visual review separately. Repeated identical intents/layouts
are reported explicitly, not disguised as design diversity. Raw responses,
requests and timings retained even on failure. Local inference settings differ
from previous coordinate experiment only in output cap500 (intent much shorter)
and prompt/task. Model produces meaningful choices, but geometry success
belongs to deterministic solver+checker, not autonomous local-model drawing.

Every successful candidate must save/close/reopen in actual FreeCAD, preserve
solver coordinates, pass native solid/door-void checks, produce model-derived
PDF/PNG and receive visual review. New GUI reopen is not required and must not
be claimed. Same existing section/projected-edge -> ReportLab -> PDFium route,
not independent hand-drawing or proven TechDraw. No Revit/IFC claims.
