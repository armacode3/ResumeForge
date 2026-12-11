# Architectural decisions

## ADR-001 — Modular monolith with an interface-independent engine

**Status:** Accepted for Phase 0.

Use one Python package with a thin Typer boundary and future focused domain modules.
The alternative, building FastAPI/extension/services first, adds deployment and security
complexity before the core workflow works. A shared engine later supports CLI and API callers.
Do not create empty module hierarchies just to mirror the long-term design.

## ADR-002 — Installable `src/` package and explicit engineering gates

**Status:** Implemented in Phase 0.

Use Hatchling, `pyproject.toml`, Python 3.12+, Typer, pytest, Ruff, strict mypy, and GitHub Actions.
An editable install supports development; tests from outside the repository and a wheel smoke
test verify packaging rather than relying on `PYTHONPATH` tricks. Metadata is the version source.
Alternatives: a root-level script (easy initially, harder to reuse/test) or larger scaffolding
frameworks (unnecessary). Start with 90% branch-aware coverage, not coverage as a correctness claim.

Use standard-library `venv` and pip for accessible setup. A pip-compatible exact-version snapshot
pins runtime, development and build tools; supported ranges remain in `pyproject.toml`.
The snapshot is not hash-verified and must be tested across CI interpreters. Alternative dedicated
lock tooling may become worthwhile later; do not require a system `uv` installation now.
Include Hatchling's dynamic `editables` helper in development dependencies so the documented
locked, non-isolated editable install works in a fresh environment, not only an existing one.

## ADR-003 — Evidence-first data and human review

**Status:** Profile schemas and provenance-link validation implemented; generation pipeline deferred.

The profile is the fact source. Pydantic profile models and stable accomplishment IDs establish
provenance for future matching, generation and validation. Historical approvals improve wording,
not verified biography. Prefer deterministic checks plus explicit human review over treating
an LLM's self-review as proof. Keep rules separate from machine-readable layout constraints.

## ADR-004 — Add infrastructure only at the point of need

**Status:** Accepted design; implementations deferred.

Use Jinja2 and trusted Jake's Resume LaTeX after license review, then `latexmk`/PyMuPDF.
Use SQLite for initial history; defer ORM and vector database until justified. Add provider SDKs,
Docker, FastAPI and the extension only in their roadmap phases. This reduces dependencies,
testing costs and attack surface. No cloud provider or production deployment is selected.

## ADR-005 — Private by default

**Status:** Git safeguards implemented; runtime safeguards deferred with features.

Ignore private inputs, artifacts, databases and secrets; track synthetic fixtures separately.
Document untrusted-content boundaries before enabling providers, URL ingestion or compilation.
Git ignores are not encryption or a substitute for staged-diff review. Provider data disclosure,
history deletion, compiler isolation and API access control require tests when implemented.
No project license is assumed on the user's behalf; decide before public distribution.

## ADR-006 — Explicit versioned profile facts plus preserved Markdown notes

**Status:** Implemented in Phase 1.

Use YAML front matter for structured fields and a Markdown body for rough notes. Alternative:
infer facts/IDs from arbitrary prose headings. Explicit structure is less forgiving to author,
but deterministic, reviewable, and independent of an LLM. A complete fictional example and
`docs/PROFILE_FORMAT.md` document the convention. Exact decoded source/body are retained;
this is not an auto-rewriting Markdown serializer.

Use a common typed background-entry shape across eight sections, with section-specific ID
prefixes and optional metadata; defer profession-specific models until real requirements arise.
Require explicit schema version 1 and a name, but allow incomplete background with warnings.
Unknown fields, duplicate IDs/keys, reversed dates and invalid evidence references are hard errors.
Dates use month precision; do not invent precision for uncertain dates. ID assignment is explicit
and stable across edits, not generated from list positions.

Accomplishments default to unverified. Verified bullet references must exist and point to
verified accomplishments; this validates the graph, not semantic entailment. The `verified`
flag records the user's assertion. Markdown notes and historical AI output do not become facts
through parsing. Missing metrics are not errors or prompts to fabricate values.

Use PyYAML with a bounded SafeLoader subset, duplicate-key rejection, explicit booleans,
no YAML object tags/anchors/aliases, and a depth cap. The CLI displays safe domain errors rather
than raw YAML/Pydantic exception dumps, while a separate gap pass reports incomplete details.
No generic Markdown parser, email-validation dependency or provider SDK is needed for this feature.

## ADR-007 — Provider-neutral job contracts with explicit offline replay first

**Status:** Offline contracts implemented first in Phase 2; local inference added under ADR-008.

Use a small Python Protocol and dependency injection for structured JSON completion, not a
framework, a hard-coded remote SDK or model-generated executable tools. Requests separate
versioned trusted instructions, untrusted job text and a JSON schema. The job service has no
candidate-profile input. This tests the integration boundary without data disclosure or API costs.

The initial adapter was a fake returning an explicitly supplied fixture. Alternative:
pretend a fixed/keyword-based fake is useful semantic extraction for arbitrary jobs. Reject that
ambiguity: `analyze-job` requires `--mock-response`, identifies fake provider/model, and prints an
offline notice. Structured extraction by a real provider remains a distinct authorized feature.
The fake is also useful for repeatable failure, Unicode/layout and packaging tests.

Require literal job facts with source quotations rather than unconstrained paraphrased summaries
in this initial schema. Validate text-within-quote and quote-within-source, stable unique job IDs,
strict field types, explicit empty categories and nullable unknown metadata. Quotation existence
does not prove correct interpretation, classification or completeness; retain human review.
Hash exact source bytes and record provider/model/prompt version for later history provenance.

