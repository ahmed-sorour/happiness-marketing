# WP5 Director templates (owner: Claude)

**Status: wired and merged.** PR #15 merged the templates to `main` at `bc0905e` (merge commit `8e5f938`, 2026-12-14). They are served by the production renderer in Arabic and English.
- The templates bind the named slots that `director_web.py` passes to `director_*` and `execution_item`. `check_wp5_server.py` requires the recorded slots to equal `render_wp5.SERVED` for all 14 templates.
- History: first staged against #12 `3213f83`, then followed `955b230` (localized notices, usage-row fields, `director_chip`) and `a449d45` (R1–R3). #12's `b2e12dc` fixed the `server.py` start-up crash (`Worker(…, lang=…)`) that `a449d45` had introduced.
- The bodies do not repeat the view title, which `page.html` renders as the h1, and artifact captions are not headings (#14 `b91d08f`, `d51b930`).

## 0. Status at `main` `8e5f938`

| Item | State |
| --- | --- |
| R1 label binding, R2 locale, shell and titles, R3 model strings | Landed (#12). Served with no stand-in in Arabic and English. |
| `python3 server.py [--lang ar\|en]` | Starts and serves (fixed in #12 `b2e12dc`; checked by `test_cli_starts_worker_and_serves_workspace` and `check_wp5_http.py`). |
| R6 / PR12-04 (separate worker in the test), R7 (CI) | Landed. CI job `wp5-closure` runs `check_wp5_server.py`, `check_wp5_http.py` and the bilingual browser and axe suites. |
| Reviews | Codex and Antigravity approved `bc0905e` for the local synthetic scope (#15 comments 7676780529 and 7676891503). PR15-01 (LOW) is this status update. |
| R5 (`$execution_items` slot in `proposal_page.html`) | Open (frontend). `server.py` still appends the slot when the template lacks it; adding it to the template makes that fallback a no-op. |
| R4 (`proposal_url`, `proposal_title` and a finer `ceiling_percent` in the template slots) | Optional. |
| Manual assistive-technology testing | Not done. Only automated axe, focus and keyboard checks have run. |

Contract basis:
- `docs/WP5_DIRECTOR_APP.md` (merged in #10 at `db56505`);
- the binding agreement (#10 comment 7673168796, `ui/docs/wp5-binding-agreement.md` on #11);
- the WP4 service in `director.py` (`22e83f2`).

Everything shown is synthetic. Every Director page carries a non-dismissable synthetic-mode banner. Actual spend is always `$0`, and the only cost figures are estimates at the fictional tariff.

## 1. How the overlay binds

- **Page bodies:**
  - `director_plan`, `director_grant` and `director_run`;
  - `director_notice`, the body for 409, 403 and 503 command outcomes.
- **Partials:**
  - rows: `director_node_row` (used on both the plan and the run), `director_artifact`, `director_event`, `director_usage_row`;
  - `director_chip`, which #12 renders into each usage row's `result_chip`;
  - forms: `director_{authorize,start,cancel,revoke}_form`;
  - proposal page: `execution_item`.
- **Slots.** Names and escaping follow #12's `present()`:
  - fragments are `*_form`, `run_link`, `grant_link`, `inputs_html`, `hidden_inputs`, `*_invalid_attr` and the rendered row lists;
  - every other slot is a scalar escaped once.
- **Unused #12 slots.** #12's fallback `$body` is never bound. Neither are the slots carrying Arabic text that #12 hard-codes (`button_label`, `notice_text`, `revoke_note`, `synthetic_label`).
- **Labels.** Template prose comes from `$l_*` labels (§2).
- **Conditional copy without template logic.** Text that depends on state comes from labels switched by `data-*` attributes and CSS, the same pattern as WP3's `.when-approved`. Hidden alternatives are `display: none`, so assistive technology does not read them. This covers:
  - the closure reason (`data-close-reason`);
  - the run outcome (`data-status`). On a failed run, #12's localized `run_notice` (which step failed, after how many attempts, or that the ceiling refused it) is shown under the outcome;
  - the receipt state (`data-grant-state`);
  - the notice kind (`data-notice`);
  - optional links with an empty URL (`a[href=""]`);
  - empty times and labels.
- **Authorization confirmation.** It is a `required` checkbox **without a name**. Browsers enforce it without JavaScript, and the POST carries only #12's fields: `read_form` rejects unknown fields with 400.
- **Headings.** Since `a449d45`, #12 passes the view title (`director.{plan,grant,run,notice}.title`) to `page.html`, which renders it as the h1. The bodies add no heading of their own at that level, and the breadcrumb's last item carries the record number (`aria-current`). Every check requires exactly one h1 and no two headings with the same text; the per-artifact “Text” caption is a paragraph, not an h3, so six artifacts do not add six identical headings. Only notice pages carry `data-focus` (PR12-01).
- **Relative links.** The run page builds proposal and plan links from `proposal_id` with relative URLs (`../proposals/$proposal_id`). Refresh links to `$run_id`.

## 2. Labels

- **Model labels** are the unprefixed keys `director_web.label()` reads: `node.*`, `role.*`, `ns.*`, `rs.*`, `as.*`, `ev.*`, `actor.local-worker` and `grant.{active,used,revoked,expired}`.
  - In `ui/labels.json` they override #12's built-in Arabic defaults, because `server.py` already runs `director_web.LABELS.update(LABELS)`.
- **Template labels** are `director.*`. A template sees each as `$l_<key without "director." with . and - → _>`. They are plain text, escaped once.
- **Presenter labels** are `director.usage.*`, `director.button.*`, `director.link.*`, `director.notice.text.*`, `director.error.invalid_ceiling`, `director.list_sep`, `director.art.synthetic_label`, `director.cost.actual_value` and `director.page_title`. They replace strings that #12 hard-codes in Arabic in its models (R3).
- `director.run.failed_detail` and `director.run.failed_budget` (with `{step}` and `{n}`) and `director.usage.unknown` are already read from the catalog by #12 at `955b230`. Its `label()` now prefers a `director.`-prefixed key over the unprefixed one; no key in either catalog collides.
- **Catalogs:**
  - `ui/labels.json` holds Arabic, as served. The 36 WP3 keys are unchanged; WP5 keys are added only.
  - `ui/labels.en.json` holds English for every WP5 key. It is new.
  - `render_wp5.py` checks that both catalogs have the same `director.*` keys, that every template label is used, and that each model-label group is complete.
- **Reference presenter.** `ui/tools/director_view.py` mirrors #12's models field for field. It differs only where R1 and R3 ask #12 to change, and `render_wp5.py` asserts that its models carry exactly the keys in `SERVED`.
- **`SERVED` is verified, not only transcribed.** With `--label-fields`, `check_wp5_server.py` records the fields #12 passes to each template over its whole suite and requires them to equal `SERVED` exactly.

## 3. Validation against #12's served-state matrix

`python3 ui/tools/check_wp5_server.py REPO OUT --ui ui [--label-fields]` copies a checkout and overlays this `ui/`. It runs the backend suite and #12's `test_director_web.ApplicationTest.test_served_browser_states`, then checks every served page. `--label-fields` stands in for R1.

| Run on #12 `955b230` with this overlay | Result |
| --- | --- |
| Without R1 | Backend suite fails; served-state matrix fails with `KeyError: 'l_…'`. No page renders. |
| With R1 (`--label-fields`) | Backend suite: 32 tests OK. Served matrix: OK, 16 pages (preview, invalid ceiling, active grant, 503, running, retrying, succeeded with a partial estimate, three audit pages, budget denial, cancelled, partial failure, expired, revoked, stale). Per-page checks: one h1 and one view title, no unbound slot, overlay banner, no fallback body, focus only on notices. The slots #12 passes equal `SERVED` for all 14 templates. |
| Browser checks on those 16 served pages | `check_wp5_pages.cjs`: 434 passed, 0 failed. `check_pages.cjs` (the CI loop #12 adds): 176 passed, 0 failed, including axe WCAG 2.2 AA at 1280 and 390. |

### Direct HTTP workflows (`check_wp5_http.py`)

`python3 ui/tools/check_wp5_http.py COMBINED OUT [--lang ar|en|both] [--stand-ins]` first starts the shipped `server.py` once per language, then runs a combined checkout (#12's backend with this `ui/`). It starts the real `WorkspaceServer` and the local `Worker` thread, as `server.py`'s `__main__` does, through a launcher. The launcher adds:
- `WorkspaceServer(lang=...)` when the backend has it (`a449d45` and later); the R1 and R2 stand-ins are used only with `--stand-ins`, for older heads;
- three test controls, driven by files: pause the worker, shift the clock, and fail the next start once with 503.

It changes no backend file. It posts the forms the pages render (action plus named inputs), as a browser does.

| Workflow (each in Arabic and English) | Asserted |
| --- | --- |
| Plan | 200 with the authorize form. Title escaped once. Confirmation required and unnamed. `?ceiling=abc` returns 400 with the field marked invalid and nothing to authorize. Arabic-Indic digits are accepted. |
| Authorize | 303 to the receipt. A replay returns the same receipt. The same key with different content returns a 409 key-conflict notice. A stale digest returns a 409 stale notice with a link to the current state. Afterwards the plan shows a receipt link and no second form. |
| Receipt and start | Active receipt offers start and revoke. A start while unavailable returns a 503 notice, focused, whose retry form resends the same key (303). A start replay returns the same run. While the run is running, the receipt shows "used" with the run linked, revoke still offered and no second start. |
| Monitoring | Running with refresh and cancel. The real worker finishes it: 6/6 steps, 6 artifacts linked from their steps, actual `$0`, six measured attempts, no failure detail, new-plan link. |
| Audit | Following the rendered "next" links at `limit=4` gives contiguous events from 1. The last page offers start and previous. The server offers "next" after any full page (a live log), so one page past the end reads "caught up". |
| Cancel | 303 back to the run, closed as cancelled, cancel no longer offered. A replay is a no-op. A new key on a closed run is also a no-op. |
| Revoke | Receipt revoked, nothing more offered. Its run closes with reason revoked. Starting it again returns a 409 closed notice. |
| Budget | A ceiling of 40 fails the run, and the localized notice says the step was refused before its first attempt. |
| Expiry | With the clock shifted past the lifetime, the worker closes the run as expired. The receipt reads expired and offers nothing to start. |
| Proposal and 404 | One history item per authorization, each linked. An unknown run returns 404. |
| Every page | One h1, no repeated heading text, no unbound slot, synthetic banner, `data-focus` only on notices. |
| Shipped entry point | `python3 server.py --lang ar|en` starts and serves the workspace in that language (the suite never runs `__main__`). |
| English | Director content is English. Since `a449d45` no Arabic remains; any Arabic outside the known R3 list fails the check. |
| Keyboard (`check_wp5_live.cjs`, Chromium at 1280 and 390) | Tab reaches the confirmation with a visible focus ring; Space checks it; Enter authorizes. Tab then Enter starts the run. Tab, Enter, Tab, Enter goes through the cancel confirmation and cancels. No console errors. |

The saved pages also pass `check_wp5_pages.cjs` (axe, direction, overflow, graph, notices) and, for Arabic, `check_pages.cjs`.

## 4. Requests to Codex (#12)

**R1 — required.** Pass the label fields to every `director_*` and `execution_item` render. The minimal form is one wrapper in `server.render`, as in the `--label-fields` shim:
```python
if template_name.startswith("director_") or template_name == "execution_item":
    fields = {**DIRECTOR_LABEL_FIELDS, **fields}   # "l_" + key[9:] with . and - → _, escaped, for director.* keys
```
For English, the catalog is chosen per request. Whether that comes from an operator setting or `Accept-Language` is Codex's and Ahmed's decision; the templates are the same either way.

**R2 — page shell.**
- Use a per-view title instead of the fixed «مدير التسويق»: `director.plan.title`, `director.grant.title`, `director.run.title`, `director.notice.title`.
- Add `$lang` and `$dir` to `page.html` for English. `render_wp5.py` stands in for this with a string replacement.

**R3 — localize model strings** #12 hard-codes in Arabic. Each should come from the catalog:

| Model field | Label key |
| --- | --- |
| `estimate_label` | `director.usage.estimate` / `director.usage.partial` |
| `estimate_text`'s `µUSD` unit (minor; it is shown left-to-right) | a unit label, if wanted |
| `actual_usd` | `director.cost.actual_value` |
| `synthetic_label` | `director.art.synthetic_label` |
| `button_label` | `director.button.*` |
| link texts in `grant_link`, `run_link` and the proposal history | `director.link.*` |
| `notice_text` | `director.notice.text.*` |
| `ceiling_error` | `director.error.invalid_ceiling` |
| the `", "` joining `dependency_labels` | `director.list_sep` («، » in Arabic) |
| `inputs_html` link text, which shows node keys today | node labels |
| proposal-history run link «تشغيل {id} · {status}» and the receipt's «عرض التشغيل» / «عرض التفويض» | `director.link.run` / `director.link.grant` |

The overlay already avoids the strings it can (buttons, notices, synthetic chip). Those that reach the page are `estimate_label`, the link texts, the separator and the ceiling error. Unknown usage and the failed-run detail are read from the catalog since `955b230`.

**R4 — fields to add later.** These are optional: the overlay does not bind them yet, so nothing breaks.
- `proposal_url` on the grant model. Today the receipt's breadcrumb cannot link to the proposal.
- `proposal_title` on the run model.
- A finer `ceiling_percent`. Integer division shows 0% for 678 of 100,000 tokens.

**R5 — proposal page.** #12 appends `$execution_items` to `proposal_page` when the slot is missing. After #12 merges, the overlay adds the slot inside a titled section. Adding it now would break `main`, where `proposal_view` does not pass it.

**R6 — test note.** `test_served_browser_states` sets `actor = "local-worker"` on `self.director`, then starts later runs with that same instance. Those runs' start events are therefore credited to the worker instead of the operator (visible on the budget-denial page). A separate worker instance keeps the matrix faithful to `director_worker.tick`.

**R7 — CI** (workflow edits are Codex's). After merge, add these to the job:
- `python3 ui/tools/render_wp5.py "$RUNNER_TEMP/wp5-fixtures"`;
- `node ui/tools/check_wp5_pages.cjs` on it and on the served `"$RUNNER_TEMP/wp5"` (the served pages need a parent directory containing `ar/`);
- `check_pages.cjs` on `wp5-fixtures/ar`.

`check_wp5_server.py` is not needed in CI once R1 is in the code.

## 5. Binding table

Generated from the templates and from `SERVED` in `ui/tools/render_wp5.py`, which transcribes #12's slots. `$l_*` label slots are not listed.

| Template | Slots bound (all served by #12 at `955b230`) | #12 slots left unused |
| --- | --- | --- |
| `director_artifact.html` | `digest`, `format`, `generation`, `inputs_html`, `node_key`, `node_label`, `raw_json`, `task_id`, `text` | `synthetic_label` |
| `director_authorize_form.html` | `action_url`, `confirm_error`, `confirm_invalid_attr`, `hidden_inputs` | `approval`, `button_label`, `ceiling`, `digest`, `request_key`, `version` |
| `director_cancel_form.html` | `action_url`, `hidden_inputs` | `button_label`, `confirm_error`, `confirm_invalid_attr`, `request_key` |
| `director_chip.html` | `label`, `state` | — |
| `director_event.html` | `actor`, `actor_label`, `at`, `event_label`, `generation`, `node_label`, `seq` | — |
| `director_grant.html` | `actor_label`, `approval_id`, `approved_version`, `attempt_limit`, `ceiling_tokens`, `digest`, `expires_at`, `grant_id`, `grant_state`, `grant_state_label`, `issued_at`, `proposal_title`, `revoke_form`, `run_link`, `start_form` | `body`, `receipt_url`, `revoke_note` |
| `director_node_row.html` | `artifact_url`, `attempt_number`, `blocked_by_label`, `dependency_keys`, `dependency_labels`, `failure_reason_label`, `last_result`, `last_result_label`, `lease_deadline`, `max_attempts`, `next_attempt_at`, `node_key`, `node_label`, `role_label`, `state`, `state_label`, `task_id` | `operation`, `parents`, `role`, `schema` |
| `director_notice.html` | `notice_kind`, `receipt_url`, `retry_form` | `body`, `notice_text` |
| `director_plan.html` | `approval_id`, `approved_version`, `attempt_limit`, `authorize_form`, `ceiling_error`, `ceiling_invalid_attr`, `ceiling_tokens`, `ceiling_value`, `digest`, `grant_link`, `lease_seconds`, `lifetime_minutes`, `node_rows`, `proposal_id`, `proposal_title` | `body`, `ceiling_form`, `confirm_error`, `confirm_invalid_attr`, `notice`, `receipt_url`, `versions` |
| `director_revoke_form.html` | `action_url`, `hidden_inputs` | `button_label`, `confirm_error`, `confirm_invalid_attr`, `request_key` |
| `director_run.html` | `actual_usd`, `artifact_rows`, `audit_next_url`, `audit_prev_url`, `audit_range`, `audit_rows`, `audit_start_url`, `cancel_form`, `ceiling_percent`, `ceiling_tokens`, `close_reason`, `created_at`, `estimate_label`, `estimated_microusd`, `estimated_usd`, `finished_at`, `grant_id`, `grant_url`, `next_wake`, `node_rows`, `progress_done`, `progress_total`, `proposal_id`, `refresh_after`, `rerun_url`, `reserved_tokens`, `run_id`, `run_notice`, `settled_tokens`, `status`, `status_label`, `tariff`, `unknown_attempts`, `usage_rows`, `used_tokens` | `approved_version`, `body` |
| `director_start_form.html` | `action_url`, `hidden_inputs` | `button_label`, `confirm_error`, `confirm_invalid_attr`, `request_key` |
| `director_usage_row.html` | `charged_text`, `estimate_text`, `generation`, `input_text`, `node_key`, `node_label`, `output_text`, `result_chip`, `status`, `unknown` | `charged`, `estimated_microusd`, `input_tokens`, `output_tokens`, `reserved`, `status_label` |
| `execution_item.html` | `grant_id`, `grant_state`, `grant_state_label`, `grant_url`, `run_link` | `run_id`, `run_url`, `status_label` |

## 6. Fixture scenarios (`render_wp5.py`)

The real `Director` runs on temporary SQLite with a controlled clock, and the worker on a separate `local-worker` instance. Every scenario renders in Arabic and English (50 pages):

- **Plan:** preview; 400 for a non-numeric ceiling and for 0; Arabic-Indic digits; authorized (links to the receipt).
- **Notices:** 409 stale, 409 closed, 409 key conflict, 503 on start (same key in the retry form, plus a link to the current state).
- **Grant:** active; used while its run is running; revoked; expired.
- **Run:**
  - running; retrying (backoff plus a lease);
  - succeeded with a transient attempt (partial estimate);
  - partial failure (a failed step, a skipped dependent, an independent step that succeeded, and an Arabic artifact containing markup);
  - budget denial;
  - cancelled, revoked, expired;
  - audit first, middle and last pages (limit 8).
- **Proposal:** the execution-history fragment.

## 7. Commands

```bash
python3 ui/tools/render_wp5.py /tmp/ui-wp5
node ui/tools/check_wp5_pages.cjs /tmp/ui-wp5 /tmp/ui-wp5-shots path/to/axe.min.js
node ui/tools/check_pages.cjs /tmp/ui-wp5/ar /tmp/ui-wp5-ar-shots path/to/axe.min.js
python3 ui/tools/check_wp5_server.py PATH/TO/pr12-checkout /tmp/ui-wp5-served --ui ui --label-fields
python3 ui/tools/check_wp5_http.py PATH/TO/combined-checkout /tmp/ui-wp5-http
node ui/tools/check_wp5_pages.cjs /tmp/ui-wp5-http /tmp/ui-wp5-http-shots path/to/axe.min.js
node ui/tools/check_pages.cjs /tmp/ui-wp5-http/ar /tmp/ui-wp5-http-ar-shots path/to/axe.min.js
node ui/tools/check_wp5_pages.cjs /tmp/ui-wp5-served /tmp/ui-wp5-served-shots path/to/axe.min.js
```
