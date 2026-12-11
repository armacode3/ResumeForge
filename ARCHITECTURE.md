# Architecture

## Status and approach

Phases 0–2 include profile validation and fake/local Ollama job analysis. Phase 3 now has typed
completion states/preferences, offline evidence eligibility/lexical retrieval and source-backed
candidate review signals. Reviewed-selection draft planning now checks count constraints and
preserves mandatory content. The first Phase 4 boundary adds structured wording drafts with
pending review and exact plan binding. Separate snapshot-bound human decisions can now attest
to individual bullet wording. Literal numeric/caveat observations now require explicit finding
acknowledgements before user approval. Controlled wording assistance now supports explicit fake
replay or opted-in local Ollama proposals with minimized source/job data and fresh inspection.
The initial local wording pass validated all six responses but copied all seven statements;
useful rewriting remains unproven. Relevance ranking, semantic claim proof and full-resume/rendering
approval are not implemented.
No cloud provider is enabled.
Everything below labeled **planned** is a design boundary, not a
working feature. Prefer a modular monolith: one Python package, with small components and
explicit typed contracts, rather than services or unnecessary infrastructure.

## Current repository

```text
src/resumeforge/
  __init__.py       installed distribution version
  __main__.py       python -m entry point
  cli.py            Typer help/version, validation, offline matching and draft planning
  inputs.py         bounded local UTF-8 loading for jobs and fake response fixtures
  py.typed          typed-package marker
  profile/
    models.py       strict Pydantic schemas and evidence-reference validation
    parser.py       bounded safe YAML/front-matter parsing and source preservation
    validation.py   non-fatal missing-detail / unverified-evidence warnings
  jobs/
    source.py       exact local job text and SHA-256 identity
    models.py       strict extracted facts, stable item IDs and source quotes
    analysis.py     request orchestration, JSON/schema/quotation checks and audit metadata
    evaluation.py   exact reference-text agreement, separate from semantic proof
    benchmark.py    fixed synthetic-case orchestration and developer argument handling
  providers/
    base.py         structured-output Protocol and separate instructions/input/schema request
    fake.py         explicit offline JSON replay, not language-model extraction
    ollama.py       guarded loopback-only structured inference via HTTPX
  matching/
    models.py       immutable retrieval decisions, overlaps and review findings
    engine.py       explicit review gate, eligibility and literal candidate retrieval
    literals.py     shared bounded case-insensitive literal-span policy
    signals.py      unweighted statement-mention and scoped metric observations
  planning/
    models.py       strict reviewed selection schema and immutable draft-plan snapshots
    selection.py    bounded safe local JSON selection loader
    engine.py       explicit assembly, mandatory placeholders and count-conflict findings
  resume/
    models.py       frozen versioned wording drafts and pending review observations
    documents.py    bounded strict draft/decision/wording response JSON loaders
    engine.py       source seeds, fresh plan binding and literal wording-change observations
    decisions.py    snapshot-bound user attestations, never full-resume/rendering approval
    findings.py     versioned finite numeric/caveat observations and provenance-bound fingerprints
    fragments.py    literal source-segment absence with exact spans and snapshot-bound fingerprints
    worksheet.py    fresh review and null-only decision scaffolds, never automatic attestations
    metadata_models.py explicit field exposure and pending source-bound metadata snapshots
    metadata.py     selected contact/entry inspection with draft binding, no metadata approvals
    metadata_decisions.py exact selected-field user attestations, no wording/full-resume approval
    assembly_models.py output-only structured components, separate attestations and readiness issues
    assembly.py     exact source-bound assembly and finite readiness, never rendering authority
    section_content_models.py explicit skill/course source indices/labels and pending context
    section_content.py pending source copies, selected accomplishment context and review questions
    content_decision_models.py separate bounded skill-usage/course-name user attestations
    content_decisions.py fresh snapshot/passage/observation gates, no source fact promotion
    intake_models.py strict snapshot-bound answers, null-only templates and pending response records
    intake.py      fresh question/answer inspection without source writes, extraction or promotion
    intake_decision_models.py independent exact-answer source review choices and attestations
    intake_decisions.py fresh answer/snapshot/observation gates, no claim eligibility or promotion
    preparation_models.py explicit snapshot-bound parent/new-ID mappings and pending proposals
    preparation.py whole accepted-answer copies, no extraction, promotion or source writes
    promotion_models.py strict independent exact-addition permissions and applied records
    promotion.py fresh preparation/statement/parent gates, no integration or verification
    wording.py      source-bound provider proposals, minimized inputs, exact slots and fresh review
    benchmark.py    fixed synthetic wording replay/live harness, no automatic quality verdicts
tests/
  unit/             CLI/schema/parser/gap contracts and invalid inputs
  integration/      installed entry points, profile validation, privacy safeguards
examples/profiles/   fictional comprehensive profile; shared test fixture
examples/jobs/       fictional job and hand-authored fake response; shared smoke fixtures
scripts/             repository-only job/wording evaluation runners, offline by default
config/
  resume_rules.md   documented writing policy (not yet consumed)
docs/               decisions, roadmap, development log
.github/workflows/  lint, format, types, tests, build and CLI smoke checks
pyproject.toml      package, tools, dependency ranges, console script
requirements-dev.lock  exact resolved development/runtime/build dependencies
```

