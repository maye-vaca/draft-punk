# Assembly decisions before adoption

Stop for selection or explicit delegation when a revision introduces a new load
path, substrate/anchorage, panel cutout, shared service/support penetration,
weatherproofing strategy, fire barrier or wiring-compartment arrangement.
Record a typed blocking decision with its actual source:

```json
{"support":{"status":"awaiting_choice","blocks_modeling":true,"selected_option":null,"source":"Support strategy has not been selected"}}
```

Use two small reference-aligned sections where useful; do not model/export a
detailed provisional design while awaiting a consequential choice. Selecting
an appearance is not selecting a structural/electrical assembly.

For one requested panel penetration, distinguish conduit diameter from total
sleeve, movement and weather-collar opening. Minimizing hole count is not
necessarily minimizing damage. Explain unresolved opening size and feasibility.
Do not let thin cladding or electrical conduit silently carry fixture load.

Expose, rather than resolve without evidence:

- Gravity/wind loads, anchors, backing, cantilever and corrosion compatibility.
- Differential movement, thermal bridges, drainage/ventilation and maintainability.
- Air/water/fire barrier continuity and compatible flashing/sealant geometry.
- Fixture listing, access to connections and permitted integral wiring compartment.

Removing a separate back box remains conditional on the approved electrical
arrangement. Sealant product/joint geometry and manufacturer clearances need
actual evidence; a generic standard reference is not approval.

After selection, use a sourced `brief_updates.decisions` record. The shared
runtime archives the earlier record. Use `retire_decisions` for a renamed
replacement; do not keep both alternatives active. Keep unsized/unverified
engineering in `revision.open_decisions`. Never set `user_approval` or raise
the professional stage because generation or pixel checks passed.
