# Draft-punk

**Solve difficult drawing edits around applicable requirements and client intent.**

Experimental prerelease **0.1.0-alpha.9**. Draft-punk combines a thin agent,
two reusable skills and a portable offline drawing-review viewer. It helps
clarify intent, preserve unaffected details and coordinate drawing revisions.
It is not a BIM application, licensed professional or construction approval.
Generic concept creation and understanding existing drawings are supporting
workflows. The new constraint-driven editing workspace is a bounded first
implementation, not a general code-compliance or native drawing-editing engine.

## What it does

- Drawing-first intake: source format, orientation, dimensions, datums and
  explicit consequential assembly choices before committing geometry.
- **Existing PDF:** additive text, lines and rectangles over immutable source.
  Physical sheet settings and protected regions are checked.
- **New NTS SVG concepts:** a bounded stable-ID primitive subset with sourced
  facts and cross-view bindings, not a bespoke revision history.
- Shared revision identities, decision supersession, original source hashes,
  copied runtime and exact portable replay.
- Checked before/after review with pending revisions, user-operated Apply,
  current unresolved notes and retained page/zoom/pan.
- Offline drawing-anchored evidence, proposed facts, questions and explicit
  resolution; hash-chained snapshots and explicit three-way response reconciliation.
- Selectable PDF text excerpts located on the displayed sheet, explicitly
  retained as unverified evidence; manual transcription for raster/ambiguous notes.
- Sourced code/client requirement matrices and bounded numeric or explicitly
  recorded review checks; unknown/violated mandatory requirements block edits.
- Pictured two/four-option studies, dry-run dependency/requirement impact,
  exact-context selection and promotion through the existing revision engine.

## Constraint-driven editing workspace

Start with an initialized supported drawing project, using its copied runtime:

```powershell
python .\runtime\drawing_revision.py workspace init .
python .\runtime\drawing_revision.py workspace render . --output .\workspace-01.html
```

Open the generated page locally to anchor evidence/questions, record proposed
facts, declare PDF change scopes and prepare a requirement matrix. Edits are
memory-only until downloaded and imported. A download request is not proof of
a saved file or a project update:

```powershell
python .\runtime\drawing_revision.py workspace import . --input C:\authorized\draft-punk-workspace-edits.json
python .\runtime\drawing_revision.py workspace render . --output .\workspace-02.html
```

For selectable PDF notes, draw an anchor rectangle, open **Inspect selectable
PDF text**, and find the text fully inside it. Locate an excerpt, compare it
with the visible drawing, then explicitly retain it as unverified evidence.
Its exact parser excerpt and CropBox-relative anchor are saved with the
displayed base identity. On a candidate, the layer may include generated notes.
Extraction neither proposes nor confirms a fact, infers a dimension, nor proves
that every note was found. Clipped boxes and raster text require manual
transcription; no OCR dependency or service is used.

The page can prepare a sourced bound-fact proposal without hand-editing JSON.
Preview and promote it with the current `head_sha256` from export/render:

```powershell
python .\runtime\drawing_revision.py workspace preview . --proposal C:\authorized\drawing-edit-proposal.json
python .\runtime\drawing_revision.py workspace promote . --proposal C:\authorized\drawing-edit-proposal.json --expected-head <head-sha256>
```

Promotion generates a checked candidate; it does not operate Apply. The editing
workspace advances to that candidate independently of the displayed review.
Use the existing checked review for human Apply and stage direct children in order.
The source-inspection workspace cannot Apply anything.

When a reviewer responds to an earlier workspace snapshot of the same drawing,
preserve both versions with a merge preview:

```powershell
python .\runtime\drawing_revision.py workspace reconcile . --input C:\authorized\reviewer-response.json --output .\merge-preview.json --review-output .\merge-review.html
```

Independent record changes combine automatically in the preview; conflicting
records require an explicit **Keep current** or **Use incoming** selection.
The offline review downloads decisions without changing project files. Commit
them with the exact current head shown in the page:

```powershell
python .\runtime\drawing_revision.py workspace merge . --input C:\authorized\draft-punk-merge-decisions.json --expected-head <head-sha256>
```

The CLI recomputes and validates the merge under the workspace lock. Replaying
an integrated response cannot undo later work. Responses to a different
drawing revision still require manual re-anchoring. Changed evidence requires
fresh fact confirmation; affected resolved issues return to recheck.

See the [workspace protocol and requirements](drawing-revision/references/constraint-workspace.md)
for studies, review checks, failure recovery and current limits. In a newly
qualified package, `examples\checked-study\workspace.html` contains a synthetic
four-option exercise: A violates a synthetic minimum, B/C meet both declared
limits, and D violates a synthetic client maximum. These are **not real code
rules**. Inspect and preview each option before generating a candidate.
`examples\reviewer-study\merge-review.html` demonstrates a client/reviewer datum
conflict and an independent reviewer question. Only collaboration state is merged.