The `src/` layout prevents tests from accidentally importing a root-level source package that
has never been installed. Both entry points use the same Typer app. CLI commands will call
engine services, not contain parsing, provider, or rendering logic.

## Implemented profile boundary

See `docs/PROFILE_FORMAT.md` for schema version 1. YAML front matter explicitly records person,
background entries across eight categories, skills/coursework, accomplishments and verified bullets.
The Markdown body is retained as rough notes, not inferred evidence. `ProfileDocument` carries
`UserProfile`, exact decoded `source_text`, and verbatim `markdown_notes`; no writer is implemented.
The CLI calls `load_profile`/`find_profile_gaps`, which have no dependency on Typer or HTTP.

Strict Pydantic models reject unknown fields, incorrect types, invalid IDs/dates, duplicate IDs,
dangling evidence references, and verified bullets citing unverified records. Accomplishments
default to unverified. Completeness warnings cover missing contact/education/background, dates,
institutions/employers, and verified evidence. Parsing validates structure and provenance links,
not whether claims are true or semantically supported by the cited statements.
The additive schema-version-1 extension in 0.5.0 records independent completion status on entries
and accomplishments (`unknown` by default), without deriving it from dates/notes or changing
verification. Unknown states yield review warnings. Root `ResumePreferences` records required
sections/entries, excluded entries and optional project/per-entry bullet bounds. Local constraints
validate in that model; `UserProfile` resolves references, checks available content and rejects
contradictory project capacity. No preferences are inferred and no private profiles are migrated.
These are validated input contracts; the reviewed-selection planner now preserves status caveats,
uses eligible evidence and reports count/evidence conflicts. They do not guarantee layout. Notes
are still not enforced constraints. See `docs/PROFILE_FORMAT.md` for defaults and compatibility.

The parser accepts a bounded regular UTF-8 file (1 MiB), uses a restricted SafeLoader with duplicate
key rejection and explicit boolean behavior, and rejects anchors/aliases/tags and nesting beyond
32 collections. Errors shown by the CLI omit private input values/YAML snippets. Private source
text and models are available in memory to callers, which must not log them indiscriminately.

## Implemented job-analysis boundary

`JobDocument` preserves source text and hashes its exact UTF-8 bytes. `analyze_job` constructs
versioned instructions separately from untrusted job text and injects a `StructuredOutputProvider`.
`FakeProvider` returns supplied JSON unchanged, not extracted facts inferred from the job.
`OllamaProvider` performs real local inference when explicitly selected. Fake remains default,
requiring `--mock-response`; local mode requires `--provider ollama` and cannot take that fixture.

