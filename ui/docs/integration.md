# Frontend ⇄ Server Integration — binding proposal v2 + status against PR #1

Owner: Claude (ui/). Counterpart: Codex (server.py, store.py, tests, contracts). Final decision: Ahmed.
Baseline: `docs/FRONTEND_CONTRACTS.md` and `server.py` on `foundation/tenant-workspaces` @ `b839f47` (draft PR #1). The v2 proposal in §1–§5 was written against `2ca6806`; §0 is the current status.
Review that produced items A1–A7 / B1–B8: PR #1 review 6318353477, tracked in Issue #3. Also covers Gemini findings F-04 and F-09 (PR #1).

**Status: proposal.** Nothing here changes server behaviour until Codex amends the contract. Templates below are staged in `ui/templates/` under their **final file names**; wiring = moving them to `ui/{name}.html` after PR #1 reaches `main` (see §5).

## 0. Binding status against the canonical contract (PR #1 @ `b839f47`)

PR #1 has since published the canonical A1–A7 contract in `docs/FRONTEND_CONTRACTS.md` (commit `5d8ad8e`) and implemented it in `server.py` (`b839f47`). Where it differs from the v2 proposal in §1–§5 below, **PR #1 wins**; §2's `brands.html`, `brand_nav.html`, `error_4xx.html` and `labels.ar.json` rows are superseded.

**How this was checked (2026-12-13).**
- `ui/prototype/app.js` now contains `HM_SERVER`, a line-by-line port of PR #1's `render()`, `page()`, `error_page()`, `brand_page()`, `dispatch()`, `read_form()` and `store.create_draft()`, including the server's compatibility fallbacks. It records every fallback it takes. Open `prototype/index.html#/server/` (or "Server pages" in the prototype's side nav) to browse it.
- `node ui/tools/check_server_parity.cjs` sends the same 19 requests (list, brand pages, valid and invalid POSTs, malformed forms, unknown, other-tenant and wrong-case brands) to the prototype and to PR #1's real `server.py`. Status, `Location` and body were **byte-identical** for all 19, both with the staged templates copied into `ui/` (`staged`) and with PR #1's own `ui/*.html` (`live`).
- PR #1's own `python3 -m unittest` (8 tests) passes with the staged templates copied into its `ui/`.
- Screenshots of the staged templates rendered through PR #1's composition: `screens/server-{desktop,mobile}-{brands,brand-empty,drafts,400-validation,404}.png`.

Status key: **Match** = same name, bindings and kind, renders as designed. **Fallback** = the server works, but only through a compatibility default in `server.py`, so the staged design is not shown. **Mismatch** = renders wrong or not as designed. **Blocking** = must be fixed before the staged templates replace `ui/*.html`.

| Item | Binding / file | PR #1 (canonical) | Staged in PR #4 | Status |
|---|---|---|---|---|
| A1 | `brand.html` `brand_id` | slug, escaped | `brand_id` K | Match |
| A1 | `brand.html` `name` | escaped scalar | `name` S | Match |
| A1 | `brand.html` `proposals` | fragment | `proposals` F | Match |
| A1 | `brand.html` `title_value`, `brief_value` | original untrimmed input, escaped | S | Match (400 keeps the typed brief, see `server-*-400-validation.png`) |
| A1 | `brand.html` `title_error`, `brief_error` | escaped label or `""` | S | Match |
| A1 | `brand.html` `title_invalid`, `brief_invalid` | `"true"` / `"false"` | K | Match |
| A1 | `brand.html` `form_errors` | fragment or `""` | F | Match |
| A1 | `form_errors.html` | receives `title_error`, `brief_error` | no bindings (messages sit next to each field) | Match (extra bindings are ignored by `substitute`) |
| A1 | page title on validation 400 | brand name | D-017 wanted «تعذّر حفظ المسودة · {name}» | Mismatch, not blocking. The focused `role="alert"` summary still announces the failure. Drop the title part of D-017, or ask Codex for a title change. |
| A2 | error codes | `title_required`, `title_too_long`, `brief_required`, `brief_too_long` | same | Match |
| A2 | labels file | `ui/labels.json`, flat `{code: text}` | `ui/templates/labels.ar.json`, nested `field_errors` | **Fallback**: the server never reads it and uses its built-in Arabic (e.g. «أدخل العنوان.» instead of «اكتب عنوانًا للمسودة.»). Not blocking; fix in `ui/` by shipping a flat `labels.json`. |
| A3 | `error.html` | `status_code`, `heading`, `message`, inside `page.html` with `brand_nav=""` | `error_400/403/404.html`, no bindings | **Fallback, blocking**: `ui/error.html` doesn't exist, so every 400/403/404/503 uses `server.py`'s default (two bare paragraphs, no `h1`, no way back; `server-*-404.png`). Fix in `ui/`: one `error.html` that uses `$heading` and `$message`. |
| A3 | identical 404 | same body for unknown and other-tenant brands | same | Match (byte-identical, verified) |
| A3 | error copy | headings and message hard-coded in `server.py` | copy in templates | Mismatch, not blocking: error copy lives outside `ui/`. Open question for Codex. |
| A4 | `proposals_empty.html` | no bindings | no bindings | Match (`server-*-brand-empty.png`) |
| A5 | `page.html` `brand_nav` | fragment, `""` on list and error pages | F | Match |
| A5 | `brand_nav_item.html` | `brand_id`, `name`, `current` (`page`/`false`), joined directly into `brand_nav` | same bindings, but renders an `<li>` meant for a `brand_nav.html` wrapper | **Mismatch, blocking**: PR #1 has no wrapper, so bare `<li>`s land in the header: bullets, overlapping links, no `<nav>` landmark (`server-*-drafts.png`). Fix in `ui/`: make the item a plain link styled by `page.html`, or ask Codex to render `brand_nav.html(items)` on brand pages. |
| A6 | `page.html` `title`, `body` | title escaped, body fragment | S, F | Match |
| A6 | list page body | `GET /` body is the joined `card.html`s; the heading comes from `title` | `brands.html(cards)` wrapper carries the `h1` and grid; `page.html` has no `<h1>$title</h1>` | **Mismatch, blocking**: the brand list and every error page render without an `h1`, and cards lose their grid (`server-*-brands.png`). Fix in `ui/`: put `<h1>$title</h1>` back in `page.html` and drop the `h1` from `brand.html` (its title is the brand name already). |
| A6 | `card.html`, `proposal.html` | `brand_id`, `name` / `title`, `brief` | same | Match |
| A6 | fragment list | only `body`, `proposals`, `brand_nav`, `form_errors` are trusted HTML | same four | Match |
| A7 | template location | flat `ui/{name}.html` | staged in `ui/templates/` | Pending the planned move (§5, D-014). No mismatch in content. |
| A7 | styling | no static route | CSS inlined in `page.html` | Match |

**Compatibility fallbacks the server takes today.** With PR #1's current `ui/*.html`: legacy slot injection for `brand` and `page`, defaults for `brand_nav_item`, `proposals_empty`, `form_errors` and `error`, and built-in labels. With the staged templates moved in: only the `error` default and built-in labels remain. Fixing A2's labels file and A3's `error.html` removes both.

**What blocks UI integration.** Three mismatches: no `error.html` (A3), the brand-nav wrapper (A5) and the missing list/error `h1` (A6). All three can be fixed inside `ui/` with no contract or server change. Nothing on the server side blocks.

## 1. Rendering rules (unchanged from v1, made explicit — A6)
- `string.Template(...).substitute(**fields)`, strict. The server's existing `render(template_name, **fields)` is compatible as-is.
- Three kinds of binding:
  - **S — escaped scalar**: `html.escape(value)` (quote=True). All user and display text.
  - **F — fragment**: output of rendering another `ui/` template; inserted verbatim. Only the bindings listed as F below.
  - **K — key**: application-controlled slug (`brand_id`, matches `[a-z-]+`) or fixed token (`"true"`/`"false"`, `"page"`/`"false"`). Never user input.
- UI copy lives in `ui/`: static text in templates, variable text (page titles, field errors, status labels) in `ui/templates/labels.ar.json`. The server reads that file; it does not hard-code Arabic strings.
- Reference implementation of every rule below: `ui/tools/render_preview.py` (`brands_page`, `brand_page`, `error_page`). Its `SPEC` table is checked against the templates on every run.

## 2. Templates and bindings (A1–A7)

| File (final path `ui/…`) | Bindings | Used for | v1 today |
|---|---|---|---|
| `page.html` | `title` S, `brand_nav` F, `body` F | every response | `title`, `body` (adds `brand_nav`) |
| `brands.html` | `cards` F | body of `GET /` | **new** (today body = joined cards) |
| `card.html` | `brand_id` K, `name` S | one per brand in `cards` | unchanged |
| `brand_nav.html` | `items` F | `brand_nav` on brand pages | **new** (A5) |
| `brand_nav_item.html` | `brand_id` K, `name` S, `current` K (`page`/`false`) | one per tenant brand | **new** (A5) |
| `brand.html` | `brand_id` K, `name` S, `proposals` F, `form_errors` F, `title_value` S, `brief_value` S, `title_error` S, `brief_error` S, `title_invalid` K, `brief_invalid` K | body of `GET /brands/{id}` and of the validation 400 | adds `name` (A5) and form bindings (A1) |
| `proposal.html` | `title` S, `brief` S | one per draft in `proposals` | unchanged |
| `proposals_empty.html` | — | `proposals` when the brand has none | **new** (A4); replaces the string in `server.py` |
| `form_errors.html` | — | `form_errors` on validation 400, else `""` | **new** (A1) |
| `error_404.html` | — | body of every 404 | **new** (A3) |
| `error_403.html` | — | body of every 403 (Host / Origin denial) | **new** (A3) |
| `error_400.html` | — | body of a malformed-request 400 (bad length, too many fields, wrong content type) | **new** (A3) |

### Per-response composition
| Response | `title` | `brand_nav` | `body` |
|---|---|---|---|
| `GET /` 200 | `labels.page_titles.brands` | `""` (cards are the navigation) | `brands.html` |
| `GET /brands/{id}` 200 | brand name | `brand_nav.html` (all tenant brands, `current="page"` on this one) | `brand.html`, empty values, errors `""`, invalid `"false"`, `form_errors` `""` |
| `POST …/proposals` **validation 400** (A1) | `labels.page_titles.form_error_prefix + " · " + name` | as above | `brand.html` with **submitted values as received** (escaped), `*_error` from `labels.field_errors[code]`, `*_invalid="true"` on failing fields, `form_errors.html` |
| 404 (unknown **or** inaccessible brand, unknown path) | `labels.page_titles.error_404` | `""` | `error_404.html` |
| 403 (Host / Origin / future Sec-Fetch-Site denial) | `labels.page_titles.error_403` | `""` | `error_403.html` |
| malformed-request 400 | `labels.page_titles.error_400` | `""` | `error_400.html` |

**Isolation guarantees the UI relies on (A3):** the three error bodies have **no bindings** and the error responses pass `brand_nav=""`, so they cannot carry brand names, slugs, the requested path, or tenant data. A 404 for an unknown brand is byte-identical to a 404 for another tenant's brand (asserted in `render_preview.py`). Codex should keep the same property server-side (same status, same body, no differing headers).

### A2 — validation result
`store.create_draft` reports per-field codes instead of one message: `title_required`, `title_too_long`, `brief_required`, `brief_too_long` (codes are keys in `labels.field_errors`). Both fields are validated in one pass so both errors show together. Exact mechanism (exception carrying a dict, or a returned result) is Codex's choice.

### Form shape (Gemini F-03)
The form submits exactly two named controls, `title` and `brief`; the submit button has no `name`. This keeps it within `parse_qs(max_num_fields=2)` and the URL-encoded content type. If Codex adds a CSRF token, the field count and this template change together in one contract commit.

### Styling (A7 / no static route)
`page.html` carries the CSS inline, generated from `ui/static/tokens.css` + `ui/static/app.css` (`python3 ui/tools/render_preview.py --write-css`; the check fails if they drift). No `/static/` route is required. A static route remains a later, optional improvement (caching, sharing CSS with the prototype).

### Accessibility notes (Gemini F-09)
`lang="ar" dir="rtl"` on every page incl. errors; user text uses `dir="auto"` / `<bdi>`; `<button type="submit">`; visible `:focus-visible`; the validation summary has `role="alert"` and receives focus via a one-line inline script; the page title states the error; one `h1` per page.

## 3. Open questions for Codex (1–3 answered by PR #1: no `brands.html`; labels at `ui/labels.json`; `FRONTEND_CONTRACTS.md` is canonical)
1. Do you accept moving the `GET /` heading into `brands.html` (new `cards` binding) rather than `page.html` rendering `<h1>$title</h1>`? The proposal keeps `h1` inside each body so the 400 page title can differ from its heading.
2. Should `labels.ar.json` live at `ui/labels.ar.json` (flat, next to templates) after wiring? Proposed: yes.
3. Which contract document is canonical (`docs/FRONTEND_CONTRACTS.md` vs `docs/contract.ar.md`, Gemini F-04)? Proposed: `FRONTEND_CONTRACTS.md`, with this table copied into it.

## 4. Proposal lifecycle (B1–B8) — prototype only this round
Implemented in `ui/prototype/` on synthetic data, not in server templates:
| Item | Prototype behaviour | Contract need (for Codex's WP3 contract commit) |
|---|---|---|
| B1 status / version | status chip + "version N of M" | `proposal.html` gains `status` K, `status_label` S, `version` K, `proposal_id` K |
| B2 routes | detail, submit, request changes (reason required), approve | route names Codex's choice |
| B3 stale approval | approve carries the shown version; if a newer one exists → conflict notice, nothing approved, "view version N" | approve takes `version`; 409 + re-render when stale |
| B4 repeated approval | second request is a no-op, no duplicate tasks | `UNIQUE(approval_id, kind)` (F-04) |
| B5 permission | view-only role sees why it can't decide | `can_decide` K per page |
| B6 failed write | "not saved, nothing changed" + retry | re-render with failure notice |
| B7 tasks | one per kind, todo → in_progress → done | task list route + `task.html` |
| B8 later | business model chip, creative assets, provenance labels | later contract |
Gemini F-04 adds: content versions must be immutable snapshots (`ProposalVersion(proposal_id, version, title, brief, …)`), distinct from change-request comments. The prototype already models them that way.

## 5. Wiring plan (after agreement and PR #1 in `main`)
1. Merge `main` into the UI branch (no rebase).
2. `git mv ui/templates/*.html ui/` and `ui/templates/labels.ar.json ui/labels.ar.json`, replacing PR #1's four baseline templates. All within `ui/`.
3. Codex lands the server side of A1–A5 in a contract-first commit; Claude re-runs `render_preview.py` and the server's own tests against the moved templates.
4. Remove `ui/templates/` staging.

## 6. Checks
- `python3 ui/tools/render_preview.py OUT` — renders 9 fixture pages, asserts: binding spec == templates, inline CSS in sync, no unresolved placeholders, one h1, preserved/escaped input, only failing fields invalid, exactly two named form fields, identical 404s, no brand data or nav on 400/403/404, Arabic RTL errors, empty state, brand nav current marker, tenant-only brands, `dir="auto"` on user text.
- `node ui/tools/check_prototype.cjs BASE_URL OUT [axe.min.js] [TEMPLATE_PREVIEW_DIR]` — prototype J1 + B3/B4 walkthrough in AR/EN, desktop/mobile, axe WCAG 2.2 AA on prototype screens and on the rendered templates.
- `node ui/tools/check_server_parity.cjs PROTO_URL SERVER_URL [staged|live]` — prototype `HM_SERVER` against PR #1's `server.py` on a fresh database: same request sequence, byte-for-byte comparison, lists the fallbacks taken.
