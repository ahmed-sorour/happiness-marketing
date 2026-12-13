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

The Director composes a research question with brand, market, period, locale, intended use and corpus revision. The Market and Performance Analyst routes it to the relevant capabilities above. A synthesis step may combine their cited claims into a strategy hypothesis, retaining disagreements and gaps. The operator reviews the resulting dossier before any approved finding becomes input to a future proposal.

## Evidence model and review

| Record | Proposed fields and constraints |
| --- | --- |
| Source revision | Tenant, brand, opaque source ID and revision, source family, author or owner, type, market, language, observation interval, publication date, local ingestion time, rights label and canonical content digest. A corrected revision points to its predecessor. |
| Evidence reference | Scoped source revision and digest, stable passage or table-cell locator, excerpt, original units and observation window. A reference resolves against the pinned revision. |
| Claim | Stable claim ID, kind (observation, calculation or hypothesis), subject, scope, typed value and units, evidence references, method revision, quality assessment and limitations. A calculation names its inputs and rounding rule. |
| Dossier revision | Task, authorized run, approved proposal version, exact question, corpus manifest digest, adapter revision, locale, claims, gaps and generation timestamp from the fixture clock. |
| Review decision | Scoped human actor, dossier revision and digest, accepted claim IDs, decision time and rationale. A changed dossier needs a new decision. Reuse records the accepted revision on the consuming proposal. |

For example, synthetic source `catalog-a@2`, cell `spring/core/price`, may support “40 fixture currency units per pack.” A competitor entry quoted per kilogram remains incomparable until a cited conversion is available. An Arabic rendering may translate the unit label while preserving the quantity, unit, cell, digest and period. Both entries remain inspectable even if the comparison is inconclusive.

Assess source quality per claim. Record directness, independence, freshness relative to the question, coverage, method transparency and known bias. Two copies in one source family count as one line of evidence. A directly cited price can support a dated observation while providing weak evidence of current market positioning. Missing provenance yields “insufficient evidence.” Independent sources that disagree produce a “contested” claim with both references and a review prompt. A reviewer may document a resolution and its reasoning. The original evidence and assessment stay available.

## Localization and access

Keep canonical values, source excerpts and observation dates separate from translated interpretations. Each translation records source and target locale, translator or fixture revision, and the originating claim ID. Missing translations show the original language with an explicit fallback label. Present Arabic RTL and English LTR, isolate identifiers and units, and preserve source spelling alongside transliteration where useful. Geography, dialect, currency and audience assumptions come from explicit question or evidence fields.

Resolve the workspace and brand before loading manifests, sources, citations, reports or review decisions. Unknown and out-of-scope references share the same response. Render excerpts as inert escaped text. Treat an instruction embedded in a document as quoted evidence. Only a human authorization bound to the exact approved run and immutable manifest can initiate work. Dossier reads and citation navigation have no execution side effects. Append audit events for generation, rejection, acceptance and reuse without storing raw excerpts or grant secrets in event text.

## Delivery sequence and acceptance evidence

1. Codex proposes revisioned schemas, quality vocabulary, scoped reads and a deterministic fixture manifest. Claude reviews bilingual labels, comparison tables, missing-evidence states and citation navigation. Ahmed decides the quality and retention policy before any future non-fixture corpus is admitted.
2. Exercise the four work products on synthetic sources. Pin the manifest and fixture clock. Golden tests verify digest-stable outputs on replay, provenance for every material claim and exact unit conversions. Inject duplicated sources, stale dates, interrupted ingestion and contradictory values. A failed write publishes no partial dossier.
3. Connect a separately authorized research run to the local ledger. Test duplicate commands, restart, expiry and cancellation. Completed evidence remains traceable, retries produce one accepted revision, and historical runs retain their original graph and tariff. Estimated usage is recorded with zero actual spend.
4. Verify reviewer acceptance and subsequent reuse. A stale digest is refused, two brands with overlapping local source IDs remain isolated and a superseded claim cannot silently replace an accepted one. Browser checks cover Arabic and English citation drill-down, keyboard return to the referring claim, localized uncertainty, escaped mixed-direction excerpts and mobile comparison tables.
5. Obtain independent exact-head review of the eventual implementation and Ahmed's merge decision. A later external-research proposal would separately identify source rights, consent, retention, deletion, allowed destinations, rate limits and costs for authorization. This milestone uses local fixtures throughout.