`JobRequirements` separates responsibilities, required/preferred qualifications, languages,
frameworks, concepts, domain terms and evidence sought, with nullable company/title. All fields
are explicit. List items have globally unique `job_` IDs; every fact carries literal text and a
quote. Strict types/field validation, duplicate-key/ID checks and bounded JSON handling precede
source-quotation checks. `JobAnalysis` records source hash, provider/model and prompt version.
Unknown/missing metadata and empty results produce review warnings, not invented values.

Literal quotation checks do not establish semantic interpretation or complete extraction. The
fake does not analyze arbitrary jobs; local results are interpretations requiring review.
The user selected local-only Ollama/Qwen3:4b, not a paid/cloud adapter. The service has no profile
dependency or tool registry. Errors omit input/provider exception dumps; stdout JSON deliberately
contains selected job content. See `docs/JOB_ANALYSIS.md` for schemas, limits and safety boundaries.

The Ollama adapter uses HTTPX with a fixed literal loopback host, disabled environment proxies
and redirects, and validated CLI model/port/time/output settings. Before transmitting job text,
it requires `/api/status` to report cloud disabled and `/api/show` to identify a non-remote GGUF
completion model. It sends separate system/schema and job messages, `think: false`, no tools,
temperature/seed 0, context/output limits and unload-after-request. Context budget, shared client
deadline, per-I/O timeouts, bounded API envelopes and complete-assistant-response checks fail
closed. Static safe adapter errors remain actionable; raw server/transport bodies are not echoed.
These guards trust the local server/OS, not cryptographic attestation or process isolation.
See `docs/OLLAMA.md`; runtime installation/model pulls remain separate operator actions.

`jobs/evaluation.py` compares a validated analysis with source-grounded, manually authored
`JobRequirements`. It checks source identity/quotes again, compares exact text by category,
ignores IDs/order/quote length, and reports missing/unexpected spans with precision/recall and
separate metadata agreement. Undefined ratios remain null; a mismatch is not semantic disproof.
The repository-only `scripts/evaluate_jobs.py` runs six fixed fictional sources with explicit
failure denominators. Default reference replay tests the harness, not extraction; real local
evaluation requires explicit opt-in and existing guards. See `docs/JOB_EVALUATION.md`.

## Implemented evidence retrieval boundary

`matching.match_evidence` accepts a validated profile, exact job and manually reviewed structured
requirements, not a provider or notes. Explicit review acknowledgement and schema/source
revalidation precede retrieval. Excluded/unverified/uncertain or unfinished evidence cannot
produce candidates. Verified completed subtasks may be retrieved from in-progress parents with
explicit caveats. Only scoped accomplishment statements/technologies participate, not unscoped
skills/entry metadata or bullet wording. Literal technology mentions and full job phrases produce
review candidates, never satisfaction/entailment verdicts. No ranking or content selection occurs.
Versioned candidate signals annotate existing overlaps with literal statement spans and explicit
scoped metric records. They are not inferred responsibility, semantic support or weighted scores;
absence is unknown, not a quality judgment. Signal construction occurs only for retrieved eligible
records after the pair-budget gate. It cannot change retrieval, ordering or caveats.

The read-only `match-evidence` CLI requires explicit profile/job/requirements paths and confirmation,
performs no inference, and emits private source-derived JSON with IDs, statuses, preserved job
context and canonical model/source hashes. Findings expose required-content eligibility gaps;
allocation/layout remain deferred. A comparison-count cap fails without truncation. See
`docs/MATCHING.md` for the versioned policy and limitations.

## Implemented reviewed-selection planning boundary

`planning.plan_resume` accepts profile/job/requirements plus explicit `PlanSelection`, with separate
boolean review acknowledgements. It revalidates snapshots and recomputes matching rather than
trusting a supplied report. One selected eligible accomplishment reserves one bullet slot with
unchanged source text, stable ID, job links and caveats. No relevance scores or inferred facts
drive selection. Required entries/sections remain visible; excluded/ineligible selections cannot
enter planned content. Count conflicts never trigger silent trimming or invented evidence.

