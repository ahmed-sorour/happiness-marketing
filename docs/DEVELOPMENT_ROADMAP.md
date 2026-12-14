# Delivery roadmap

| Milestone | Accountable owner and deliverable | Exit evidence |
| --- | --- | --- |
| Foundation and A1–A7 | Codex owns tenant storage, local HTTP and CI. Claude owns the brand workspace and its RTL templates. | Merged foundation and UI with isolation, escaped-input and identical-404 checks. |
| WP3 proposal review | Codex owns the merged proposal lifecycle and frontend bindings. Claude owns final template wiring in #6. Codex owns the separately reviewed CI patch in #9. | Frontend merged. Review #9’s fixture, live HTTP, browser and accessibility checks against current main. |
| WP4 deterministic execution | Codex owns local Director and ledger. Gemini reviews implementation against the approved architecture. Ahmed authorizes merges. | Independent scoped approval, merge and successful main push CI recorded in project status. |
| WP5 Director application | Codex owns request policy, scoped presenters, worker entry point and contract tests. Claude owns the Director screens, labels, RTL behavior and synthetic frontend fixtures. | Agree bindings, pin merged prerequisites, demonstrate preview → grant → start → inspect, including denied, replayed, expired, failed and cancelled scenarios. Obtain exact-head independent review and Ahmed's decision. |
| Future provider-neutral sandbox | Codex owns the adapter contract and offline conformance harness. Ahmed owns any later decision on provider, identity, data handling, retention, credentials and cost envelope. | Complete offline fault and receipt tests first. Submit a separate sandbox proposal and receive explicit authorization before provisioning or running a provider. |

For current SHAs and review evidence see [project status](PROJECT_STATUS.md). The [WP5 contract](WP5_DIRECTOR_APP.md) defines the application slice and sandbox prerequisites. UI merge order, dates and provider choice remain subject to the recorded gates.

## WP6 and subsequent research capabilities

WP6-D01–D03 authorize design requirements for independent pre-proposal research, evidence governance and external source control. The first proposed delivery uses deterministic synthetic fixtures. The entries below are **future capability proposals**. Their data sources, schema details and any activation require separate review. [Owner decisions and WP6 acceptance matrix](WP6_MARKET_INTELLIGENCE.md)

| ID | Capability | Proposed delivery gate |
| --- | --- | --- |
| WP6-E1 | First-party performance feedback into research | Version aggregate performance, attribution windows and KPI definitions as cited sources. Validate fixture conversion/CPA comparisons and tenant isolation before proposing a live source. |
| WP6-E2 | Competitive creative and channel intelligence | Compare dated hooks, formats, offer cadence and seasonal cost pressure by market. Validate synthetic channel examples and rights coverage before any ad-library ingestion proposal. |
| WP6-E3 | Brand knowledge ingestion | Isolate parsing and indexing by tenant/brand. Test deterministic passage addressing, redaction, limits and rejected files with synthetic documents before proposing uploads. |
| WP6-E4 | Machine-enforceable grades and hypothesis handling | Encode high, moderate, low and insufficient grades plus denominator and sample size. Reject unsupported assertions and prevent hypotheses from entering factual creative claims. |
| WP6-E5 | Source rights and erasure | Define rights allowlists, permitted uses, jurisdictional retention, revocation and erasure tombstones. Verify that removed content becomes inaccessible while minimal lawful history remains verifiable. External rights and usage budgets require Ahmed’s authorization. |
| WP6-E6 | Persistent provenance marker | Propagate synthetic origin through research, translations, proposal revisions and downstream derivatives. Require a live execution gate to reject any synthetic dependency even when the surrounding corpus is verified. |
