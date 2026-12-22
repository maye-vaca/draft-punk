# Curated CAD export and historical evidence

This repository slice preserves one fresh-seed confirmation example:
**confirm_555**, a recorded local-model design intent with deterministic
placement. It is not a new inference run, manual qualification input or new
FreeCAD validation. The historical reason text remains unverified model
rationale. No model or FreeCAD process was launched during migration.

## What is included

| Location | Scope |
|---|---|
| `evidence\confirm\555` | Original intent, placement, layout, checks and result; no raw request/response |
| `renders\confirm_555.FCStd`, `.pdf`, `.png` | Byte-identical representative native file, A3 plan and raster |
| `renders\confirm_555.geometry.json`, `.layout.json`, `.check.json` | Recorded reopened-model geometry and matching inputs/checks |
| `renders\cad_verification.json`, `occ_verification.json`, `pdf_verification.json` | Unchanged historical metadata for all 12 designs, not new checks |
| `solver_plans.png` | Byte-identical historical comparison sheet for the eight local intents |
| `results.json`, `results.csv`, `visual_review.json` | Historical totals, manual/local provenance and practical caveats |
| `solver_report.md`, `local_ai_design_plan.md` | Historical reports, including original-session claims and commands |
| `historical_manifest.json` | Original 210-entry manifest for the external 211-file package |
| `curated_manifest.json` | Repository-byte hashes, original paths/hashes and adaptation labels for this slice |

The original reports still describe 4 manual qualification designs, 3 local
explorations and 5 fresh confirmations. Only confirm_555 has its detailed
placement and native/drawing artifacts here. Their statements that frozen
hashes match, all outputs exist, or no repository files changed refer to the
original session, not this migration. Use the commands below for this subset.
The collage and aggregate metadata do not make the omitted raw evidence or
11 omitted native models available for independent revalidation.

## Offline verification

From the repository root with Python 3.10+ and its standard library:

```powershell
python -B -m unittest discover -s .\examples\freecad-studio-trial\guardrail_trial -p test_checker.py -v
python -B -m unittest discover -s .\examples\freecad-studio-trial\solver_trial -p "test_*.py" -v
python -B .\examples\freecad-studio-trial\solver_trial\run_experiment.py verify
python -B .\examples\freecad-studio-trial\solver_trial\verify_evidence.py
python -B .\examples\freecad-studio-trial\solver_trial\summarize_results.py
```

Default evidence verification requires every curated inventory entry, checks
current hashes and their recorded historical provenance, reruns the saved
confirm_555 intent through deterministic placement, compares the stored layout,
screen and intent checks, and reads only the native archive's serialized XML
metadata. It checks relationships with the historical native/PDF/OCC records.
It does **not** load the BRep into FreeCAD, perform OCC operations, rerender
the PDF, authenticate raw inference, or revalidate all 12 historical models.
Its output explicitly keeps those current-run claims false.

`summarize_results.py` is a read-only adapter for historical recorded totals.
It keeps manual and local counts separate and never replaces the historical
results with the count of this one included representative.

### Full historical bundle mode

The original 211-file ZIP stays external; no package or raw archive is copied.
Extract it unchanged into a separate authorized folder containing sibling
`solver_trial` and `guardrail_trial` directories. Full mode requires the
original `solver_trial\manifest.json` and **all 210 listed files**, including
all manual/explore/confirm requests, responses, intents, results, rendered
artifacts, native/export records and the three original guardrail helpers.
Keep original bytes and line endings; repository-adapted scripts cannot replace
those historical files.

```powershell
python -B .\examples\freecad-studio-trial\solver_trial\verify_evidence.py --full-bundle C:\authorized\original-extraction\solver_trial
```

Full mode refuses a missing or partial inventory, checks all historical hashes
and frozen sources, request/settings/intent relationships, and replays all
12 saved layouts offline. It still does not launch FreeCAD, rerender PDFs,
rerun inference or verify a ZIP that has not been extracted. Full mode was
not run against a complete external extraction during this migration.

## Explicit native regeneration, not an offline test

The tools are portable adapters for the representative only. Running them is
a separate authorized action requiring an existing FreeCAD environment that
provides `FreeCAD` and `Part`. Drawing additionally needs existing ReportLab,
pypdfium2 and Pillow. No dependencies or runtimes are installed by these tools.
The historical runtime is documented in the report; native compatibility
after migration remains unverified.

The following are command templates, **not commands executed for this
migration**. Replace the first executable with your approved FreeCAD-capable
Python interpreter; system Python generally cannot import FreeCAD.

```powershell
& 'C:\approved\FreeCAD\bin\python.exe' .\examples\freecad-studio-trial\solver_trial\export_cad.py --output C:\authorized\regenerated-confirm-555
& 'C:\approved\FreeCAD\bin\python.exe' .\examples\freecad-studio-trial\solver_trial\verify_native.py --directory C:\authorized\regenerated-confirm-555 --output C:\authorized\regenerated-confirm-555\occ_verification.json
python -B .\examples\freecad-studio-trial\solver_trial\draw_plans.py --directory C:\authorized\regenerated-confirm-555
```

Export requires a new directory outside the preserved example; native
verification and drawing refuse to replace their existing output reports.
The exporter uses the existing sibling native builder and current screen,
then saves/closes/reopens the new native file with replay provenance. It
retains the input's historical solver hash as provenance of the saved
coordinates, not as the hash of today's exporter. New aggregate reports are
explicitly scoped to the supplied files and never overwrite historical ones.
The native builder creates its output folder only when building, not on import.

`make_package.py` is deliberately omitted: its whole-tree archive, hard-coded
Windows fonts and full comparison-sheet assumptions do not describe this
curated slice. The unused previous drawing helper is also omitted. No new
archive, comparison sheet, CAD model, PDF or image was generated here.

## Line endings and integrity boundaries

Historical text copies use LF with no other content changes; binary CAD/PDF/PNG
files are unchanged. The native/export verifier, summary and drawing entry
points have explicit scope/output compatibility changes; the new evidence
tests cover the migrated boundary. Their hashes cannot match the original
historical tool hashes. `curated_manifest.json` records those differences
without rewriting `historical_manifest.json` or `pipeline_freeze.json`.
These inventories check consistency, not independent authenticity.

The existing `current_tree_freeze.json` remains unchanged: no frozen
placement, prompt, runner, protocol, solver/runner tests or checker changed
in this slice. New native/export tools and curated evidence are separately
covered by `curated_manifest.json`; passing its checks is not a new passed
historical experiment or a professional design/code approval.
