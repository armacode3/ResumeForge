# Exact prepared-addition promotion decisions — 0.25.0

`prepare-sources --promotion-decisions ... --confirm-promotion-decisions` records separate unsigned
user permission for exact prepared profile additions. **It does not integrate or write a profile.**
The permission concerns the entire proposed statement, chosen new ID and chosen parent, while
verification stays false, completion unknown and technologies/metrics empty. It is not independent
truth, semantic support, evidence eligibility, resume approval or rendering authorization.

## Private workflow

1. Run ordinary [SOURCE_PREPARATION.md](SOURCE_PREPARATION.md) with original sources, explicit
   answers/source decisions/mappings and their confirmations. Inspect full statements, qualifiers,
   parent contexts, unresolved mappings, source observations and all original evidence.
2. Author a separate private promotion-decision file bound to that exact preparation. For each
   deliberately reviewed mapped addition, choose `approve_addition`, `reject`, or `needs_revision`
   and supply a nonblank reason. Separately record `statement_confirmed` and
   `parent_relationship_confirmed`; do not infer or prefill either from earlier source acceptance.
3. Run the same command with its nine explicit paths and four confirmations, adding:

   ```bash
   --promotion-decisions data/promotion-decisions.json --confirm-promotion-decisions
   ```

The illustrative path is private, not a bundled fixture. File/confirmation must be paired; option
checks precede any source read. Promotion JSON validates before profile access. The CLI makes no
automatic output writes and invokes no provider. Keep all text, reasons, hashes and outputs out of
Git. Ordinary preparation remains unchanged, including its null proposals and pending states.

## Strict v1 input

Root fields, no extras:

| Field | Value from current preparation |
| --- | --- |
| `schema_version` | Strict integer `1`. |
| `promotion_version` | `source-promotion-decisions-v1`. |
| `preparation_version` | `source-preparation-v1`. |
| `plan_sha256` | `document.plan_sha256`. |
| `preparation_document_sha256` | Outer `document_sha256`. |
| `mappings_model_sha256` | `document.mappings_model_sha256`. |
| `source_decisions_model_sha256` | `document.source_decisions_model_sha256`. |
| `additions` | Zero or more unique current mapped-ID decisions. |

Each addition has exactly `accomplishment_id`, `decision`, nonblank `reason` (at most 8,192
characters), strict boolean `statement_confirmed`, and strict boolean `parent_relationship_confirmed`.
Both booleans must be explicitly present, even on rejection/revision records; true means a user
assertion about the whole exact statement or the parent relationship, not authentication or proof.
Integer/string/null coercion, duplicate IDs, unknown/unmapped IDs, blank reasons and unknown fields
fail. Replacement text, parent/ID overrides, verification, completion, dates, technologies and metrics
are forbidden. To change a proposal, deliberately change its original answer/mapping, then inspect
fresh sources and review fresh decisions. Reasons cannot fill missing source acceptance or proposals.

Fresh reconstruction runs existing preparation and source-decision engines with all originals.
The complete preparation document binds exact text, parents/new IDs, mapping order/reasons, all
source/answer/decision identities, parent contexts and unresolved issues. Any bound change invalidates
old permission; root bindings are checked independently too. Markdown notes remain outside enforced
model hashes. Decision ordering cannot reorder prepared content. Copied hashes cannot restore a
colliding ID, unselected/excluded parent, stale source acceptance or rejected answer. Old receipts,
documents and claimed permission flags are not input authority; no automatic approval migration.

## Effective permission

Every current mapped addition has a separate applied record preserving requested choice/reason,
nullable confirmations, `addition_authorized`, and effective `review_status`:

1. Missing choice → `pending_promotion_review`, null confirmations, no permission.
2. `reject` → `rejected_by_user`, retaining exact original content and no permission.
3. `needs_revision` → `needs_revision`, no automatic rewrite and no permission.
4. Attempted approval with plan conflicts → `blocked_by_plan`.
5. Null proposal, unresolved source/mapping issue or either false confirmation → pending, no permission.
6. Otherwise → `approved_for_profile_addition`, `addition_authorized: true` for the exact pending record.

Collective status prioritizes `blocked_by_plan`, then `has_rejections`, then `needs_review` for any
missing/revision/unprepared/unconfirmed/empty record set. Only a nonempty wholly approved mapped set
yields `profile_additions_approved_by_user` and root `promotion_authorized: true`. Missing choices,
empty mappings and acknowledgements of uncertainty never pass by vacuity. Rejections/revision choices
stay visible even when a plan conflict dominates the collective status. Partial useful review is
retained but root permission stays false; there is no automatic selection of an approved subset.

`SourcePromotionResult` includes the full fresh unchanged preparation `review`, source-mapping-
ordered applied `additions`, compact validated `decisions_model_sha256`, policy and warnings.
Scope is `prepared_profile_additions_only`. All original proposals retain their exact text,
`verified: false`, `completion_status: unknown`, empty technologies/metrics and pending promotion
state; original preparation still has `promotion_authorized: false`. The separate decision envelope
does not modify those records. Individual/whole-set permission is local user intent, not truth or
proof that the relationship is correct. Code cannot detect uncertainty hidden inside answered text.

`profile_write_authorized`, `claim_use_authorized`, and `rendering_authorized` stay false on every
result. No integration, writer, replacement, completion inference, evidence matching, source
verification, bullet/metadata/content approval transfer or assembly-blocker clearance is added.
Future integration must freshly reconstruct these decisions from originals and explicitly confirm
the intended complete addition set, not import a receipt or silently choose a partial approved set.

## Bounds, exits and API

Existing strict UTF-8/JSON and API model revalidation retain 1 MiB input/full default indented output
caps, 32-level JSON depth, BOM support and duplicate-key/nonstandard-number/type/unknown-field
rejection. At most 1,024 decisions and 8,192-character nonblank reasons. Excessive inputs/output fail
without partial JSON or truncation, and errors omit private values. All original limits and gates
still apply. Untrusted text cannot grant tool permission. No dependency/provider/prompt/evaluation change.

Decision mode exits **0** only for whole-set user permission, **3** emits complete unresolved/rejected/
revision/blocked reports, **1** rejects invalid/stale/excessive input/output with no JSON, **2** rejects
usage before reads. No exit writes a profile or makes evidence eligible.

Public exports: `SourcePromotionDecisions`, `SourcePromotionResult`,
`parse_source_promotion_decisions`, `load_source_promotion_decisions`,
`apply_source_promotion_decisions`. The apply API takes all nine preparation inputs plus promotion
decisions and seven exact-true flags: requirements/plan/content reviewed, answers confirmed, source
decisions confirmed, mappings confirmed, and `promotion_decisions_confirmed`. Safe failures raise
`ResumeError`; local reads may raise `InputError`.

Next: deliberate append-only profile integration with retained provenance, preserving independent
verification/completion and original profile text/notes. Gap/change reports, full-resume publication
approval and Phase 5 rendering/export remain separate work.
