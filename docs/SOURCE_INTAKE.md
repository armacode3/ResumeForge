# Guided pending source intake — 0.22.0

`review-intake` prepares a blank answer template for the current selected skill/coursework
questions and optionally inspects separately confirmed user answers. It preserves exact submitted
text as **unverified pending source statements**, not verified accomplishments or resume content.
It performs no extraction, profile writes, source promotion, approval transfer or inference.

## Private workflow

1. Review original profile/job/requirements, plan and content choices, then seed/review a current
   wording draft. See [SECTION_CONTENT_REVIEW.md](SECTION_CONTENT_REVIEW.md).
2. Run intake with all six explicit paths and `--confirm-review`:

   ```bash
   resumeforge review-intake --profile data/profile/user_information.md \
     --job data/job.md --requirements data/requirements.json \
     --selection data/plan-selection.json --draft data/draft.json \
     --content-selection data/content-selection.json --confirm-review \
     > data/intake-review.json
   ```

   Paths here are illustrative private files, not bundled inputs. The command writes nothing;
   the shell redirection explicitly saves sensitive JSON. Keep directories/files private and out
   of Git. The report contains fresh full selected context/questions, not a sanitized public form.
3. Extract only `answer_template` to a separate private answer file. Its bindings/references are
   already current; `disposition` and `text` are always null. Read the corresponding question in
   `responses`; do not guess answers from employer keywords, source context or prior attestations.
4. Deliberately complete records answered by the user; remove remaining null records. Missing
   questions remain visible as unanswered. Choose `answered`, `uncertain`, `not_applicable` or
   `declined`. `answered` requires nonblank text; other choices permit explicit null text or nonblank
   context. Preserve supervision, uncertainty, non-use, incomplete work and scope qualifiers.
5. Submit with the same six paths and `--confirm-review`, adding
   `--answers data/intake-answers.json --confirm-answers`.

`--confirm-answers` acknowledges these exact submitted responses, **not factual approval**.
File/confirmation must be paired; option checks precede input reads, and answer JSON validates
before profile access. Untouched nonempty templates and whole report envelopes are not answer
input. A newly emitted template stays entirely blank, even after submission; no previous answers
or decisions are imported/prefilled. Re-run with the original private answer file deliberately.

## Strict v1 answer contract

Root fields, with no extras:

| Field | Value |
| --- | --- |
| `schema_version` | Strict integer `1`. |
| `intake_version` | `pending-source-intake-v1`. |
| `section_content_version` | `source-bound-section-content-v1`. |
| `plan_sha256` | Current template value. |
| `wording_document_sha256` | Current template value. |
| `content_selection_sha256` | Current template value. |
| `content_document_sha256` | Current full selected-content document identity. |
| `answers` | Zero or more unique source/question response records. |

Each answer has exactly `source_ref`, strict integer `question_index` (`0` or `1`), `disposition`
and explicitly present nullable `text`. Source refs are opaque snapshot-local exact strings, not
evaluated paths. Unknown/unselected refs, duplicate source/question pairs, blank non-null strings,
new question text, verified/approved flags and extra fields fail. Current policy requires exactly
two questions per selected item; a changed question shape fails closed rather than guessing indices.

Fresh reconstruction checks original sources, current explicit draft and content selection, not
an old report or receipt. Whole-document bindings invalidate answers after bound source, job,
requirements, wording, selections, citations, context, questions or content-policy changes. Review
again rather than automatically copying hashes to carry old answers forward. Hashes establish
snapshot identity, not truth, authentication, attention or semantic support.

## Output and state

`SourceIntakeReview` includes fresh unchanged `review`, null-only `answer_template`, source/question-
ordered `responses`, finite `findings`, warnings and validated compact `answers_model_sha256` (null
without supplied answers). Response order follows current source questions, never submitted order.
Exact validated text is retained, including whitespace/Unicode, with no date/metric/ownership parsing.
Each response has `verified: false`, `review_status: pending_source_review`, receipt presence,
nullable disposition/text and `answer_sha256`. The last hashes sorted compact UTF-8 JSON containing
intake policy, current content-document identity and that exact validated answer; input ordering
does not change individual identities. Missing responses have null answer hashes.

Status precedence:

1. `blocked_by_plan` when fresh source inspection has plan conflicts, even with complete answers.
2. `needs_user_answers` when questions are empty or at least one response is missing.
3. `pending_source_review` when every nonempty current question has an explicit disposition,
   including uncertainty, not-applicability or refusal. This means collection only, never approval.

Findings expose `no_selected_questions`, `question_unanswered`, `uncertain_response`,
`not_applicable_response`, and `declined_response`. No response/disposition or empty finding set
establishes absent experience, satisfies a requirement or resolves semantic support. Existing
selected labels/context/findings, pending source/wording states and independent decisions stay intact.
Scope is `selected_content_intake_only`; `profile_write_authorized` and `rendering_authorized` are
always false. Answers/reports cannot be used as drafts or content decisions and do not enter assembly
or clear its blockers. Intake grants no source use, accomplishment creation or publication authority.

## Limits, privacy and APIs

Strict loaders retain the existing 1 MiB UTF-8 and 32-collection-depth limits, BOM support and
duplicate-key/nonstandard-number/unknown-field/type rejection. At most 1,024 answers, 8,192 characters
per non-null text, with existing content-selection limits unchanged. API models are revalidated and
byte-checked. Complete default indented output is capped at 1 MiB; excessive inputs/output fail
without truncation or partial JSON. Errors omit raw source/answer values. These are bounded local
application contracts, not encryption or process isolation.

There is no automatic contact/unselected-list disclosure; submitted text and selected statements
may themselves identify people. Treat all text as private untrusted data, never executable
instructions. No provider, writer, research, PDF importer, interactive framework or new dependency.

CLI exits: **0** for pending unconflicted collection, **3** for plan-blocked output, **1** for
invalid/stale/oversized input/output with no JSON, **2** for usage/confirmation errors before reads.
Zero is not approval. API exports from `resumeforge.resume`: `SourceIntakeAnswers`,
`SourceIntakeReview`, `parse_source_intake_answers`, `load_source_intake_answers`,
`review_source_intake`. Review requires all six originals and exact-true requirements, plan-selection
and content-selection review flags. Supplied answers need exact-true `answers_confirmed`; absent
answers require exact false. Safe failures raise `ResumeError`; file reads may raise `InputError`.

Separate [INTAKE_SOURCE_DECISIONS.md](INTAKE_SOURCE_DECISIONS.md) now records exact-answer user
source review with independent decision confirmation; it grants no claim eligibility/profile edits.
Explicit pending source preparation/mapping is documented in [SOURCE_PREPARATION.md](SOURCE_PREPARATION.md).
Promotion before answers become evidence, before-edit gap and proposed change/omission reports
remain future separate slices. Existing profile,
draft, content inspection/decisions, bullet/metadata/assembly policies and provider/frozen evaluation
contracts are unchanged. No automatic source migration, semantic proof or rendering is implemented.