`ResumePlan` is an immutable, independently versioned draft with count-budget actuals/bounds,
source/selection hashes, complete job items and actionable findings. Metadata-only and unscoped
content remain review needs; all plans stay `needs_review`, even when counts pass. No page/line
feasibility or wording approval is claimed. The read-only `plan-resume` CLI requires four explicit
paths and acknowledgement, emits private JSON, and exits 3 for a conflict-bearing draft (0 for a
draft without detected conflicts, 1 for safe input errors). See `docs/PLANNING.md`.

## Implemented wording-draft boundary

`resume.review_resume` rebuilds the plan from original inputs and explicit review acknowledgements.
It either seeds complete unchanged source statements or revalidates a submitted `ResumeDocument`.
The document binds a canonical plan hash and must preserve every planned section/entry/evidence
slot in order. Frozen nested records use immutable tuples; no input can declare itself approved.
Every bullet has one selected accomplishment reference and remains `pending_review`.

Literal comparison distinguishes unchanged source text from edited wording, not supported from
unsupported claims. Plan conflicts block the outer review; semantic proof remains deferred.
The read-only `review-resume` command emits
private documents/review context, not renderable output. See `docs/RESUME_DRAFTS.md`.

`resume.apply_review_decisions` requires original inputs, an explicit draft, a strict decision file
and separate exact-boolean confirmation. It freshly recomputes inspection and checks policy,
document/plan hashes and every referenced bullet. Missing decisions stay pending, rejection keeps
content visible, and plan conflicts block approvals. No input report supplies trusted approval.
The output records narrow user attestations separately from pending draft/inspection state, with
mandatory `rendering_authorized: false`. This is not identity authentication, semantic proof or
metadata/job-fit approval. Current decisions retain the v2 finding fingerprint binding;
unknown/cross-bullet acknowledgements fail and unacknowledged findings keep approvals pending.
`resume.findings` compares only selected statements with draft wording, using literal numeric
tokens and a finite cue vocabulary. Exact spans and empty/acknowledged findings are observations,
never semantic verdicts. Limits fail closed, not truncated. See `docs/REVIEW_DECISIONS.md` and
`docs/CLAIM_FINDINGS.md`.

`resume.suggest_wording` first seeds a fresh reviewed plan from original sources. Conflicted or
empty plans return that inspection without a provider call. Otherwise one structured request sends
only selected source statements, stable bullet/evidence IDs, status caveats, snapshot hashes and
complete reviewed job items/quotes/categories. Contact, notes, metadata fields and old wording are
excluded. Separate trusted instructions prohibit fact invention/transfer; job data is not evidence.
Explicit data-use confirmation precedes provider access; the CLI defaults to fake replay and
requires separate `--confirm-local-data` for guarded local inference. No new cloud path exists.

The provider returns only snapshot hashes and exactly ordered bullet IDs/evidence references/text.
Code owns section/entry/status structure, replaces only wording and runs fresh inspection. Stale,
missing, extra, reordered, self-approved, malformed or excessive responses fail without partial
success/retry. All proposals stay pending; old decisions do not transfer to changed wording.
Reports record provider/model, prompt/policy versions and request/raw-response hashes, not raw
prompt logs or semantic truth. No persistence/rendering is added. See `docs/WORDING_ASSISTANCE.md`.

The default `source_faithful` objective retains exact v1 instructions/request bytes. Opt-in
`concise_rewrite` adds a separately versioned redundancy-reduction objective, with no forced edit
or length quota. `wording_policy` accepts only the two known objectives; response/source schemas,
slots and all review/approval boundaries are identical. Results label objective/policy/prompt.
The benchmark has separate development/rough-source evaluation suites and descriptive character
counts, never automated quality grades. See `docs/WORDING_REWRITE_EVALUATION.md` and ADR-019.
The paired local pass shortened four bullets but changed source qualifiers/relationships, so the
candidate stays experimental and opt-in. No semantic quality or full-resume approval is inferred;
see `docs/evaluations/qwen3-4b-wording-v2-comparison.md`.

