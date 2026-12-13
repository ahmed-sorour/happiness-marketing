# Frontend ⇄ Server Integration — aligned to canonical contract v1

Owner: Claude (ui/). Counterpart: Codex (server.py, store.py, tests, contracts). Final decision: Ahmed.
**Canonical contract:** `docs/FRONTEND_CONTRACTS.md` on draft PR #1 @ `b839f47f8cb9744065e00b8f34bfaee69c61f956` ("Claude handoff A1–A7"). `docs/contract.ar.md` now points to it (Gemini F-04 resolved).
History: review 6318353477 (A1–A7, B1–B8) → proposal v2 (PR #4 @ `0271590`) → Codex published the canonical bindings in `5d8ad8e`/`b839f47` → staged templates aligned in this branch.

Templates are staged in `ui/templates/` under their final names. Wiring = `git mv ui/templates/*.html ui/` and `ui/templates/labels.json ui/labels.json` once PR #1 is in `main` (§5).

## 1. Rendering rules (canonical)
- Flat `ui/{name}.html`, `string.Template.substitute`. Trusted fragments: `body`, `proposals`, `brand_nav`, `form_errors`. Every other scalar is escaped once by the server; `brand_id` is a controlled `[a-z-]+` slug.
- Field messages: `ui/labels.json`, flat `{code: Arabic text}` for `title_required`, `title_too_long`, `brief_required`, `brief_too_long`.
- Foundation keeps temporary fallbacks (built-in `error`, `form_errors`, `proposals_empty`, `brand_nav_item` templates, default labels, and slot injection into the old `brand.html`/`page.html`) until these templates land.

## 2. Templates and bindings (as staged)
| File | Server passes (b839f47) | Staged template uses |
|---|---|---|
| `page.html` | `title`, `body`, `brand_nav` | all three; renders `<h1>$title</h1>` and wraps `brand_nav` in `<nav><ul>…</ul></nav>` (hidden when empty) |
| `card.html` | `brand_id`, `name` | both; `GET /` body is the joined cards (grid via CSS) |
| `brand_nav_item.html` | `brand_id`, `name`, `current` (`page`/`false`) | all three |
| `brand.html` | `brand_id`, `name`, `proposals`, `form_errors`, `title_value`, `brief_value`, `title_error`, `brief_error`, `title_invalid`, `brief_invalid` | all ten |
| `proposal.html` | `title`, `brief` | both |
| `proposals_empty.html` | — | — |
| `form_errors.html` | `title_error`, `brief_error` | none (field messages render beside each field; the summary is a focusable alert) |
| `error.html` | `status_code`, `heading`, `message` (server constants) | `status_code`, `message`; `heading` is shown as the page `h1` via `title` |

Responses: `GET /` → title «البراندات», nav `""`. Brand page and validation 400 → title = brand name, nav = joined items. 400 / 403 / 404 / 503 → `error.html`, nav `""`, no reflection.

## 3. Open follow-ups (non-blocking)
1. Error headings, the shared error message and «البراندات» are server constants; move them to `ui/labels.json` in a later contract change so all copy lives in `ui/`.
2. `test_workspace.py:113` asserts the server's default wording «أدخل العنوان». The staged `labels.json` keeps that wording for `*_required` so the suite passes; prefer asserting the label read from `ui/labels.json`.
3. Unsafe characters (control characters, RLO/LRO) return a generic 400 and the user's draft is lost; a field code (e.g. `title_unsafe`) would let the brand page re-render with the input.
4. `server.py` reads templates and labels with `read_text()` (locale encoding); `encoding="utf-8"` avoids failures on non-UTF-8 locales.
5. A validation 400 keeps the brand name as the page title; the error is announced by the focused summary instead of the title.

## 4. Proposal lifecycle (B1–B8) — prototype only this round
Implemented in `ui/prototype/` on synthetic data, not in server templates:
| Item | Prototype behaviour | Contract need (for Codex's WP3 contract commit) |
|---|---|---|
| B1 status / version | status chip + "version N of M" | `proposal.html` gains `status` K, `status_label` S, `version` K, `proposal_id` K |
| B2 routes | detail, submit, request changes (reason required), approve | route names Codex's choice |
| B3 stale approval | approve carries the shown version; if a newer one exists → conflict notice, nothing approved, "view version N" | approve takes `version`; 409 + re-render when stale |
| B4 repeated approval | second request is a no-op, no duplicate tasks | canonical: retry returns existing approval; `UNIQUE(proposal_id, version)`, `UNIQUE(approval_id, kind)`; kinds copy, design, video, voice |
| B5 permission | view-only role sees why it can't decide | `can_decide` K per page |
| B6 failed write | "not saved, nothing changed" + retry | re-render with failure notice |
| B7 tasks | one per kind, todo → in_progress → done | task list route + `task.html` |
| B8 later | business model chip, creative assets, provenance labels | later contract |
Gemini F-04 adds: content versions must be immutable snapshots (`ProposalVersion(proposal_id, version, title, brief, …)`), distinct from change-request comments. The prototype already models them that way.

## 5. Wiring plan (once PR #1 is in `main`)
1. Merge `main` into the UI branch (no rebase).
2. `git mv ui/templates/*.html ui/` and `git mv ui/templates/labels.json ui/labels.json`, replacing PR #1's four baseline templates. All within `ui/`.
3. Re-run `render_preview.py`, `check_server_integration.py` against the merged tree, the server's own suite, and the prototype/axe checks.
4. Remove the `ui/templates/` staging directory and point the tools at `ui/`.
No further server change is required for A1–A7; §3 items are follow-ups.

## 6. Checks
- `python3 ui/tools/render_preview.py OUT` — composes 10 fixture pages exactly as `server.py` @ b839f47 and asserts: templates use only contract bindings and all required ones; flat `labels.json` with the four codes; inline CSS in sync; no unresolved placeholders; one `h1`; nav items inside a list; preserved, escaped input; only failing fields invalid; exactly two form fields; identical 404s; no brand data and an empty nav on 400/403/404/503; Arabic RTL; empty state; current-brand marker; tenant-only brands; `<bdi>` isolation of user text.
- `python3 ui/tools/check_server_integration.py SERVER_CHECKOUT OUT` — copies a server checkout to a temp dir, overlays the staged templates and labels, runs the server's own suite, then checks the live HTTP responses (status codes, staged templates used instead of fallbacks, A1–A5, identical 404s, no brand data on denial pages) and saves them for axe.
- `node ui/tools/check_prototype.cjs BASE_URL OUT [axe.min.js] [TEMPLATE_PREVIEW_DIR]` — prototype J1 + B3/B4 walkthrough in AR/EN, desktop/mobile; axe WCAG 2.2 AA on prototype screens and on every HTML file in TEMPLATE_PREVIEW_DIR.
