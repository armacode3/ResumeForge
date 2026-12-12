# Exact intake source-statement decisions — 0.23.0

`review-intake --decisions ... --confirm-decisions` separately records unsigned user review of
**entire exact submitted answers**, preserving all qualifiers. Acceptance is not independent truth,
verified accomplishments, evidence eligibility, skill proficiency, course attendance, resume
approval or permission to use a claim. No profile writer or source-promotion engine is implemented.
Original intake answers and all existing resume decisions remain unchanged.

## Private workflow

1. Collect and inspect answers using [SOURCE_INTAKE.md](SOURCE_INTAKE.md). Keep all six original
   sources, explicit current wording draft and selections, and the explicit private answer file.
2. Review the full answer, question, selected context, original statements, caveats and observations.
   Do not infer supervision, contribution, dates, metrics, completion or factual certainty from a
   label or lexical mention. A source answer can contain uncertainty even if marked `answered`;
   code does not classify its meaning or prove support.
3. Author a separate private decision file for records deliberately reviewed. Copy current bindings
   and per-answer identities below, not prior approvals or an old receipt. Choose `accept_as_source`,
   `reject`, or `needs_revision` and give a nonblank reason. No choice or reason is generated for you.
4. Run the same `review-intake` command with its six explicit paths, `--confirm-review`, and:

   ```bash
   --answers data/intake-answers.json --confirm-answers \
   --decisions data/intake-source-decisions.json --confirm-decisions
   ```

These are illustrative private paths, not bundled facts. All three CLI confirmations are separate:
source selections reviewed, exact answers submitted, and exact source decisions confirmed. Source
decisions require the answer file; each confirmation must be paired with its file. Usage checks
precede source reads, and both JSON formats validate before profile access. Ordinary blank-template
and pending-answer inspection modes are unchanged. Templates remain null-only after any decision.

## Strict v1 decision input

The root has exactly:

| Field | Value from current pending intake inspection |
| --- | --- |
| `schema_version` | Strict integer `1`. |
| `decision_version` | `intake-source-decisions-v1`. |
| `intake_version` | `pending-source-intake-v1`. |
| `section_content_version` | `source-bound-section-content-v1`. |
| `plan_sha256` | `answer_template.plan_sha256`. |
| `wording_document_sha256` | `answer_template.wording_document_sha256`. |
| `content_selection_sha256` | `answer_template.content_selection_sha256`. |
| `content_document_sha256` | `answer_template.content_document_sha256`. |
| `answers_model_sha256` | Outer current `answers_model_sha256`; not a file hash. |
| `responses` | Zero or more unique source/question decision records. |

Every response has exactly `source_ref`, strict integer `question_index` (`0` or `1`), current
`answer_sha256`, `decision`, `reason`, and `acknowledged_findings`. The source/question pair must be
currently selected **and have an explicitly submitted response**. A missing response cannot receive
even a rejection. Unknown/cross-question/stale refs, duplicate pairs, null choices, blank reasons,
new/replacement text, accomplishment/parent assignments, verified flags and unknown fields fail.
Source refs are opaque snapshot-local strings, never evaluated paths.

`acknowledged_findings` is an array containing exact current intake findings for that same question,
including `code`, nullable `source_ref` and nullable `question_index`. Current v1 policy has at most
one per question. Unknown, edited or cross-question observations fail. Missing acknowledgements
remain visible and prevent acceptance; acknowledgement is not resolution or semantic proof.
Overall `no_selected_questions` is not a question-level acknowledgement or an empty-set waiver.

Fresh intake reconstruction checks all original bindings, answer schema and exact submitted text.
The root binds the entire validated compact answer bundle, including response order; editing,
adding, removing, reordering or changing a disposition invalidates prior decisions. Individual
answer hashes additionally prevent transferring a decision between questions, even if root hashes
are copied. Decision ordering cannot reorder output questions or text. Bound source/model/job/
requirements/selection/citation/wording/question/policy changes invalidate answers or decisions.
Markdown notes remain outside enforced model hashes; inspect originals. Nothing migrates old
approvals or authenticates user identity/attention.

