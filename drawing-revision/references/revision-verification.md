# Verification and honest review status

The runtime checks:

- Immutable original source SHA-256, tracked brief identity and saved parent chain.
- Exact runtime/dependency versions and proposal/artifact hashes.
- Valid page/detail target, paper-region bounds, font/stroke extents and cross-target protection.
- Page count/order, Media/Crop/Trim/Bleed/Art boxes, rotation and UserUnit preservation.
- Before/after rendering at fixed 300 DPI in 1024-pixel tiles, with annotations visible.
- Zero changed pixels outside predeclared allowed rectangles plus a fixed
  two-pixel antialiasing border; each target must have visible changed pixels.
- Independent regeneration of PDF/review/images/checks from original source and
  saved proposals; no absolute originating session path.
- For declared coordination: complete fact/view coverage, current generated
  annotation values, immutable view/font/scale declarations and old/new masks.
- Portable packet images, brief identities, exact direct-parent descriptor and
  source/runtime/coordination context, before enabling offline Apply.

For [bounded SVG concepts](checked-svg-concepts.md), the original SVG stays
authoritative; the same PDF checks operate on deterministic derived renderings.
Additional gates check immutable SVG masks/permissions, protected element
inventories, declared fact/attribute/text bindings, and exact regeneration of
SVG/PDF/previews/packet. This does not extend the additive-PDF path into original
PDF replacement, nor qualify arbitrary SVG/HTML or cross-renderer equality.

The outside-mask comparison is exact for this renderer/environment, not a vague
image-similarity score. Do not change DPI, threshold or masks after failure.
Protected areas are excluded from allowed masks including the border.
Both PDFs use the same tiled rendering and global pixel frame. PDFium can
rasterize text edges differently in a clipped tile versus one large bitmap;
the check does not compare unlike render layouts. Pixel dimensions use PDFium's
ceiling rule (up to one additional edge pixel), without changing physical page
boxes or scaling PDF content.

The check does not certify geometric/physical scale, PDF object semantics,
leader endpoints, correct annotation meaning, identical output across renderers,
or professional acceptance. Page geometry is preserved; the tool does not infer
whether a printed source scale or measured drawing was correct in the first place.
Source text/graphics remain beneath additive annotations: no redaction claim.

Hashes establish content identity, not authorization or tamper resistance against
an actor rewriting every hash/manifest. An agent-authored `selected` source string
is not identity authentication. Host permissions and human review still apply.

With a declared contract, review.html presents the displayed reference and a
staged candidate, with page/zoom/pan controls, current deliverable and unresolved
notes. Display images are 72 DPI; that does not lower verification quality.
Apply is user-operated in the same page. Its receipt/sessionStorage records only
offline review selection, never an authenticated identity, native write or
professional approval. `verify --include-packet` regenerates before returning a
handoff. Browser integrity checks do not replace that verification command.

Without a contract, review.html remains a static pending reference. See
[checked 2D review](checked-2d-review.md) for precise staging, persistence and
dependency limitations. PDFs are not wrapped in fake mesh metadata.
