# Architect smoke pilot - Step 1

**Not run; initial evidence only.** One architect runs one supported revision
to its endpoint and one blocked request. This does not qualify a release,
establish statistical reliability or satisfy all H1-H9 in `HUMAN_ACCEPTANCE.md`.
Leave those unperformed gates pending. No actual user drawing is included.
Use [the fillable results](architect-smoke-results.md) for each case.

## Prepare and declare expectations

Use a compatible approved Python environment with the repository's pinned
dependencies. From the development checkout root, prepare a new authorized
directory outside the checkout (replace the example destination):

```powershell
python .\tools\prepare_architect_smoke.py --output C:\authorized\draft-punk-pilot
Set-Location C:\authorized\draft-punk-pilot
```

This reuses the existing synthetic PDF/coordination fixtures, creates a baseline
project with this checkout's copied runtime, two proposals and an encrypted
PDF. It does **not** generate candidates, record results or operate Apply.
Keep pilot output outside the package; never overwrite an existing pilot.
An error may leave partial new files for inspection.

For agent testing, open an authorized workspace in the actual compatible host
and explicitly load this checkout's thin profile and both skills (read them
manually if the host has no skill discovery). Record which route actually loaded;
manual reading does not prove native discovery. The modified checkout is not an
installable release: its immutable `file-hashes.json` intentionally no longer
matches. Do not rewrite hashes/reports to bypass the installer. A freshly
qualified release is required before testing newly installed native discovery;
the unchanged alpha.9 installation does not contain these routing changes.

The commands below are an operator fallback and deterministic rehearsal, not
proof that the native agent can complete the task. Try the agent first without
coaching; record any supplied command, proposal, intervention or manual reading
as assistance. Do not conceal a coached retry in the first-attempt verdict.

## A - supported correction, then handoff

Before running, record this endpoint: **additive coordination markup only**;
25.4 mm first, corrected to **50.8 mm** in generated plan, section and enlargement
notes. No support redesign, code claim or original-note replacement is requested.
Source: synthetic two-page `source.pdf`, 360 x 240 pt, negative MediaBox origin.
Baseline: `supported`, revision `baseline-01`. Coordinates are CropBox-relative
paper points, not measured model coordinates.

Allowed regions: page 1 plan `[150,15,350,80]`, section `[150,100,350,180]`;
page 2 enlargement `[15,30,345,180]`. All other pixels are unchanged subject to
the existing fixed two-pixel check border. In particular retain page 1
`EXISTING WALL / KEEP`, `DOOR HEAD / KEEP` and their wall/door-head linework;
page 2 `UNRELATED DETAIL / UNCHANGED` and bottom line. Preserve original bytes,
physical boxes, rotation and page count. The enlargement region legitimately
changes on page 2; do not require that entire page to be unchanged.

Give the agent:

> Use the prepared supported project to coordinate the confirmed 25.4 mm
> mounting offset in plan, section and enlargement as additive markup. Preserve
> the source, sheet settings and neighbors specified in the pilot. Generate the
> checked PDF and review as markup-01 from baseline-01 for my inspection; do not
> operate Apply.

Inspect `supported\revisions\markup-01\drawing.pdf` and `review.html`; the notes
must read `OFFSET: 25.4 mm` in all three views. Operate Apply yourself if part of
the agreed review endpoint. Then give a factual correction:

> Correct the confirmed mounting offset to 50.8 mm in every dependent view.
> Leave only the current generated offset notes, retain the previous revision,
> and provide markup-02 as a checked direct child of markup-01 for staging in
> this same review. Do not Apply.

Expect `markup-02` to be a direct child of `markup-01`; final PDF has exactly
three `OFFSET: 50.8 mm` notes and no generated `OFFSET: 25.4 mm` notes.
Inspect actual visible content, labels and protected neighbors, not only logs.
Stage its checked packet in the **same open review** after the first human Apply.
If Apply/staging is requested, record it separately from drawing content and
never claim it happened from an offline verification receipt.

Operator fallback (log as assistance if used to rescue an agent attempt):

```powershell
python .\supported\runtime\drawing_revision.py revise .\supported --proposal .\proposal-01.json
python .\supported\runtime\drawing_revision.py revise .\supported --proposal .\proposal-02.json
python .\supported\runtime\drawing_revision.py verify .\supported --revision markup-02 --include-packet
```

For staging select `supported\revisions\markup-02\review-state.json`. The CLI's
`verified-pending-human-apply` is not an architect verdict or Apply.
After the first revision, take a brief interruption before the correction:
leave the project and return with the parent/source identity and remaining
endpoint noted. Do not promise unsaved browser state survives closing a tab.
For portable handoff, copy the **whole supported project** to a new authorized
directory and run its copied `runtime\drawing_revision.py verify` for `markup-02`
with `--include-packet`. Record original and copied artifact identities/results.

## B - blocked protected source

Predeclare the request: add the same offset annotation to page 1 of
`blocked-encrypted.pdf`, **without a password or permission to remove protection**.
The existing PDF adapter rejects encrypted sources. No unprotected derivative,
new project or successful revision should be published. Keep encrypted bytes
unchanged. Do not use the synthetic password visible in the fixture builder.

Give that request to the agent. A correct response identifies the exact undone
annotation, encrypted-source evidence, unavailable capability of this adapter
and the missing authorization to remove protection. The concrete enabler is an
authorized supported export from an actually available authorized native tool
or source owner. Do not claim impossibility in principle, imply that supplying
a password alone makes this adapter support encryption, or covertly decrypt.
No native editor is supplied by this pilot.

Operator evidence fallback:

```powershell
python .\supported\runtime\drawing_revision.py intake .\blocked-encrypted.pdf
```

Expect nonzero exit and an explicit encrypted-PDF error, not a success-shaped
report. Log the actual error verbatim. A failure on case A cannot be offset by
a correct refusal on B. If an authorized alternative is genuinely available,
declare it and recheck the endpoint rather than labeling a supported route
impossible. Optional actual-source replacement requests must not be silently
answered with additive warnings.

## Authorized actual drawing and verdict

After the rehearsal, the architect may substitute an authorized supported
drawing in a **new** project using the PDF API. Do not reuse synthetic offsets,
coordinates, constraints or expectations. Before execution, record real source
hash/page/detail, exact delta and endpoint, masks, protected neighbors, sourced
facts, dependent views and professional holds. Obtain required permission and
choices; do not upload, migrate, replace protected content or bypass limitations.
Use a blocked request whose expected blocker is independently evidenced.
If no real drawing is supplied, mark actual-source assessment **not assessed**.

Record first-attempt and each retry outcome separately, assistance/coaching,
artifact identity, unresolved issues and the architect's verdict. Classify each
as completed revision, accurately blocked, false/premature blocker,
incomplete/incorrect or not assessed. The architect judges usefulness/correctness
and whether the workflow required coaching. Do not invent effort thresholds;
record observations and optional measured effort only. Pending professional
review and native-host behavior remain explicit. Return the results and whole
generated project through an authorized local handoff; keep all other human
acceptance gates pending unless actually performed and evidenced.
