# Constraint-driven editing workspace (alpha.9)

The primary outcome is a difficult drawing edit respecting declared applicable
requirements and client intent. Understanding and concept creation support
that outcome. This first implementation supports the existing additive PDF and
bounded NTS SVG engines, not replacement of original PDF geometry/notes.

## Trust and capability boundaries

Code applicability, jurisdiction, adopted edition, local amendments and source
sections must be supplied with evidence. The runtime validates these fields,
not the truth or legal applicability of an external reference. It does not
research code, independently verify citations or infer a whole building's
compliance. Never represent a preservation pass as a code-compliance pass.

Each requirement has `id`, `kind` (`code`, `client`, `existing`, `manufacturer`),
`description`, boolean `mandatory`, `source`, `applicability` and `check`.
Every source has `reference`; code sources also require `jurisdiction`,
`edition`, `amendments`, `section` and ISO-date `accessed`. State "none verified"
for amendments only if actually established. Code requirements cannot be
preferences. Applicability has `status` (`applicable`, `unknown`,
`not_applicable`) and nonempty `evidence`.

Numeric checks contain `kind: "numeric"`, `fact`, `unit`, `operator`
(`<`, `<=`, `==`, `>=`, `>`) and finite numeric `value`. No implicit unit
conversion or numerical tolerance is applied. Missing/estimated/assumed facts,
unit mismatches and unknown applicability remain unknown, not passed.

Non-numeric checks use `kind: "review"`, `result` (`satisfied`, `violated`,
`unknown`), `evidence` and `basis_sha256`. The basis is the hash returned by
`workspace preview` for the exact proposed brief and edit. An old review cannot
pass a new candidate just because dimensions have not changed. Record actual
review evidence, never manufacture it from generation success. Attestations are
self-declared and unauthenticated, not professional or authority approval.

Adopted requirement definitions are immutable and inherited by ordinary
PDF/SVG child revisions, not just workspace promotions. Fresh review
attestations may replace stale ones without changing the definition. Revised
thresholds, sources or applicability require a new project in this increment;
cross-contract migration is not implemented.

## Workspace records

Initialize against an existing project baseline or a checked revision:

```powershell
python .\runtime\drawing_revision.py workspace init . --revision baseline-01
python .\runtime\drawing_revision.py workspace export . --output .\workspace-export.json
python .\runtime\drawing_revision.py workspace render . --output .\workspace-01.html
```

The workspace has six lists: `evidence`, `facts`, `issues`, `requirements`,
`scopes`, `studies`. The viewer supplies guided forms for the common cases.
Every record has a unique ID within its list. PDF anchors use CropBox-relative
lower-left paper points; SVG anchors use top-left paper points and can name an
original stable element. These are not model units. The viewer supports
rectangle dragging and keyboard-entered coordinates.

Evidence includes a crop anchor, exact observation/excerpt, source and method
(`manual` or `pdf-text`). A rendered PDF workspace embeds selectable text-box
excerpts from its displayed editing base, in CropBox-relative lower-left
coordinates. Candidate bases can contain generated notes as well as original
text. Open **Inspect selectable PDF text**, select a rectangle, locate a complete
box and compare its excerpt to the visible drawing before retaining it.
Retaining is an explicit unsaved evidence edit; save/import it normally.
It neither creates a fact proposal nor confirms a value.

The parser's exact Unicode excerpt is preserved without dimension parsing or
unit inference. Evidence source text identifies the displayed base and original
source hash. These are provenance declarations, not authenticated extraction
attestations. PDF text layers may be wrong, invisible, duplicated or reordered.
Only boxes wholly within the displayed sheet and selected rectangle are offered;
out-of-sheet/degenerate boxes are counted as omitted. Partial-box selection does
not imply there is no note: expand the selection or transcribe manually.
Pages with no selectable text, including raster-only pages, say so explicitly.
SVG evidence remains manual. There is no OCR or network text service.

