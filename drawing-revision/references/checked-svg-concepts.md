# Checked SVG concepts (alpha.5)

Use this path for an explicitly selected **new NTS concept** when no native
drawing exists. It closes the custom-HTML/brief/archive gap seen in the fence
pilot. It does not import, migrate or replace that pilot, nor qualify its
unsupported HTML/pattern/path source automatically.

Author a standalone source SVG and a sourced shared brief, then initialize
before iterating. The source bytes, masks and permissions become immutable.
Use the shared brief's decisions, dependencies, supersession and deliverable:
do not invent another history format or silently weaken a blocking strategy
to obtain output. An appearance-only scope may leave engineering questions
open only when they genuinely do not determine the selected concept geometry.
State those questions explicitly; engineering-dependent work still waits.

## Supported subset

- One UTF-8 sheet: SVG namespace, root `width="720pt" height="480pt"`
  and matching `viewBox="0 0 720 480"` (example dimensions).
  One SVG unit is one paper point. **NTS** is not a measured model scale.
- Groups, rectangles, lines, polygons, polylines and printable ASCII text.
  Every non-root element has a unique stable ID.
- Explicit numeric geometry; `#RRGGBB`/`none` fill and stroke; positive
  stroke widths/font sizes. Fonts: Helvetica, Courier, Times-Roman.
  No font files are bundled. These are PDF base fonts for derivation, not a
  promise of identical standalone SVG font resolution in every browser.
- No paths, CSS/style elements, references, patterns, images, transforms,
  scripts, event handlers, declarations/entities or processing instructions.
  Unsupported input fails; do not silently flatten or redraw an existing SVG.
- In-frame NTS and NOT FOR CONSTRUCTION text, at least 8 pt. Text/stroke
  extents must fit the sheet; polygon joins use conservative bounds.

`examples\svg` in a qualified package contains complete synthetic source,
brief, immutable target/binding contract and two proposals.

```powershell
python .\drawing-revision\scripts\drawing_revision.py svg intake .\examples\svg\source.svg
python .\drawing-revision\scripts\drawing_revision.py svg init .\examples\svg\source.svg .\concept-study --brief .\examples\svg\brief.json --contract .\examples\svg\contract.json
python .\concept-study\runtime\drawing_revision.py svg revise .\concept-study --proposal .\examples\svg\proposal.json
python .\concept-study\runtime\drawing_revision.py svg verify .\concept-study --revision markup-01 --include-packet
```

Open `concept-study\revisions\markup-01\review.html`: baseline is displayed,
candidate pending. Only the user operates Apply on real work.
After their selection, generate the checked direct child and stage the handoff
in the **same** open page; do not navigate away or infer their selection.

```powershell
python .\concept-study\runtime\drawing_revision.py svg revise .\concept-study --proposal .\examples\svg\proposal-02.json
python .\concept-study\runtime\drawing_revision.py svg verify .\concept-study --revision markup-02 --include-packet > .\concept-study\handoff-02.json
```

## Contract and edits

The intake contract has `schema_version`, `source`, `targets` and `bindings`.
Each target names an existing element/group ID, its allowed/protected rectangles,
editable geometry attributes, and explicit `append`/`text` permissions.
Subtrees cannot overlap. Fonts, paint, sheet frame and masks are not editable.
Mask rectangles are **SVG top-left coordinates in paper points**; the adapter
converts them into PDF bottom-left coordinates before the shared pixel check.
Never enlarge a mask after failure; a changed scope requires a new explicit
contract/project, retaining prior evidence.

Proposals name `revision_id`, `parent_id`, original `source_sha256`, sourced
`delta`, and target entries with `id`, `detail`, `reason`, `operations`.
Optional `updates`, `preserve`, `brief_updates` use the shared revision API.
Operations are bounded `set` of permitted existing geometry attributes,
`text` on permitted text nodes, or `append` of one namespaced primitive into
an authorized group. No removal or element-type replacement is implemented.
New IDs must also be unique. Unselected elements keep their local inventories,
and protected pixels must match exactly.

Bindings name `id`, `view` (target ID), `fact`, `unit`, `element`, `attribute`.
Numeric bindings use fixed `factor` and `offset`: illustrative drawing value =
sourced fact value * factor + offset. Text bindings use `template` with literal
`{value}` and `{unit}` only. Every shared fact/view dependency needs a binding;
all declared bindings are measured against the resulting source. Fact changes
therefore require all affected targets. Manually conflicting bound edits fail.
Unbound original notes and undeclared relationships are **not** semantic checks.

## Evidence and limits

`source.svg` is authoritative and unchanged. `baseline.pdf` is a deterministic
derived rendering, not a substituted authoritative source. Each new immutable
revision includes `drawing.svg`, `drawing.pdf`, shared snapshots, saved proposal,
before/after PNGs, verification report and staged review packet.
Packet context binds original SVG hash, rendered baseline, runtime and contract.
The existing PDF engine checks the derived PDF at 300 DPI with zero changed
pixels outside intake masks plus the fixed two-pixel border; 72-DPI images
are display previews only. This is not a cross-renderer SVG pixel-equivalence
claim or an arbitrary architectural/structural check.

`svg verify` replays from source and compares the exact complete generated set.
Copy the whole project to a new folder and run its copied runtime:

```powershell
python .\copied-study\runtime\drawing_revision.py svg verify .\copied-study --revision markup-02 --output .\new-regenerated-output --include-packet
```

Failed candidates are retained without a verification report or staged packet.
Use a new revision ID, not an overwrite. Source, accepted files and older copied
runtimes are never migrated implicitly. Offline Apply changes review-session
selection only, not project files, brief approval or professional acceptance.