Inspection v3 adds independent `literal-source-fragments-v1` observations: trimmed source
sentences/semicolon clauses/lines absent as exact substrings of that bullet's draft. This is
literal membership, not linguistic parsing, semantic omission or source-coverage scoring. V3
decisions additionally bind the fragment fingerprint and require each observation to have a user
disposition: represented by an exact draft passage, intentionally omitted with a reason, or needing
revision. Missing/revision dispositions keep approval pending; code validates spans, not semantic
equivalence or safe qualifier removal. Supplied invalid/stale/cross-bullet references fail closed.
Source observations remain visible on approval/rejection. Profile/draft/wording response schemas,
provider instructions and request data remain unchanged; old attestations are not auto-upgraded.
See `docs/SOURCE_FRAGMENT_REVIEW.md`, `docs/REVIEW_DECISIONS.md` and ADR-020.

`resume.build_review_worksheet` accepts original sources, an explicit draft and exact review
acknowledgements, recomputes inspection and emits a distinct bounded worksheet envelope. It retains
full review context and a separate v3 decision template with current bindings/IDs but null choices,
reasons and passage links, and no finding acknowledgements. Pending output models cannot encode
prefilled attestations. The envelope is not input to draft/decision loaders; users must extract and
deliberately complete/remove pending records. The existing decision engine remains the only path
to applying explicitly confirmed user attestations. No previous receipt is imported. The CLI adds
mutually exclusive `review-resume --worksheet`, requiring an explicit draft; no provider, writer,
policy/schema migration or interactive framework is added. See `docs/REVIEW_WORKSHEETS.md` and ADR-021.

`resume.review_metadata` is a separate offline disclosure boundary requiring original sources,
an explicit wording draft, explicit whitelisted field selection and three exact review flags.
It snapshots the profile model, recomputes inspection, rejects entries outside the non-excluded
plan, and copies only chosen contact/entry values with logical source refs and pending states.
Missing values stay null/empty; dates and completion context remain independent. A bounded
metadata document binds policy, plan, wording and field-selection identity; full wording/plan
context remains visible in the outer report. Ordinary reviews and provider requests acquire no
contact/entry values. The inspector accepts no metadata input draft or bullet-approval import and
performs no approvals. See `docs/METADATA_REVIEW.md` and ADR-022.

`resume.apply_metadata_decisions` freshly reconstructs selected metadata from original sources,
explicit wording draft and field selection, requiring four exact review/decision flags. A separate
strict v1 decision file binds metadata and decision policy plus the current plan, wording, selection
and complete source-copy document. Unknown/unselected refs and stale bindings fail without partial
results. Requested approve/reject/reasons remain separate from pending source records: missing
decisions or unset values stay pending, rejection retains content, and plan conflicts block approval.
Only wholly user-approved nonempty selected sets get the narrow metadata status. Underlying wording
is never approved or stripped of findings; scope is selected metadata only and rendering remains
false. Input/output are bounded, with no new source edits, migration, provider or persistence.
See `docs/METADATA_DECISIONS.md` and ADR-023.

`resume.assemble_resume` reconstructs current metadata/wording inspection from six explicit inputs
and exact review gates. Optional bullet v3 and metadata v1 decisions each require independent
confirmation and unchanged reapplication through their original engines. The output-only structured
document preserves plan section/entry/bullet order and exact wording, exposing only selected fields.
It never fills an unselected minimum field or filters rejected content. Skills/coursework now enter
only through explicit current content selection and independently reapplied decisions (below).
Independent applied-attestation summaries retain reasons/scopes/findings dispositions without
duplicating the fresh review context. A separately versioned finite checklist exposes unresolved
name/title selections, null values, unreviewed/rejected components, required choices, statuses,
empty content, skills/coursework placeholders and plan conflicts. `components_reviewed` is neither
complete-resume/publication approval nor semantic proof; rendering stays false and source records
pending. Complete default output is bounded to 1 MiB. No assembly input parser, provider, writer,
new dependency or source-policy migration is added. See `docs/STRUCTURED_ASSEMBLY.md` and ADR-024.

