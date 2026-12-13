# WP3 screens ⇄ PR #5 lifecycle contract — frontend handoff

Owner: Claude (ui/). Counterpart: Codex (server, store, contract). Final decision: Ahmed.

## 0. Status: aligned to canonical C1–C8 @ `31aca225aafa461f006563990ea1b843132f4c94`
Codex published the canonical bindings in `docs/FRONTEND_CONTRACTS.md` ("C1–C8 proposal reads and browser writes") on draft PR #5. The staged templates in `ui/templates/wp3/` now use those names and bindings: `proposal_page`, `proposal`, `version_item`, `change_request_item`, `task_item`, `notice`, `actions_{submit,review,resubmit}`, plus `labels.json` (the live field codes + every backend lifecycle label, overridden with the UI wording).
Verified by `tools/check_wp3_server.py` against a copy of PR #5 @ `31aca22` with these templates overlaid: the server suite passes (14 tests) and one synthetic proposal goes through draft → submit → 400 → request changes → 409 invalid → 400 resubmit → resubmit → 409 stale → approve → approval retry → task advance → 409 task step → unknown 404, every page rendered by the staged templates (no backend defaults) — 28/28, and 143/143 browser checks on the served pages.

| Item | Canonical binding (31aca22) | Staged template | Status |
|---|---|---|---|
| C1 detail | `proposal_page`: status, status_label, version, version_count, brief, versions, change_requests, approval_id/approved_version/approver/approved_at (`""` when not approved), tasks, actions, notice | all used; title is the page `h1` | Match. Absent parts arrive as `""`, so empty notes, the approval block and the pending-tasks state are shown or hidden by CSS on `data-status` / `:empty` instead of extra templates |
| C1 items | `version_item`, `change_request_item` (row columns), `task_item` (+ kind_label, task_status, task_status_label, advance_form) | all used | Match; change-request status text chosen in the template from `status` (M5) |
| C2 list | `proposal`: title, brief, status, status_label, version, detail_url | all used | Match |
| C3 | 303 to detail on success; JSON with `Accept: application/json` | — | Match |
| C4 | 409 → detail + `notice` (conflict, current_version, message, retained) | `notice` | Match; stale comment stays editable, superseded input read-only in `retained` (M3) |
| C5 | 400 → detail with `*_error`, values kept | `actions_*` | Match except `aria-invalid` (M1) |
| C6 | 503 → detail, failure notice, action label becomes «أعد المحاولة» | `notice`, `*_label` | Match |
| C7 | `ui/labels.json` over Arabic defaults: status.*, task_status.*, kind.*, conflict.*, failure, retry, comment_*, invalid_fields | `templates/wp3/labels.json` | Match |
| C8 | flat names above | same names | Match |

### Mismatches for Codex (none blocks the templates; M1–M4 should be settled before live wiring)
- **M1 `aria-invalid`.** Action templates get `*_error` but no `comment_invalid` / `title_invalid` / `brief_invalid` (`true|false`), so a failing field cannot be marked invalid as A1/A2 do; the message is still linked by `aria-describedby`. Please pass the three tokens.
- **M2 Task advance form is built in Python.** `advance_form` markup, classes and wording come from `proposal_view.py`; the button text is the next *status* («مكتمل», «قيد التنفيذ»), which reads as a state, not an action, and gives no kind context to assistive tech. Please render it from a `task_advance` template with `advance_url`, `next_status`, `next_status_label`, `kind_label`, or pass those as `task_item` bindings.
- **M3 Retained input.** The read-only `<textarea>`s are labelled with the raw field key (`aria-label="brief"`) and lack `dir="auto"`. Please use a localized label (e.g. labels `field.title|brief|comment`) and `dir="auto"`.
- **M4 Brand nav on detail.** `proposal_page()` renders with an empty `brand_nav`; the brand switcher (A5) disappears on proposal pages. Please pass the same nav as the brand page.
- **M5 Change-request status label.** `change_request_item` gets `status` but no label; the template picks the text from the token for now. A `status_label` (labels `cr_status.open|resolved`) would keep all wording in labels.
- **M6 Timestamps.** `created_at` / `approved_at` are SQLite `YYYY-MM-DD HH:MM:SS` (UTC, no zone). Prefer ISO 8601 with `Z`; display format waits on D-004. Legacy change requests have `""` (hidden).
- **M7 Action captions.** «إرسال للمراجعة», «اعتماد الإصدار N», «طلب تعديل», «إعادة الإرسال» are server constants; move them to `ui/labels.json` like the other copy.
- **C9 Operator display name** remains open: owner/approver/author show `fixture-pilot-operator`.

