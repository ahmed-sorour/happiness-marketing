# Delivery roadmap

| Milestone | Accountable owner and deliverable | Exit evidence |
| --- | --- | --- |
| Foundation and A1–A7 | Codex owns tenant storage, local HTTP and CI. Claude owns the brand workspace and its RTL templates. | Merged foundation and UI with isolation, escaped-input and identical-404 checks. |
| WP3 proposal review | Codex owns the merged proposal lifecycle and frontend bindings. Claude owns final template wiring in #6. Codex owns the separately reviewed CI patch in #9. | Pin frontend merge SHA, rerun wired fixture, live HTTP, browser and accessibility suites on the integrated tree. |
| WP4 deterministic execution | Codex owns local Director and ledger. Gemini reviews implementation against the approved architecture. Ahmed authorizes merges. | Obtain the implementation verdict for the live #8 SHA, address blockers, then verify authorized merge and push CI. |
| WP5 Director application | Codex owns request policy, scoped presenters, worker entry point and contract tests. Claude owns the Director screens, labels, RTL behavior and synthetic frontend fixtures. | Agree bindings, pin merged prerequisites, demonstrate preview → grant → start → inspect, including denied, replayed, expired, failed and cancelled scenarios. Obtain exact-head independent review and Ahmed's decision. |
| Future provider-neutral sandbox | Codex owns the adapter contract and offline conformance harness. Ahmed owns any later decision on provider, identity, data handling, retention, credentials and cost envelope. | Complete offline fault and receipt tests first. Submit a separate sandbox proposal and receive explicit authorization before provisioning or running a provider. |

For current SHAs and review evidence see [project status](PROJECT_STATUS.md). The [WP5 contract](WP5_DIRECTOR_APP.md) defines the application slice and sandbox prerequisites. UI merge order, dates and provider choice remain subject to the recorded gates.