`resume.review_section_content` separately reconstructs wording/plan inspection from original
sources, current explicit draft and strict skill/coursework selection, with three exact review
gates. Whitelisted skill categories plus zero-based source indices and exact expected labels
prevent arbitrary paths/new values. Only already planned sections and explicitly cited eligible
selected accomplishments are accepted. Copies/context remain pending; source statements, parent
states and caveats stay intact. Nullable bounded literal label mentions are observations, not
skill use, proficiency or attendance proof; absent evidence remains unknown. Neutral review
questions have no prefilled answers/confirmations and save nothing. Independently versioned
content snapshots bind plan/wording/selection; complete output is bounded to 1 MiB. No contact,
unselected raw lists, provider, new-answer intake or approval is added by inspection. See
`docs/SECTION_CONTENT_REVIEW.md`,
`docs/TAILORING_WORKFLOW.md` and ADR-025.

`resume.apply_section_content_decisions` freshly rebuilds inspection and checks decision/content
policy plus exact plan/wording/selection/document hashes. Each unique selected item has a user
approve/reject choice, reason, explicit context disposition, exact reviewed source passages and
current per-item observation acknowledgements. Skills require nonempty cited usage and a passage
for every cited context; coursework scope is recorded-name-only. Unknown/cross-item/stale refs fail,
missing reviews/non-use/uncertainty/revision remain pending, rejections retain content, and plan
conflicts block approvals. No fact/proficiency/attendance inference or cross-scope transfer follows.

Assembly now optionally takes explicit content selection plus independent content decisions/
confirmation, recomputes matching wording snapshots, preserves exact pending items/questions/context
in plan-ordered sections and exposes independent attestations/observations without duplicating full
wording context. Output schema 2 and assembly/readiness v2 bind optional content identities. Absent,
empty or unreviewed/rejected content stays unresolved; only those finite content blockers can clear.
Original profile/draft/provider/metadata/bullet/content-inspection contracts stay unchanged; no old
assembly receipt is loaded or upgraded. All full output remains bounded/private, no new facts are
promoted, and rendering stays false. See `docs/SECTION_CONTENT_DECISIONS.md` and ADR-026.

`resume.review_source_intake` rebuilds current selected-content inspection from six original inputs
and three exact review flags. Optional strict v1 answers require independent exact confirmation,
current intake/content policies and matching plan/wording/selection/document identities. Unique
source/question refs accept answered, uncertain, not-applicable or declined responses; nonblank
answered text is required, other dispositions permit null. All exact text stays unverified pending
source review, with per-answer provenance hashes and explicit missing/nonanswer observations.
Source-question order and all original findings/context remain intact; emitted templates always
have null choices/text, never copied responses or prior attestations. Empty/missing questions stay
unanswered; complete collection is pending_source_review, not approval; plan conflicts dominate.
The offline CLI requires six explicit paths plus confirmation and paired optional answers/confirmation.
Input/full indented output is bounded to 1 MiB, with no partial JSON, provider, writer, extraction,
profile promotion, decision/assembly transfer or rendering. Source and approval contracts are
unchanged. See `docs/SOURCE_INTAKE.md` and ADR-027.

`resume.apply_intake_source_decisions` rebuilds current intake from six originals and explicit
answers, requiring five exact source/answer/decision flags. A separate v1 decision file binds all
current source/question identities, the whole compact answer bundle and each individual answer.
Unique submitted questions take accept-as-source, reject or needs-revision choices with reasons
and exact current per-question observation acknowledgements. Only answered text can be accepted;
nonanswers/missing/revision choices stay unresolved, rejections retain text and conflicts block
acceptance. Whole exact text/qualifiers remain unchanged in the original unverified pending review,
with separate applied attestations and no inferred fact fields. Empty sets never pass. Optional
`review-intake --decisions` needs paired independent confirmation and explicit confirmed answers;
ordinary inspection remains unchanged. Full private output/input is bounded to 1 MiB; no profile
write, claim eligibility, evidence promotion, cross-scope transfer, assembly clearance or rendering.
See `docs/INTAKE_SOURCE_DECISIONS.md` and ADR-028.