### Notes on Codex's frontend gaps (PR #5 comment 7670768296)
- Parity 22/25: expected. `HM_SERVER` in the prototype ports the A1–A7 brand list at `b839f47`; C2 adds link, status and version. It will be re-ported when PR #5 is in `main`.
- `check_pages.cjs` now serves pages over loopback HTTP, so it no longer needs `file://` navigation.
- Prototype console errors: the prototype now declares an empty favicon. `prototype/tokens.css` could not be reproduced here (served from `ui/`, 0 console errors in AR/EN desktop/mobile); the exact static-server command would help.

---
*Earlier review (§1–§4) against `f382c4d`, kept for history. Items C1–C8 are now addressed by the canonical contract above.*

Reviewed: draft PR #5 `backend/wp3-proposal-lifecycle` @ `f382c4d830788bd52462a007a49de99aa5110b1f` (base `4fc9326`), against `main` @ `f257e01` (PR #4 UI) and the J1 prototype (`ui/prototype/`).
Method: read `docs/FRONTEND_CONTRACTS.md` "WP3 local lifecycle", `lifecycle.py`, `server.py`, `store.py`; ran PR #5 merged with `main` in a throw-away worktree (suite OK) and drove every route over HTTP with synthetic input. PR #5's branch was not changed.
Status: **live wiring deferred until the bindings below are agreed.** The UI keeps working on synthetic fixtures.

## 1. Screens and actions → current contract
| J1 step / screen | UI action | PR #5 route (POST, form) | Today's response | Wireable? |
|---|---|---|---|---|
| Brand page: drafts list (A4/A6, live) | create draft | `/brands/{b}/proposals` `title, brief` | 303 → brand page | yes (live) |
| Brand page: draft item | submit for review | `…/proposals/{id}/versions/0/submit` (no fields) | 200 JSON `{version, status}` | **no** — no page to land on (C1, C3) |
| Proposal review (version N of M, history, open request) | view | — | **no GET route** (`/brands/{b}/proposals/{id}` → 404) | **no** (C1) |
| Request changes (reason required) | send | `…/versions/{n}/request-changes` `comment` | 200 JSON / 400 generic | **no** (C1, C3, C5) |
| Revise and resubmit | send new version | `…/versions/{n}/resubmit` `title, brief` | 200 JSON / 400 generic | **no** (C1, C3, C5) |
| Approve "version N" (+ tasks created) | confirm | `…/versions/{n}/approve` (no fields) | 200 JSON `{approval_id, version, status}`; retry → same id | **no** (C1, C3) |
| Production tasks (one per kind, owner, todo → in_progress → done) | advance one step | `…/versions/{n}/tasks/{kind}/advance` `status` | 200 JSON (no task state) | **no** (C1, C3) |
| Stale decision | — | any of the above with an old `{n}` | 409 generic error page | **no** (C4) |
| Storage failure | — | any write | 503 generic error page | **no** (C6) |
| Creative review (B8) | — | not in contract | — | prototype only |

What already fits the UI design: the version in the URL is the version the user read (B3), approval retries return the same approval (B4), four kinds copy/design/video/voice with one owner each (B7), resolve-then-resubmit for change requests, immutable snapshots, generic 404 for out-of-scope proposals.

