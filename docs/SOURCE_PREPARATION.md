# Explicit source-preparation proposals — 0.24.0

`prepare-sources` pairs exact intake statements with deliberately chosen existing parents and new
accomplishment IDs. It emits **pending proposals**, not profile edits or verified evidence. It
reapplies original source decisions; receipts and previously generated proposals are not authority.
No extraction, rewriting, automatic parent choice, promotion or claim eligibility is implemented.

## Private workflow

1. Collect answers and separately review exact statements as described in
   [SOURCE_INTAKE.md](SOURCE_INTAKE.md) and [INTAKE_SOURCE_DECISIONS.md](INTAKE_SOURCE_DECISIONS.md).
2. Author a separate private mapping file using current bindings below. Select only the questions
   you deliberately want to prepare. Choose an existing **explicitly selected, non-excluded entry in
   the current plan**, a new distinct `acc_...` ID, and a nonblank mapping reason. Parent choice is your
   assertion, not proof that the answer belongs to that class/project/job. Citations never choose it.
3. Run with all nine paths and four separate confirmations:

   ```bash
   resumeforge prepare-sources --profile data/profile/user_information.md \
     --job data/job.md --requirements data/requirements.json \
     --selection data/plan-selection.json --draft data/draft.json \
     --content-selection data/content-selection.json \
     --answers data/intake-answers.json --source-decisions data/intake-source-decisions.json \
     --mappings data/source-mappings.json --confirm-review --confirm-answers \
     --confirm-source-decisions --confirm-mappings
   ```

These are illustrative private paths, not bundled inputs. The command writes nothing and invokes
no model. JSON stdout contains private text/context/reasons/hashes. All confirmations/required paths
are checked before input reads; mappings, answers and source decisions validate before profile access.
No default private profile, implicit source seed or old report is used. Keep all artifacts out of Git.

## Strict v1 mapping contract

Root fields, no extras:

| Field | Current value |
| --- | --- |
| `schema_version` | Strict integer `1`. |
| `preparation_version` | `source-preparation-v1`. |
| `intake_version` | `pending-source-intake-v1`. |
| `section_content_version` | `source-bound-section-content-v1`. |
| `source_decision_version` | `intake-source-decisions-v1`. |
| `plan_sha256`, `wording_document_sha256`, `content_selection_sha256`, `content_document_sha256` | Corresponding current intake `answer_template` bindings. |
| `answers_model_sha256` | Current pending intake `answers_model_sha256`. |
| `source_decisions_model_sha256` | Current source-decision result `decisions_model_sha256`. |
| `mappings` | Zero or more explicit source/question → parent/new-ID mapping records. |

Each mapping has exactly `source_ref`, strict integer `question_index` (`0`/`1`), current
`answer_sha256`, existing `entry_id`, new `accomplishment_id`, and nonblank `reason` (8,192 characters
maximum). No replacement statement, dates, verification/completion, technologies, metrics, section
override or inferred parent fields are accepted. Source refs are opaque snapshot-local strings,
not executable paths. One answer can map once, to one parent/new ID; duplicate source/question pairs
and proposed IDs fail. There is no splitting, merging, automatic deduplication or multi-parent reuse.

Every mapped question must have a currently submitted answer with its exact per-answer hash.
Unknown/unsubmitted/cross-question refs fail, even when they would remain unresolved. New IDs must
not collide with any existing profile accomplishment, including excluded/unverified evidence;
updates/replacements are not supported. Parents must be explicit selections in the freshly rebuilt
plan and not excluded. Required-only placeholders, unselected/unknown/excluded entries cannot be
targets. All eight background categories are supported; no new entry is created or metadata copied.
Parent completion context stays visible and never determines proposed accomplishment completion.

All source/answer/decision/mapping inputs are revalidated. Whole snapshot bindings invalidate
mappings after bound profile model/job/requirements/selection/wording/question/answer/source-decision
changes, including decision reasons or answer-bundle ordering. Notes remain outside enforced model
hashes. Reinspect rather than automatically carrying old bindings forward. A hash is provenance,
not truth, identity, human attention or proof of a parent relationship.