Fail on duplicate/nonstandard/malformed JSON and bounded size/depth violations; sanitize errors,
including provider exceptions. Call once, with no implicit retry/provider fallback. A live adapter
will need explicit network timeouts/limits and structured-output compatibility decisions.
Keep stdout machine-readable; diagnostic/mock notices go to stderr. Do not add paid dependencies
or claim live extraction is complete until an adapter is selected, approved and tested.

## ADR-008 — Explicit local-only Ollama with fail-closed inference

**Status:** Implemented following user selection of Ollama; model quality remains review-dependent.

Use Qwen3:4b initially through Ollama's HTTP API and the existing provider Protocol. The user
preferred free/local inference and approved this local setup. Alternatives: a free cloud tier
(quotas/data-use constraints, private data leaves the machine) or a larger local model (more
memory/download/latency). Do not activate a cloud fallback or pull another model automatically.

Use HTTPX rather than a provider-specific SDK so loopback address, disabled environment proxies,
no redirects, bounded response reads and timeouts are explicit and mockable. A separate server
process must report cloud disabled via `/api/status`; `/api/show` must identify a local GGUF
completion model with no remote host/model. Only then transmit job text. A trusted local server
is still required; its metadata is not cryptographic attestation or OS isolation.

Keep fake mode the default for compatibility and zero implicit inference. Ollama mode is explicit,
mutually exclusive with mock input, and uses validated model/port/time/output flags, schema-guided
non-thinking generation, no tools, conservative context budgeting, no retry and unload-on-finish.
Client cancellation does not guarantee server computation stopped; model tags are not pinned
weight digests. Runtime installation/pulls and opt-in evaluations are separate operator actions.

Map adapter failures to explicitly safe `ProviderError` messages; preserve them through the engine
without exposing server bodies. All model content still passes existing strict schema, provenance
and quotation checks. Early live trials exposed casing, absent-metadata and duplicate-ID failures;
add regression tests and refine prompt/schema descriptions rather than silently repairing facts
or weakening validators. Structured JSON and two passing examples would not prove general accuracy.

## ADR-009 — Small exact-reference evaluation before relying on extraction tags

**Status:** Implemented; the initial six-case local review is complete, not a quality approval.

Use six fictional sources and manually authored `JobRequirements` references, validated through
the same engine as model output. Compare exact case-sensitive text sets per category, ignoring
generated IDs, ordering and valid quote-length differences. Report missing/unexpected spans,
item precision/recall (undefined denominators null), separate nullable metadata checks, and all
validation failures. Do not drop invalid responses from case counts or label annotation agreement
as universal accuracy. Alternative semantic/LLM judging introduces additional model variability
and cannot prove truth; embeddings/benchmark frameworks are unnecessary for this initial corpus.

Keep the runner repository-only and default to explicit reference replay, clearly labeled as a
harness check. Independently captured raw responses can be replayed offline; their original model
identity is not inferred from the JSON. Local inference is explicit, synthetic-only and guarded
by the existing Ollama adapter. No live run, model pull, profile access or cloud fallback is a test
side effect. Unmatched alternate spans need review, not silent fact normalization or weaker
quotation checks. This does not implement matching/planning or candidate-claim approval.

The unchanged prompt-v3 Qwen3:4b single pass validated all six responses but exactly matched none
of the references. Missing tags and known metadata remain review blockers for unattended ranking;
see `docs/evaluations/qwen3-4b-v3.md`. Typed completion/preference work can proceed independently,
but future matching must use reviewed requirements or deterministic fixtures and preserve context.

## ADR-010 — Additive typed completion states and profile preferences before planning

**Status:** Implemented as the first Phase 3 prerequisite; selection/ranking/layout remain deferred.

Keep existing schema-version-1 profiles valid by adding optional `completion_status` to both
entries and accomplishments, defaulting to `unknown`. Never infer completion from prose, dates
or verification, and never propagate parent/subtask states. The exact lifecycle vocabulary is
`unknown`, `planned`, `in_progress`, `completed`, `on_hold`, `cancelled`; retain detailed qualifiers
in factual text. A verified statement of ongoing work is not proof of a completed achievement.
Unknown states warn without silently excluding content or invalidating old reviewed graphs.

Store a separate optional `ResumePreferences` object in profile front matter, not in evidence or
unparsed notes. Accept required sections/entry IDs, excluded entry IDs and nullable 0–20 integer
project/per-entry bullet bounds. Validate strict types, duplicates, min/max ordering, overlapping
instructions and existing references. Reject required empty/all-excluded sections, impossible
project minima and maxima conflicting with required project content. Standalone preference models
cannot resolve profile references; those checks belong to `UserProfile`.

Alternative: a new separate preferences file/loader or a breaking profile-version migration.
For this small local slice, one optional root object reuses the bounded parser, evidence graph
and existing read-only CLI without introducing another command or guessing private migration.
Schema version 1 remains appropriate because old inputs/field meanings stay valid; older app
versions reject added fields rather than misreading them. Application version is 0.5.0.

These constraints do not prove verified-evidence sufficiency or readable one-page feasibility.
Preferences must not approve claims, erase excluded source evidence, or override completion
caveats. Later planning must honor exclusions transitively for claims, preserve required content
or surface conflicts, and use reviewed job requirements. No model calls, ranking, generation,
font/layout policy, automatic profile edits or new dependencies are part of this feature.

## ADR-011 — Offline candidate retrieval before ranking or claim approval

**Status:** Implemented in 0.6.0; semantic qualification, ranking and resume planning remain deferred.

