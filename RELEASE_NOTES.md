# Draft-punk 0.1.0-alpha.9

**Experimental prerelease - anchored selectable PDF text evidence.**

The source-inspection workspace now includes bounded PDF text-layer excerpts
from its exact displayed editing base. Select a paper rectangle, locate a
complete text box, compare the excerpt with the visible note and deliberately
retain it as unverified evidence. Original and generated candidate notes remain
distinguishable by the displayed base identity. Retaining an excerpt creates
no fact proposal, confirmation, drawing change or Apply.

CropBox offsets are preserved; off-sheet and partially clipped boxes are
omitted with a count. Pages without selectable text explicitly retain manual
transcription. Bounded character/rectangle/excerpt limits produce an explicit
manual-only status, not a partial extraction presented as complete. PDF text
can be wrong, invisible, duplicated or out of reading order; this is not OCR,
dimension inference, original-note semantic understanding or code research.

Independent human extraction and architectural acceptance remain pending.
Existing projects retain their copied runtimes; no implicit migration.

## Previous: 0.1.0-alpha.8

**Experimental prerelease - explicit reviewer response reconciliation.**

Adds a three-way merge preview against a known workspace snapshot of the same
drawing revision. Independent records combine; conflicting records require
explicit current/incoming choices in an offline review page. Commit recomputes
the preview under lock, rejects changed heads and invalid record combinations,
and atomically records state plus a response-content receipt. Duplicate responses
cannot undo later work, including when incoming conflicts were declined.

Changed supporting evidence now requires fresh fact confirmation, and changed
issue questions/anchors/dependencies invalidate old resolutions. Existing
immutable drawing histories, requirement gates and human-only Apply remain
separate. A synthetic reviewer-study demonstrates one disputed datum and an
independent incoming question.

No automatic cross-drawing-revision rebasing, authenticated reviewer identity,
code-applicability certification or source-replacement adapter is added.
Existing alpha.7 projects keep their copied runtimes; no implicit migration.
Human independent-handoff and architectural acceptance remain pending.

## Previous: 0.1.0-alpha.7

**Experimental prerelease - first constraint-driven editing increment.**

Adds a serverless source-inspection workspace with anchored evidence, explicit
fact confirmation, issue resolution/recheck, PDF scope forms, requirement forms
and proposal export. The workspace CLI validates hash-chained snapshots,
rejects conflicting responses, previews declared impact and promotes exact
pictured alternatives through the PDF/SVG checked engines. Recovery can finish
workspace advancement after a checked drawing commit without operating Apply.

Sourced numeric/manual-review requirements block unknown/violated mandatory
conditions and persist into ordinary child revisions. Code applicability is
supplied evidence, not automatically verified. Adopted definitions stay frozen;
review attestations require the exact candidate brief/edit hash. Checked review
adds declared requirement results and target navigation.

The expanded human gates remain pending. No general code-compliance claim,
automatic OCR, full contract editor, automatic response merging or native/source
replacement adapter is included. This is the first implementation slice of the
broader plan, not completion of every planned capability.

## Previous: 0.1.0-alpha.6

**Experimental prerelease - packaging and branding.**

This is the repository-ready successor to Architecture Design Toolkit alpha.5,
now named Draft-punk. It adds a standard-library, no-network installer with
package hash verification, conflict preflight, exclusive file creation,
symlink/reparse refusal, installed-file hashes and dry run. It installs the
two full skills plus the thin Copilot `draft-punk` profile into a separate
approved project; no automatic dependencies or host settings changes.

The canonical skill names `architectural-detailing` and `drawing-revision`,
runtime namespace `archkit`, revision/packet schemas and CLI stay stable.
New review pages carry the Draft-punk name. New generated projects have
alpha.6 runtime identities; older project runtimes and releases are not
rewritten or implicitly migrated.

Carried forward from alpha.5:

- Immutable-source additive PDF markup with tiled 300-DPI preservation checks.
- Bounded new NTS SVG concepts with stable target IDs, sourced fact/view
  bindings, shared revision/decision/supersession logic and exact portable replay.
- Pending offline review, human-only real-work Apply and retained page/zoom/pan.
- Current metadata after Apply/reload, responsive long checkpoint headings
  and consistently pictured two/four-option choices.

`qualification.json`, regression and browser logs record the exact automated
scope of this build. Installer tests are isolated temporary-file exercises,
not an installation into a user's project or proof of host discovery.
Human/native/real-source architectural acceptance remains pending in
`HUMAN_ACCEPTANCE.md`. The release does not certify engineering or safe
construction and does not add native Revit or arbitrary SVG/PDF editing.
