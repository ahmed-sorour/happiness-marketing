# WP5 · Frontend binding agreement for `docs/WP5_DIRECTOR_APP.md`

**Contract reviewed.** Draft #10 at `decc560d1cbb4998d9fffb9367457f6fd89a8c75` (baseline main `22e83f2`: WP3 frontend `cdc7c2e`, WP4 Director `22e83f2`). Also covered: Gemini's guardrails WP5-01 to WP5-03 on that head.
**Owner.** Claude (ui/). Contract, routes, presenters and CI: Codex. Decision: Ahmed.
**Evidence.** The synthetic prototype in `ui/prototype/wp5/` simulates `director.py` and follows this agreement. `ui/tools/check_wp5.cjs` runs 4052 checks, all passing.

**Verdict.** The routes, the role split, the worker model and the request contract are **agreed**. Wiring can start once the additions marked **R** below are in the implementation. Items marked **O** are optional, and the UI degrades as stated if they are declined. This agreement supersedes my F1–F14 comment on `9731ae0`: F4 is withdrawn and the rest are folded in below.

## Presenter pattern

The templates stay flat `string.Template` files. As with `proposal_view.render_detail`, the presenter renders Claude's partial templates and passes the results into fragment slots. Partials receive only escaped scalars or other partials. All labels are resolved server-side from `ui/labels.json`. All times are UTC ISO `YYYY-MM-DDTHH:MM:SSZ`, or `""` when absent (M6 and WP5-02). Numbers are pre-formatted.

## 1 · Plan, grant and run navigation — agreed

- There are three page bodies: `director_plan`, `director_grant` and `director_run`. No other routes are needed.
- **Run page sections.** Graph, artifacts, audit and usage are sections of `director_run`, reached by an in-page section list (`#steps #graph #artifacts #audit #usage`). The prototype's separate views are only for exploring the design.
- **Artifacts.** Each artifact is an expandable section within the run page, so there is no artifact route.
- **Breadcrumbs:** brand › proposal › execution plan › authorization #g › run #r.
- **R.** The proposal detail page gets an `execution_items` slot: a paginated list built from `execution_item.html`, containing grant #, `grant_state_label`, run #, `status_label` and links. Recovery must not depend on browser history.
- **O.** The agent registry view (F9) is deferred to WP6. Until then, the roster stays in the docs and the prototype.

## 2 · Agent execution monitoring — agreed with additions

- **R.** `director_run`: `run_id`, `grant_id`, `grant_url`, `proposal_id`, `approved_version`, `status`, `status_label`, `created_at`, `finished_at`, `progress_done`, `progress_total`, `next_wake`, `refresh_after` (seconds until `next_wake`, `""` when terminal), `cancel_form`, `run_notice`, `node_rows`.
- **R.** `director_node_row.html` (one per node):

  | Binding | Notes |
  |---|---|
  | `node_key`, `node_label` | |
  | `role_label` | |
  | `dependency_keys`, `dependency_labels` | keys are space-separated |
  | `state`, `state_label` | CSS takes the tone from `data-state` |
  | `attempt_number`, `max_attempts` | |
  | `last_result`, `last_result_label` | |
  | `lease_deadline`, `next_attempt_at` | |
  | `blocked_by_label` | transitive failed ancestor, for skipped nodes |
  | `failure_reason_label` | |
  | `task_id` | |
  | `artifact_url` | `""` when there is none |

- **Refresh.** Pages work without JavaScript through a plain "Refresh" link. Claude's progressive script refetches the same GET every `refresh_after` seconds, swaps only the live region while focus is outside it, and announces only status changes. It is read-only and never drives `step` (the worker does).
- **R.** The worker runs under its **own system identity** (for example `local-worker`, displayed as «النظام (عامل محلي)» / "System (local worker)"). `Director.event` stamps the instance's actor, so if the worker is built with the operator's identity, the audit would credit the human with claims, retries and expiry. Human events are authorize, start, cancel and revoke. Everything else is the worker.
- **O.** The graph is drawn from the node rows' `data-node`, `data-needs` and `data-state` by a small script. The table is always rendered.

## 3 · Audit pagination — agreed as merged (F4 withdrawn)

- Keep `inspect(run, cursor, limit)` as merged: oldest first, `seq > cursor`, contiguous per-run ordinals. A descending cursor is not needed.
- **R.**
  - `audit_rows` uses `director_event.html` with `seq`, `at`, `actor_label`, `event_label` (`ev.{operation}.{reason}`) and `node_label`/`generation`.
  - `audit_range`.
  - Plain links:
    - `audit_start_url` (`cursor=0`, empty on the first page);
    - `audit_prev_url` (`cursor=max(0, cursor−limit)`, covering WP5-03);
    - `audit_next_url` (`cursor=next_cursor`, empty when the page is short or empty, which means caught up).
  - Limit: default 50, range 1–100. Query parsing follows WP5-01.
- The script's "Load more" appends rows and dedupes by `seq`. Focus moves to the range text after a page change. `correlation`, claims and request keys never appear.

## 4 · Authorization and receipt recovery — agreed with additions

