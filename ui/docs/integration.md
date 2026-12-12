# Frontend ⇄ Server Integration (for Codex)

Owner: Claude. Reviewer: Codex. Scope: `ui/` only; nothing here changes `server.py`, `store.py`, tests, or `docs/contract.ar.md`.
Each item marked **REQUEST** needs Codex to accept it and, where it changes shared behaviour, amend the contract first (per contract §التسليم والملكية).

## 1. Template rendering contract (v1 routes)

- Engine: Python stdlib `string.Template`, `substitute()` (strict — a missing key is a bug).
- **Every value is HTML-escaped by the server** (`html.escape(value, quote=True)`), except keys listed as *fragment*, which hold already-rendered partials.
- Page = `base.html` with `content` = rendered page template.
- Reference implementation of exactly this contract: `ui/tools/render_preview.py` (pure functions `index_page`, `brand_page`, `error_page`). Codex may copy it or call it; it has no I/O beyond reading `ui/templates`.

| Template | Variables | Fragments |
|---|---|---|
| `base.html` | `page_title` | `env_banner` (`partials/env_banner.html` in local dev, else `""`), `brand_context` (`partials/brand_context.html` or `""`), `content` |
| `index.html` | — | `brand_cards` = `partials/brand_grid.html{items}` of `partials/brand_card.html`, or `partials/empty_brands.html` |
| `partials/brand_card.html` | `brand_id`, `brand_name`, `brand_initial`, `proposal_count_label` | — |
| `brand.html` | `brand_id`, `brand_name`, `proposal_count`, `title_value`, `brief_value`, `title_error`, `brief_error`, `title_invalid`, `brief_invalid` (`"true"`/`"false"`) | `proposal_list` = `partials/proposal_list.html{items}` of `partials/proposal_row.html`, or `partials/empty_proposals.html`; `form_error_summary` = `partials/form_error_summary.html` or `""` |
| `partials/proposal_row.html` | `title`, `brief_excerpt` (≤160 chars + "…"), `status`, `status_label` | — |
| `partials/brand_context.html` | `brand_name` | — |
| `error.html` | `status_code`, `error_title`, `error_message` | — |

Labels (statuses, validation messages, Arabic plural counts) are in `ui/templates/labels.ar.json` so the server never hard-codes UI copy.

## 2. Requests

| # | REQUEST | Why | Shared change? |
|---|---|---|---|
| R1 | Serve `ui/static/*` at `GET /static/{file}` (`text/css`), files `app.css` and `tokens.css`. | Every template links `/static/app.css`; `app.css` `@import`s `tokens.css`. | Adds a route → contract amendment. |
| R2 | On 400 from `POST /brands/{id}/proposals`, render `brand.html` (status 400) with submitted values and per-field errors, instead of a bare 400. | Users lose their brief otherwise (up to 3000 chars). Status code is unchanged. | Response body only; recommend noting in contract. |
| R3 | Field-level error keys: `title_required`, `title_too_long`, `brief_required`, `brief_too_long` (copy in `labels.ar.json`). | Consistent messages. | No. |
| R4 | 404 body: `error.html` with `not_found_*` labels. | Consistent error page. | No. |
| R5 | Add `Brand.business_model` (`ecommerce` / `services`). | Brand switcher and cards show the model; the two pilots differ in KPIs (orders vs leads). | Schema → contract amendment. |
| R6 | Next-phase routes as listed in `information-architecture.md` §4 (proposal detail, submit, revisions, approve with `version`, tasks, task status). | Needed to implement J1 server-side. Names are a proposal; Codex decides. | Yes. |
| R7 | Approve endpoint must take the `version` the user saw and reject (409) if it is no longer the version in review. | The UI labels the button "Approve version N"; the server must guarantee that is what gets approved. | Yes. |
| R8 | An identity for "approver" and a permission flag (`can_approve`) per user/brand, even if stubbed. | Permission-denied state; contract names an approver but no permission model. Not building a competing auth system — UI only reads the flag. | Yes. |
| R9 | Creative assets (`Asset(id, task_id, format, state)`), not in contract yet. | Creative review step of J1. | Yes, later phase. |

## 3. What the UI will not do
- No client-side storage of real data, no client-side authorization decisions (the UI hides actions the server says are not allowed; the server must still enforce).
- No status values sent from the client except as the explicit action routes above (consistent with "لا تقبل الواجهة الحالة من العميل").
- No live account connections, publishing, or spend.

## 4. Check tools
- `python3 ui/tools/render_preview.py OUT` — renders every v1 template with fixtures; fails on unresolved placeholders; verifies escaping visually.
- `node ui/tools/check_prototype.cjs BASE_URL OUT [axe.min.js]` — i18n parity, J1 walkthrough assertions in AR/EN desktop/mobile, axe-core WCAG 2.2 AA scan, screenshots. These are UI checks; the server test suite remains Codex's.
