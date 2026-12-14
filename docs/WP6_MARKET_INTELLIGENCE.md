# WP6 proposal · Market intelligence and research agents

A brand operator should be able to ask what the available evidence supports, inspect the source behind each material claim and decide which findings the Marketing Director may reuse. The first milestone uses a versioned, local corpus of invented brands, markets, competitors and aggregate cohorts. Fixture conclusions describe only that corpus.

This proposal builds on the [AI organization](AI_ARCHITECTURE.md), [execution ledger](WP4_DIRECTOR_LEDGER.md) and [Director application contract](WP5_DIRECTOR_APP.md). Implementation would begin after review of this proposal and verification of the merged WP5 interfaces. The existing six-node execution plan and its grants remain bound to their recorded policy and schema revisions. A new research capability requires a separately versioned registry, task graph, manifest and human authorization.

## Research questions and outputs

| Work product | Agent responsibility | Evidence the operator sees |
| --- | --- | --- |
| Brand intelligence brief | Compare approved positioning, offer, geography, voice and constraints with the current synthetic catalog. Distinguish approved facts from analyst hypotheses. | Each assertion links to the exact brand document revision and passage. Superseded positioning stays visible in history. |
| Competitor comparison | Compare invented peers on like-for-like offers, dates, markets, units and channels. | Each comparison cell cites its source. Incompatible units or periods leave a labelled gap. A missing price supplies no ranking. |
| Audience segments | Group synthetic aggregate cohorts by observed needs, purchase context and language preference. | Each segment lists inclusion and exclusion rules, the denominator, method, coverage and uncertainty. Missing counts stay unknown. No individual profiles or sensitive-trait inference enter the data model. |
| Market research brief | Summarize demand signals, seasonal patterns and constraints within a named geography and observation window. | Each finding states its population, period, method, limitations and competing explanations. One observation cannot establish a trend. |

The Director composes a research question with brand, market, period, locale, intended use and corpus revision. A typed work-product selection maps to an allowlisted, versioned capability graph at preview. The Market and Performance Analyst executes the frozen graph. Free-text questions, corpus excerpts and adapter output cannot add a capability or change dependencies after authorization. A synthesis step may combine their cited claims into a strategy hypothesis, retaining disagreements and gaps. The operator reviews the resulting dossier before any approved finding becomes input to a future proposal.

## Evidence model and review

| Record | Proposed fields and constraints |
| --- | --- |
| Source revision | Tenant, brand, opaque source ID and revision, source family, author or owner, type, market, language, observation interval, publication date, local ingestion time, rights label and canonical content digest. A corrected revision points to its predecessor. |
| Evidence reference | Scoped source revision and digest, stable passage or table-cell locator, excerpt, original units and observation window. A reference resolves against the pinned revision. |
| Claim | Stable claim ID, kind (observation, calculation or hypothesis), subject, scope, typed value and units, evidence references, method revision, quality assessment and limitations. A calculation names its inputs and rounding rule. |
| Dossier revision | Task, authorized research run, immutable research brief revision, optional scoped campaign proposal version, exact question, corpus manifest digest, adapter revision, locale, claims, gaps and generation timestamp from the fixture clock. |
| Review decision | Scoped human actor, dossier revision and digest, accepted claim IDs, decision time and rationale. A changed dossier needs a new decision. Reuse records the accepted revision on the consuming proposal. |

For example, synthetic source `catalog-a@2`, cell `spring/core/price`, may support “40 fixture currency units per pack.” A competitor entry quoted per kilogram remains incomparable until a cited conversion is available. An Arabic rendering may translate the unit label while preserving the quantity, unit, cell, digest and period. Both entries remain inspectable even if the comparison is inconclusive.

Assess source quality per claim. Record directness, independence, freshness relative to the question, coverage, method transparency and known bias. Two copies in one source family count as one line of evidence. A directly cited price can support a dated observation while providing weak evidence of current market positioning. Missing provenance yields “insufficient evidence.” Independent sources that disagree produce a “contested” claim with both references and a review prompt. Acceptance of a contested claim requires a nonblank resolution rationale linked to the competing evidence. The original evidence and assessment stay available.

## Localization and access

Keep canonical values, source excerpts and observation dates separate from translated interpretations. Each translation records source and target locale, translator or fixture revision, and the originating claim ID. Missing translations show the original language with an explicit fallback label. Present Arabic RTL and English LTR, isolate identifiers and units, and preserve source spelling alongside transliteration where useful. Geography, dialect, currency and audience assumptions come from explicit question or evidence fields.

Resolve the workspace and brand before loading manifests, sources, citations, reports or review decisions. Unknown and out-of-scope references share the same response. Render excerpts as inert escaped text. Treat an instruction embedded in a document as quoted evidence. A human grant binds the brief revision, frozen preview and immutable manifest before the research run can start. Dossier reads and citation navigation have no execution side effects. Append audit events for generation, rejection, acceptance and reuse without storing raw excerpts or grant secrets in event text.

## Delivery sequence and acceptance evidence

