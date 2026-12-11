# Coordinated architectural review

Review current sourced intent, not the last image alone:

| Check | Evidence required |
|---|---|
| Datums | Mounting face, rib crest/recessed flat and opening centerline are named consistently. |
| Views | Plan, section and enlargement use the same selected offset, opening and support intent. |
| Existing construction | Unaffected wall/door-head, flashing and panel remain intact. |
| Annotations | Leaders reach intended features; references exist; no obsolete active back-box or dimension note. |
| Interfaces | Load path, electrical arrangement, barrier continuity and movement questions are explicit. |
| Units/scale | Model dimensions versus paper points are distinguished; no silent resizing or fit-to-page. |
| Status | Concept stage and unresolved professional/manufacturer checks remain visible. |
| Reproduction | Source hash, proposal, runtime, outputs and verification remain bound after copying. |

The PDF runtime checks declared regions, visible markup, source/artifact hashes,
page settings and exact outside-mask pixels. An explicit coordination contract
binds current sourced facts to generated plan/section/enlargement annotations.
Changing a fact must cover every dependent view's old/new annotation extent;
annotations are regenerated from one current value, never duplicated over an
obsolete generated note. Markup font/scale declarations are pinned.

This does NOT infer architectural correctness, check all leader semantics,
detect an unrecorded strategy decision, or discover conflicting notes in the
original PDF. Inventory and manually review those notes first; the adapter cannot
delete or replace them. State the declared graph and everything left unchecked.

Never equate a render, pixel pass, user concept selection, or generic material
note with structural/electrical/envelope/code approval. Professional review is
separate from collaboration review.
