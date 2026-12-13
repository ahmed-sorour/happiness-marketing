# WP5 Director templates: bindings for wiring (owner: Claude)

Status: **prepared, not wired**. These templates render the plan, grant and run views from `docs/WP5_DIRECTOR_APP.md` (merged in #10 at `db56505`) against the WP4 service in `director.py` (merged at `22e83f2`), under the binding agreement in #10 comment 7673168796 (`ui/docs/wp5-binding-agreement.md` on #11). No route, presenter, worker or CI file is changed here. Codex owns those, and this document lists what the wiring needs from them.

Everything shown is synthetic. Every Director page carries a non-dismissable synthetic-mode banner with the adapter and catalog revisions (`fixture-v1`, `cedar-v1`). Actual spend is always `$0.000000`. The only cost figures are estimates at the fictional tariff `fixture-usd-v1`.

## 1. How it renders

- Page bodies: `director_plan`, `director_grant` and `director_run`. Each goes in `$body` of `ui/page.html` with the scoped brand navigation, exactly like the WP3 pages.
- Partials are listed in §3. Each one is rendered by the server and passed into a fragment slot (F). Untrusted text is escaped once, as a scalar (S). Tokens (K) are integers, enums, ISO timestamps or URLs built from them.
- Labels:
  - Templates contain no prose. Every label arrives as `$l_<key>`, where `<key>` is the `director.*` key with its prefix removed and `.` and `-` replaced by `_`. For example, `director.plan.title` becomes `$l_plan_title`.
  - The presenter passes all director labels to every director render. The reference is `View.render` in `ui/tools/director_view.py`.
  - Labels are plain text and are escaped once. In labels with `{placeholders}`, the escaped label is filled with values that are already escaped.
- Arabic labels are in `ui/labels.json` (247 `director.*` keys plus `actor.local-worker`). English labels are in `ui/labels.en.json`, with the same key set. `render_wp5.py` checks that the two sets match.
- Reference presenter: `ui/tools/director_view.py`.
  - It turns the outputs of `Director.preview()` and `Director.inspect()`, plus a grant row, into page bodies.
  - It is **not served**. It is offered so the presenters Codex writes can be compared against it, or adopted.
  - It mirrors the agreed derivations:
    - budget denial is shown as a failed step with no attempt;
    - reserved tokens count running attempts only;
    - unknown attempts are non-running attempts with no reported usage;
    - the estimate is marked partial whenever usage is unknown;
    - epoch values are shown as ISO `Z`;
    - a skipped step names its failed prerequisite;
    - `refresh_after` is set from `next_wake`;
    - the rerun link opens a new plan.

## 2. Behaviour the templates rely on

| Area | What the template does | What the server must provide |
| --- | --- | --- |
| Forms | Authorize, start, cancel and revoke are POST forms. Each carries a hidden `request_key`. Cancel and revoke open a JavaScript-free `<details>` confirmation step first. | Mint an opaque key per rendered form. After a 503, re-render the **same** key and include a link to the receipt (`notice.unavailable` plus `notice.receipt`). |
| Validation | Ceiling errors re-render with the typed value, `aria-invalid="true"` and a message. A missing confirmation marks the checkbox invalid. | Return 400 with `ceiling_error` or `confirm_error` (label text). |
| Notices | `director_notice` uses `role=alert` and `data-focus`, so `page.html` focuses it on load. Kinds: `stale_preview`, `approval_mismatch`, `closed`, `key_conflict`, `expired`, `revoked`, `unavailable`. | Map refusals to these kinds: 409 for `stale_preview`, `closed`, `expired`, `revoked` and `approval_changed`; 503 for storage. |
| Live run | `#run-live` holds status, steps, graph, artifacts and usage. A small script re-fetches the same URL every `data-refresh-after` seconds. It replaces the region only when focus is outside it and no `<details>` is open, and it announces status changes in `#run-announce`. It only reads; it never posts. | `GET /execution-runs/{id}` must stay read-only and idempotent. Set `refresh_after` = seconds to `next_wake`, at least 1, and empty when the run is terminal. |
| Graph | The SVG is drawn from the steps table (`data-node`, `data-needs`, `data-state`). It mirrors in RTL and turns vertical below 600px. The table remains the no-script fallback. | Node rows in plan order with their parent keys. |
| Audit | The audit is ascending, outside the live region, with start/previous/next links (`?cursor=&limit=#audit`). Next appears only when the page is full; otherwise the page says it is caught up. | Per-run ordinals and `next_cursor`. Previous is computed as `max(0, cursor − limit)`. No correlation tokens or request hashes are rendered. |
| Actors | Labels come from `actor.<id>`; an unknown id is shown as-is inside `<bdi>`. | **Worker events use the separate actor `local-worker`** (agreement R; see §4). |
| Artifacts | Collapsible, with the text `dir=auto` and escaped once. Each has metadata, inputs linked to their producing artifacts, and the raw canonical JSON in `<pre>`. | Artifact rows for every generation that succeeded, including in failed or cancelled runs. |

## 3. Binding table

Generated from `CONTRACT` in `ui/tools/render_wp5.py`, which checks it against the files. `$l_*` label slots are not listed.

| Template | Tokens (K) | Escaped scalars (S) | Server-rendered fragments (F) |
| --- | --- | --- | --- |
| `director_synthetic.html` | — | `adapter`, `catalog` | — |
| `director_plan.html` | `proposal_url`, `approved_version`, `approval_id`, `lifetime_minutes`, `attempt_limit`, `lease_seconds` | `proposal_title`, `digest`, `digest_short`, `ceiling_tokens`, `versions` | `synthetic`, `notice`, `ceiling_form`, `plan_steps`, `cost`, `authorize_panel` |
| `director_plan_step.html` | `node_key`, `step_number` | `node_label`, `role_label`, `capability_label`, `schema`, `needs_text`, `task_text` | — |
| `director_plan_cost.html` | — | `estimate_max_usd`, `actual_usd`, `tariff` | — |
| `director_ceiling_form.html` | `plan_url`, `approved_version`, `approval_id`, `ceiling_invalid` | `ceiling_value`, `ceiling_error` | — |
| `director_authorize_form.html` | `authorize_url`, `approved_version`, `approval_id`, `ceiling`, `confirm_invalid` | `request_key`, `digest`, `allow_limits`, `confirm_error` | — |
| `director_grant_link.html` | `grant_state`, `grant_url` | `grant_done`, `grant_state_label`, `grant_note` | — |
| `director_grant.html` | `proposal_url`, `plan_url`, `grant_id`, `grant_state`, `approval_id`, `approved_version`, `issued_at`, `expires_at`, `attempt_limit` | `proposal_title`, `grant_state_label`, `actor_label`, `expires_hint`, `ceiling_tokens`, `digest`, `digest_short` | `synthetic`, `notice`, `grant_alert`, `run_link`, `start_form`, `revoke_form` |
| `director_grant_alert.html` | `tone` | `text` | — |
| `director_run_link.html` | `run_url`, `status` | `run_text`, `status_label` | — |
| `director_start_form.html` | `start_url` | `request_key` | — |
| `director_revoke_form.html` | `revoke_url` | `request_key`, `revoke_note` | — |
| `director_cancel_form.html` | `cancel_url` | `request_key`, `cancel_note` | — |
| `director_notice.html` | `tone`, `notice_kind` | `notice_text` | `notice_action` |
| `director_link.html` | `link_class`, `link_id`, `href` | `text` | — |
| `director_run.html` | `proposal_url`, `plan_url`, `grant_url`, `grant_id`, `run_id`, `run_url`, `status`, `refresh_after`, `progress_percent`, `created_at`, `finished_at`, `next_wake`, `estimate_partial`, `ceiling_bar`, `unknown_attempts` | `proposal_title`, `status_label`, `progress_text`, `estimate_label`, `estimated_usd`, `estimated_microusd`, `actual_usd`, `ceiling_percent`, `ceiling_text`, `settled_tokens`, `reserved_tokens`, `used_tokens`, `formula_text`, `audit_range` | `synthetic`, `notice`, `cancel_form`, `run_notice`, `node_rows`, `artifacts`, `partial_note`, `usage_rows`, `unknown_note`, `audit_rows`, `audit_start`, `audit_prev`, `audit_next` |
| `director_node_row.html` | `node_key`, `dependency_keys`, `state` | `role_label`, `dependency_labels`, `state_label`, `attempt_text`, `task_text` | `node_name`, `last_result`, `detail` |
| `director_chip.html` | `state` | `label` | — |
| `director_time_note.html` | `at` | `label` | — |
| `director_text_note.html` | `note_class` | `text` | — |
| `director_run_notice.html` | `tone`, `kind` | `title`, `text` | `rerun` |
| `director_rerun.html` | `rerun_url` | — | — |
| `director_artifact.html` | `node_key` | `node_label`, `format`, `text`, `role_label`, `generation_text`, `task_text`, `digest`, `raw_json` | `inputs_html` |
| `director_event.html` | `seq`, `at` | `actor_label`, `event_label`, `node_label`, `generation_text` | — |
| `director_usage_row.html` | `unknown`, `generation` | `node_label`, `input_text`, `output_text`, `charged_text`, `estimate_text` | `result_chip` |
| `director_empty.html` | — | `text` | — |
| `director_empty_row.html` | `columns` | `text` | — |
| `director_list_empty.html` | — | `text` | — |
| `director_executions.html` | — | — | `plan_link`, `execution_items`, `more_link` |
| `execution_item.html` | `grant_state`, `grant_url` | `grant_state_label`, `grant_text` | `run_link` |

## 4. Coordination items for Codex

1. **Page language and direction.** `page.html` hard-codes `lang="ar" dir="rtl"` and an Arabic title suffix. English Director pages need a page-level binding: either `$lang`, `$dir` and `$title_suffix`, or a server-chosen locale. `render_wp5.py` stands in for this with a string replacement, for fixtures only. Until the binding exists, the served pages are Arabic only.
2. **Locale selection.** `ui/labels.en.json` is new. Which locale applies (an operator setting, a query parameter or `Accept-Language`) is a decision for Codex and Ahmed. The templates do not change either way.
3. **Proposal page entry point.** `proposal_page.html` needs one new slot, `$executions`, holding `director_executions`. It lists the proposal's grants and runs and links to a new plan when the proposal is approved. That slot is not added here: an unknown slot would break `substitute` for the live server. Codex adds the slot and the presenter together.
4. **Worker identity.** `Director` stamps the instance actor (`fixture-pilot-operator`) on every event. The agreement asks that worker operations (`claim`, `settle`, `retry`, `finish`, `deny`, and `close` on expiry) be recorded as `local-worker`. The fixtures set `.actor` on a second instance to show the result; the served worker needs the equivalent.
5. **Plan cost (F1, revised).** `preview()` has no input token counts, so the plan cannot honestly show an "expected" cost. The plan therefore shows an **upper bound** from the ceiling at the highest fictional rate, ⌈ceiling × 200,000 / 10⁶⌉ micro-USD, and actual spend of $0. If Codex later exposes per-node reservations at preview time, an expected figure can be added as a separate, labelled metric.
6. **Labels in every render.** The presenter passes the label fields to every director template. Alternatively, a server helper can merge them, as `View.render` does.
7. **CI (proposal only; workflow edits are Codex's).** Add `python3 ui/tools/render_wp5.py "$RUNNER_TEMP/wp5"` to the render step. In the browser job, run:
   - `node ui/tools/check_wp5_pages.cjs "$RUNNER_TEMP/wp5" "$RUNNER_TEMP/shots-wp5" "$axe_bundle"`;
   - `check_pages.cjs` on `"$RUNNER_TEMP/wp5/ar"`.

   The expected axe scans are 2 × the page count in each run.

## 5. Fixture scenarios (`render_wp5.py`)

Every scenario runs against the real `Director` on a temporary SQLite database with a controlled clock, and is rendered in Arabic and English (47 pages in all; the proposal page is rendered in Arabic only):

- **Plan:** preview, 400 invalid ceiling, 400 missing confirmation, 409 stale preview, authorized (links to the receipt), new plan after a used grant.
- **Grant:** active, 503 on start (same key plus a receipt link), used (running), revoked, expired.
- **Run:**
  - running;
  - retrying (backoff plus a lease);
  - succeeded with a transient attempt (partial estimate);
  - succeeded with a 409 closed notice;
  - partial failure (a failed step, a skipped dependent, an independent step that succeeded, and Arabic artifact text containing markup);
  - budget denial;
  - cancelled, revoked, expired;
  - audit first, middle and last pages (limit 8).
- **Proposal page:** the execution section (as it would appear once item 3 is wired).

## 6. Wiring plan

When Codex's routes and presenters land:
1. Run `render_wp5.py`'s contract checks against the served templates.
2. Add an HTTP check modelled on `check_wp3_server.py`. It copies the tree, starts the server with a temporary database, and walks the scenarios:
   - preview → authorize → start → worker steps → cancel / revoke, plus duplicate submits and 503 recovery;
   - checks status codes, notices, focus, escaping and no writes on GET.
3. Run `check_wp5_pages.cjs` on the served pages. Until then nothing here is reachable from `server.py`.