Use explicit manual job-review acknowledgement, source/schema revalidation and versioned
deterministic retrieval before selecting resume content. Only verified, completed accomplishments
with non-excluded completed/in-progress parents are eligible; completed subtasks retain the
parent's in-progress caveat. Other statuses require review rather than inferring completion from
dates/prose. Required preferences cannot approve evidence, and excluded records cannot re-enter
via independently matched bullet wording.

Literal technology mentions from scoped accomplishment metadata and full job phrases found in
verified statements yield **lexical candidates**, not satisfied qualifications. Keep all job
categories, complete qualification text and quotes so preferences, alternatives and negation
are not converted into mandatory skill lists. Do not inherit technologies from unscoped skills,
parent entries or historical wording. No stemming, aliases, embeddings, LLM judging, numeric
relevance score or keyword-count ranking is justified for this first retrieval boundary.

Return immutable typed decisions, stable IDs, exact overlap spans, canonical input hashes and
explicit required-content review findings. Missing lexical matches are not missing experience
or proof of job absence. Preserve all inputs; enforce a pair-comparison guard without truncation.
The offline CLI requires explicit file paths and acknowledgement, no default private-profile
access and no provider selection. Existing JSON validation is reused with deterministic replay
to ingest reviewed requirements, not to imply extraction or record an inferred model provenance.

This remains a human-reviewed retrieval aid. False positives from negation/common words and
false negatives from wording are expected limits. Later ranking must use additional evidence
signals and selection must honor required/excluded content, budgets and readable layout; candidate
retrieval is not permission to author or approve claims. See `docs/MATCHING.md`.

## ADR-012 — Source-backed observations before relevance scoring

**Status:** Implemented in 0.7.0; relevance ordering/weights and resume planning remain deferred.

Annotate only already-retrieved eligible candidates with immutable, independently versioned
signals. Reuse existing full-phrase/technology overlaps and the same literal boundary policy;
distinguish technology mentions in the scoped statement from metadata-only overlaps. Preserve
explicit accomplishment metric records and show nullable literal statement spans. Stable IDs,
exact labels/spans and complete statements provide inspectable provenance without inventing
quantities, ownership, responsibility, scale, relevance or semantic proof.

Do not introduce arbitrary weights, keyword/metric-count ranking, action-verb quality heuristics
or LLM judging. Metrics need not be numeric or aligned with the statement/job; a negated mention
still has a literal span. Nulls/empty fields are unknown, not penalties or proof of absent skills.
Neither numbers in prose nor parent/bullet/skill metadata supply inferred facts. Signals cannot
create candidates, bypass eligibility/review/budget gates, change ID order or approve claims.

This small step exposes useful distinctions for manual review while keeping future scoring
policy separate. Synthetic tests check source agreement and invariants, not semantic or ranking
quality. `matching_version` stays v1 for unchanged retrieval; additive report fields identify
`signals_version: evidence-signals-v1`. Profiles need no rewrite. Output gains scoped candidate
metric text and remains private. See `docs/MATCHING.md` for the exact contract and limitations.

## ADR-013 — Explicit reviewed selections before automatic planning/ranking

**Status:** Implemented in 0.8.0; automatic relevance selection, wording and layout remain deferred.

Use a separate version-1 `PlanSelection` JSON contract for deliberate entry/accomplishment choices
and an optional total bullet-slot cap. Existing typed profile preferences constrain that selection.
One selected eligible accomplishment reserves one slot; it is not approved resume wording.
Alternative automatic count/keyword/metric-based selection would imply an unchosen ranking policy
and silently trade off evidence/content. Keep selection explicit instead; choose no arbitrary
weights or default page/slot limits. No new dependency or profile migration is necessary.

Revalidate snapshots and freshly run the reviewed-input matcher, not a caller-supplied report.
Unknown/cross-parent selection references fail safely. Excluded or ineligible evidence produces
explicit conflicts and no planned claim text. Omitted required entries/sections remain visible
as placeholders; do not choose accomplishments or arbitrary entries to fill them. Metadata and
unscoped sections require review. Unknown statuses/ongoing-parent caveats remain explicit.

Check project/per-entry counts plus the selection's total cap, preserving eligible selected and
required content on over-budget drafts. Report actuals/bounds, insufficient slots and unselected
required sections without fabricating support, relaxing constraints, trimming mandatory content
or shrinking typography. These are count constraints, not line/page/readability guarantees.

Return immutable `ResumePlan` snapshots with evidence/source/selection identity, full job context,
literal associations, budgets and findings. All plans remain `needs_review`; no claim or requirement
is declared approved/satisfied. A draft with conflicts exits 3; invalid inputs exit 1 with no partial
JSON; no-conflict drafts exit 0 but are not generation-ready. Explicit confirmation precedes all
CLI input I/O. No default private profile, inference, automatic writes or live services are added.
See `docs/PLANNING.md` for selection ordering, privacy and the intentional sample conflict.

## ADR-014 — Plan-bound wording drafts remain pending, including verbatim seeds

**Status:** Implemented as a Phase 4 prerequisite in 0.9.0; semantic checks and approval deferred.

Add a strict version-1 `ResumeDocument` boundary before model-assisted wording or rendering.
Recompute the reviewed-selection plan from source snapshots, then bind its canonical hash and
require exact section/entry/evidence-slot alignment. Preserve mandatory metadata placeholders,
full source statements and status caveats in review context. Do not trust supplied plan reports,
historical wording, claimed approval flags or copied hashes as evidence eligibility/claim proof.

Allow a deterministic source seed or submitted wording on the existing one-accomplishment/slot
model. All bullets stay `pending_review`; documents can only declare `needs_review`. Distinguish
literal `verbatim_source` from `edited_requires_review`, not semantic correctness. Flag every edit
without pretending a verb/number/technology heuristic proves support or detects every fabricated
claim. Even full source agreement cannot approve biography, metadata, qualifiers or resume fit.

