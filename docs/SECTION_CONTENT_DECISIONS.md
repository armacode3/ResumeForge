# Snapshot-bound skill-usage and course-name decisions — 0.21.0

`review-content --decisions ... --confirm-decisions` reapplies separate unsigned user decisions
to fresh selected-content inspection. Skills require user-reviewed cited source passages;
coursework scope is **recorded course name only**. No decision proves semantic support,
proficiency, attendance, completion, qualifications, factual truth or safe publication.
Original profile/job/requirements/plan selection, current explicit wording draft and explicit
content selection remain required. Old reports, assemblies, worksheets and receipts are not authority.

## Explicit private workflow

1. Inspect the original sources and run ordinary `review-content`; see
   [SECTION_CONTENT_REVIEW.md](SECTION_CONTENT_REVIEW.md). Review each selected label, full cited
   statements, caveats, questions, observations and original context.
2. Author a private decision file using current bindings below. Do not copy old approvals forward,
   bulk-approve because a schema passed, or treat source matches as proof of your contribution.
3. Apply with all six original paths, `--confirm-review`, plus
   `--decisions artifacts/content-decisions.json --confirm-decisions`.

Both confirmations are required; file without decision confirmation or confirmation without file
is a usage error before input reads. Decision JSON validates before profile access. No provider,
new-answer intake, automatic writer, source correction, research or rendering is introduced.
To change facts, deliberately correct/review private sources and reseed/reinspect affected snapshots.
Reasons and source passages are review attestations, not new verified profile evidence.

## Strict version-1 input

The root has exactly:

| Field | Value from current content inspection |
| --- | --- |
| `schema_version` | Strict integer `1`. |
| `decision_version` | `section-content-decisions-v1`. |
| `section_content_version` | Current `document.section_content_version`: `source-bound-section-content-v1`. |
| `plan_sha256` | `document.plan_sha256`. |
| `wording_document_sha256` | `document.wording_document_sha256`. |
| `content_selection_sha256` | `document.content_selection_sha256`. |
| `content_document_sha256` | Outer inspection `document_sha256`, not a file hash. |
| `items` | Unique selected `source_ref` decision records; may be partial or empty. |

Each item has exactly `source_ref`, `decision` (`approve`/`reject`), nonblank `reason` (at most
8,192 characters), `context_disposition`, `source_passages`, and `acknowledged_findings`.
No replacement text, new usage facts, skill level, dates, grades or self-approval fields.
Source refs are opaque exact snapshot-local strings, never evaluated paths. Unknown/unselected
refs fail even for rejections. Whole-document bindings invalidate choices after bound source,
job/requirements, selection/citation, wording, question, context, literal observation or policy changes.

### Context dispositions

- Skills: `cited_usage_reviewed` is the only approval-capable disposition. At least one eligible
  current-plan accomplishment must be explicitly cited in the source selection, with one reviewed
  source passage for **every** cited context. A reason cannot fill/waive missing cited usage.
- Coursework: `recorded_course_name_only` is the only approval-capable disposition. It attests only
  to selecting that exact recorded name, with no attendance/completion/status/skill claim. No
  accomplishment citation is mandatory for this narrow scope. If citations are supplied, every one
  still needs a reviewed passage. Project/work statements do not establish course attendance.
- `not_used`, `uncertain`, `needs_revision` keep requested approvals pending in either section.
- Skill/course-specific dispositions cannot be interchanged, including on rejections. All supplied
  records must be valid, even when they would not grant approval.

Each `source_passages` record is `{accomplishment_id, source_span: {start, end, text}}`. It must
reference this same item's current explicitly cited context. Offsets are zero-based, end-exclusive
Python Unicode character offsets into that context's **original source statement**, not draft
wording or job text. Text must be nonblank and match exactly, with ordered in-range offsets. One
passage per context, at most 32. Code checks substring agreement, **not whether a chosen passage
actually establishes skill use, personal contribution or equivalence**. Full context stays visible.

### Observation acknowledgements

`acknowledged_findings` contains exact current per-item `SectionContentFinding` records copied
from inspection, including `code`, `section`, `source_ref`, and nullable `accomplishment_id`.
All findings on that item must be explicitly acknowledged before approval applies. Missing ones
stay pending; duplicate/unknown/cross-item or edited records fail. Whole-document/policy binding
and exact record comparison preserve current observations without changing the v1 inspection
contract. Changes to finite observation rules require explicit policy versioning, not silent upgrades.
Section/overall empty-selection findings cannot be acknowledged as item findings or waived.
Acknowledgement is review intent, not support, resolution or proof that a human paid attention.

## Effective results

`SectionContentDecisionResult` retains the fresh pending `review`, decision version, validated
compact input `decisions_model_sha256`, warnings and source-ordered applied `items`. Each records
the requested choice/reason/disposition, citation-ordered reviewed passages, observation-ordered
acknowledged/unacknowledged findings, unreviewed accomplishment IDs and `context_review_complete`.
The last means only the finite disposition/passage gate was met, not semantic context resolution.