- **R.** `director_plan`:
  - `proposal_id`, `proposal_title`, `approved_version`, `approval_id`, `digest`, `ceiling_tokens`, `lifetime_minutes`, `attempt_limit`, `lease_seconds`, `versions`, `node_rows` (plan variant), `notice`;
  - `ceiling_form`: `ceiling_value`, `ceiling_error`, `ceiling_invalid_attr`. An invalid ceiling re-renders the plan with 400, not a bare error page. The server accepts Arabic-Indic digits.
  - `authorize_form`: hidden `request_key`, `version`, `approval`, `ceiling`, `digest`; plus `confirm_error`, `confirm_invalid_attr`. When a grant already exists, `grant_link` replaces this form.
- **R.** `director_grant`:
  - `grant_id`, `grant_state` (active · used · revoked · expired), `grant_state_label`, `proposal_title`, `approval_id`, `approved_version`, `actor_label`, `issued_at`, `expires_at`, `ceiling_tokens`, `attempt_limit`, `digest`, `run_link`;
  - `start_form` / `revoke_form` (each `""` when not allowed, each with its `request_key`);
  - `revoke_note`: names the run that will stop when one is active.
- **R.** Recovery. After a 503 or a lost response, the same form is re-rendered with the **same** `request_key` plus `receipt_url`. Refusals map to `notice_kind` + `notice_text`:

  | Refusal | Notice |
  |---|---|
  | 409 `stale_preview`/`approval_mismatch` | stale; focused alert, "Reload the plan" |
  | 409 `closed` | terminal receipt or run |
  | 409 `key_conflict` | conflict |
  | 403 | denied |
  | 404 | generic not found |
  | 503 | unavailable; retry with the same key |

## 5 · RTL, responsive behaviour and accessible focus — agreed

- Pages are `lang`/`dir` from the workspace; Arabic is the default.
- Identifiers, digests and times are isolated (`<bdi>`, `<time dir="ltr">`). Artifact text uses `dir="auto"`.
- Button names are a localized verb plus its object.
- Every state chip has a glyph and a text label.
- **Focus.**
  - Without JavaScript, any notice comes first in `main` with `role=alert`.
  - With JavaScript, after a POST→303 the script focuses the notice if one exists, otherwise the `h1`.
  - A validation error focuses its field, with `aria-invalid` and `aria-describedby`.
  - Confirmation dialogs focus the safe choice.
- **Up to 959px.** Decision panels are static, never a sticky bar over content.
- **Up to 599px.** The graph is vertical and audit rows stack.
- Digits are Latin pending D-004; inputs accept both.

## 6 · Partial usage estimates and simulated costs — agreed with additions

- **R.** Usage bindings:
  - `ceiling_tokens`;
  - `settled_tokens`, `reserved_tokens` (running attempts only), `used_tokens`, `ceiling_percent`;
  - `unknown_attempts` (finished attempts with no reported usage, WP5-02);
  - `estimate_label` («تقدير جزئي» / "Partial estimate" when `unknown_attempts > 0`, otherwise «التكلفة التقديرية» / "Estimated cost");
  - `estimated_microusd`, `estimated_usd` (fixed 6 decimals), `actual_usd` (always `$0`), `tariff`;
  - `usage_rows`, which show «غير معروف» / "Unknown" for unreported tokens, never 0.
- Note: a transient attempt reports no usage, so a *succeeded* run can carry a partial estimate.
- **O (F1).** `estimate_expected_usd` and `estimate_max_usd` on the plan page. If they are declined, the plan shows only the ceiling and the tariff.

## 7 · Artifact inspection — agreed with additions

- **R.** `director_artifact.html`: `node_key`, `node_label`, `generation`, `format`, `digest`, `synthetic_label`, `text` (escaped once, `dir=auto`), `raw_json` (escaped canonical content), `inputs_html` (anchors to parent artifacts on the same page), `task_id`.
- Accepted artifacts render in failed and cancelled runs. Embedded URLs stay inert text.

## 8 · Cancellation, failure and retry states — agreed with additions

- **Retry.** Shows `attempt_number`/`max_attempts` and `next_attempt_at`. The run stays running.
- **Failure.** `run_notice` names the failed step and its attempts.
- **Budget denial (WP5-02).** The node fails at generation 0 with no attempt. The presenter reads `deny:budget` from the events, giving `failure_reason_label` «تجاوز السقف» / "over the ceiling". Its dependents show `blocked_by_label`.
- **Cancel.** The confirmation names the run and its unfinished steps. Accepted artifacts and usage remain.
- **Revoke.** While a run is active, `revoke_note` says the run stops.
- **Expiry and approval change.** The close reason is shown in `run_notice`.
- **R.** `rerun_url` on terminal runs, pointing to the plan for the current approved version. Running again needs a new plan and a new authorization. Automatic retries are never offered by hand.

## Fixture states the overlay must cover (step 4 of #10)

The overlay must cover these states:
- preview;
- active grant;
- running;
- retrying;
- succeeded with a partial estimate;
- partial failure with a skipped dependent;
- budget denial;
- cancelled;
- expired;
- revoked;
- stale preview (409);
- unavailable (503) with the same-key retry;
- the first, middle and last audit pages.

Each is checked in Arabic and English, at 1280 and 390 px, with axe.