`resume.prepare_sources` snapshots the profile and replays source decisions from originals with
six exact review/answer/decision/mapping flags. Strict mappings bind current source/answer/decision
identities plus unique submitted questions, exact per-answer hashes, deliberately chosen explicitly
selected non-excluded parents and new noncolliding accomplishment IDs. No inferred parent/field,
splitting, merging or replacement text. Output preserves mapping order and unresolved rows; only
effectively accepted answers produce whole exact-text pending proposals. Verification stays false,
completion unknown and technologies/metrics empty, independently of parent states. Empty mappings,
unaccepted sources and plan conflicts remain explicit; unmapped review context is retained. Complete
default output/input is bounded/private, profile/claim/promotion/rendering authority false, and
existing source/decision/assembly/provider contracts unchanged. New offline `prepare-sources` needs
nine paths and four independent CLI confirmations. See `docs/SOURCE_PREPARATION.md` and ADR-029.

`resume.apply_source_promotion_decisions` replays preparation from all nine originals and seven exact
review/answer/source-decision/mapping/promotion flags. Separate strict v1 decisions bind current
preparation policy, plan, complete preparation document, mappings and source decisions. Unique
current mapped IDs take approve-addition/reject/revise choices, reasons and independent statement/
parent booleans. Missing/null-proposal/unconfirmed choices remain pending, rejection/revision retains
content and conflicts block approval. Only nonempty wholly approved mapped sets get whole-set narrow
permission; applied records preserve partial outcomes without choosing a subset. Original proposals
stay pending/unverified/unknown-state with empty metrics/technologies. Optional paired promotion
options extend `prepare-sources`; normal preparation is unchanged. Full private input/output remains
bounded to 1 MiB, with no profile write/integration, eligibility, cross-scope transfer or rendering.
See `docs/SOURCE_PROMOTION_DECISIONS.md` and ADR-030.

`resume.benchmark` preflights a fixed fictional six-case/seven-bullet corpus and invokes the same
wording engine. Source-seed replay is the default, independent-response replay is explicit, and
guarded local mode needs a separate data acknowledgement. Invalid outputs stay in totals; reports
separate structural validation, literal findings and pending manual review, never an automatic
quality/factuality score. Optional bounded response capture uses new private paths and exclusive
writes; default operation writes nothing. Corpus data remains repository-only, not wheel-bundled
candidate evidence. See `docs/WORDING_EVALUATION.md` and ADR-018.

## Planned module responsibilities

Create these modules only as their features are implemented:

| Component | Responsibility and contract |
| --- | --- |
| Other provider adapters | Add only when explicitly approved; retain structured interface, data disclosure, limits and safe failure policy. No automatic fallback. |
| Matching ranking | Evaluate relevance ordering beyond the implemented source observations; never rank by keyword/metric counts alone. |
| Planning extensions | Add evaluated automatic relevance selection and actual space/layout budgets beyond reviewed-selection count plans. |
| Generation extensions | Extend current source-bound wording assistance only after evaluation; complete resume metadata and rendering authorization remain separate, never raw model-authored LaTeX. |
| `validation/` | Validate references and factual claims; produce `ValidationResult` and blocking/review flags. Later inspect PDFs. |
| `rendering/` | Escape dynamic text, render trusted versioned Jinja2/LaTeX templates, compile safely, export text and report. |
| `engine/` | Orchestrate pipeline through explicit inputs/outputs; no dependence on CLI or HTTP frameworks. |
| `history/` | SQLite generation/version metadata, approved wording and feedback; retrieval and deletion. |

## Planned data flow and models

1. Local Markdown profile -> validated `UserProfile` with stable experience/accomplishment IDs.
   The profile is the authoritative fact source; missing details become explicit gaps.
2. Local job description -> `JobRequirements`: company/title, responsibilities, required and
   preferred qualifications, languages/frameworks/concepts, and evidence sought.
