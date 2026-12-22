# Drawing-first intake

Establish the next deliverable from the user's request. If the user asks only
to mark an existing detail, do not redesign the support or produce a whole new
sheet. If a separate coordination sketch is chosen, label it as such.

Before drafting, declare the requested endpoint, expected artifact/content and
unchanged neighbors. Check its feasibility using the companion drawing skill's
completion/blocker protocol: source protection, actual tools/permissions,
required input and consequential decisions. An additive note is not a substitute
for requested removal/replacement. Do not start a misleading candidate merely
to demonstrate activity; do not prematurely refuse supported work.

Inspect source content, not only filename: a `.crdownload` might be a completed
PDF, or an incomplete download. Require successful parsing before use.
Keep authoritative source bytes immutable. Record sheet/detail identity, page
index and dimensions, MediaBox/CropBox, origin, rotation, UserUnit, fonts,
annotations, reference scale and source hash. The current tool rejects rotated,
nonstandard-UserUnit, form/signed/layered/interactive and oversized pages.
Do not flatten these to get past the refusal.

Determine whether evidence is native CAD/BIM, vector/mixed PDF or raster.
PDF text and paths are not semantic wall objects. OCR does not establish
dimensions. A photo must be calibrated and its perspective/uncertainty recorded.

Inventory the existing assembly from interior to exterior. Name structural
backing, sheathing, insulation, air/water barriers, cavity, cladding, flashing,
fixture interface, and nearby door/window conditions only when evidenced.
Mark unknown layers rather than inventing them.

Record a physical frame and a drawing frame separately. For example:
physical +X exterior, +Z up; paper CropBox lower-left X right/Y up in points.
The markup API uses paper coordinates, not model millimetres. A change in camera
does not redefine physical left/right. A source printed at 1:4 stays 1:4 only
when page geometry and content are not scaled.

Resolve these with marked-up evidence when ambiguous:

- Alternating rib/flat widths versus gaps between panels.
- Rib crest versus recessed flat as mounting datum.
- Fixture mounting face versus outermost fixture face.
- Existing hole versus a proposed opening including movement/seal clearances.

Ask one focused question at a time and pause. Do not repeatedly ask about
already selected offsets or interpret noncritical confirmation as whole-design
approval. A/B sections share orientation, scale, fixed endpoints and labels.
When both the datum and measured endpoint are unresolved, use the shared
four-option checkpoint on one page. Titles do not include their own option
prefix: the renderer owns the unique A/B/C/D label. The question's choices must
match every pictured label exactly. Reopen/inspect the rendered comparison
before asking, rather than assuming successful file generation proves clarity.