## 2. Backend contract changes needed for wiring
- **C1 Read route (blocking).** `GET /brands/{b}/proposals/{id}` renders a proposal page (generic 404 when unknown or out of scope, as A3). Bindings, kinds as in the A1–A7 contract (S escaped scalar, K controlled token, F fragment):
  - proposal: `brand_id` K, `status` K (`draft|in_review|changes_requested|approved`), `status_label` S, `version` K (current; 0 = unsubmitted), `version_count` K, `brief` S (current snapshot). The current title is the page `h1` via `page.html` `title`;
  - `versions` F — one `version_item` per snapshot, newest first: `version` K, `title` S, `brief` S, `created_by` S, `created_at` K (ISO), `current` K (`true|false`);
  - `change_requests` F — one `change_request_item` each: `version` K, `comment` S, `requested_by` S, `cr_status` K (`open|resolved`), `cr_status_label` S, `created_at` K (**`change_request` has no timestamp today; add one**), or `change_requests_empty.html`;
  - `approval` F — `approval.html` (`approval_id` K, `approved_version` K, `approver` S, `approved_at` K), or `""` when not approved;
  - `tasks` F — `tasks_pending.html` before approval; after it, `tasks.html` (`approved_version` K, `task_rows` F) with one `task_item` per kind (`kind_label` S, `owner` S, `task_status` K, `task_status_label` S, `advance` F). `advance` is `task_advance.html` for the one valid next step (`kind` K, `next_status` K, `next_status_label` S, plus the route keys), or `task_final.html` when done;
  - `actions` F — the forms valid for the current status, each posting to the route with the current `{n}`: `actions_submit.html` (draft), `actions_review.html` (in review: approve + request changes, with `comment_value` S, `comment_error` S, `comment_invalid` K), `actions_resubmit.html` (changes requested: `next_version` K and the A1-style `title_*` / `brief_*` bindings), or `""` (approved);
  - `notice` F — empty, or `notice_stale.html` (`current_version` K, `attempted_version` K), `notice_invalid.html` (`status_label` S), `notice_failed.html`, `notice_fields.html` (C4–C6).
