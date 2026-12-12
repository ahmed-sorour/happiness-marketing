# Design Decision Log

| ID | Date | Decision | Rationale | Status |
|---|---|---|---|---|
| D-001 | 2026-12-12 | Frontend is server-rendered HTML + plain CSS + optional vanilla JS; no framework, no build step. | Contract v1 already fixed Python 3.12 stdlib + SQLite + server-rendered Arabic HTML. Adding a JS framework would be a framework decision requiring Codex agreement. Progressive enhancement keeps every core action working without JS. | Adopted (revisit with Codex if a richer client is needed for Creative Studio / Calendar) |
| D-002 | 2026-12-12 | All work stays in `ui/`. Shared-interface needs are written as requests in `integration.md`, not code. | Contract ownership: Claude owns `ui/` only. | Adopted |
| D-003 | 2026-12-12 | RTL-first; CSS logical properties only. Arabic is the default `lang`. | Contract UI is Arabic; both pilots are Arabic-first. Logical properties make LTR free. | Adopted |
| D-004 | 2026-12-12 | Western (Latin) digits in both languages; currency as ISO code. | Consistent with ad-platform exports and mixed-language business use. | **Open — needs PO confirmation** |
| D-005 | 2026-12-12 | Neutral working identity ("مساحة التسويق / Marketing Workspace", indigo accent, ✦ mark) defined only in tokens. | Final name and identity not approved; must be independent of the Accounting SaaS. Swap = token change. | Adopted (placeholder) |
| D-006 | 2026-12-12 | Approve button always names the version ("Approve version 2"); confirmation restates version and lists the tasks that will be created. | Contract approves a specific version and creates tasks in the same transaction; the human must know both before committing. | Adopted |
| D-007 | 2026-12-12 | Request changes requires a reason; validation on submit, not a disabled button. | Contract requires a reason; disabled buttons don't explain themselves. | Adopted |
| D-008 | 2026-12-12 | Approval is unavailable while a revision is open, with an inline explanation. | Contract: after changes_requested a new version must be resubmitted before approval. | Adopted |
| D-009 | 2026-12-12 | Three provenance types (Actual / Estimate / Recommendation) distinguished by label + border style + icon, never colour alone; never summed together. | Mandate: clear separation between actual results, estimates and recommendations. | Adopted |
| D-010 | 2026-12-12 | Non-dismissable banner whenever data is synthetic or local-dev. | Mandate: do not represent mock data as live results. | Adopted |
| D-011 | 2026-12-12 | Side nav is ordered by lifecycle (Understand → Plan → Produce → Run → Measure → Operate); unbuilt modules are shown as "Planned", not hidden. | Teaches the product model and sets expectations; no dead links. | Adopted |
| D-012 | 2026-12-12 | Decision panel is a sticky aside on desktop and a sticky bottom bar on mobile. | The decision must be reachable without scrolling back, on any device. | Adopted |
| D-013 | 2026-12-12 | Brand business model shown everywhere the brand is named. | Pilots differ (orders vs leads); avoids wrong-brand mistakes for agencies. Needs `Brand.business_model` (integration R5). | Adopted in prototype; pending contract |
