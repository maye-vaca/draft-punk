---
name: drawing-revision
description: Inspect drawing formats and produce source-preserving PDF markup or bounded checked SVG concepts. Use when iterations must preserve unaffected content, scale and sheet settings. Includes immutable-source revisions, protected-region checks and portable staged review; not arbitrary SVG/PDF editing or native CAD authoring.
---

# Source-preserving drawing revisions

Read [completion and exact blockers](references/completion-and-blockers.md)
at intake and handoff. Prioritize actual requested drawing completion; checked
output, additive warnings, saved discussion and offline Apply are not completion
when requested content remains incorrect. Check feasibility early and explain
the exact undone change, evidence, category and enabling condition when blocked.
For an architect-led two-case rehearsal, use
[the smoke pilot](references/architect-smoke-pilot.md); it is not qualification.

Read [format routing](references/format-routing.md), then
[the PDF API](references/pdf-targeted-revisions.md) for PDF markup or
[checked SVG concepts](references/checked-svg-concepts.md) for new NTS concepts.
Use [verification](references/revision-verification.md) for handoff.
For supporting documentation or exports from a separately authorized geometry
workflow, also use [deliverable fidelity](references/deliverable-fidelity.md).
For staged review also read [checked 2D review](references/checked-2d-review.md).
Use the companion architectural skill for construction interpretation and
strategy decisions; do not treat PDF tooling as design expertise.
For code/client-constrained edits, also read
[the constraint workspace](references/constraint-workspace.md). Use its declared
requirement checks and frozen-context promotion, not a bespoke issue/history
format. Applicability and sources need actual evidence; the runtime does not
independently determine code compliance.
For concurrent reviewer responses use the explicit three-way reconciliation
preview. Preserve all conflicting versions and require current/incoming
dispositions; never overwrite the project with a stale bundle. Different
drawing revisions need manual re-anchoring. A merge commits collaboration
state only, not a drawing, assembly selection or Apply.
For selectable PDF notes, use the workspace's bounded text inspection and
locate the exact excerpt before retaining it as unverified evidence. PDF text
layers can be wrong or invisible, and candidate bases can include generated
notes. Do not infer dimensions, confirm facts or conclude that no note exists
from extraction alone. Raster, clipped and ambiguous notes require manual
transcription; no OCR service or dependency is installed automatically.

Use only authorized source files/execution locations. Do not install dependencies
unless the chosen command reports missing dependencies or a dependency manifest
is intentionally changed. Never upload drawings to an external converter.

The current alpha supports additive red text, lines and unfilled rectangles
over immutable vector/mixed/raster PDFs, plus a bounded one-sheet SVG subset
for explicitly selected new NTS concepts. Use the SVG shared revision/contract
path rather than bespoke HTML, brief JSON and archive history. Unsupported
SVG/HTML needs a capability response, not an unannounced flatten/redraw.
Paper geometry is preserved. The PDF path cannot
remove source content, white-out, redact, replace a detail, edit native CAD/BIM,
or infer scale or engineering correctness. Unsupported inputs fail explicitly.

Copy source into a new project with the CLI, record a sourced brief, and describe
the exact target page/detail, allowed masks and protected regions. Resolve
blocking choices before `revise`. Use named parent revision/source hash and new
revision IDs. Keep all accepted source/files untouched while exploring.

`revise` creates a checked pending candidate. With a declared coordination
contract it generates a staged offline 2D review; otherwise it is a static
before/after reference with no Phase C handoff.
`verify` replays saved proposals from the original source with the copied runtime
and compares generated evidence. `verify --include-packet` returns the checked
2D handoff for staging in the same open review. Neither command Applies a design.
There is a staging API, not an agent-callable Apply API. Leave the actual button
to the user on real work. Offline Apply records review-session selection only;
never create a fake professional acceptance receipt or brief approval.

Deliver the complete project, including runtime and source, rather than only
a flattened PDF or session-dependent script. Do not call a generated file
"displayed" until actually opened through an available approved surface.
