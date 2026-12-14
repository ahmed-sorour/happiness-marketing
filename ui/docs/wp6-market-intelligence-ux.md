# WP6 Market Intelligence: UX, prototype and Increment 1 bindings (owner: Claude)

**Status: synthetic prototype for review. Nothing is wired.**

| | |
| --- | --- |
| Contract | `docs/WP6_MARKET_INTELLIGENCE.md` (merged in #13 at `f30b6c5`), owner decisions WP6-D01 to D03 |
| Increment 1 (Codex) | Draft #17 (`backend/wp6-research-preview` at `b288930`, approved by Codex and Antigravity) and its `docs/WP6_DISCOVERY_HTTP.md` |
| Prototype | `ui/prototype/wp6/` (static; no server, no network). `#/payload` renders responses captured from `b288930` (`contract-b288930.js`) |
| Checks | `ui/tools/check_wp6.cjs` |

This branch changes no backend, storage, HTTP, CI or contract file.

Every value in the prototype is invented: sources, brands, prices, counts, dates and digests. Every page carries the non-dismissable synthetic banner and the `synthetic · research-fixture-v1` chip. Every claim and source shows its own synthetic marker. Screens beyond Increment 1 are labelled "prototype only" on the page and in the navigation. They are not active functionality.

## 1. Information architecture

The workspace sits under one brand, chosen in the side navigation. Switching brand resets the view. IDs never cross brands: an ID from another brand reads exactly like an unknown ID.

| Group | Route (prototype hash) | Stage | Purpose |
| --- | --- | --- | --- |
| Research | `#/` overview | Inc 1 + prototype cards | Briefs, manifest, dossier progress, freshness alerts, increment map |
| | `#/briefs`, `#/briefs/new`, `#/brief/:id` | **Inc 1** | Brief list, creation form, revision detail, pinned evidence, read-only plan preview |
| | `#/sources`, `#/source/:id/:rev` | **Inc 1** | Manifest, source revisions, freshness, inert excerpts, "cited by" |
| Dossier | `#/wp/brand`, `#/wp/competitors`, `#/wp/audience`, `#/wp/market` | Prototype (Inc 3–5) | The four work products as claim cards; comparison and segment tables |
| | `#/claim/:id[/:ref]` | Prototype (Inc 3–5) | Claim inspection: evidence edges, quality factors, limits, translation |
| Governance | `#/review` | Prototype (Inc 4) | Per-claim disposition, contested rationale, stale-digest refusal, receipt and fact set |
| | `#/freshness` | Prototype (Inc 4) | Expiry, supersession, reconfirmation or revision |
| Prototype | `#/states` | — | Gallery of every empty, error and evidence state |

On the brief detail page, the "Authorize research" panel is an Increment 2 prototype. Its button is disabled and labelled as inactive.

## 2. Vocabulary shown to people

All labels exist in Arabic and English (`i18n.js`; the parity check fails if a key is missing in either language). Chips always pair a glyph with text, so meaning never depends on colour.

| Axis | Values | Notes |
| --- | --- | --- |
| Claim kind | observation, calculation, hypothesis | A hypothesis keeps its label in the fact set and in reuse. |
| Claim status | supported, contested, insufficient, gap | *Contested*: independent sources disagree. *Insufficient*: missing provenance, count or method, or a single observation. *Gap*: a calculation lacks a cited conversion. |
| Evidence grade | high, moderate, low, insufficient | Roadmap WP6-E4. Shown next to six quality factors: directness, independence, freshness, coverage, method and known bias. |
| Freshness | fresh, expiring (≤ 3 days), stale, validity not set, superseded, reconfirmed | Computed from the category policy. Supersession makes a source stale at once. |
| Disposition | pending, accepted, rejected | Contested acceptance needs a written rationale. Blocked claims cannot be accepted, and the reason is shown. |
| Provenance | synthetic | Shown on every claim, source, preview and receipt. |

Two copies of a source in one family count as **one line of evidence**. The claim page says so, and the source list shows the copy relation.

### Uncertainty and limits

- Unknown values stay unknown. A count the source never observed renders as "Not observed", never as 0. Segment sizes show numerator, denominator and margin only when the source gives them.
- When sources disagree on a value, the comparison table puts both readings in the cell, marks it contested and refuses to rank.
- A hypothesis is never phrased as a fact.
- Currency is shown as an integer minor-unit value with its code, using Latin digits in both languages.

### Mixed-direction and untrusted text

- Excerpts render inside `<blockquote lang dir="auto">` as inert text. The fixture includes a passage with an embedded instruction; it is shown as quoted evidence, with a note that it is not executed and does not change the source's classification.
- When no translation exists, the claim shows the original text, marked with its language, plus a "Translation not available" label. A translation shows who translated it.

## 3. Increment 1 binding proposal (for Codex, against Draft #17)

The prototype now follows #17's shape where the two differ. The items below are what the screens need. **R** items ask for something new. **C** items confirm a choice. Nothing here blocks #17's storage or preview tests.

### 3.1 Screens and what they read

| Screen | #17 route | Fields used |
| --- | --- | --- |
| Brief form | POST `/brands/{b}/research/briefs/{id}` with `expected_revision=0` | `question`, `intended_use`, `products`, `market`, `language`, `dialect`, `register`, `observed_from`, `observed_to`, `sources[{source_id, revision}]`; receipt `brief_id`, `revision`, `digest`, `manifest_digest` |
| Source picker (in the form) | GET `/catalog` | `products`, `sources[].source_id`, `revision`, `family`, `category`, `valid_until_exclusive`, `predecessor`, `citation_url` |
| Brief detail + read-only preview | GET `/briefs/{id}/revisions/{n}/preview` | `plan.brief.*`, `brief_digest`, `manifest_digest`, `sources[]`, `graph[].node/capability/parents/actor_role`, `registry_revision`, `adapter_revision`, `limits.max_nodes/max_tokens/ttl_seconds/actual_spend_microusd`, `requires_human_authorization`, `provenance_mode` |
| Source detail | GET `/sources/{id}/revisions/{n}` | `owner`, `family`, `category`, `market`, `language`, `observed_from/to`, `published_on`, `ingested_at`, `locator`, `excerpt`, `value{coefficient, exponent, unit}`, `rights`, `digest`, `freshness_policy{revision, validity_days, basis, jurisdiction}`, `valid_until_exclusive`, `predecessor` |

### 3.2 Confirmations (prototype already aligned)

| # | Item |
| --- | --- |
| C1 | **Brief ID is chosen by the client.** The form has a *Brief ID* field, prefilled with a suggestion and validated as `[a-z][a-z0-9-]{0,47}`. An ID already used in the brand is refused in the form before submitting. |
| C2 | **The brief pins its own evidence.** The form lists the current source revisions as checkboxes, all selected by default. Clearing them all is allowed and records an **explicit evidence gap**. The detail page then shows a warning instead of the evidence table. Superseded revisions are not offered. |
| C3 | **The preview is read-only and belongs to Increment 1.** It shows the digests, the registry and adapter revisions, the ordered nodes with capability keys, the limits, `$0` actual spend, provenance, and "requires separate human authorization". Only authorization is labelled Increment 2. |
| C4 | **Validity end is exclusive.** Columns read "Expires on" and show `valid_until_exclusive`; a source is stale on that date. An offer end is treated as its last valid day, so it expires the day after. |
| C5 | **Fixed-point values.** The UI renders `coefficient × 10^exponent` with the unit as given (4000, −2 → `40.00`), with Latin digits and no float arithmetic. |
| C6 | **Excerpts are inert** and link only the server-provided `citation_url`. |
| C7 | **One 404 for unknown and cross-brand IDs.** The not-found page says the same for both. The check compares their full text. |

### 3.3 Requests

| # | Request | Why |
| --- | --- | --- |
| R1 | **Brief list:** GET `/briefs` returning each brief's latest `revision`, `question`, `market`, `language`, `register`, `observed_to` and save time; and GET `/briefs/{id}` returning its revision history (`revision`, `digest`, save time). | The brief list, the revision timeline and the overview count need them. Today only a known `(id, revision)` can be read. Without the list, the UI cannot check an ID collision before POST. |
| R2 | **Machine-readable refusal reasons.** On 400/403/409, return the existing `Refusal` code (and the field where one applies), e.g. `{"error":"invalid_language","field":"language"}`. | `error_page(status)` currently drops the code. The form needs it to mark the right field and link it from the error summary. A 409 needs it to tell "brief changed" (`revision_conflict`) apart from other conflicts. |
| R3 | **Localizable `intended_use` and `dialect`.** Either enumerated keys (`pre_proposal` / `discovery` / `proposal_support`; `egyptian` / `gulf` / `levantine` / `msa` / `none`), or confirmation that both stay free text. | Keys can be shown in both languages; free text is shown as typed (`dir="auto"`). The prototype uses keys. Ahmed's call (WP6-D02 asks for structured dialect). |
| R4 | **Optional `region`** (e.g. "Greater Cairo") **and optional `proposal`** (`proposal_id` and version). | The contract lists "market country/region" and the optional campaign proposal version (WP6-D01). Both are in the prototype form and are absent from `BRIEF_FIELDS`. |
| R5 | **Language/dialect consistency and window end ≤ fixture clock.** Refuse an Arabic dialect on a non-Arabic language tag, and refuse `observed_to` later than the fixture clock. | The prototype refuses both client-side. The server should be the authority. |
| R6 | **Freshness categories.** #17 seeds `positioning` / `offer` / `audience` / `market`. The contract table also has *regulated* (30 days from primary verification, with `primary` and `jurisdiction`) and *currency* (as-of date). Please add them, or confirm they are deferred to Increment 3. | The prototype shows both categories (the regulated health claim and the currency comparison gap). |
| R7 | **Labels.** Server-rendered pages should take labels from `ui/labels.json` keys, the same way WP3 and WP5 do. I will add the `wp6.*` keys from `i18n.js` when the routes have HTML views. | Keeps one source of strings. |
| R8 | **HTML or JSON.** #17 responds with JSON. Choose one: (a) server-rendered `research_*` templates with named slots, matching the WP3/WP5 pattern (proposed: `research_briefs`, `research_brief_form`, `research_brief`, `research_source`, `research_notice` for 400/403/409/503); or (b) the UI renders the JSON client-side. | I recommend (a): no client JavaScript is needed, and the escaping and label binding are already proven there. Ahmed decides. |

### 3.4 Verified against `b288930`

I ran the approved head unchanged on a local loopback server (fresh database, `--lang ar` and `--lang en`), saved briefs over HTTP and captured the JSON into `ui/prototype/wp6/contract-b288930.js`. The prototype's `#/payload` views render those responses with the bindings above, and `check_wp6.cjs` asserts them.

| # | Observation | UI handling |
| --- | --- | --- |
| V1 | Catalog, citation and preview fields are as in §3.1. `citation_url` is brand-scoped; `predecessor` links revisions. | Bound as listed. A revision is shown as superseded when the catalog holds a higher revision of the same `source_id`. |
| V2 | Arabic, mixed-direction and markup text (`«Pack 6» <b>x</b>`) round-trips unchanged in `question`, `intended_use` and `dialect`. | Escaped once, inside `<bdi dir="auto">`. Excerpts in `<blockquote lang="{language}" dir="auto">`. |
| V3 | `sources: []` saves and previews with `sources: []`. | Explicit evidence gap alert; no evidence table. |
| V4 | Fixed-point values (`4000`, `-2`). | `40.00` plus `unit` by string arithmetic. |
| V5 | **Errors are always HTML** (`error_page`), including with `Accept: application/json`, and carry no refusal code. | See blockers B2 and B3. |
| V6 | Error headings are Arabic constants even with `--lang en`, inside `<html lang="en" dir="ltr">`. This predates #17 and applies to all generic errors. | Needs localized error headings or a `lang` on the heading (WCAG 3.1.2). Folded into PR17-03. |
| V7 | No evaluation date is returned with catalog or preview. | Without one, the UI can show the expiry date and the policy, but cannot honestly label a source fresh or stale. The prototype uses a visible fixed date. Request R9 below. |
| V8 | A superseded revision (`catalog@1`) can be pinned into a new brief. The English tag with a dialect, and an observation end after the fixture date, are accepted. | The form does not offer superseded revisions and checks the rest client-side. Server-side rules are requested in R5 (non-blocking). |

**R9.** Add an evaluation date (`evaluated_at`, the fixture clock in this milestone) to the catalog and preview responses, or a per-source `freshness_state`. Needed before the UI shows fresh, expiring or stale for Increment 1 sources.

### 3.5 Integration blockers (for UI wiring, not for merging #17)

| # | Blocker | Tracks |
| --- | --- | --- |
| B1 | No brief or revision listing: saved briefs cannot be reopened without knowing `(brief_id, revision)`. | PR17-01 / R1 |
| B2 | Error responses carry no reason code or field and ignore `Accept: application/json`, so the form cannot mark fields or tell a revision conflict apart. | PR17-03 / R2 |
| B3 | HTML views or JSON client: the error format and the label binding follow from this choice. | R8 (Ahmed) |

R3–R7 and R9 are needed for full bilingual polish but do not block wiring.

### 3.6 Outcome states (drawn in `#/states` and the brief form)

| Server outcome | UI |
| --- | --- |
| 400 + reason | Field error and summary; input kept (`#form-summary`, field-level `aria-invalid`). |
| 403 `rights_denied` | "Save refused" (states gallery). Copy specific to rights is to follow once R2 exposes the code. |
| 404 | The identical not-found page. |
| 409 `revision_conflict` | "The brief changed since you opened it": reopen the current revision and reapply. Nothing is saved. |
| 503 `workspace_unavailable` | "Workspace unavailable": nothing is saved; retry later. |
| Identical retry | Not drawn: #17 returns the original receipt, so the UI shows the saved brief as normal. |

## 4. Future-stage screens (prototype only)

These are drawn on fixtures to fix the interaction design early. None of them calls anything.

- **Increment 2: authorization.** A disabled button on the brief. It explains that the grant binds the exact preview digest and that any change needs a new preview and grant.
- **Increments 3 and 5: dossier and work products.**
  - *Brand:* claims and a positioning history.
  - *Competitors:* a comparison table with a contested cell and a refusal to rank.
  - *Audience:* segments, with unknown values kept unknown.
  - *Market:* findings, with competing explanations.
  - Every claim links to its evidence. Drill-down goes claim → cited passage (focus on the passage) → back to the same reference (focus restored).
- **Increment 4: review and reuse.**
  - Per-claim dispositions. Accept is disabled with a reason when a claim is blocked (gap, insufficient, regulated without a primary source, stale, superseded, validity not set).
  - Contested acceptance needs a rationale.
  - A stale dossier digest is refused, and the newer revision can be reloaded.
  - The receipt shows counts, a dispositions table and the **fact set**: accepted *and* eligible claims only, with the hypothesis labelled.
  - Freshness view:
    - reconfirmation needs an attestation in a dialog;
    - a correction that changes substance asks for a revised claim instead of reconfirmation.

## 5. Scenarios (prototype controls)

| Scenario | Clock | Shows |
| --- | --- | --- |
| Discovery | 2026-03-15 | Briefs and sources only; dossier views say "no dossier". |
| Review | 2026-03-15 | Dossier d-7 awaiting review. |
| Decided | 2026-03-20 | Decision dd-3. The competitor price is now stale and drops out of the fact set. |
| Corrected | 2026-03-20 | `catalog-a@3` supersedes `@2`. The changed price needs a revised claim; the unchanged positioning claim can be reconfirmed. |
| Stale digest | 2026-03-15 | Submitting the review is refused until the newer dossier revision is reloaded. |

The second brand, *Dar Al Mizan*, has formal Arabic for a Saudi VAT question with a primary circular, jurisdiction and effective date. It also reuses a local source ID (`catalog-a`) to test brand isolation.

## 6. Accessibility and responsive behaviour

- **Direction and language:** `lang` and `dir` are set on `<html>`. Codes, IDs and dates are wrapped LTR inside RTL text, and digits are Latin in both languages.
- **Structure:** one `h1` per page, focused on route change. Headings are not repeated. A skip link is provided.
- **Wide tables:** they sit in labelled, focusable scroll regions on desktop. Below 640 px they stack, and every cell carries its column name.
- **Forms:** each has an error summary that receives focus and links to its fields. Fields use `aria-describedby` for hint and error, and `aria-invalid` when wrong. Required markers are visual, and the requirement is also stated in the legend or label.
- **Dialog:** reconfirmation uses a native `<dialog>` with a required attestation. It opens on Cancel.
- **Navigation:** the mobile navigation toggle has `aria-expanded`, and Escape closes the menu and returns focus to the toggle.

## 7. Evidence

Run the checks:

```
python3 -m http.server 8766 --directory ui &
node ui/tools/check_wp6.cjs http://127.0.0.1:8766 /tmp/wp6-shots path/to/axe-core/axe.min.js
```

The check needs `playwright`. The axe argument is optional (`npm i axe-core`).

**Result on this branch:** 6371 passed, 0 failed. The run covers:
- string parity;
- 27 views (including the six `#/payload` views of captured #17 responses) × 5 scenarios × Arabic/English × desktop 1280 / phone 390. For each: no console errors, no external requests, one `h1`, correct `lang`/`dir`, banner and synthetic chip, no horizontal overflow, no unresolved placeholders, a synthetic marker on every claim and a stage label on every screen beyond Increment 1;
- the evidence rules above;
- keyboard flows: the brief form (including ID collision, non-slug ID and evidence gap), citation drill-down and return, contested rationale, stale digest, the reconfirm dialog, corrected supersession and the mobile menu;
- axe-core 4.14.1 (WCAG 2.2 A/AA) on every view and on the error, dialog and receipt states: 0 violations.

Screenshots (2×) are in `screens/wp6-*.png`.

**Gaps:**
- Not tested with a screen reader (NVDA, VoiceOver).
- No real Increment 1 responses: #17 is still a draft, so nothing is wired.
- CI does not run `check_wp6` (CI is Codex's).
- The fixture digests are a stand-in hash, not SHA-256.
