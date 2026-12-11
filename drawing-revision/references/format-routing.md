# Format and capability routing

Use [completion and exact blockers](completion-and-blockers.md) before selecting
a route. Check the actual requested change, not only the input extension.
The table describes this bundle, not every possible authorized workflow.
An unavailable adapter is not proof that a change is impossible in principle.
Do not silently substitute additive markup for required source replacement.

| Input | Supported next step | Boundary |
|---|---|---|
| Vector/mixed PDF | Inspect page geometry/fonts/text/images; additive scoped markup and exact protected-pixel checks. | PDF paths are not semantic wall/fixture objects. |
| Raster PDF | Same additive markup over retained image. | No OCR or uncalibrated real-world measurement claims. |
| PNG/JPEG | Visual reference for intake. | No image-patch editor included; converting format does not create dimensions. |
| New NTS SVG concept | Bounded stable-ID edits with shared sourced revisions, immutable masks, derived-PDF pixel checks and staged review. | One-sheet primitive subset only; see [checked SVG concepts](checked-svg-concepts.md). No arbitrary existing SVG/HTML import, CSS/paths/patterns or silent migration. |
| Other existing SVG | Preserve IDs/styles/units in a separately qualified editor. | Unsupported by this bounded adapter; do not silently flatten/redraw. |
| DXF | Qualified entity/layer/block/layout editor, with object/round-trip checks. | Not implemented; ezdxf is not a DWG converter or CAD kernel. |
| DWG/RVT/RFA | Native authorized application/adapter. | No native editing or integration is included. |
| IFC/GLB/STL | Reference/concept geometry via an existing qualified workflow. | Not automatically native Revit authoring or exact sections. |

Current PDF refusal cases: encrypted files, forms/signatures, optional-content
layers, document open actions/JavaScript, rotation other than 0, UserUnit other
than 1, CropBox outside MediaBox, and pages over 200 million rendered pixels at
300 DPI. Verification is tiled and supports 44 x 34-inch sheets without resizing;
do not lower DPI, resize, flatten or crop merely to evade the qualified limit.

Tool inspection classifies content from extractable text/path/image evidence;
it does not recover source authoring semantics. Nested PDF resources, malformed
content and uncommon features may raise explicit parser errors.

Native Revit and SketchUp are not prerequisites for this skill. No MCP server,
cloud renderer, fonts or other integration is installed by this bundle.
