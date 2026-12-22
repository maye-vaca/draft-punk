# FreeCAD studio apartment: controlled trial

**Result:** An editable native FreeCAD model, a model-derived A3 floor-plan PDF,
matching PNG and an actual FreeCAD axonometric view were created and reopened.
This is a conceptual study, not construction documentation.

## Installation and source

- Trial date: 18 December 2026.
- No FreeCAD executable was found on PATH or in the inspected standard
  Program Files, local Programs or Downloads locations before this trial.
- Official stable release: [FreeCAD 26.3](https://github.com/FreeCAD/FreeCAD/releases/tag/26.3).
- Download: <https://github.com/FreeCAD/FreeCAD/releases/download/26.3/FreeCAD_26.3-Windows-x86_64.7z>.
- SHA-256: `097f7bb05e43770583599ed9f079ae3a70649be23a776fa7c426cb33c3413a5a`.
  This matched the digest returned by the official GitHub release asset API.
- Actual runtime: FreeCAD **26.3.0**, build `20261203`, commit
  `bdfd04f951df2520c80ef7229a83e37b1d89d4a2`;
  Open CASCADE 8.0.2; Qt 6.11.3; bundled Python 3.13.18.
- Windows ARM64 host; the stable x86-64 build ran successfully under Windows
  compatibility. The separately offered ARM64 build was labelled experimental
  and was not used. Performance was not benchmarked.
- Extracted session-locally to
  `..\tools\FreeCAD_26.3-Windows-x86_64`.
  No administrator installation, global PATH modification or file-association
  changes were made. FreeCAD may retain its ordinary per-user preferences.
  Running the downloaded software was explicitly approved.

## Conceptual assumptions

The exterior footprint is **6000 x 8000 mm**, or **48 m2 gross**. Inside the
200 mm exterior walls the footprint is 5600 x 7600 mm, 42.56 m2 before
partitions. Walls are 2700 mm high. No real site or orientation is implied;
the drawing's north arrow is diagrammatic only.

Open living/sleeping space contains a 1400 x 2000 bed, sofa, coffee table,
dining table and storage. The kitchenette includes counter, sink, cooktop
and refrigerator massing. The enclosed southeast bathroom has a
**2200 x 2400 mm clear** interior, shower, toilet and vanity; its partitions
are 100 mm thick. Entry and bathroom openings are respectively 900 and
800 mm wide and 2100 mm high. Three exterior windows have 900 mm sills
and 2200 mm heads. Both doors have plan swing geometry.

## Authoring and export route

`studio_trial.FCMacro` runs the adjacent `studio_trial.py` **inside FreeCAD**.
It uses FreeCAD Part boxes, real Boolean-cut door/window voids, native
annotation objects and native edge geometry for swings and dimension lines.
The saved document has 59 objects, including 31 displayed solid objects;
the remaining objects include Boolean operands, groups and annotations.
Primitive dimensions and placements are editable in the native file.

The macro saves the FCStd, closes it, reopens it and derives **44 wall
section edges at z=1200 mm**. Furniture and glazing edges are projected to
XY; door swings come from saved native edges. Qt QPainter lays out this
model-derived geometry with text on an A3 portrait vector PDF, at 1:50 when
printed at 100%, and on a matching 1782 x 2520 PNG. Page labels, scale bar
and fills are presentation elements. This is **not** a separately hand-drawn
SVG/PDF, nor a tested native TechDraw publishing workflow.

The axonometric PNG is exported by the FreeCAD 3D view after a styled save
and another close/reopen. Walls are intentionally translucent for inspection.
Native plan annotations are hidden by default for the clean 3D view; they
remain in `PlanAnnotations`.

## Verification actually performed

- Saved, closed and reopened the model in the FreeCAD GUI, then repeated
  save/reopen with view properties. Visually observed the final model in
  the running FreeCAD application.
- Independently reopened the final FCStd in a separate bundled FreeCAD
  Python process: 59 objects, all 31 displayed solid shapes valid,
  6000 x 8000 mm slab, storage at `(200, 1600, 0)`.
- Measured the bathroom clear bounds as 2200 x 2400 mm.
- Sampled both door openings at multiple positions and heights through
  2099 mm: voids clear, adjacent jamb material present.
- Sampled all three window openings: voids clear at 1200 mm; solid sill
  material at 850 mm and header material at 2250 mm.
- Rendered the actual PDF with the system's existing pypdfium2/PDFium
  package: one A3 page, 842 x 1191 PDF points; title, overall dimensions
  and bathroom label are extractable text.
- Visually inspected that independent PDF raster, matching PNG and
  axonometric: complete page, readable labels/dimensions, visible window
  gaps and door swings, and storage clear of the north window.
- Ran the final companion macro wrapper successfully, not just its Python
  body. Machine-readable results are in `verification.json`.

These are focused geometry checks, not a comprehensive clash, circulation,
egress, structural, plumbing, ventilation or daylight analysis.

## Friction and limits

The initial standalone offscreen Qt application stalled on this host and
was stopped; running within the actual FreeCAD GUI worked. FreeCAD's
compatibility PySide wrapper did not expose QtPdf, and direct QtPdf loading
lacked a DLL. The existing external PDFium installation supplied independent
PDF verification without adding packages.

A compound-level inside test gave misleading union results; checking each
solid corrected that test. During iteration, FreeCAD reused an already-open
file when slash-normalized paths did not match; normalized path comparison
and an explicit reopened-storage-position assertion fixed stale exports.
Final files were regenerated and independently rechecked after these fixes.

This trial proves a small scripted editable CAD concept and model-derived
presentation exports. It does not prove a full BIM workflow. These are
Part primitives/Boolean features, not semantic BIM wall/door families.
Swings, text and dimension graphics are not a fully constrained associative
drawing set. Changing native geometry does not automatically republish the
PDF. The macro regenerates the baseline design and overwrites same-named
outputs, so copy the folder before experimenting with manual edits.

No code, accessibility, permit or construction-readiness claim is made.
RFA/Revit compatibility and IFC export were not requested and were not tested.
No repository, PR or draft-punk files were modified.

## Deliverables and reproduction

| File | Purpose |
|---|---|
| `studio_apartment.FCStd` | Native editable model |
| `studio_floor_plan.pdf` | One-page A3 conceptual plan |
| `studio_floor_plan.png` | Matching readable preview |
| `studio_axonometric.png` | Actual FreeCAD 3D-view export |
| `studio_trial.FCMacro`, `studio_trial.py` | Reproducible authoring/export |
| `verify_pdf.py` | Independent PDF verification using existing pypdfium2 |
| `verification.json` | Recorded geometry/export checks |
| `studio_pdf_render.png` | Independent raster of the actual PDF |

Keep the macro and Python body together. In FreeCAD, use **Macro > Macros**
to select and execute `studio_trial.FCMacro` from this folder. Alternatively
open it in FreeCAD and execute the macro. It intentionally rebuilds the
baseline and leaves the reopened final native model visible.
For independent PDF checks, run `python verify_pdf.py` with the system
Python that already provides pypdfium2 and Pillow.