Effective item state: missing choice → `pending_review`; reject → `rejected_by_user` while retaining
content; attempted approval with plan conflicts → `blocked_by_plan`; missing observations, passages,
cited skill usage or a non-approval disposition → `pending_review`; otherwise `approved_by_user`.
Collective status prioritizes plan conflicts, then rejections, then pending/empty selected items or
any planned content section without selected items. Only a nonempty wholly approved set with no
empty planned skill/coursework section yields `section_content_approved_by_user`.

All results retain `scope: selected_section_content_only`, `rendering_authorized: false`.
Underlying item, source and wording records remain pending. Questions/observations/caveats remain
visible; answers are not fabricated or promoted. Bullet/metadata decisions remain independent.

## Deliberate assembly integration (output schema/policies v2)

`assemble-resume` optionally accepts `--content-selection`. Its existing `--confirm-review` then
also acknowledges that explicit selection. Add separate `--content-decisions` and
`--confirm-content-decisions` to reapply content choices; the pair additionally requires selection.
There is no import of a content review/receipt, no inferred selection and no cross-scope consent.
All option/confirmation combinations validate before I/O and decision formats before profile access.

Assembly freshly reconstructs the same wording/content snapshots and reapplies each supplied scope
through its original engine. Output-only `StructuredResume` is now schema **2** with
`structured-resume-assembly-v2`; readiness is `structured-resume-readiness-v2`. No old assembly
receipt is loaded, upgraded or used as authority. Original profile/wording/provider/metadata/bullet
and content inspection schemas/policies remain unchanged.

Each planned section now has pending `items` as well as existing `entries`. Skills/coursework items
are exact selected source copies/context/questions, in original selection order, even when rejected
or unresolved; entries/bullets retain plan order and exact wording. The structured document binds
optional current content policy, selection and content-document hashes; absent content yields null
bindings and empty items, not automatic disclosure. Decision reasons/status never change content.
The report retains separate `content_attestations` and `section_content_findings` without repeating
full wording context. All three user-decision scopes remain independently required where applicable.

Without explicit content selection, planned skills/coursework keep `unscoped_section_unresolved`.
With it, empty sections/empty overall content yield `section_content_empty`; missing/pending,
rejected or plan-blocked item choices yield `content_decision_pending`, `content_decision_rejected`
or `content_decision_blocked`. Resolved finite content checks remove only these content blockers,
never bullet/metadata/required-field/state/count issues. `components_reviewed` still means only
finite component prerequisites, not full-resume truth/publication/layout or rendering approval.

## Bounds, privacy and exits

Strict JSON retains 1 MiB UTF-8/32-level bounds, BOM support, duplicate-key/nonstandard-number,
wrong-type and unknown-field rejection. At most 512 decisions, 32 passages and 34 acknowledgements
per item; source selection's existing combined item/link bounds still apply. API objects are
revalidated/byte-checked. Full default indented content-decision and assembly output is capped at
1 MiB without partial JSON or truncation; deliberately reduce selections/rationale when necessary.
These are application limits, not source authentication, process isolation or human-attention proof.
All statements, passages, reasons, context and hashes are private, not anonymized; never commit real
outputs/decisions or let untrusted source text activate tools. No private user review was performed.

Content decision mode exits **0** only for `section_content_approved_by_user`, **3** emits complete
pending/rejected/blocked results, **1** rejects invalid/stale/oversized input/output with no JSON,
**2** rejects usage errors before I/O. Ordinary inspection behavior is unchanged. Assembly retains
its finite readiness exit semantics; no exit code authorizes a final resume or rendering.

API exports from `resumeforge.resume`: `SectionContentDecisions`, `SectionContentDecisionResult`,
`parse_section_content_decisions`, `load_section_content_decisions`, `apply_section_content_decisions`.
The apply API requires original six inputs plus decisions and four exact-true flags: requirements,
plan selection, content selection reviewed, and decisions confirmed. Assembly additionally requires
exact `content_selection_reviewed` for supplied content selection and independent decision
confirmation; absent optional inputs require exact false flags. Safe failures raise `ResumeError`
(file reads can raise `InputError`). No automatic approval migration or source promotion.

Separate [SOURCE_INTAKE.md](SOURCE_INTAKE.md) now covers guided pending answers; these never supply
decision passages, promote evidence or clear assembly blockers. Independent exact-answer source
review is now documented in [INTAKE_SOURCE_DECISIONS.md](INTAKE_SOURCE_DECISIONS.md); it cannot grant
content approvals or claim eligibility. [SOURCE_PREPARATION.md](SOURCE_PREPARATION.md) now covers
explicit pending parent/new-ID proposals, not profile writes. Independent
[SOURCE_PROMOTION_DECISIONS.md](SOURCE_PROMOTION_DECISIONS.md) now records addition permission without
content approval or integration. Profile integration, before-edit requirement gap
and proposed change/omission reports remain future separate slices.
Research/PDF/ranking/rendering remain separate.