Use frozen nested models/tuples, strict bounded JSON, safe errors and independently versioned
review output. Source seeds beyond draft limits fail rather than truncate facts. Preserve plan
conflicts as `blocked_by_plan` with exit 3; conflict-free reviews exit 0 but remain unapproved.
The offline command requires explicit source paths/review acknowledgement before I/O, accepts
only the inner document as optional draft input, and performs no inference, rendering or writes.

Next, human review decisions must bind exact wording and evidence snapshots; neither IDs nor old
review flags can transfer approval to changed content. No new dependency/profile migration,
automatic relevance ranking, semantic entailment guarantee or live-provider activation is added.
See `docs/RESUME_DRAFTS.md` for the exact contract, hashes, limitations and privacy boundaries.

## ADR-015 — Separate user attestations bind current bullet wording, not a whole resume

**Status:** Implemented in 0.10.0; semantic checks, metadata review and rendering remain deferred.

Accept a distinct strict decision file with inspection version, canonical plan/document hashes,
unique bullet IDs, approve/reject choices and required reasons. Require separate explicit caller
confirmation, original sources and an explicit draft; do not approve implicit seeds, trust prior
reports or let draft text declare itself approved. Rebuild inspection before applying decisions.

Whole-document binding conservatively invalidates earlier decisions after any wording/source/
plan change. Unknown, duplicate, stale or detached references fail closed. Missing decisions stay
pending, even for verbatim wording. Rejections retain content rather than silently dropping required
material. Plan conflicts block every attempted approval. Empty documents never pass by vacuity.

Keep pending draft/inspection records unchanged and return immutable, separate applied-decision
records. Only nonempty wholly approved wording under a conflict-free plan yields
`bullet_wording_approved_by_user`; scope is always `bullet_wording_only` and rendering authorization
is always false. This represents local unsigned user attestations, not authenticated identity,
semantic truth, promoted biography, metadata/job-fit review, final-resume approval or a history DB.

Extend the existing offline command with optional decisions and separate confirmation. Validate
option combinations before I/O, preserve safe failures and bounded JSON, write no input files,
and call no model. No new dependency or profile/draft schema rewrite is needed. See
`docs/REVIEW_DECISIONS.md` for exact status/exit behavior, snapshot limitations and privacy.

## ADR-016 — Finite literal findings with explicit snapshot-bound acknowledgement

**Status:** Implemented in 0.11.0. Semantic proof and model-assisted wording remain deferred.

Observe numeric-token additions and removal of a published finite caveat vocabulary against only
the selected accomplishment statement. Preserve exact Unicode string spans, full source context,
independent finding policy, deterministic provenance-bound IDs and an ordered snapshot fingerprint.
Do not classify factual support, inherit other fields as evidence, rewrite wording, or treat an
empty finding list as safety. Synthetic characterization includes false alarms and deliberate misses;
it measures literal-rule behavior, not semantic precision/recall. Fail on excessive observations,
never truncate them. No model, dependency, source migration or retrieval change is required.

Bump inspection/decision policy to v2 and decision schema to 2; draft/profile schemas stay intact.
Require current findings fingerprint and explicit per-bullet acknowledged IDs. Reject old formats,
stale fingerprints, duplicate/unknown/cross-bullet acknowledgements. Requested approvals with any
unacknowledged finding remain pending. Missing decisions, rejection and plan-conflict precedence
remain intact. Applied records expose acknowledged/unacknowledged IDs; findings stay visible even
on user approval. Acknowledgement is an unsigned attestation, never resolution or semantic proof.

This conservative contract is preferable to a broad unsupported-claim classifier without measured
quality or an LLM judge treated as truth. Full-resume/metadata approval and rendering remain outside
scope. Changed observation policies need explicit versioning; do not mechanically upgrade historical
decisions. See `docs/CLAIM_FINDINGS.md` and `docs/REVIEW_DECISIONS.md`.

## ADR-017 — Source-bound wording proposals, never provider-owned plans or approvals

**Status:** Implemented in 0.12.0; real-model wording quality has not been evaluated.

Reuse the existing structured-output provider Protocol and guarded local Ollama adapter, with
explicit offline replay as the default. Revalidate original sources and reviewed selections, seed
from entire scoped statements, and skip provider calls for conflicted/empty plans. Never feed old
bullet wording, user decisions, notes or parent metadata back as biographical evidence.

Minimize the request to selected statements/IDs/status caveats, snapshot hashes and complete
reviewed job items with categories/quotes/lexical associations. Keep trusted versioned instructions
separate; job context cannot supply candidate facts. Wording changes involve profile-derived data,
unlike job analysis, so require separate explicit `--confirm-local-data` for local mode in addition
to source-review acknowledgement. No contact fields, cloud fallback, runtime/model setup, implicit
inference, automatic retries or new dependencies. No live inference/private data was used to
implement this feature; mock tests are not model-quality or injection-resistance evidence.

Accept only a strict snapshot-bound list containing one text per existing bullet/evidence pair in
the same order. Code owns structure, metadata placeholders and pending states. Reject omission,
reordering, reference changes, self-approval, unknown fields and bounded-input violations. Rebuild
inspection after substitution, retaining findings and caveats. All wording stays pending; unchanged
text gains no new approval, and changed text invalidates prior document-bound decisions.