- **C2 Brand page list (blocking, regression).** PR #5 changes `store.proposals()` to `status='draft'` only. Verified: after `submit`, the proposal disappears from the brand page and the page shows «لا توجد مسودات بعد», with no route to find it again. List every proposal with `proposal_id` K, `status` K, `status_label` S, `version` K and a link to C1 (`proposal.html` gains those bindings); the empty state applies only when the brand has no proposals.
- **C3 Browser responses (blocking).** These are plain HTML form posts; a 200 JSON body leaves the user on raw JSON. Success → **303 to the C1 page** (as draft creation does). Keep JSON only behind `Accept: application/json` if an API client needs it.
- **C4 409 re-render (blocking for B3).** Re-render the C1 page with status 409 and a `notice` carrying `conflict` K = `stale_version` (URL `{n}` ≠ current) or `invalid_transition` (right version, action not allowed now, e.g. approve after changes requested, task skipping a step), plus `current_version` K. Preserve the typed `comment` / `title` / `brief` (escaped) in the re-rendered form. Today both cases return the generic error page «تعارض في الإصدار … يمكنك العودة إلى الصفحة الرئيسية.», which loses the text and does not say what changed.
- **C5 Field errors (blocking for request-changes and resubmit).** Re-render C1 with 400, input preserved and per-field messages, as A1/A2. Today an empty comment or empty resubmit title returns the generic 400 page. `validate_text("comment", …)` validates the comment under the *brief* rules, so codes would be `brief_*`; add `comment_required`, `comment_too_long` (and reuse `title_*`, `brief_*` for resubmit) in `ui/labels.json`.
- **C6 Failed write (blocking for B6).** A storage failure after the brand and proposal are in scope re-renders C1 with status 503, `notice` = not saved, and the form input preserved, so the user can retry. Keep the generic 503 only when the workspace itself is unavailable (no proposal context, no brand data).
- **C7 Labels.** Server reads `status.*`, `task_status.*`, `kind.*`, `conflict.*` and `failure` copy from `ui/labels.json` (the UI owns the wording); `comment_*` codes from C5.
- **C8 Template names.** As staged in `ui/templates/wp3/`: `proposal_page.html`, `proposal.html` (brand-list item, replaces today's), `version_item.html`, `change_request_item.html`, `change_requests_empty.html`, `approval.html`, `tasks_pending.html`, `tasks.html`, `task_item.html`, `task_advance.html`, `task_final.html`, `actions_{submit,review,resubmit}.html`, `notice_{stale,invalid,failed,fields}.html`. Final names are Codex's call; the UI will match.
- **C9 Actor display name.** `created_by`, `requested_by`, `approver` and `owner` hold the fixture ID `fixture-pilot-operator`, which the page would show verbatim. Pass a display name (S) for the operator, e.g. from `ui/labels.json` or the workspace record.
- **C10 Dates.** Timestamps are shown as ISO in a left-to-right `<time datetime>` until a display format is agreed; a localized date needs the digit-style decision (D-004).
- Not needed now: `can_decide` (B5) — the local fixture has a single operator, so every action shows; revisit with real identity.

## 3. UI behaviour
**Stale version (409, `stale_version`).** Nothing was saved. The page shows the current version (title, brief, status) with a focused `role="alert"` notice: «وصلت نسخة أحدث (الإصدار {n}). لم يُعتمد شيء ولم يتغيّر شيء. راجع الإصدار {n} قبل أن تقرر.» The decision buttons are re-rendered for the current version only ("Approve version {n}"), so a second click cannot approve the old one. A typed comment or revision stays in its field. Same layout desktop and mobile; the notice sits above the decision panel.
**Invalid transition (409, `invalid_transition`).** «لم يعد هذا الإجراء متاحًا: حالة المقترح الآن {status}. لم يتغيّر شيء.» with the page reflecting the actual status (e.g. already approved → tasks shown, no decision buttons).
**Failed write (503 in scope).** «لم يُحفظ. لم يتغيّر شيء.» focused notice, the same form with the user's input, primary button «أعد المحاولة». Approve retries are safe (same approval, no duplicate tasks), so the retry needs no extra warning.
**Approval retry (200, same `approval_id`).** Land on the approved page; no "approved again" message, no duplicate tasks.
All notices: Arabic RTL, user text in `<bdi>`, no brand data on generic pages, no colour-only meaning.

## 4. UI-only work (no contract change)
- U1 **Done (staged), aligned to canonical C1–C8 @ `31aca22`.** Templates and labels in `ui/templates/wp3/`; CSS additions in `ui/static/app.css` (D-021, D-022).
- U2 **Done.** `ui/tools/render_wp3.py` ports `proposal_view.render_detail()` and the C2 brand list at `31aca22` and renders 16 fixture pages (every status, 409 stale editable / read-only, 409 invalid, 400 comment / resubmit, 503 approve / resubmit / task, C2 list, generic 404): 134 checks. `ui/tools/check_wp3_server.py` runs the real server: 28 checks. `ui/tools/check_pages.cjs` (loopback HTTP): 176 fixture-page and 143 server-page browser checks. Screens: `screens/wp3-server-*.png`, `screens/wp3-fixture-*.png`.
- U3 Prototype alignment: owner = the workspace operator, one-step task advance, the two 409 messages above.
- U4 Creative review (B8) and permissions (B5) stay prototype-only.
Live wiring (moving templates to `ui/{name}.html`, parity against PR #5's server) starts once C1–C7 are agreed and in `main`.