## Effective state and scope

Each current question has a separate applied record with answer hash, requested choice/reason,
current acknowledged/unacknowledged observations and effective `review_status`:

1. No choice → `pending_source_review`.
2. `reject` → `rejected_by_user`, preserving all original text/context.
3. `needs_revision` → `needs_revision`, with no replacement text or automatic rewrite.
4. Requested acceptance under a conflicted plan → `blocked_by_plan`.
5. Non-`answered` disposition or missing observation review → `pending_source_review`, even if
   nonblank context is present or every observation is acknowledged.
6. Otherwise → `accepted_as_source_by_user`, attesting only to the entire exact answered text.

`uncertain`, `not_applicable` and `declined` cannot become accepted statements through reasons or
acknowledgements. They establish neither absent experience nor satisfied job requirements. To
correct an answer, deliberately edit/review the answer file and inspect fresh bindings; old choices
do not transfer. Code does not detect uncertainty hidden in free text or safe qualifier treatment.

Collective status prioritizes `blocked_by_plan`, then `has_rejections`, then `needs_review` for any
missing/revision/nonanswer/empty outcome. Only a nonempty set of **all current questions** with
accepted statements yields `source_statements_reviewed_by_user`. Partial useful review is retained,
but missing answers/decisions and empty sets never pass by vacuity. Rejections/revision requests
remain visible even when plan conflicts dominate the collective result.

`IntakeSourceDecisionResult` retains full fresh unchanged pending `review`, source-question-ordered
applied `responses`, compact validated `decisions_model_sha256`, warnings and independent decision
policy. Its scope is `intake_source_statements_only`; `profile_write_authorized`,
`claim_use_authorized`, and `rendering_authorized` are always false. Every original response stays
`verified: false`, `review_status: pending_source_review`. No fact extraction, source replacement,
accomplishment creation, completion inference, evidence eligibility, content/bullet/metadata
attestation transfer or assembly-blocker clearance occurs. Reports are not input authority.

## Bounds, privacy and APIs

Strict UTF-8/JSON and API model revalidation retain 1 MiB input/full default indented output caps,
32-level JSON depth, BOM support and duplicate-key/nonstandard-number/unknown-field/type rejection.
At most 1,024 decisions, 8,192 characters per nonblank reason and one acknowledged finding per
question. Existing intake/content/source limits remain intact. Oversized inputs/output fail without
partial JSON or truncation; errors omit private values. Text, reasons, hashes and selected context
are private untrusted data, not anonymized public artifacts or executable instructions.

Decision mode exits **0** only for `source_statements_reviewed_by_user`, **3** emits complete pending/
revision/rejected/plan-blocked results, **1** rejects invalid/stale/oversized inputs/output with no
JSON, **2** rejects usage before reads. No exit authorizes factual claims or rendering.

Public exports from `resumeforge.resume`: `IntakeSourceDecisions`, `IntakeSourceDecisionResult`,
`parse_intake_source_decisions`, `load_intake_source_decisions`, `apply_intake_source_decisions`.
The apply API requires the six originals, explicit answers and decisions, with five exact-true
flags: `requirements_reviewed`, `selection_reviewed`, `content_selection_reviewed`,
`answers_confirmed`, `decisions_confirmed`. No implicit source seed or prior receipt is accepted.
Safe failures raise `ResumeError`; local reads may raise `InputError`.

Separate [SOURCE_PREPARATION.md](SOURCE_PREPARATION.md) now covers explicit parent/new-ID mappings
and pending whole-answer proposals, not profile writes. Separate
[SOURCE_PROMOTION_DECISIONS.md](SOURCE_PROMOTION_DECISIONS.md) now records exact-addition permission
without verification/integration. Deliberate profile integration remains future work;
before-edit gap/change reports remain separate.
Existing source/intake/provider/decision/assembly
contracts and frozen evaluations are unchanged; no inference, research, PDF import or new dependency.
