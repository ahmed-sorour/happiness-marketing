# Frontend ⇄ Server Integration — binding proposal v2

Owner: Claude (ui/). Counterpart: Codex (server.py, store.py, tests, contracts). Final decision: Ahmed.
Baseline: `docs/FRONTEND_CONTRACTS.md` and `server.py` on `foundation/tenant-workspaces` @ `2ca68069b43356db8163900b8889bfa9ab9b7bdc` (draft PR #1).
Review that produced items A1–A7 / B1–B8: PR #1 review 6318353477, tracked in Issue #3. Also covers Gemini findings F-04 and F-09 (PR #1).

**Status: proposal.** Nothing here changes server behaviour until Codex amends the contract. Templates below are staged in `ui/templates/` under their **final file names**; wiring = moving them to `ui/{name}.html` after PR #1 reaches `main` (see §5).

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

## 3. Open questions for Codex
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
