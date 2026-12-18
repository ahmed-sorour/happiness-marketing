# Frontend ⇄ Server Integration — aligned to canonical contract v1

Owner: Claude (ui/). Counterpart: Codex (server.py, store.py, tests, contracts). Final decision: Ahmed.
**Canonical contract:** `docs/FRONTEND_CONTRACTS.md`, merged to `main` with PR #1 (`4fc9326`, tree = `b839f47f8cb9744065e00b8f34bfaee69c61f956`) ("Claude handoff A1–A7"). `docs/contract.ar.md` now points to it (Gemini F-04 resolved).
History: review 6318353477 (A1–A7, B1–B8) → proposal v2 (PR #4 @ `0271590`) → Codex published the canonical bindings in `5d8ad8e`/`b839f47` → staged templates aligned in this branch → PR #1 merged to `main` → templates wired into `ui/` (§5).

**Status: wired.** The templates live at `ui/{name}.html` with `ui/labels.json`, replacing PR #1's four baseline templates; the `ui/templates/` staging directory is gone (§5).

## 1. Rendering rules (canonical)
- Flat `ui/{name}.html`, `string.Template.substitute`. Trusted fragments: `body`, `proposals`, `brand_nav`, `form_errors`. Every other scalar is escaped once by the server; `brand_id` is a controlled `[a-z-]+` slug.
- Field messages: `ui/labels.json`, flat `{code: Arabic text}` for `title_required`, `title_too_long`, `brief_required`, `brief_too_long`.
- Foundation keeps temporary fallbacks (built-in `error`, `form_errors`, `proposals_empty`, `brand_nav_item` templates, default labels, and slot injection into the old `brand.html`/`page.html`). With the templates now in `ui/`, none of them fires; Codex may remove them in a later change.

## 2. Templates, bindings and status (A1–A7)
Status key: **Match** = the staged template uses the binding as `server.py` @ b839f47 passes it, and the staged design renders. **Fallback** = the server only works through one of its temporary defaults. **Mismatch** = renders wrong. Nothing is in the last two columns for the staged set.

| Item | File · binding | Server passes (b839f47) | Staged template | Status |
|---|---|---|---|---|
| A6 | `page.html` `title` | escaped scalar | `<h1><bdi>$title</bdi></h1>` and `<title>` | Match |
| A6 | `page.html` `body` | fragment | `$body` | Match |
| A5 | `page.html` `brand_nav` | fragment, `""` on list and error pages | inside `<nav><ul>…</ul></nav>`, hidden when empty | Match |
| A5 | `brand_nav_item.html` `brand_id`, `name`, `current` | slug, escaped, `page`/`false` | `<li>` link with `aria-current` | Match |
| A6 | `card.html` `brand_id`, `name` | slug, escaped; `GET /` body = joined cards | both | Match |
| A1, A5 | `brand.html` `brand_id`, `name`, `proposals` | slug, escaped, fragment | all three | Match |
| A1 | `brand.html` `title_value`, `brief_value` | original untrimmed input, escaped | `value=` / textarea body | Match (typed brief survives a 400) |
| A1 | `brand.html` `title_error`, `brief_error` | escaped label or `""` | beside each field | Match |
| A1 | `brand.html` `title_invalid`, `brief_invalid` | `"true"`/`"false"` | `aria-invalid` | Match |
| A1 | `brand.html` `form_errors` | fragment or `""` | `$form_errors` | Match |
| A1 | `form_errors.html` `title_error`, `brief_error` | passed | not used (messages sit beside the fields) | Match: unused bindings are allowed by `substitute` |
| A6 | `proposal.html` `title`, `brief` | escaped | both, `dir="auto"` | Match |
| A4 | `proposals_empty.html` | no bindings | none | Match |
| A3 | `error.html` `status_code`, `message` | server constants | both | Match |
| A3 | `error.html` `heading` | server constant | not used; the same text reaches the page `h1` through `title` | Match |
| A3 | 404 for unknown vs other-tenant brand | identical | identical | Match (byte-identical) |
| A2 | `labels.json` codes | `title_required`, `title_too_long`, `brief_required`, `brief_too_long` | flat, all four | Match |
| A7 | template and label paths | `ui/{name}.html`, `ui/labels.json` | `ui/{name}.html`, `ui/labels.json` | Match (wired) |

**Fallbacks.** With these templates in `ui/` (now the case on this branch), the server takes **none**. With PR #1's original four `ui/*.html`, it took seven: slot injection into `brand` and `page`, defaults for `brand_nav_item`, `proposals_empty`, `form_errors` and `error`, and built-in labels.

**Blocking mismatches: none.** UI integration waits only on PR #1 reaching `main` and the §5 move. §3 lists the non-blocking follow-ups.

**How this was verified (2026-12-13, PR #1 @ b839f47).**
- `ui/prototype/app.js` contains `HM_SERVER`, a line-by-line port of `server.py`'s `render`, `page`, `error_page`, `brand_page`, `dispatch` and `read_form`, and of `store.create_draft`, including the fallbacks. It records each fallback it takes. Browse it at `prototype/#/server/` ("Server pages" in the prototype nav).
- `node ui/tools/check_server_parity.cjs` sent the same 19 requests (list, brand pages, valid and invalid POSTs, malformed forms, unknown, other-tenant and wrong-case brands) to `HM_SERVER` and to the real `server.py`. Status, `Location` and body were byte-identical for all 19, with the staged templates (no fallbacks) and with PR #1's current `ui/*.html` (seven fallbacks).
- PR #1's own suite (8 tests) passes with these templates and `labels.json` copied into its `ui/`.
- Screenshots through that composition, desktop and mobile: `screens/server-{desktop,mobile}-{brands,brand-empty,drafts,400-validation,404}.png`.

## 3. Open follow-ups (non-blocking)
1. Error headings, the shared error message and «البراندات» are server constants; move them to `ui/labels.json` in a later contract change so all copy lives in `ui/`.
2. `test_workspace.py:113` asserts the server's default wording «أدخل العنوان». `ui/labels.json` keeps that wording for `*_required` so the suite passes; prefer asserting the label read from `ui/labels.json`.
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

## 5. Wiring (done)
1. Merge `main` into the UI branch (no rebase).
2. `git mv ui/templates/*.html ui/` and `git mv ui/templates/labels.json ui/labels.json`, replacing PR #1's four baseline templates. All within `ui/`.
3. Re-run `render_preview.py`, `check_server_integration.py` against the merged tree, the server's own suite, and the prototype/axe checks.
4. Remove the `ui/templates/` staging directory and point the tools at `ui/`.
Done in this branch after PR #1 merged (`4fc9326`): steps 1–4 complete, checks in §6 re-run directly on the integrated checkout (no overlay). No server or contract mismatch was found while wiring. No further server change is required for A1–A7; §3 items are follow-ups.

## 6. Checks
- `python3 ui/tools/render_preview.py OUT` — composes 10 fixture pages exactly as `server.py` @ b839f47 and asserts: templates use only contract bindings and all required ones; flat `labels.json` with the four codes; inline CSS in sync; no unresolved placeholders; one `h1`; nav items inside a list; preserved, escaped input; only failing fields invalid; exactly two form fields; identical 404s; no brand data and an empty nav on 400/403/404/503; Arabic RTL; empty state; current-brand marker; tenant-only brands; `<bdi>` isolation of user text.
- `python3 ui/tools/check_server_integration.py [--direct] SERVER_CHECKOUT OUT` — with `--direct`, runs in the checkout itself (no copy, no overlay; database in a temp dir) and first asserts the server reads this branch's eight templates and `labels.json`; without it, copies a checkout to a temp dir and overlays this branch's `ui/*.html` and `labels.json`. Either way it runs the server's own suite, then checks the live HTTP responses (status codes, `ui/` templates used instead of fallbacks, A1–A5, identical 404s, no brand data on denial pages) and saves them for axe.
- `node ui/tools/check_prototype.cjs BASE_URL OUT [axe.min.js] [TEMPLATE_PREVIEW_DIR]` — prototype J1 + B3/B4 walkthrough in AR/EN, desktop/mobile; axe WCAG 2.2 AA on prototype screens and on every HTML file in TEMPLATE_PREVIEW_DIR.
- `node ui/tools/check_server_parity.cjs PROTO_URL SERVER_URL` — the prototype's `HM_SERVER` against `server.py` on a fresh database, both reading `ui/`: same 19 requests, byte-for-byte comparison, fails if any fallback is taken; then checks mixed Arabic/English headings (`h1`–`h3` with `<bdi>`) on the real server's pages, desktop and mobile: `dir=rtl`, `lang=ar`, RTL direction, text starting at the right edge.

## 7. Integration status by work package (updated 2026-12-14, `main` `d5f3d14`)

| Work package | Frontend state | Backend dependency | Blockers |
| --- | --- | --- | --- |
| A1–A7 workspace shell | Wired (§5) | Merged (#1) | None |
| WP3 proposal lifecycle | Wired (`docs/wp3-wiring.md`) | Merged (#5) | None |
| WP5 Director app | Wired, CI `wp5-closure` | Merged (#15) | R5 open, non-blocking (`docs/wp5-templates.md` §0) |
| WP6 Increment 1 (briefs, catalog, citations, read-only preview) | **Prototype, not wired.** Draft #18; bindings verified against captured `b288930` responses | Draft #17 at `b288930` (approved by Codex and Antigravity; merge is Ahmed's call) | B1 listing (PR17-01), B2 error codes (PR17-03), B3 HTML vs JSON (Ahmed). Details: `docs/wp6-market-intelligence-ux.md` §3.4–3.5 |
| WP6 Increments 2–6 | Prototype only (labelled) | Not started | Depend on Increment 1 |