**Not supported:** arbitrary SVG/HTML, CSS/paths/patterns, PDF deletion,
replacement or redaction, original-note semantic understanding, native
DWG/Revit/SketchUp editing, safe structural repair design or professional
sign-off. Unsupported formats/settings fail explicitly; they are not silently
flattened, resized or redrawn. See [format routing](drawing-revision/references/format-routing.md).

## Quick start

For the narrowed Step 1, use the
[architect-led smoke pilot](drawing-revision/references/architect-smoke-pilot.md)
and [fillable results](drawing-revision/references/architect-smoke-results.md).
It prepares two synthetic cases outside the checkout, then lets an architect
judge a supported correction and exact protected-source blocker. No architect
run or actual-source acceptance is claimed. Development routing changes require
manual host loading or a newly qualified package, not installer hash bypass.

Use Python 3.10+ and a clean release extraction or clone:

```powershell
gh repo clone maye-vaca/draft-punk
Set-Location .\draft-punk
```

The installer uses only the standard library and no network. Run from the
repository root in PowerShell; replace `python` with your approved Python
executable if needed.

### 1. Inspect and install into a separate project

```powershell
python .\install.py --host copilot --destination "..\my-drawing-project" --dry-run
python .\install.py --host copilot --destination "..\my-drawing-project"
```

The destination is an authorized **project/workspace**, not global Copilot
configuration. Unrelated existing files stay untouched. The installer creates:

```text
.github\
  agents\draft-punk.agent.md
  skills\architectural-detailing\...
  skills\drawing-revision\...
.draft-punk\
  requirements.txt
  installation.json
  ...release metadata, notices and human acceptance checklist
```

Dry run verifies the complete package inventory and checks all conflicts without
creating the destination. Real installation verifies copied bytes and records
their hashes. Any existing target skill folder, Draft-punk metadata directory,
profile, symlink or reparse path is refused, including identical installations.
There is **no force/overwrite option**. Use a new workspace for updates; do not
delete customizations to silence conflicts. A write failure reports nonzero
and may leave partial new files for inspection; it is not a filesystem sandbox
or concurrent-writer lock.

Nothing installs Python dependencies, integrations, models or host software.
No provider, permission or global host settings change. Existing drawing
projects and copied runtimes are never migrated implicitly.

### 2. Open the project with your agent host

Open the destination in a compatible Copilot host and choose **draft-punk**.
Verify that it actually loads `architectural-detailing` and `drawing-revision`;
copying files alone does not establish discovery or native acceptance.

Suggested first request:

> Use Draft-punk to help me create a new NTS architectural concept. Clarify the
> immediate drawing deliverable and consequential unknowns first. Use the
> checked SVG workflow and leave proposed revisions pending for my review.

Only a Copilot project-local adapter is packaged. For another host, explicitly
read both `SKILL.md` files, map its actual question/file/browser capabilities
and honor its permissions. Other-host startup has not been qualified.

### 3. Check the runtime environment before drawing

The skills use pinned `pypdf`, `pypdfium2`, ReportLab and Pillow. First try
the intended command in an existing approved compatible environment:

```powershell
python .\drawing-revision\scripts\drawing_revision.py intake .\examples\source.pdf
```

If that fails because dependencies are missing, intentionally provision an
approved environment. For example, from the extracted package root:

```powershell
python -m venv ..\draft-punk-env
..\draft-punk-env\Scripts\python.exe -m pip install -r .\requirements.txt
..\draft-punk-env\Scripts\python.exe .\drawing-revision\scripts\drawing_revision.py intake .\examples\source.pdf
```

Those commands download dependencies only when **you explicitly run them**.
Do not install or upgrade packages to evade an unrelated input error.
Installed workspaces also receive `.draft-punk\requirements.txt`.
Use the same pinned environment for generation and verification; changed
runtime/dependency identities require an explicit qualified migration.

## Try the included synthetic drawings

The examples contain no user drawings or private session history. From the
extracted package root, use your chosen Python executable:

```powershell
python .\examples\checked-study\runtime\drawing_revision.py verify .\examples\checked-study --revision markup-01 --include-packet
python .\examples\checked-svg-study\runtime\drawing_revision.py svg verify .\examples\checked-svg-study --revision markup-01 --include-packet
```

Open either project's `revisions\markup-01\review.html` locally. Its baseline
is displayed and first candidate is **pending**, not accepted. The viewer
embeds its images and needs no server, browser extension or cloud upload.
Desktop Chromium/Edge is the qualified browser family; other browsers and
file-preview wrappers are not qualified.