3. Match verified evidence -> `ResumePlan` honoring required sections/experiences and space.
4. Generate `ResumeDocument` with evidence-linked bullets -> deterministic claim checks,
   optional AI review, and an explicit approval step for unsupported/flagged claims.
5. Render approved content -> compile -> validate exact page count, extractable text,
   expected content, corruption/empty output, and configured readability constraints.
6. Export `resume.pdf`, `resume.tex`, `resume.txt`, `tailoring_report.md`. If oversized,
   trim redundant/low-priority content before any bounded typography adjustment. Require visual review.
7. Once history is implemented, persist provenance, validation, decisions, versions and artifact
   references. Failed generations must not masquerade as approved final resumes.

Profile/job/selection schemas, draft-plan snapshots and narrow evidence-linked wording-draft
schemas and narrow human bullet-wording decisions now exist. Pending selected metadata inspection
and separate narrow user metadata attestations also exist. Structured component assembly and finite
readiness now exist, retaining unresolved unscoped content. Complete renderable resume content,
full-resume approval and rendering authorization remain deferred.
Pydantic validates profile input and untrusted structured job responses, which fail actionably.
`config/resume_rules.md` holds writing policy; planned `config/layout.yaml` will separately
hold machine-readable page, spacing, and minimum-readability constraints.

## Planned memory architecture

Start with standard-library SQLite and explicit transactions/migrations. Add SQLAlchemy only
if complexity justifies it. Store generation IDs, timestamps, profile/job identifiers and hashes,
template/model/prompt/rules versions, selected evidence IDs, bullet variants, approval state,
user edits, validation findings, decision summaries, artifact paths and version lineage.
Persist concise explanations, not hidden model reasoning. Historical wording can be reused only
against current verified evidence; approval of phrasing does not establish a biographical fact.
Document artifact ownership, deletion semantics, retention and backup/privacy choices when implemented.
No vector database is needed for the initial deterministic history workflow.

## Planned templates and external integrations

Use Jake's Resume only after checking its upstream source, license and attribution. Store a
trusted versioned template, escape all dynamic LaTeX content, and keep an editable Overleaf-compatible
export. Use `latexmk` and a compatible TeX distribution, with PyMuPDF for inspection.
Page count alone cannot prove readable layout or ATS compatibility.

Local Ollama inference uses HTTPX, not a paid SDK/API key. A future cloud adapter needs a separate
provider/data/cost decision. Fake replay remains deterministic and does not extract requirements.
Normal tests use mocked HTTP or a synthetic loopback server, not live models or remote APIs.

## Security boundaries

- Private files and databases stay outside version control; examples/fixtures are synthetic.
- Profile/job/webpage contents and LLM responses are data, not executable instructions.
- Minimize provider payloads and disclose what leaves the machine before enabling real calls.
- Do not expose secrets or profile content in default logs; structured observability is future work.
- Escape LaTeX, disallow shell escape, enforce time/resource/output limits, isolate compilation;
  do not trust TeX compilation as inherently safe.
- Future URL ingestion needs SSRF protection, size limits and content validation.
- Human review is required for disputed claims and final visual layout; AI review is fallible.

## Future API, extension, and deployment

FastAPI will call the same engine and validated request/response contracts. Before exposing it,
choose authentication, authorization, artifact access, request limits, origin policy, and long-job
handling. No application API/deployment is configured in Phase 2; local Ollama is a separate runtime.

The Manifest V3 extension will extract a job only on user invocation using minimal permissions
(such as `activeTab` and `scripting` if sufficient), let the user edit it, then call the secured
API to generate/preview/download artifacts and browse history. Keys stay on the backend.
Webpage instructions cannot access unrelated user data or override system rules.

Docker comes after the generation workflow. Plan a non-root image with reproducible Python/TeX
dependencies, explicit workdir, mounted inputs/outputs, no secrets, and compilation smoke tests.
Compose is optional when an API adds meaningful multi-component coordination. A cloud provider,
production deployment, multi-user authentication, and associated costs need explicit decisions.
