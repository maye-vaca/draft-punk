# Local AI design-choice plan

Implemented22Dec2026, following explicit user authorization. This is a runnable
separation of responsibilities, not a plan to let a language model execute
arbitrary CAD code.

## Contract

1. **User/brief owns requirements.** Current conceptual studio is6000x8000mm
   outside, with200mm exterior walls, complete100mm bath ring, living/sleeping,
   kitchen/fridge, bathroom fixtures, table and wardrobe. No site facts.
2. **Local AI owns bounded design intent.** It independently chooses bathroom
   corner, different sleeping quadrant, kitchen wall, two window walls, and
   one ranking priority: open center, sleeping distance from entry, or kitchen
   proximity to windows. The prompt/schema are `design_brief.txt`.
3. **Deterministic solver owns every coordinate.** `placement.py` enumerates
   room/door/window and furniture candidates, rejects conflicts, propagates
   remaining domains and prunes disconnected sampled routes. It cannot change
   hard AI choices to manufacture a success.
4. **Unchanged independent screen owns acceptance.** Full geometry, program,
   fronts, door swings and sampled circulation must pass
   `guardrail_trial/checker.py`; extra checks confirm the AI choices survived.
   The checker and solver are separate functions, but share geometric
   primitives; additional native OCC checks reduce, not eliminate, that
   correlated-implementation risk.
5. **Actual FreeCAD owns the editable artifact.** Saved/closed/reopened native
   models carry intent, raw layout and solver-hash metadata. Model-derived
   PDF/PNG drawings are visibly labeled and inspected.
6. **Human design judgment remains necessary.** A passing trial screen is not
   a comfortable, detailed, accessible or permit-ready apartment.

The AI's `reason` text is preserved verbatim as **unverified model rationale**.
It is not a new requirement or evidence of daylight, ventilation, acoustic
privacy or entry-distance optimization. Actual spatial choices, not persuasive
prose, determine geometry.

## Running and reviewing a design

The independent request sends only the same concise schema/brief, not a
finished plan, reference coordinates, earlier response or repair hint.
`run_experiment.py` records exact local request/response/settings, validates
the intent and calls the solver once. Invalid intent or exhausted search is
an explicit failure, never a cloud or manual-layout fallback.

Mandatory choices are separate from soft search ordering. The solver respects
the selected bath corner, bed-center quadrant, kitchen long-back edge on the
selected wall/front inward, and selected glazing walls. Priorities rank
candidates; they do not prove global optimality.

The current first-feasible algorithm is intentionally modest: a finite set of
corner bath envelopes, south-entry offsets, perimeter-aligned furniture and a
coarse table grid. A failure only means that bounded candidate search failed,
not that no floor plan can exist. Exact search settings are in `protocol.md`.

Review complete drawings and recorded non-veto preferences before accepting a
concept. Current visual issues include fridges far from kitchen, a wardrobe
along glazing in some outputs, unspecified dining-chair clearances and
unoptimized sofa/table relationships.

## Evidence and next decision boundary

Four manually specified qualification intents cover all four bathroom
corners; they are not local inference. Three exploratory local-intent runs
and five fresh-seed runs under the identical frozen pipeline have passed the
unchanged screen, actual native export, independent OCC volume checks and
visual review:8 distinct intents/geometries. Shared-backend windows were
explicitly coordinated; no other project's inference was interrupted.
This is small-sample exploratory repeatability, not statistical or
professional qualification.

If future refinement is desired, explicitly add and qualify practical
requirements such as fridge/kitchen adjacency, window/storage avoidance,
furnished dining clearance and visual/privacy objectives. Then declare a
new version and repeat the same process. Do not silently add those rules
while interpreting this frozen experiment, or claim that a preference label
already enforces them.
