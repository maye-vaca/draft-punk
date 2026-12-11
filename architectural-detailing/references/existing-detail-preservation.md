# Preserve existing construction and conventions

Before revision, declare:

1. The requested delta and its source.
2. Fixed assembly components, sheet settings and reference datums.
3. Dependent plan/section/enlargement/leader/note regions.
4. Protected neighboring details, title block and unaffected linework.

Keep the original source as the reproduction baseline. Never use a previously
flattened deliverable as an implicit generator input. Save proposals and runtime
inside the project and create new revision directories; never overwrite a
checked candidate to reuse its identity.

Preserve source lettering, hatching, lineweights, leaders, dimension ticks and
detail references unless style change was requested. Additive red markup is
an explicit coordination layer, not a claim to match the original drafting.
The current runtime has one Helvetica markup font and cannot restyle source
content. Source font detection is not permission to redistribute fonts.

A separate NTS sketch is not a partial revision of the original sheet. Changing
from a 44 x 34-inch sheet to 17 x 11 sheets requires a different deliverable
contract; do not preserve an old scale label after resizing.

Allowed masks include every authorized dependent note/leader, but no more.
Protected masks cannot overlap allowed masks, including the fixed antialiasing
border. If an annotation needs to cross a protected wall region, explain the
conflict and obtain an updated scope; do not enlarge masks after a failing diff.

Crop/white-out is not deletion or redaction. Hidden geometry/text can remain
extractable. This alpha refuses removal/replacement operations rather than
masking away old construction or annotations.
