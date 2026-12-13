# WP5 · Marketing Director workspace — UX design and frontend bindings

**Status.** Design and synthetic prototype only. Nothing here is wired to the server, adds a route, or calls a provider. Owner: Claude (`ui/`). Contract owner: Codex. Decisions: Ahmed.

**References.**
- WP4 architecture: [`docs/WP4_DIRECTOR_LEDGER.md`](../../docs/WP4_DIRECTOR_LEDGER.md).
- WP4 application service `director.py`, merged in main `22e83f2` (PR #8 head `863d53d`).
- Proposed WP5 contract: Draft #10 at `9731ae0` (`docs/WP5_DIRECTOR_APP.md`). Section 4 below lists the binding findings for it.

**Prototype.** `ui/prototype/wp5/` runs in the browser with no server. Its fixture simulator (`fixtures.js`) reproduces the `director.py` semantics:
- claim order is the lowest node key;
- retry backoff is 2^(generation−1) s;
- the reservation is tokens(content) + 128;
- the estimate in micro-USD is ⌈(in×100000 + out×200000)/10⁶⌉;
- unknown usage on abandoned attempts charges the full reservation;
- skipping is transitive;
- the operation and reason codes are as listed in §3.

`inspect()` returns the PR #8 shape. Every screen carries the synthetic banner, the `fixture-v1` chip and the "fabricated, not published" note.

```bash
python3 -m http.server -d ui 8766
```
Open `http://localhost:8766/prototype/wp5/?s=retrying&lang=ar#/run`. Scenarios: `preview authorized running retrying succeeded partial cancelled expired stale budget`. Language: `ar` (default, RTL) or `en`.

## 1. Principles

1. **Arabic first.** Layouts use logical properties. Identifiers, digests, codes and timestamps are LTR-isolated (`<bdi>`, `dir=ltr`, `<time>`). Artifact text uses `dir=auto`. Digits stay Latin pending D-004.
2. **Synthetic is unmistakable.** The page banner, the topbar chip, and a note on every data view always show. Actual spend is always shown as `$0`, next to the estimate and never merged with it.
3. **Humans authorize, the worker executes.** The Director reviews a fixed plan, authorizes exactly that plan once, and starts it. The page never drives execution. The prototype's "advance one step" control stands in for the local worker and sits in a clearly labelled prototype panel.
4. **Retry is not rerun.** Automatic retries show the attempt count, the limit and the next eligible time. A failed or cancelled run stays terminal. Running again means a new plan and a new authorization.
5. **Unknown is not zero.** Unreported usage shows as "Unknown" / «غير معروف». The estimate is then labelled "Partial estimate" / «تقدير جزئي».
6. **State is never colour alone.** Every state chip has a glyph and a text label. Every graph has a table alternative.

## 2. The ten areas

| # | Area | Prototype view | #10 view or binding | Notes |
|---|---|---|---|---|
| 1 | Agent registry and capabilities | `#/agents` | — (not in #10) | Eight roles: the Director coordinates, six execute, and Media Buying is reserved with no capability. Pinned versions are shown. See F9. |
| 2 | Execution plan preview | `#/plan` | `director_plan` | Scope, six ordered steps (role, capability, schema, dependencies, WP3 task), the limits, and the ceiling input. Cost: expected and upper bound (both estimates) plus actual `$0`. |
| 3 | Human authorization | `#/plan` aside → `#/grant` | `authorize_form` → `director_grant` | Lists what is allowed and what is not, then a required confirmation. An unconfirmed submit focuses the checkbox (`aria-invalid`). Success opens the receipt page, which offers Start and Revoke while the grant is eligible. |
| 4 | Dependency graph | `#/graph` | node rows (`dependency_labels`) | A layered DAG. It runs horizontally and mirrored in RTL, and vertically up to 599px. `role=img` with a text summary, a legend, and a dependency table. See F10. |
| 5 | Run and task monitoring | `#/run` | `director_run` header and node list | Status, progress, the times, the next activity, and cancel with confirmation. Per node: state, attempt n/3, last result, lease deadline, next attempt time, WP3 task, and "skipped because X failed". |
| 6 | Artifact inspection | `#/artifacts`, `#/artifacts/{node}` | artifacts | A "not published" warning. Escaped text with `dir=auto`. Raw canonical JSON showing `synthetic: true`. Format, attempt, task, inputs and digest (copyable). Accepted artifacts stay visible in a failed run. |
| 7 | History and audit | `#/history` | audit page | Oldest first, as `inspect()` pages. Ordinal, UTC time, actor (human or local worker), localized event, step and attempt. Start, previous and next links. Rows stack on phones. No correlation tokens. |
| 8 | Failure, retry, cancellation | `#/run` alert, `#/states` | node list, refusals | Covers retry wait, exhausted attempts with transitive skips, cancel, revoke, expiry and stale preview (409, focused alert). The gallery adds loading, empty, denied, not found, unavailable, lost response, invalid graph and conflict. |
| 9 | Token usage and estimated cost | `#/usage` | usage | The estimate (partial when needed), actual `$0`, and ceiling use split into settled charges, active reservations and the unknown-attempt count. A per-attempt table. The formula and tariff. |
| 10 | Synthetic-mode indicators | every view | — | Banner (`aside`, labelled), chip with adapter id, page note, and artifact chip. The raw JSON shows `synthetic: true`. |

## 3. Codes the UI labels

Each node state has a label and a tone:

| Node state | Tone |
|---|---|
| waiting | neutral |
| ready | info |
| running | info |
| retry_wait | warning |
| succeeded | success |
| failed | danger |
| skipped | warning |
| cancelled | muted |

- **Run states:** running, succeeded, failed, cancelled.
- **Attempt results:** success, transient, deadline, invalid_input, invalid_output, denied, plus the close reasons cancelled, revoked, expired, approval_changed and plan_changed.
- **Events:** each `operation.reason` pair from `director.py` has an Arabic and an English label (`ev.*` in `i18n.js`). An unknown pair falls back to the raw codes and is never blank.

The labels live in `ui/prototype/wp5/i18n.js`, 354 keys in each language. When wiring is approved they move into `ui/labels.json`, following the C9 pattern.

## 4. Binding findings on Draft #10 (`9731ae0`)

> **Superseded by [`wp5-binding-agreement.md`](wp5-binding-agreement.md)** for #10 at `decc560`. F4 is withdrawn: the merged ascending cursor is kept, with start, previous and next links. The other findings are folded into the agreement.

Templates are flat `string.Template` files: they cannot branch, loop or format. Every condition, list, label and number below must therefore arrive pre-rendered from the presenter, or as a server-rendered partial.

| # | Area | Finding | Proposal |
|---|---|---|---|
| F1 | Plan cost | #10's plan bindings carry no cost. The Director should see the expected and worst-case estimates before authorizing. | Add `estimate_expected_microusd` and `estimate_max_microusd` (attempt limit × reservation at the tariff), both labelled Estimate, with `actual_microusd` = 0. If declined, the UI drops the cost card. |
| F2 | Ceiling input | A GET input with a 400 for an invalid value would replace the whole page. | Re-render `director_plan` with `ceiling_value`, `ceiling_error` and `ceiling_invalid` (for `aria-invalid`). Accept Arabic-Indic digits and separators server-side (the prototype normalizes them). Range 1–1,000,000, as in `director.py`. |
| F3 | Grant receipt | The template needs one state, not several booleans to combine. | `grant_state` ∈ active·used·revoked·expired (+ `grant_state_label`), `issued_at` / `expires_at` as ISO UTC `Z` (as M6), `actor_label` (C9), `run_link` partial, and `start_form` / `revoke_form` partials that are empty when not allowed. If revoking also closes an active run, the confirmation must say so; F3a adds `revoke_closes_run`. |
| F4 | Audit order | `inspect()` pages ascending after a cursor. The Director needs the latest events first. | Add a `before` cursor (descending), or confirm oldest-first with "Load newer". The prototype assumes newest-first. Also needed: `events_html` partial rows, an `older_url` (a plain link that works without JS), and an empty value meaning caught up. Event time as ISO UTC, with `ev.{operation}.{reason}` label keys resolved server-side. |
| F5 | Usage | Matches #10. The template needs flags it cannot derive. | `estimate_partial` (true when any finished attempt has unknown usage), `settled_tokens`, `reserved_tokens`, `unknown_attempts`, `ceiling_percent` (formatted), and `attempt_rows_html` with in/out shown as "Unknown" rather than 0. |
| F6 | Node rows | "Link skipped work to its failed prerequisite" needs graph traversal. | `blocked_by_label` (the transitive failed ancestor), `state` token + `state_label`, `next_attempt_at`, `lease_deadline`. CSS maps the tone from `data-state`, so no tone binding is needed. |
| F7 | Refresh and focus | A full-page refresh cannot keep keyboard focus. | Keep a "Refresh" link (no JS). Progressively enhance it: fetch the same URL every `refresh_after_seconds` (from `next_wake`, null when terminal), swap only `#run-live` while focus is outside it, and announce only status changes (`role=status`). This is read-only and never calls step. |
| F8 | Rerun | Agreed. | On a terminal run, `rerun_url` → `director_plan` for the current approved version. If the approval has changed, the plan page shows the 409 stale notice. |
| F9 | Registry | There is no registry read. The roster and the reserved Media Buying role are only in docs. | A read-only `director_agents` presenter (role, capability, operation schema, dependencies, task kind, state) with pinned registry/graph/adapter/catalog/tariff versions. Alternatively, defer the view to WP6. |
| F10 | Graph | An SVG needs coordinates and edge keys, not labels. | Server-render the dependency table (always available). Enhance it with a small script that reads `data-node`, `data-needs` and `data-state` from the table rows and draws the SVG. Needs `dependency_keys` alongside `dependency_labels`. |
| F11 | Artifacts | Matches #10. | Also `format` (from content), `synthetic_label`, `inputs_html` (links to parent artifacts), `task_id`, and `raw_json` (escaped canonical content). |
| F12 | Request keys | Agreed, server-generated. | Each form partial carries its hidden `request_key`. After a 503 or lost response, the template shows the same form with the same key plus `receipt_url` ("Check the receipt"). |
| F13 | Refusals | Status codes need distinct notices. | 409 `stale_preview` / `approval_mismatch` → plan page with a focused `role=alert` and "Reload the plan". 409 `closed` → the receipt or run page in its terminal state. 403 → the denied state. 404 → the generic not-found state. 503 → the unavailable state with retry. Request `notice_kind` + `notice_html`. |
| F14 | Discovery | #10 asks for a lookup ordered by descending grant ID. | A partial `execution_item.html` on the proposal detail page (grant #, state, run #, run state, links), paginated. |

## 5. Accessibility and responsive results (prototype)

The check is `ui/tools/check_wp5.cjs` (Playwright and axe-core 4.14.1, WCAG 2.2 AA tags):
```bash
python3 -m http.server -d ui 8766
```
```bash
node ui/tools/check_wp5.cjs http://localhost:8766 /tmp/wp5-shots path/to/axe.min.js
```

**Result: 4052 passed, 0 failed** (the same on three consecutive runs). It covers:
- **Every view:** 11 views × 10 scenarios × ar/en × 1280 and 390 px. Each has no console errors, no external requests, and one `h1` at the reading start. `lang`/`dir` are correct, the synthetic banner and chip are present, there is no horizontal overflow, and no `undefined`, `NaN` or `{placeholders}` appear.
- **Content rules:** estimate and actual are labelled, with actual `$0`. Unknown usage is never shown as 0. The partial estimate is labelled. Run and node states match the simulator. Skipped steps name their failed prerequisite. Terminal runs offer a new plan, not a retry. The audit pages are oldest first, contiguous, with start, previous and next. Human and worker actors are distinct. Budget denial shows its reason without an attempt.
- **Graph:** an `img` with a text alternative, 6 nodes and 8 edges. No overlapping nodes in either language. Vertical on mobile.
- **Keyboard flows:**
  - An unconfirmed authorization focuses the checkbox.
  - Success moves focus to the receipt heading.
  - Start opens the run.
  - The cancel dialog focuses "keep", Escape keeps the run, and confirming cancels it.
  - Revoke shows the revoked receipt.
  - An invalid ceiling keeps focus with `aria-invalid`; Arabic-Indic digits are accepted and produce a new fingerprint.
  - A stale preview's alert receives focus.
  - The mobile menu opens with focus inside it; Escape closes it and returns focus to the toggle.
- **axe:** all views in three scenarios, in both languages and at both widths. Run, graph, usage and receipt for every scenario. The authorization error, the ceiling error and the cancel dialog. No violations.

Screens are in `ui/docs/screens/wp5-*.png`.

## 6. Gaps and open decisions

- Nothing is wired. Templates and `labels.json` entries follow once #10 is agreed and its implementation has merged.
- D-004 (Arabic-Indic or Latin digits) and D-005 (product name) remain Ahmed's decisions. The prototype uses Latin digits and accepts both on input.
- The prototype's grant, run and approval IDs and digests are fixed fakes (`fakeHex` is not SHA-256). Timestamps are synthetic and start at 2026-12-13T09:00Z.
- The check needs axe-core supplied locally. CI for the prototype is Codex's decision (Draft #9 already pins a browser/axe job for WP3).
- Not covered: screen-reader testing on real devices. The axe and keyboard checks above are automated only.