Only **you** operate Apply on real work. To inspect the second checked child,
after applying the first choose that project's `handoff-02.json` using
**Stage checked revision** in the **same open review page**. Do not navigate
away to a new page just to update. Stale/wrong-source/parent packets are refused.
Apply selects an offline review revision only: it changes neither source
files nor engineering approval. Tab-scoped storage/receipts are not authenticated
identity or a professional signature.

For your own project, read the
[PDF API](drawing-revision/references/pdf-targeted-revisions.md) or
[bounded SVG contract](drawing-revision/references/checked-svg-concepts.md).
Record real source identities, a sourced brief and target/protected masks;
never adopt example facts or geometry as measured design information.
Send the **whole generated project**, not only its flattened PDF.

## What's in the repository

| Path | Purpose |
|---|---|
| `architectural-detailing` | Architectural intake, decisions and coordination skill. |
| `drawing-revision` | Format-aware skill, Python runtime and offline review template. |
| `adapters\copilot` | Thin Draft-punk profile; canonical skill IDs stay stable. |
| `install.py` | Verified, no-network, project-local installer. |
| `examples` | Synthetic PDF/SVG projects, source/proposals and pictured choices. |
| `tests`, `tools` | Regressions, real-Edge harness and release qualifier. |
| `toolkit.json`, `VERSION` | Product and version metadata. |
| `qualification.json`, `*-results.*` | Bounded automated evidence, not human acceptance. |
| `file-hashes.json` | Integrity inventory, not a publisher signature. |
| `SHARED_SOURCE.json`, `shared-foundation.patch` | Reused shared module provenance. |
| `LICENSE`, `THIRD_PARTY_NOTICES` | MIT terms and dependency/legal boundaries. |

Use an unchanged release extraction for installation. A clean git checkout of
that extraction is also supported: `.git` metadata and Python caches are
ignored. Other unlisted files or modifications invalidate the release inventory.
Keep virtual environments, generated designs and notes outside the package.
The repository's `.gitattributes` preserves exact file bytes across checkouts;
line-ending conversion would invalidate both the inventory and copied runtimes.

## Development and release

Use the pinned environment described above. GitHub Actions runs the regression
suite on Windows with Python 3.12 for development pushes and pull requests.
Tag runs additionally verify the checkout's immutable release package inventory;
development edits are not required to match the previous release's hashes.
Installer integrity checks and full release qualification remain mandatory for
distributing an installable package. The workflow does not replace full release
qualification or human acceptance.
The checked-in qualification reports describe the bundled alpha.9 runtime;
initial GitHub documentation and repository setup do not constitute a new
runtime qualification.

```powershell
python -m unittest discover -s .\tests -v
```

After intentional source or repository-metadata changes, the existing
`file-hashes.json` no longer describes the working tree. Generate and qualify a
new release before distributing an updated installable package; do not treat
updated inventory hashes alone as new qualification evidence.

For the focused development pilot checks (no release inventory rewrite):

```powershell
python -m unittest discover -s .\tests -p test_architect_smoke.py -v
```

Development CI runs these regressions without rewriting the release inventory.
Release-tag inventory verification and installation still reject changed source
until a new package is qualified. These deterministic checks do not exercise
native agent behavior, human Apply or architectural judgment.

Rebuilding requires the original Mechanical Design Toolkit **0.1.0-alpha.5**
source for exact shared-module provenance, Python's pinned dependencies, Node
22+ and Microsoft Edge. Other host/platform execution remains unqualified.

```powershell
python .\tools\qualify_package.py --output C:\authorized\draft-punk-release --shared-source C:\authorized\mechanical-design-toolkit
```

Output must be new and outside the source tree. The qualifier generates
synthetic examples, checks exact shared patches, runs installer/runtime tests,
PDF/SVG CLI generation, relocated and archive-extracted replay, and real Edge
staging/retention/failure paths. It writes `draft-punk-0.1.0-alpha.9.zip` with
**README at archive root** and `release.json` beside it. Browser input is
synthetic test automation, never a real person's approval.

For a repository, extract the ZIP at the repo root, preserving notices.
Publish the toolkit contents only, not surrounding session/trial folders.
If publishing a release, label `0.1.0-alpha.9` a **prerelease** and attach
the ZIP. Packaging does not create, commit or publish a repository.

## Acceptance and safety

The prior bounded concept pilot demonstrated useful intake and local drawing
iteration, not structural safety or a complete real-source preservation trial.
This release is **automation-qualified; human acceptance remains incomplete**.
See [the final human checklist](HUMAN_ACCEPTANCE.md) and
[release notes](RELEASE_NOTES.md) for precise scope.

PDF checks compare deterministic derived output at 300 DPI with zero changed
pixels outside predeclared masks plus a fixed two-pixel border. Display previews
are 72 DPI. Declared bindings are checked, not arbitrary original notes,
load paths, weather sealing or engineering. Source content under PDF markup
remains present. No construction, electrical, envelope or wind-resistance
approval is implied.
