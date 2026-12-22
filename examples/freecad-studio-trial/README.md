# FreeCAD studio trial: baseline, checker and local-intent pipeline

This example preserves the original studio trial source, historical report and
standalone geometric checker with CRLF line endings normalized to LF; all other
copied bytes are unchanged. It is an experimental concept study,
not construction documentation, a code-compliance check or an installed
Draft-punk runtime integration.

## Offline checker tests

From the repository root, using Python 3.10+ and only its standard library:

```powershell
python -B -m unittest discover -s .\examples\freecad-studio-trial\guardrail_trial -p test_checker.py -v
```

`guardrail_trial\test_checker.py` imports the adjacent `checker.py` and reads
`reference.json`; no FreeCAD, model service, network or third-party packages
are required. `brief.txt` records the synthetic trial dimensions, schema and
guardrails, not a real regulatory standard. Do not use Python's `-O` option:
the unchanged checker uses assertions for schema validation.

The reference fixture qualifies the checker across three stages and is not
the original CAD layout. In particular, its bathroom clear dimensions are
2000 x 2400 mm, versus 2200 x 2400 mm in the original CAD trial. The suite
covers size, containment, overlap, openings, swings, working fronts, frozen
geometry and malformed coordinates. Route checks use a 600 mm disk on a
100 mm grid with midpoint edge checks; they are a finite-grid screen, not an
exact continuous-path proof or an accessibility/egress certification.

## Deterministic placement

The [solver example and intent contract](solver_trial/README.md) add bounded
coordinate placement using the sibling checker without duplicating it.
Run its focused offline tests from the repository root:

```powershell
python -B -m unittest discover -s .\examples\freecad-studio-trial\solver_trial -p test_placement.py -v
```

The included intent is a manually specified qualification fixture, not model
inference. Placement is separate from the original CAD macro; it does not
update that macro or generate native CAD/export artifacts.

## Local-intent pipeline verification

The solver folder also includes the bounded local-intent runner, original
prompt/protocol and historical freeze. Its [pipeline instructions](solver_trial/README.md#local-intent-runner-and-offline-pipeline-verification)
separate mocked offline tests and current-tree fingerprint verification from
explicit live phases. Historical hashes are retained, not rewritten to claim
that migrated LF-normalized sources reproduce the recorded experiment.

## Representative CAD and historical evidence

The [curated export/evidence guide](solver_trial/EVIDENCE.md) covers the saved
confirm_555 native model, actual-model PDF/PNG, historical local-intent
comparison sheet, reports and scoped deterministic replay. Export helpers
require explicit separate output locations. Historical native checks are
preserved, not rerun or presented as new FreeCAD validation after migration.

## Original CAD reproduction

Keep `studio_trial.FCMacro` beside `studio_trial.py`. Copy this example to a
separate working folder before running the macro inside the FreeCAD GUI:
it regenerates the design and overwrites same-named model, PDF, PNG and
verification outputs beside the source. It may close an already-open document
whose filename matches the generated model. The script requires FreeCAD Part,
its PySide Qt bindings and an active GUI; it is not a standalone system-Python
script. The historical runtime and known host limitations are in
`trial_report.md`.

The original script bundles native authoring, reopen checks and Qt/GUI exports.
That source is intentionally unmodified rather than splitting its internal
export logic in this baseline. No separate export pipeline is included.

## Historical scope

`trial_report.md` retains the original session's account, including
its caveats, environment-specific paths and statements about what was tested
or modified then. Those statements are not new verification of this copy.
Its listed generated CAD/PDF/image outputs, `verification.json`,
`verify_pdf.py` and independent PDF-verification prerequisites are not included
in this source-only baseline; the report's PDF-verification command cannot
be run from this subset.

Full raw-response archives, most native outputs, caches and model weights
remain excluded. The included representative binary artifacts and historical
reports are explicitly scoped in the evidence guide. The offline unit tests do not
run or revalidate FreeCAD generation, exports or independent OCC checks.