1. Codex proposes revisioned schemas, quality vocabulary, scoped reads and a deterministic fixture manifest. Claude reviews bilingual labels, comparison tables, missing-evidence states and citation navigation. Ahmed decides the quality and retention policy before any future non-fixture corpus is admitted.
2. Exercise the four work products on synthetic sources. Pin the manifest and fixture clock. Golden tests verify digest-stable outputs on replay, provenance for every material claim and exact unit conversions. Inject duplicated sources, stale dates, interrupted ingestion and contradictory values. A failed write publishes no partial dossier.
3. Connect a separately authorized research run to the local ledger. Test duplicate commands, restart, expiry and cancellation. Completed evidence remains traceable, retries produce one accepted revision, and historical runs retain their original graph and tariff. Estimated usage is recorded with zero actual spend.
4. Verify reviewer acceptance and subsequent reuse. A stale digest is refused, two brands with overlapping local source IDs remain isolated and a superseded claim cannot silently replace an accepted one. Browser checks cover Arabic and English citation drill-down, keyboard return to the referring claim, localized uncertainty, escaped mixed-direction excerpts and mobile comparison tables.
5. Obtain independent exact-head review of the eventual implementation and Ahmed's merge decision. A later external-research proposal would separately identify source rights, consent, retention, deletion, allowed destinations, rate limits and costs for authorization. This milestone uses local fixtures throughout.

## Owner decision record

Ahmed authorized the following WP6 design requirements. The schema, suggested durations and delivery sequence below are engineering proposals for independent review.

| Decision | Approved requirement |
| --- | --- |
| WP6-D01 · Pre-proposal research | Provide standalone, versioned, brand-scoped research briefs. Discovery may precede campaign strategy and proposal approval. Executing research requires a separate human authorization. |
| WP6-D02 · Evidence governance | Only accepted claims may support downstream strategies. Require documented human resolution for contested claims, revision tracking, freshness checks and reconfirmation. Regulated claims require appropriate primary-source substantiation. Support configurable category-specific freshness policies and structured market, language, dialect and register. |
| WP6-D03 · External research control | Every external source requires separate authorization from Ahmed covering licensing, privacy, retention, source permissions, usage limits and budget. Synthetic research must remain visibly and structurally identified through every consumer. |