Record prompt/policy versions, provider/model and request/raw-response digests in an immutable
result, not raw prompt logs or stored source facts. Hashes are not identity, pinned weights, semantic
support or evidence that the provider obeyed its instructions. Suggestions may still transfer facts
between bullets, hallucinate, lose qualifiers or fail strict schema/budgets. The existing finite
findings cannot certify support. Full-resume/metadata approval, rendering, history and automatic
ranking remain separate. Next is an explicitly opted-in synthetic wording-quality evaluation.
See `docs/WORDING_ASSISTANCE.md`.

## ADR-018 — Fixed synthetic wording evaluation separates validity from reviewed fidelity

**Status:** Implemented in 0.13.0. A live pass requires explicit separate opt-in.

Add a small repository-only six-case/seven-bullet corpus with explicit fictional sources,
reviewed quoted job items, deliberate selections and a predeclared source-fidelity rubric. Use
the unchanged wording/inspection engine. Default to verbatim source-seed replay to exercise the
harness without implying model quality. Independently captured responses may be replayed without
inferring their author/model identity. Normal tests and CI never run a model or install/pull one.

Preflight all selected cases before provider use. Invalid corpus cases remain visible; valid
cases are not run if any input fails. Keep provider/validation/replay failures in case totals.
Report call counts, current input/request/response provenance, pending results and literal
observations, not a preferred-wording exact-match score, factuality score or automatic approval.
No LLM judge, keyword-derived truth verdict, or shorter-is-better quality ranking is justified.

Live mode is explicitly local-only, acknowledged and guarded. Freeze corpus/prompt/schema/model/
settings before a single sequential pass; do not silently tune/retry/drop failed outputs. Optional
capture writes only bounded assistant text to new private directories with exclusive files, never
prompts/thinking, raw API errors or Git. This is a developer evaluation artifact, not persistence
of authoritative resume facts. Model/runtime downloads are separately approved operator actions.

Review every bullet's source fidelity, qualifiers, cross-evidence transfer, job-data separation
and readability separately from schema validity. Evaluation notes, including agent review, are
not user wording attestations or semantic proof. All documents stay pending and rendering stays
unauthorized. The narrow corpus is not a representative benchmark or injection-resistance proof.
See `docs/WORDING_EVALUATION.md` for the frozen protocol, modes and interpretation.

## ADR-019 — Explicit rewrite objective without replacing the conservative default

**Status:** Implemented in 0.14.0; any live comparison requires separate opt-in.

Keep `source_faithful` as the default v1 instructions/request contract and preserve the frozen
baseline corpus/protocol/results. Add opt-in `concise_rewrite` wording/prompt v2, asking for less
redundant narration while retaining every material claim/qualifier. Never force an edit, impose a
length quota, remove inconvenient caveats or equate shorter text with truth. Copy fallback stays.
Use exactly the same minimized provider data, strict response schema, slots, snapshot references,
fresh inspection, finding/user-decision gates and rendering prohibition. Unknown objectives fail
before source/provider use. Report objective and prompt/policy provenance rather than assuming an
external replay fixture was authored by the selected policy.

Use separate development and rough-source evaluation suites. The candidate prompt is fixed
before evaluation inference; do not tune on the held-out outputs, replace failures or rerun until
green. Compare v1 and v2 on the same three cases in declared order, with all failures visible.
Source/draft character counts and edit counts are observations, never automatic fidelity or
usefulness scores. Review all material facts, qualifiers, cross-slot/job-data transfer and readable
wording separately; agent evaluation is not human approval. These agent-authored evaluation cases
are held out from output-driven tuning, not independently curated representative evidence.

No provider guard, inference activation policy, dependency, response/profile/draft/decision schema,
semantic approval or layout feature changes. Old default request digests have regression coverage.
See `docs/WORDING_REWRITE_EVALUATION.md` for the frozen comparison protocol and explicit commands.

## ADR-020 — Explicit source-fragment dispositions, not inferred semantic omission

**Status:** Implemented in 0.15.0, offline only.

The paired rewrite comparison exposed qualifier loss even with a retained cue. Add a separate
literal source-fragment policy instead of changing the finite cue vocabulary, using length as a
support score, adding an LLM truth judge or tuning the frozen prompts. Split selected source text
at documented punctuation/line boundaries, preserve exact trimmed spans and expose fragments
absent as exact substrings of that same draft bullet. This deliberately flags harmless paraphrases
and can miss incorrect scope/order/repetition or copied text in false context. It is not semantic
claim extraction, equivalence, coverage or omission proof. Preserve full source/context for review.

Require explicit per-fragment user dispositions with reasons. A representation needs an exact
draft passage (code validates offsets/text, never equivalent meaning); accepted omission records
user intent, not safe qualifier removal; needs-revision or missing dispositions keep requested
approval pending. Old numeric/cue acknowledgements remain independently required. Keep rejection,
missing-decision and plan-conflict precedence. Retain all observations and original content on
every outcome; never auto-repair, silently trim or promote source facts.

Add independent fragment IDs/fingerprint and fail-closed per-bullet/document caps. Bump inspection,
decision schema and decision policy to v3; reject old formats rather than carry old attestations
forward. Frozen profile/draft/wording-response schema 1 and exact provider instructions/payloads
remain unchanged. No new provider, dependency, command, migration, model call or rendering authority.
Synthetic tests characterize literal limits and snapshot/decision invariants, not semantic quality.
See `docs/SOURCE_FRAGMENT_REVIEW.md` and `docs/REVIEW_DECISIONS.md` for contracts and blind spots.

## ADR-021 — Pending worksheet scaffolds reduce copying, never user review

**Status:** Implemented in 0.16.0, offline only.