## Output and unresolved mappings

`SourcePreparationResult` keeps the full fresh unchanged source-decision `review` and an output-only
`document` with current bindings, compact validated `mappings_model_sha256`, and ordered `items`.
Outer `document_sha256` hashes the compact complete output document, including mappings/reasons,
parent contexts, unresolved issues and exact proposals. Item order is explicit mapping order, not
source, keyword-count or relevance order; unmapped questions stay visible in the original review.

Every item retains the exact mapping, parent section/completion state and effective source-review
state. A conflicted plan gives `issue: plan_conflict` and a null proposal. Otherwise, an answer not
effectively `accepted_as_source_by_user` gives `source_not_accepted` and a null proposal, preserving
missing/rejected/revision/uncertain/non-applicable/declined state. Such mappings are not dropped,
rewritten or accepted through their reasons. Other accepted mappings may still have pending proposals.

Only an effectively accepted nonempty `answered` response yields a proposal. Its **entire exact
text**, including whitespace, supervision, uncertainty and status qualifiers, is copied unchanged.
Code does not determine whether this text is an accomplishment, fits the chosen parent or contains
semantic uncertainty despite its disposition. The proposed ID/entry are exactly your choices;
`verified` is always false, `completion_status` always `unknown`, `technologies`/`metrics` always empty,
and `review_status` always `pending_promotion_review`. These output records are not profile/draft input.

Status precedence: plan conflicts → `blocked_by_plan`; no mappings → `needs_mapping`; any unresolved
mapped source → `needs_source_review`; otherwise → `pending_promotion_review`. Preparing a deliberate
accepted subset is allowed even with unmapped pending/rejected questions. This does not approve all
answers, discard unresolved content, promote facts or clear any source/resume review gate.

All results have scope `source_preparation_only` and false `profile_write_authorized`,
`promotion_authorized`, `claim_use_authorized`, `rendering_authorized`. Original profiles/answers,
pending states, findings, independent bullet/metadata/content decisions and assembly blockers are
unchanged. There is no source writer, verified accomplishment creation, inferred completion/date,
evidence eligibility, source migration, rendering or provider call.

## Bounds, exits and API

Strict JSON retains 1 MiB UTF-8 input/default full indented output and 32-collection-depth caps,
BOM support, duplicate-key/nonstandard-number/type/unknown-field rejection. API models are also
revalidated and byte-checked. At most 1,024 mappings; nonblank reasons and copied statements have
8,192-character limits. Oversize inputs/output fail without truncation or partial JSON. Existing
intake/source-decision/content limits still apply. All text is private untrusted data, never tool
permission. No contact/unselected raw-list disclosure is added, but selected prose may identify people.

CLI: **0** means pending promotion review only; **3** retains missing mappings/unresolved/blocked
results; **1** rejects invalid/stale/excessive input/output without JSON; **2** rejects usage before
reads. No exit authorizes promotion. Public exports: `SourcePreparationMappings`,
`SourcePreparationResult`, `parse_source_preparation_mappings`, `load_source_preparation_mappings`,
`prepare_sources`. The API requires the six originals, explicit answers, independent source decisions
and mappings, plus six exact-true flags: `requirements_reviewed`, `selection_reviewed`,
`content_selection_reviewed`, `answers_confirmed`, `source_decisions_confirmed`, `mappings_confirmed`.
Safe failures raise `ResumeError`; local reads may raise `InputError`.

Separate snapshot-bound promotion decisions now exist; see
[SOURCE_PROMOTION_DECISIONS.md](SOURCE_PROMOTION_DECISIONS.md). They grant exact-addition permission,
not profile writes or verification. Deliberate profile integration with provenance and independent
verification/completion remains future work. Before-edit gap/change reports remain separate.
Existing source/intake/decision/assembly/provider contracts and frozen evaluations are unchanged.