WP6-01 is addressed by the standalone brief and grant. WP6-02 is addressed by the claim-level decision and reuse transaction. WP6-03 is addressed by the fixed capability graph sealed at preview. WP6-04 is addressed by the regional metadata, substantiation gates and cited fixed-scale conversions. [Independent review findings](https://github.com/ahmed-sorour/happiness-marketing/pull/13#issuecomment-7674063052)

## Schema contract for the synthetic milestone

All child references include tenant and brand as part of the foreign key. Immutable rows use an opaque ID, a revision and a canonical SHA-256 digest. Source, brief, dossier and decision corrections append a revision. The revision that a historical consumer cited remains resolvable.

| Record | Binding and write invariant |
| --- | --- |
| Research brief revision | Includes question, intended use, work products, market country/region, observation window, BCP-47 language tag, dialect and register, optional campaign proposal version and manifest revision. An operator can draft and authorize discovery before creating a campaign proposal. |
| Research preview and grant | The preview digest covers the exact brief, ordered nodes and edges, registry, scope, manifest, adapter, policy revisions, expiry and limits. A human actor grants that exact digest. A unique run per research grant and scoped command receipts support recovery. Campaign approval grants retain their existing schema. |
| Corpus manifest and source revision | A sorted manifest pins each admitted revision and digest, source family, rights label, freshness policy revision and validity interval. Corrections identify the superseded revision. Rights admission for this milestone accepts only synthetic fixtures. |
| Claim and evidence edge | A claim belongs to one immutable dossier revision. It cites the manifest source revision, passage locator, digest and evidence relationship. Record observation/calculation/hypothesis, evidence grade, disputed status, method, jurisdiction, compliance class, effective interval, sample size and denominator where applicable. Record null for unobserved counts. |
| Dossier decision and claim decision | Bind the exact dossier digest, reviewer, decision time and per-claim disposition. A composite key prevents accepting claims from another dossier. A contested acceptance needs the resolution rationale and evidence references. Reconfirmation appends a decision referencing the affected revisions. |
| Proposal evidence use | Each consuming proposal version pins the dossier revision, decision and explicitly accepted claim IDs. Validate eligibility and freeze the links in the same transaction as the proposal version. Later corrections affect future reuse eligibility and preserve past snapshots. |

**Review lifecycle.** A scoped operator drafts a brief, previews the frozen plan and grants that preview. Changed inputs require a new preview and human grant. A worker may claim eligible nodes under its system identity. A completed dossier enters claim review. A partial decision can approve a supported observation, reject a disputed price and leave an unsupported segment unresolved in the same revision. Only explicitly accepted, eligible claims enter the positive fact set used by strategy and creative. An unresolved, rejected or insufficient claim cannot become factual copy by inclusion in a dossier summary. A hypothesis remains labelled as a hypothesis. Expiry or source supersession marks affected accepted claims stale. New reuse requires human reconfirmation against current evidence and a revised claim or dossier when the cited substance changes.

**Regional and quantitative interpretation.** Record BCP-47 language/region separately from dialect (e.g. Gulf or Egyptian), market jurisdiction and register (formal, colloquial or mixed). A synthetic tax/accounting case uses formal Arabic with jurisdiction and effective date. A synthetic fitness case can use Gulf or Egyptian colloquial terms or bilingual search terms. Translations preserve qualifiers, disclaimers and primary citations. Tax/statutory, health/fitness and promotional-price claims require a matching primary citation, use-specific qualifiers and a substantiation decision before factual reuse. Currency uses integer minor units and an explicit currency code. Unit/FX conversions pin a cited rate or conversion factor, as-of date, direction, scale and rounding rule. Compare scaled integers or rationals. Missing or incomparable conversions produce a labelled gap.

## Freshness and provenance policy

Configure a versioned rule per evidence category and jurisdiction. The suggested fixture policy below is intended to make expiry boundaries testable. Ahmed retains the decision on any operational duration. Compute freshness from the relevant observation or verification time, using the earlier of policy expiry, offer end, legal effective end or source rights expiry when applicable. Missing or ambiguous validity blocks factual reuse until reviewed. Supersession marks a source stale immediately, even during its validity interval.

| Synthetic evidence category | Proposed default validity | Earlier invalidation |
| --- | --- | --- |
| Brand positioning and guidelines | 180 days from owner verification | An approved replacement brand revision |
| Competitor prices and offers | 7 days from observation | End of offer or corrected pack size |
| Aggregate audience and seasonal research | 90 days after observation window ends | Changed cohort definition, market or denominator |
| Regulated statutory, health and promotional assertions | 30 days from primary-source verification | Jurisdiction change, effective end or source correction |
| Currency normalization | As-of date for the specified comparison | Missing date, revised rate or unsupported currency |

Store `provenance_mode` on manifest, dossier, claim and downstream use. Synthetic origin propagates through translation, aggregation, acceptance and proposal reuse. A mixed-origin derivative retains its synthetic marker. Only the synthetic mode is admissible in milestone one. Future verified-corpus admission requires its own policy and authorization. Future live publishing and paid-media gates must reject synthetic material.

## Implementation sequence and acceptance matrix

Each row specifies a proposed independently testable increment after the WP5 integration gate. Codex owns service contracts and fixture tests. Claude owns the bilingual presentation and evidence navigation.

| Increment | Acceptance evidence |
| --- | --- |
| 1 · Storage and deterministic manifest | Create discovery briefs for two fixture brands with overlapping local identifiers and no campaign proposals. Cross-scope reads give identical 404s. Reject a cross-brand citation, invalid source rights or mutable snapshot replacement. Equivalent inputs produce the same canonical manifest digest. |
| 2 · Research preview, grant and execution | Preview has zero writes. Freeze graph and limits in the digest before grant. Concurrent same-key starts produce one run. A modified manifest or graph returns a conflict. Expiry, cancellation and late completion preserve settled evidence and usage. Injected failure rolls back the complete write. |
| 3 · Evidence validation | A calculation carries cited units/rate, scale and rounding. Missing conversion yields a gap. Syndicated copies share a source family. Regulated claims missing primary evidence cannot be accepted for strategy. Blank conflict resolution, changed jurisdiction and source correction each have distinct fixtures. |
| 4 · Human acceptance and reuse | Accept one claim, reject another and leave a third pending. Only the accepted eligible claim appears in strategy context. Reuse of an expired or superseded claim fails until reconfirmed. Recheck eligibility atomically during proposal snapshot creation and verify the old proposal remains reproducible. |
| 5 · Localization and provenance | Changing display language preserves canonical values, locators and digests. Arabic/English views expose the dialect, register, uncertainty, citation and synthetic marker. A translated synthetic claim retains its origin after review and reuse. Keyboard and mobile checks cover citation drill-down and return. |
| 6 · Independent review | Record exact implementation head, replay evidence, source-isolation tests, cost of zero and remaining gaps. Any later external corpus proposal needs source-specific owner authorization before admission. |

### WP6-D04 · Application representations

Ahmed approved named server-rendered research pages with Arabic RTL and English LTR and a preserved JSON API. Scoped listing and revision history support recovery without browser history. A new brief revision validates dialect against language, observation dates against the pinned fixture evaluation date, and source references against the current source revision. Historical previews keep their original citations. Frontend wiring follows agreement between Claude and Codex on named slots, escaped retained values and generic not-found behavior. [Frontend contract](FRONTEND_CONTRACTS.md)

Ahmed approved WP6-D05 and WP6-D06 in [the owner record](https://github.com/ahmed-sorour/happiness-marketing/pull/18#issuecomment-7695882722). Research brief revisions seal structured dialect and intended-use keys with bounded custom values. Existing revisions remain immutable. The scoped vocabulary catalog and compatibility rules are specified in [the frontend contract](FRONTEND_CONTRACTS.md). Draft #18 remains the approved design reference alongside #11. Live templates and mandatory pinned live browser checks ship in separate implementation scopes.