Extraction is bounded to 100,000 PDFium characters, 4,000 text rectangles and
200,000 excerpt characters per page. Exceeding any limit yields a visible
`manual-only-limit` status with no partial result. A successful extraction
is still not a completeness or correctness claim. Rendering/decoding failures
remain explicit errors rather than an apparently empty successful extraction.
An evidence-backed fact proposal is initially proposed; confirmation is explicit.
Its `fact` uses the ordinary sourced fact schema and `evidence` names current
evidence IDs. Neither action alone changes authoritative drawing facts.

Issues retain questions, responses, resolution evidence and explicit fact
dependencies. Answered is not resolved. Existing issues cannot be silently
deleted on import. Evidence/fact/requirement/scope changes conservatively mark
resolved issues `needs_recheck`. Promotion rechecks resolved issues with changed
fact dependencies, or all resolved issues on changed brief intent/decisions.
Blocking unresolved issues stop workspace promotion. Unknown/undeclared
relationships are not automatically discovered.
Changing an issue's question, anchor, dependencies or blocking scope also
requires recheck before retaining a resolved status. Changing an existing
evidence record resets linked confirmed fact proposals to `proposed`. Confirm
the new evidence explicitly in a later saved snapshot; neither a response nor
a merge can silently carry old confirmation over changed supporting evidence.

PDF scopes explicitly name a declared view ID, page, `allowed_rects_pt` and
`protected_rects_pt`. Every affected view needs a scope. The existing validators
check annotation/stroke extents, cross-target protection and old/new masks.
SVG uses its already frozen target contract. This increment does not offer a
general graphical contract editor or expand permissions after failed checks.

## Preview, studies and promotion

Use an ordinary format-specific proposal or prepare a bound-fact edit:

```powershell
python .\runtime\drawing_revision.py workspace preview . --revision markup-01 --fact mounting_offset --value 50 --unit mm --source "Confirmed client instruction" --delta "Coordinate selected mounting offset"
```

This dry run reports declared dependent views, old/new PDF annotation extents
or SVG binding values, requirement results and validation blockers. It performs
no rendering or pixel verification and cannot certify undeclared relationships.

A study input has `id`, the existing two/four-option `checkpoint` structure,
and `proposals` keyed by exactly the pictured A/B or A/B/C/D labels. Proposals
cannot contain nested workspace contexts or their own requirement overrides.
The CLI adds a basis hash over source, revision and all non-study workspace
state. Changes to that state invalidate the study.

```powershell
python .\runtime\drawing_revision.py workspace study . --input .\study-input.json --output .\pictured-options.html
python .\runtime\drawing_revision.py workspace preview . --study offset-options --option B
python .\runtime\drawing_revision.py workspace promote . --study offset-options --option B --expected-head <head-sha256>
```

Interpretation studies may be prepared while an assembly decision is unresolved.
Detailed generation still requires the existing sourced selection/delegation.
Option selection is not Apply. Each promoted revision embeds the complete
workspace snapshot and hash inside its saved proposal: no dangling context
reference, no dependency cycle and no later discussion substituted into history.

The checked review shows declared requirement results and target navigation.
It is a different surface from the source-inspection workspace. Only a human
operates Apply on real work, and Apply still means offline review selection only.

## Persistence, responses and failure recovery

The offline page uses memory-only editing with an unsaved warning and a
before-unload prompt. Browser storage is not the authoritative project record.
Downloading requests an export; verify the file exists and import it explicitly.
Closing/reloading before export loses local edits. No autosave is claimed.

Bundles contain schema/kind, source hash, base revision identity,
`expected_head_sha256` and state. Imports are limited to 4 MB and validate
references, coordinates and transitions. Identical current state is a no-op;
other stale/concurrent edits still fail the ordinary `import` command. Use the
separate reconciliation path below rather than overwriting either side.

### Three-way reviewer response reconciliation

```powershell
python .\runtime\drawing_revision.py workspace reconcile . --input .\reviewer-response.json --output .\merge-preview.json --review-output .\merge-review.html
```

The bundle's expected head must match a snapshot retained in this project's
validated history. Its source and drawing revision must match the current
workspace. The shared snapshot, current state and response are compared by
collection and stable record ID. Different records combine independently;
identical changes combine once. All fields of a record stay together. For
example, a response, status and resolution are never merged separately into
an apparently resolved answer nobody actually supplied.

