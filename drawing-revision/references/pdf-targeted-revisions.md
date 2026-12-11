# PDF markup API

Use Python 3.10+ and the pinned PDF dependencies in the package requirements.
Commands below assume PowerShell from the extracted bundle. Choose new project
and output paths. The example is synthetic; it is not the user's drawing.

```powershell
python .\drawing-revision\scripts\drawing_revision.py intake .\examples\source.pdf
python .\drawing-revision\scripts\drawing_revision.py init .\examples\source.pdf .\my-study --brief .\examples\brief.json --coordination .\examples\coordination.json
python .\my-study\runtime\drawing_revision.py revise .\my-study --proposal .\examples\proposal.json
python .\my-study\runtime\drawing_revision.py verify .\my-study --revision markup-01
```

`examples\proposal.json` binds the bundled example source hash. For another
source, create a new sourced brief and proposal using its real intake hash,
page identity, paper coordinates and actual user intent. Never reuse illustrative
dimensions/decisions or expose the bundled example as the user's requested design.

The project contains immutable `source.pdf`, `project.json`, a copied runtime
and version-bound dependencies, plus new `revisions\<id>` directories. A saved
candidate includes proposal, snapshot/verification report, PDF, before/after
PNGs and review.html. A declared coordination contract also produces portable
`review-state.json`; otherwise review.html is static. All generated candidates
start checked-pending-review, not approved.

Coordinates are **paper points from the displayed CropBox lower-left**, X right,
Y up. One point is 1/72 inch, not a model unit. Negative source origins are
handled by explicit translation without changing the original page boxes.
Coordinates are not a model-to-paper scale conversion.

Basic markup-only proposal shape (a coordination project also needs masks for
every changed dependent annotation; use the actual bundled proposals):

```json
{
  "schema_version": 1,
  "revision_id": "markup-01",
  "parent_id": "baseline-01",
  "source_sha256": "<actual intake hash>",
  "delta": "Annotate selected mounting-face offset only",
  "preserve": ["dimensions", "deliverable"],
  "targets": [{
    "id": "fixture-note",
    "page": 1,
    "detail": "Sheet/detail identity confirmed in intake",
    "reason": "Actual sourced requested change",
    "allowed_rects_pt": [[160,140,340,180]],
    "protected_rects_pt": [[15,20,140,215]],
    "operations": [
      {"kind":"text","at":[170,160],"text":"CONCEPT MARKUP","size_pt":9},
      {"kind":"line","start":[175,148],"end":[290,148],"width_pt":0.6}
    ]
  }]
}
```

Optional `updates` and `brief_updates` use the shared revision API for sourced
dimensions, decisions, retirement, deliverable and intent. `preserve` guards
those fields; it does not automatically identify protected PDF regions. A
blocking `awaiting_choice` or unresolved deliverable prevents publication before
an output directory is created. The tool cannot detect unrecorded ambiguity.

Allowed primitives: printable ASCII Helvetica text (4-48 pt), red lines
(0.1-5 pt) and red unfilled rectangles (`rect_pt`, `width_pt`). Text/stroke
extents must fit an allowed mask. No arbitrary code, fill/erase or unbounded
content-stream manipulation is accepted. Markup must create a visible change
in each target. Visible change is not proof every architectural assertion is true.

Use a new child revision ID for each iteration and explicitly name its parent.
The parent may be a pending study; that is not acceptance of the parent.
Original source plus saved proposal chain is always authoritative for generation;
prior PDFs are hash-checked outputs, never generator inputs.

Generation refuses existing directories. A failed candidate may remain, with no
successful verification record; inspect it and choose a new ID rather than
deleting accepted output or retrying under the same identity.

`verify --output <new directory>` independently regenerates and checks the chosen
candidate. Copy the full project first to demonstrate portability. The exact
runtime and dependency versions are bound to project.json; changing them requires
an explicit future migration/qualification, not an implicit rebaseline.
