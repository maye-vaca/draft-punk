# Shared foundation, not a second CAD runtime

The drawing skill derives `cadkit.revision` and `cadkit.checkpoint`
from Mechanical Design Toolkit 0.1.0-alpha.5 under
`drawing-revision\scripts\archkit\shared`. `SHARED_SOURCE.json` records upstream
original/bundled module hashes, scoped patch and copied MIT notice. These stdlib modules load without the
mesh-CAD package or a geometry kernel.

Use the same sourced brief, immediate-deliverable, decision gates, supersession
and snapshot identity semantics. The PDF and bounded SVG adapters call `advance_revision`,
`require_modeling_ready`, `make_snapshot` and `validate_snapshot`; it does not
invent separate decision/history rules. Hashes identify content, not the user's
identity or authorization.

Comparable A/B or A/B/C/D checkpoints can be generated with the derived `checkpoint` module
through its documented JSON input/CLI. Its polygons are conceptual alternatives,
not architectural engineering or a user selection.

For mesh work in a separately authorized CAD project, use its existing
`cadkit.incremental` and checked review commands. Do not copy this PDF runtime
over an older CAD project. Alpha.5 drawing.py is mesh-derived concept projection;
its review.py validates mesh descriptors. Neither is a PDF editor.

The 2D adapter uses the existing review surface's pending -> explicit Apply
interaction contract, but renders paper pages rather than fake mesh descriptors.
It reuses the shared revision identities, lineage and decision gates;
the mesh-specific renderer/coordinate code is not duplicated. Its standalone
review HTML embeds checked page images and retains page/zoom/pan in the same tab.
`review2d.py` and `review2d.html` implement this format adapter; they do not
replace or modify the mechanical viewer. There is deliberately no public Apply
API. User-operated offline Apply cannot commit live Revit changes; native writes
need their own qualified preflight and approval. See
`drawing-revision\references\checked-2d-review.md` for exact boundaries.

Alpha.3 fixes order-dependent new supersession entries in the shared revision
module: logically identical JSON objects must yield the same snapshot regardless
of member order. Historical lists/snapshots remain untouched. Its checkpoint
patch adds four options with one unique renderer-owned label each. The qualified
package records both upstream bytes and the exact local patch; it does not
silently modify the originating mechanical release or older copied runtimes.

Architecture alpha.5 adds checked new NTS SVG concepts using those same brief
identities and the existing derived-PDF preservation/review adapter. It does
not qualify arbitrary SVG, import the user fence pilot or invent separate
history. Its small checkpoint presentation patch removes fixed-height heading
clipping, aligns paired drawing frames and labels fixed features correctly for
four alternatives. The originating mechanical alpha.5 is still unchanged.