For each conflict, the offline page shows all three records and requires
`current` or `incoming`. An absent record is shown explicitly. Keeping current
deliberately declines that record's incoming edit. Existing issues cannot be
deleted; an incoming same-ID addition that differs from a local addition is
a conflict, not a duplicate. Array order alone does not determine ownership.

The JSON preview embeds the complete original response, conflicts, independent
changes, initial rechecks and validation holds. Only conflict `choice` fields
are editable. Download decisions from the HTML page, then commit deliberately:

```powershell
python .\runtime\drawing_revision.py workspace merge . --input .\draft-punk-merge-decisions.json --expected-head <head-sha256>
```

Commit takes the workspace lock, rereads the full history and recomputes the
preview. A changed head or edited conflict/context details are rejected.
All conflicts must have explicit choices. Final records are validated together:
for example, merging a fact that references evidence deleted on the other side
cannot publish a broken snapshot. Recheck/fact-confirmation rules apply after
the choices, and stale studies remain stale rather than being rebound.
The preview's initial summaries use current records at conflicts; the CLI
validates the final chosen combination, not just those initial summaries.

The new snapshot optionally records `response_sha256`, the canonical hash of
the complete original response. This receipt is part of the same atomic
publication as merged state, not a separately written file. A retry of that
exact response is a no-op, including after later drawing/workspace changes;
changed response content is not the same receipt. Even a merge that keeps
current at every conflict records the disposition so a repeat cannot resurrect
declined work. Historical snapshots and embedded drawing context are unchanged.
The receipt is content identity, not authentication or an external signature.

Preview never publishes workspace state. Downloading never commits it. A
successful merge publishes only collaboration state, not drawing edits,
assembly choices, code approval or offline Apply. Keep the report and source
response for audit. Responses to a different drawing revision are rejected
until manually re-anchored; automatic cross-revision rebasing and authenticated
reviewer identity remain deferred.

`workspace\snapshot-000001.json`, etc., form a continuous immutable hash chain.
The highest complete contiguous entry is the head; no separate mutable pointer
is required. All readers that author/export state and all writers take an
exclusive `workspace\write.lock`. A new snapshot is flushed/fsynced to a
temporary file in the same directory, then renamed into place. A partial write
never becomes a numbered head. This is local single-filesystem coordination,
not a distributed transaction or a guarantee against filesystem/hardware loss.

A normal exception removes its lock. An abrupt process death can leave a lock;
inspect its PID and any completed candidate before deliberately removing that
exact lock file. Never automatically discard an apparent stale lock. Leftover
`.pending-*` files are not heads. Missing interior snapshots or altered hash
links stop reading. The local chain has no external trusted tail: deliberate
tail removal or rewriting all history is not authenticated tamper protection.

Drawing generation and workspace publication are separate commits. If the
drawing completed but workspace advancement failed, inspect it and recover:

```powershell
python .\runtime\drawing_revision.py workspace recover . --revision markup-01 --expected-head <old-head-sha256>
```

Recovery requires the candidate's complete frozen context to match the current
workspace head, reruns drawing verification and then advances only the editing
context. It cannot Apply a drawing. A partially generated unchecked revision
cannot recover; retain it for inspection and use a new revision ID.

## Qualification and deferred work

Regressions cover boundary/unknown requirement checks, stale review evidence,
immutable inherited rules, exact pictured selections, source/revision conflicts,
anchor bounds, explicit issue resolution, interrupted snapshot writes, checked
candidate recovery, copied CLI execution and PDF/SVG replay. Real-Edge tests
exercise pointer anchors at 25/100/400%, inert imported text, resolution controls,
actual downloads and desktop/narrow layout, in addition to prior review tests.

Still requires human acceptance: actual code applicability, architectural
judgment, client tradeoffs, independent handoff comprehension and time/effort.
No automated run counts as those approvals.

Deferred: automatic PDF note extraction/OCR, full contract-authoring UI,
automatic option generation, code lookup, automatic cross-revision rebasing, native
CAD/BIM/source replacement and multi-sheet SVG. Generic supported concept
creation still uses the existing skill/runtime path.
