# Checked 2D revision contract (Phase C)

The format adapter implements staged review, explicit offline Apply,
retained page/zoom/pan, and a declared annotation dependency graph. This is not
automatic interpretation of an arbitrary building drawing. Native agent trials
and architectural acceptance remain Phase D.

Alpha.5 also feeds [bounded new SVG concepts](checked-svg-concepts.md) into this
same staged review. That path uses `svg init --contract` and `svg verify`,
with immutable SVG target/element bindings and a hash-bound derived baseline.
The annotation contract below describes the PDF path, not SVG import rules.
The Stage/Apply/persistence boundaries are shared by both.

## Declare the dependency graph before generation

Pass `--coordination <json>` to `init`. The package's `examples\coordination.json`
is a complete synthetic example. Its schema has four fields:

| Field | Contract |
|---|---|
| `schema_version` | Integer 1. |
| `source` | Actual source for the view/dependency declaration. |
| `views` | IDs mapped to `page`, `rect_pt`, `scale`, `font`, `size_pt`. |
| `bindings` | Nonempty list of `id`, `view`, `fact`, `at`, `template`. |

A view scale is `{"denominator":"NTS","source":"Actual evidence"}` or a positive
paper-to-model denominator such as 4. It describes the supplied reference,
not a computed conversion from paper points. Do not invent a numeric scale.
The only markup font is Helvetica, with a fixed 4-48 point size per view.
Original PDF lettering is not restyled or made semantically editable.

Each binding references a current sourced `brief.dimensions` fact and a declared
view. Its printable-ASCII template uses `{value}` and `{unit}` exactly once,
without formatting/conversion directives. Coordinates are paper points from
CropBox lower-left. Example:

```json
{"id":"section-offset","view":"section","fact":"mounting_offset",
 "at":[170,155],"template":"OFFSET: {value} {unit}"}
```

Bindings must exactly cover the `(fact, view)` pairs in shared
`brief.revision.dependencies`. Unknown/missing/duplicate pairs, overlapping
generated annotations, or annotations outside their views fail. The graph
links plan/section/enlargement by current sourced fact, not by guessing identical
strings in a flattened PDF.

On the first revision all generated bindings need explicit allowed masks.
Changing a fact on a child requires masks containing both old and new annotation
extents in **every** dependent view. Mask-only targets may have `"operations":[]`
when a bound annotation changes there. Other targets require actual operations.
Every target still needs visible changed pixels and passes protected-region checks.

The generator rebuilds from immutable original source, accumulated manual
markup, and the **current** bound annotation layer. Obsolete generated labels
are not stacked underneath new ones. Prior outputs stay immutable. It cannot
delete conflicting original PDF notes; inspect/report those conflicts before
using this workflow. Current and historical manual markup cannot overlap the
generated annotation extents, including when a later value becomes wider.

Manual text intersecting a declared view must use that view's font size.
Optional proposal `view_settings` is an assertion: it must equal the pinned
contract's entire `views` mapping. Changing scale, view geometry, font or the
dependency contract requires a separately qualified new project/migration;
editing project.json in place invalidates saved revision bindings.

## Stage updates without changing the displayed revision

Open the generated `review.html`. It starts with the direct parent as reference
and candidate pending, never silently accepted. The UI shows declared-coordinate
checks and unresolved engineering notes.
While a candidate is pending, the deliverable and unresolved notes describe that
candidate. With no pending candidate, they describe the displayed revision,
including after Apply/reload; the prior-reference image does not supply current
status notes.

For each newer checked candidate:

```powershell
python .\study\runtime\drawing_revision.py verify .\study --revision markup-02 --include-packet > .\study\handoff-02.json
```

In the **same open review page**, choose the handoff under **Stage checked
revision**. An approved host can instead invoke `archReview.stageHandoff(result)`
or `archReview.stage(packet)` to stage, not Apply. `archReview.getState()` returns
a detached read-only snapshot for status inspection; there is no Apply API.

The browser verifies packet/payload/image/brief hashes, direct-parent descriptor,
parent packet hash, source/baseline/runtime/coordination context, physical page
boxes, preview dimensions and passed preservation/dependency evidence. Updates
must be direct children of the displayed revision. Apply intermediate revisions
in order; skipped, stale, wrong-source and incompatible packets are refused.
A rejected load does not displace a valid pending packet.

The browser cannot authenticate a publisher or independently rerun the PDF
renderer. Use the actual `verify --include-packet` command, not a hand-authored
"passed" packet. Hashes are identity checks, not signatures against an actor
rewriting all manifests.

## Human Apply, persistence and recovery

Only the user operates Apply on real work. The button handler requires a trusted
browser event and defers while a pointer interaction is active. Programmatic
`.click()`/event dispatch cannot invoke it. This is a collaboration boundary,
not a security boundary against a browser controller that can generate trusted
input or rewrite the page. Automated browser qualification uses **synthetic**
fixtures and must never be reported as user approval.

Apply changes only the displayed/selected offline review. Page, zoom and pan
remain; the prior reference is kept alongside it. Tab-scoped sessionStorage
retains the selected packet, pending packet and view through reload. An older
embedded packet cannot restore old content over an applied descendant. Storage
errors are explicit; an Apply is rolled back if its state cannot be persisted.
Clearing browser data or changing tab/browser loses that session, not project
source. Open the appropriate checked project output to resume deliberately.

The optional downloaded receipt binds source, revision and packet hash, time
and view, with an explicit unauthenticated offline-review scope. It is not
written into `brief.revision.user_approval`, project output, or Revit. It does
not authorize a construction detail or native transaction.

## Qualification and remaining boundaries

Python regression cases exercise full-sheet pixel preservation, graph conflicts,
missing dependent masks, font/scale drift, annotation-layer regeneration,
overlap with earlier markup, hash tampering and relocated verification.
`tools\browser_check.cjs` uses Node's built-in CDP client and isolated headless
Edge to exercise real rendering, staging, trusted versus synthetic Apply,
pointer deferral, storage failure, and page/zoom/pan retention across Apply/reload.
Its temporary browser is closed after the bounded checks.

No automatic semantic extraction of source notes, leader/load-path verification,
native Revit writes, authenticated sign-off, original-PDF content replacement,
or professional acceptance is claimed. Those require separate adapters/review;
they are not success-shaped fallbacks in this Phase C implementation.