Add a fresh review envelope plus an unfilled v3 decision template instead of preselecting approval,
acknowledging all findings, accepting omissions or inventing rationales/draft links. Copy only
current hashes and ordered bullet/fragment IDs. Null-only typed pending fields and empty
acknowledgements keep the scaffold distinct from valid decisions; even verbatim wording gets no
attestation. Empty documents remain unapprovable by vacuity. Retain complete review/plan context.

Require original sources, explicit draft and exact review acknowledgements, not an old report,
worksheet or decision receipt. Cap complete default worksheet serialization at 1 MiB without
truncation. Reuse strict source/draft inspection and safe failures. Expose an opt-in `--worksheet`
on the existing offline command, mutually exclusive with decision application; validate options
before I/O and write nothing automatically. No interactive editor/framework, provider or dependency.

Users extract only the template, deliberately complete records actually reviewed and remove
pending records. Unchanged v3 input validation, separate confirmation, fresh bindings, independent
finding/fragment gates and plan-conflict/rejection/missing precedence still apply. Null placeholder
records are rejected, not silently converted into pending or accepted decisions. Output models
are not a new input format or converter, and generated worksheets import no earlier approval.
No profile/draft/response/decision or inspection-policy migration is needed. Provider prompts,
observation policies, frozen evaluations and rendering prohibition remain unchanged. See
`docs/REVIEW_WORKSHEETS.md` for exact workflow, limits and privacy boundaries.

## ADR-022 — Explicit source-bound metadata inspection before metadata attestations

**Status:** Implemented in 0.17.0, offline only; metadata decisions and full assembly remain deferred.

Do not extend narrow bullet approvals to contact/entry facts or silently include all profile
metadata. Add a separate `review-metadata` boundary with explicit whitelisted field choices,
original sources, current wording draft and exact review acknowledgements. Snapshot/revalidate
the profile, freshly recompute the plan/wording inspection and expose only chosen fields for
entries already in the non-excluded plan. Required metadata-only placeholders can be inspected
without approving them or widening accomplishment eligibility. No arbitrary path evaluation.

Copy profile-model values with logical references, source order determined by explicit choices,
pending states and independently versioned metadata bindings. Preserve null/empty values and
record missing-source observations, not inferred facts. Keep literal months/recorded present and
completion context independent. Links use existing model normalization, never fetching. Details,
technologies, skills/coursework, notes and historical wording are not metadata evidence here.

Retain full original plan/wording context and conflicts, with selection/document/output caps and
safe no-partial-output failures. Source copying is provenance, not verification, identity or full
resume completeness. Correct disputed metadata in the private profile, then seed/review a new
wording draft; do not accept edited metadata copies as facts. Existing v3 decisions, worksheets,
profile/draft/response schemas, provider payloads/prompts and frozen measurements remain unchanged.
No new dependency, provider, private migration or rendering authority. See `docs/METADATA_REVIEW.md`
for disclosure, exact field/hash semantics, limits and the separate next attestation slice.

## ADR-023 — Selected metadata attestations do not approve wording, unknowns or publication

**Status:** Implemented in 0.18.0, offline only.

Extend `review-metadata` with a distinct v1 decision file and separate confirmation rather than
reusing bullet decisions or trusting an old metadata report. Recompute selected metadata from
original sources and explicit wording/field selections. Require current metadata/decision policy
and exact plan/wording/selection/document bindings; reject duplicate, unselected or stale refs,
unknown fields and excessive input/output without partial approval. No metadata edits or new values.

Require approve/reject plus nonblank reasons for records actually reviewed. Missing decisions stay
pending; rejection preserves values/context. Plan conflicts dominate collective status and block
approvals. Null/empty source values cannot be approved or waived through reasons: they stay unknown
and pending, with findings visible. Empty selected sets cannot pass by vacuity. Input order cannot
reorder source copies. Preserve requested choices/reasons and missing-value signals independently
from effective status, and keep all underlying metadata/wording records pending.

Only a nonempty wholly user-approved selected set yields the narrow selected-metadata state. It is
an unsigned local assertion, not proof of facts/identity/semantic support, required-field sufficiency,
bullet approval, full-resume publication or rendering authority. Retain `rendering_authorized: false`.
No provider, dependency, source schema/policy migration, metadata rewriting, history or live run.
Current metadata v1 and bullet v3 contracts/providers/frozen comparisons are unchanged. See
`docs/METADATA_DECISIONS.md` for exact format, state/exit semantics and privacy limits.

## ADR-024 — Structured component readiness is not full-resume or rendering approval

**Status:** Implemented in 0.19.0, offline only.

Add an output-only structured component snapshot before any rendering contract. Recompute original
metadata/wording inspection, keep exact planned structure/text and only explicitly selected fields.
Require all original sources, explicit draft/field selection and review acknowledgement. Reapply
optional bullet v3 and metadata v1 choices through unchanged engines with independent confirmations;
old receipts, bulk inferred approval and user-edited metadata copies are not input authority.
Retain fresh full context once, separate scoped applied attestations and every rejected/pending value.

Use a deliberately limited independently versioned readiness policy: minimum selected name/title,
nonempty selected metadata, nonempty overall entries/bullets, current per-component attestations,
explicit required-entry choices, resolved recorded states, no empty/unscoped section placeholders
or plan conflicts. Do not invent contact-method/date requirements, infer fields/states, or turn
skills/coursework into unsupported claims. All unresolved issues remain explicit and blocking for
this checklist. Metadata-only explicitly selected entries are permitted, without invented bullets.

`components_reviewed` means only that these finite prerequisites passed, not source truth, semantic
proof, complete content, publication consent or layout feasibility. Preserve pending source/wording
states, full findings/caveats and `rendering_authorized: false`. Bound complete default output to
1 MiB and fail without truncation. No new dependency, provider, persistence, source/bullet/metadata
policy migration or live run. See `docs/STRUCTURED_ASSEMBLY.md` for exact scopes, gates and limits.

## ADR-025 — Recorded skill/course names and cited contexts are pending, not verified proficiency

**Status:** Implemented in 0.20.0, offline only.

Adopt evidence-first tailoring boundaries incrementally rather than one unconstrained prompt.
Start with explicit existing skill/coursework source choices and context/questions, not inferred
keywords, PDF import, new-answer promotion, automatic ranking or a qualification/satisfaction judge.
Preserve the profile schema's existing lists: use whitelisted categories, zero-based indices and
exact expected labels, bound to current source/plan/wording snapshots. These refs are not durable
skill IDs; changed lists require reinspection, not guessed migration or automatic deduplication.

Require original sources, explicit draft, separately reviewed content selection and fresh plan/
wording reconstruction. Selected sections must already be planned; context citations may reference
only eligible currently selected accomplishments. Retain full original statements, recorded parent
states and caveats; do not inherit evidence from job text, parent technologies or old wording.
Literal label mentions can be negated/incidental and absent mentions mean unknown, not missing
experience. A project/work citation does not prove course attendance, completion or proficiency.

All items remain pending and neutral questions have no inferred answers/confirmations. Expose
missing contexts/empty sections and independent skill/coursework review needs. Do not transfer
bullet/metadata approval or clear assembly blockers. Bound selection to 512 combined items/links,
32 links per item, 8,192-character labels and 1 MiB input/default full output; fail without partial
JSON or truncation. No contact or unselected list disclosure, provider, write-back, source migration,
new dependency, content decisions or rendering authorization. See `docs/SECTION_CONTENT_REVIEW.md`.
`docs/TAILORING_WORKFLOW.md` records adopted future intake/gap/change-report/research/rendering limits;
those are not claims that the future stages already work.

## ADR-026 — Independent source-bound skill usage and course-name-only user attestations

**Status:** Implemented in 0.21.0, offline only.

Reconstruct current content inspection from original sources, explicit draft/selection and exact
review gates; never load a report/receipt as authority. A strict separate v1 decision file binds
decision/content policy plus exact plan/wording/selection/document hashes. Require selected unique
refs, explicit approve/reject reasons, context dispositions, exact per-citation source passages and
current per-item observation acknowledgements. Exact spans and acknowledgements are user review
records, not semantic equivalence, personal-use proof or automatic verified-skill promotion.

Skills need nonempty explicitly cited eligible selected accomplishments and reviewed passages for
every citation. Coursework attests only to the recorded course name, never attendance, completion,
institution or proficiency; any supplied citations still need passages. Non-use, uncertainty,
revision, missing choices/reviews and empty sections stay pending; rejections preserve content and
plan conflicts block approvals. Reasons cannot waive missing skill usage. Keep all source questions,
observations/caveats and underlying pending states visible. No answer capture or source write-back.

Add deliberate optional assembly selection and independent decision confirmation, keeping bullet,
metadata and content scopes separate. Recompute matching snapshots, retain pending item copies and
separate applied records, and remove only satisfied finite content blockers. Version output schema
and assembly/readiness policies to 2 rather than silently changing v1 semantics; no old receipt is
loaded/upgraded and no profile/draft/source-inspection/bullet/metadata/provider policy migrates.
Keep whole indented output bounded to 1 MiB, private and rendering false even when all finite
component gates pass. No provider, dependency, research, live evaluation or full-resume approval.
See `docs/SECTION_CONTENT_DECISIONS.md` for limits, exact semantics and user-review blind spots.

## ADR-027 — Snapshot-bound new answers remain pending source text, never promoted evidence

**Status:** Implemented in 0.22.0, offline only.

Use a separate `review-intake` boundary instead of extending skill/coursework decisions to new
claims or letting free text mutate the verified profile. Rebuild current content inspection from
all original sources, explicit current draft/selection and three exact review gates. Emit an
unfilled template with current bindings and source/question refs, never guessed choices, text,
prior answers or approvals. Current policy expects two questions/item and fails closed if changed.

Optional strict v1 answer input needs independent exact confirmation and matching intake/content
policy plus plan/wording/selection/document hashes. Unique selected source/question pairs accept
answered (nonblank text), uncertain, not-applicable or declined (nullable text). Keep validated text
verbatim, including qualifiers and whitespace, as unverified pending source review, with individual
snapshot/answer hashes independent of input order. No metric/date/ownership extraction or inference.

Missing/empty questions stay `needs_user_answers`; explicit complete collection means only
`pending_source_review`, even for nonanswers. Plan conflicts dominate as `blocked_by_plan`. Expose
finite missing/nonanswer observations and complete original pending contexts/findings. Neither
collection, confirmation, hashes nor zero findings prove truth, absent experience or job fit.
Templates remain blank after submission. Reports/templates are not decisions, drafts or evidence.

Bound strict input/default full indented output to 1 MiB, at most 1,024 responses and 8,192 characters
per non-null text. Fail safely without raw private values, truncation or partial JSON. Require all
six paths and confirmation before CLI reads, validate answers before profile access, write nothing
and invoke no provider. No new dependency, source/profile migration, accomplishment creation,
decision transfer, assembly integration/blocker clearance, research or rendering authority. Existing
contracts/frozen evaluations remain intact. Separate source review/promotion is required before any
new answer can become claim evidence; it is not implemented here. See `docs/SOURCE_INTAKE.md`.

## ADR-028 — Exact-answer source review is separate from promotion and evidence eligibility

**Status:** Implemented in 0.23.0, offline only.

Add independent unsigned source-statement decisions rather than treating answer submission as
verification or letting content/wording approval authorize biography changes. Rebuild current intake
from six originals, explicit current draft/selections and submitted answers with five exact review/
answer/decision flags. Bind decision/intake/content policies, current plan/wording/selection/document,
whole compact answer bundle and each individual answer. Unique selected submitted questions take
accept-as-source/reject/needs-revision choices, nonblank reasons and exact per-question observations.
Unknown/stale/cross-question records and replacement/self-verified facts fail safely.

Acceptance attests to the entire exact answered text, preserving all qualifiers, not independently
verified truth or semantic claim support. Nonanswers cannot be accepted even with nonblank context
and all observations acknowledged. Missing choices/answers, revision requests and empty sets stay
unresolved. Rejection preserves text/context; plan conflicts dominate and block acceptance while
retaining rejections/revision requests. Only a nonempty wholly accepted current question set gets
source_statements_reviewed_by_user; original responses stay unverified pending records throughout.

Extend only `review-intake` with distinct decisions and independent confirmation requiring explicit
confirmed answers. Preserve ordinary intake/template behavior. Revalidate API/strict JSON inputs,
bound input/full default output to 1 MiB, 1,024 records, 8,192-character reasons and one current
observation per question. Fail without raw private values, truncation or partial JSON. Preserve full
inspection/context once plus separate applied choices/reasons/observations. Claim use, profile writes
and rendering remain explicitly false; no extraction, parent mapping, accomplishment creation,
source promotion, cross-scope approval or assembly integration. A source-preparation/mapping and
promotion contract is still needed before reviewed answers become profile evidence. No new provider,
dependency, migration, research or frozen evaluation rerun. See `docs/INTAKE_SOURCE_DECISIONS.md`.

## ADR-029 — Explicit whole-answer preparation does not promote or mutate profile evidence

**Status:** Implemented in 0.24.0, offline only.

Reapply independent source decisions from all originals, explicit answers/current draft/selections,
and six exact source/answer/decision/mapping acknowledgements. A strict v1 mapping file binds current
preparation/intake/content/source-decision policies, plan/wording/content/answer/decision snapshots,
each exact submitted answer, one explicitly selected non-excluded parent and a new accomplishment
ID. Require distinct source/question pairs and proposed IDs; reject collisions with all existing
accomplishments, unknown/unsubmitted refs, required-only/unselected parents and replacement facts.
No automatic selection, guessed parent relationship, split/merge, deduplication or profile migration.

Preserve explicit mapping order/reasons and all original source review/context. Each row retains
parent section/state and effective source review. Plan conflicts or unaccepted mapped answers give
visible issues/null proposals, not silent omission. Accepted mapped answers yield whole exact-text
pending proposals, retaining whitespace and qualifiers; verified stays false, completion unknown and
technologies/metrics empty, independently of parent states. Deliberate accepted subsets are allowed
without approving or dropping unmapped pending/rejected questions. Empty mappings never pass.

Use output-only snapshot documents with complete provenance/hash and private bounded full output.
Add separate read-only `prepare-sources` with nine required paths and four CLI confirmations before
I/O; validate file formats before profile access. Revalidate API inputs, preserve 1 MiB input/default
full output and 32-level JSON bounds, 1,024 mappings and 8,192-character reasons/text; fail safely
without private errors, partial JSON or truncation. Source proposals are not profile/draft input,
verification, evidence eligibility, source promotion, parent proof, cross-scope approval, assembly
clearance or rendering authority. Separate promotion review/profile integration remains future work.
No dependency, existing contract/policy migration, provider or frozen evaluation change. See
`docs/SOURCE_PREPARATION.md`.

## ADR-030 — Exact-addition permission is not verification, integration or publication

**Status:** Implemented in 0.25.0, offline only.

Reconstruct current source preparation from all originals with seven exact source/answer/decision/
mapping/promotion acknowledgements. A separate strict v1 file binds promotion/preparation policy,
plan, complete preparation document, mappings and source decisions. Unique current mapped IDs take
approve-addition/reject/revise choices, nonblank reasons and independently explicit statement and
parent-relationship booleans. No replacement text/IDs/parents, completion, metrics or verified flags.
Whole document binding covers exact proposals, qualifiers and all source/answer/context identities;
unknown/stale/duplicate references fail without partial JSON or inferred approval migration.

Only a present unblocked proposal with both confirmations can gain narrow exact-addition permission.
Missing choices, confirmations, proposals and source acceptance remain pending; reasons cannot waive
them. Rejections/revision requests preserve content, plan conflicts dominate/block approvals, and
empty sets never pass. Retain partial applied outcomes but grant whole-set promotion permission only
to a nonempty fully approved mapped set; never implicitly choose an approved subset. Original
proposal/source states remain pending/unverified/unknown-completion with empty metrics/technologies.
User assertions and hashes do not prove truth, semantic support, parent relationships or attention.

Extend only `prepare-sources` with paired optional promotion decisions/confirmation. Keep original
preparation behavior, all input/usage/read gates and 1 MiB strict JSON/API/full-output bounds, 32-level
JSON depth, 1,024 decisions and 8,192-character reasons. Full fresh context stays visible alongside
separate applied records and safe errors. Receipts are not input authority; future integration must
recompute/reapply originals with deliberate whole-set consent. No profile write/integration,
replacement, verification, eligibility, cross-scope approval, assembly clearance, inference or
rendering authority. No new dependency or existing policy/provider/frozen evaluation migration.
See `docs/SOURCE_PROMOTION_DECISIONS.md`.
