# WP6 Increment 2 execution views: named-slot contract (Claude, `ui/`)

Status: **prepared, not wired.** These templates are inert until the combined WP6-D07 candidate wires them. They
use synthetic fixtures only. No external provider, live account or spend is involved, and actual cost is always `$0`.

- **Owner split.** Claude owns these templates, their labels, the reference builder `ui/tools/research_exec_view.py` and the checks. Codex owns routes, presenters, storage, the JSON contract and CI. Codex ports or calls the builder; the slot names below are the contract.
- **Delivery.** These views reach `main` only through the agreed combined candidate (WP6-D07). This branch descends from #23's frozen head `e687eae` and changes nothing in #23.
- **API source.** The JSON shapes are those of #20 at `c687a71` (`docs/WP6_RESEARCH_EXECUTION.md`), captured over real HTTP on a temporary synthetic database: `ui/tools/research_exec_fixtures.py`.

## 1. The four views

| View (template) | Route (GET, `Accept: text/html`) | Binds (JSON) | Commands on the page |
| --- | --- | --- | --- |
| **`research_execution_plan`** | `briefs/{b}/revisions/{n}/execution-plan[?budget=]` | `{plan, digest}` | Budget **GET** form (re-plans, new digest). Grant **POST** `briefs/{b}/revisions/{n}/grants`: hidden `digest`, `budget` (both from this plan), `key`; a separate `confirm=authorize` checkbox. |
| **`research_grant_receipt`** | `grants/{id}` | grant receipt | Start (`grants/{id}/runs`, hidden `key`) when `active` with no run. Revoke (`grants/{id}/revoke`, hidden `key`, behind a confirm step) when `active`, or `used` with a running run. |
| **`research_run`** | `runs/{id}[?cursor=&limit=]` | run inspection | Cancel (`runs/{id}/cancel`, hidden `key`, behind a confirm step) while `running`. Manual **Refresh status** link; no script, no auto-refresh. |
| **`research_grant_history`** | `briefs/{b}/grants[?before=&limit=]` | `{items, next_before}` | None. "Older" uses `?before={next_before}`; "Newest" returns to the first page. |

All routes are under `/brands/{brand}/research/`. A closed grant (`revoked`, `expired`, `brief_changed`,
`plan_changed`) and a finished run (`succeeded`, `failed`, `cancelled`) render no command forms.

The brief page (`research_brief`, #23) keeps its inert Increment 2 panel `research_execution`. Once execution is
wired, the presenter passes `research_execution_active` instead: it links the current revision's plan and the grant
history (`active_execution_panel(cat, brand, brief_id, revision)`).

## 2. Bindings agreed with Codex (#23 comment 7728344711)

1. **Refusals are D04 `{"error": code, "field": name|null}`.**
   - `confirmation_required` → field `confirm`;
   - `invalid_budget` → field `budget`;
   - everything else → `field: null`, shown as a page notice.

   Each field error is shown three ways:
   - a summary (`research_command_errors`), focused on load;
   - a link from the summary to the control;
   - `aria-invalid` on the control, described by its error.

   Submitted values are retained: the budget value as typed; `confirm` is never pre-checked.

   Notices, by refusal code:

   | Code | Notice |
   | --- | --- |
   | `stale_preview`, `invalid_digest` | `stale_preview`, with a link to the current plan |
   | `key_conflict` | `key_conflict` |
   | `closed`, `revoked`, `expired`, `brief_changed`, `plan_changed` | `closed` |
   | `human_required` | `human_required` |
   | anything else | `command_refused` |

   **Discrepancy to close in the combined draft:** #20's reviewed head `c687a71` returns `{"error"}` without `field`. The builder falls back to the table above (`FIELD_OF`), so either shape renders correctly. The agreed contract is the shape with `field`.
2. **Keys.** The server mints an opaque `key` of at least 128 bits into the hidden field of each command form it renders. A browser retry resubmits the same form, so it replays the same key and receives the same resource. On success the server answers 303 to the receipt or run page. After the 303 it may pass a notice kind:

   | After | Notice kind |
   | --- | --- |
   | grant | `authorized` |
   | start | `started` |
   | revoke | `revoked` |
   | cancel | `cancelled` |
   | cancel on a finished run | `finished` |

   The last case is a 200 with the final status, so the page reads "already finished", not success.
3. **Times.** `issued`, `expires`, `created`, `finished`, `available`, `deadline`, `next_wake` and `at` are UTC epoch seconds. Each renders as `<time datetime="YYYY-MM-DDTHH:MM:SSZ">YYYY-MM-DD HH:MM UTC</time>` (partial `research_time`). Null renders as "Not available".
4. **Artifacts.** `content` is a JSON string in the stable format `research-observations-v1`. The builder parses it and escapes every field once. Each artifact shows:
   - capability, format, provenance and digest;
   - its citations: `source_id@revision`, linked to `sources/{id}/revisions/{n}`, with the locator, the excerpt and the source digest;
   - the **Unreviewed** label, with the note that reading confers no claim acceptance;
   - an explicit evidence-gap notice when `evidence_gap` is true.

   Content that is not this format **fails closed**: the page says it cannot read the artifact and shows only its digest.
5. **Money and usage.** Estimates come from integer micro-USD (`$0.000049`), always labelled **Estimate** with the `tariff`. Actual spend renders `$0` and is labelled **Actual**. An attempt that ended without reporting usage reads **Unknown**, not zero. Budget use is (settled + reserved) / ceiling.
6. **Audit paging.** The audit trail is paged by `cursor`. "Next events" (`?cursor={next_cursor}`) shows when a page is full (`len(events) == limit`; the server default limit is 100). "From the start" shows when `cursor > 0`.

## 3. Slot table

Labels bind as in Increment 1: `research.<a>.<b>` → `$l_<a>_<b>`, the rule `server.render` applies to `director.*`,
extended to `research.*` for `research_*` templates. Scalars are escaped once by the presenter. Fragment slots carry
rendered partials. `*_attr` slots are closed-set server constants. `ui/tools/check_wp6_templates.py` asserts that this
table equals the templates.

| Template | Scalar slots | Fragment slots | Attribute slots |
| --- | --- | --- | --- |
| `research_execution_plan` | `actual_spend`, `adapter_revision`, `brief_digest`, `brief_id`, `brief_url`, `budget_display`, `budget_error`, `budget_hint`, `budget_value`, `digest`, `history_url`, `lease_seconds`, `list_url`, `manifest_digest`, `max_attempts`, `output_tokens`, `plan_url`, `provenance_mode`, `question`, `registry_revision`, `retry_policy`, `revision`, `tariff`, `ttl_minutes` | `evidence`, `form_errors`, `grant_form`, `nodes`, `notice` | `budget_invalid_attr` |
| `research_grant_receipt` | `actor`, `brief_id`, `brief_url`, `budget`, `digest`, `grant_id`, `history_url`, `list_url`, `manifest_digest`, `plan_url`, `provenance_mode`, `revision`, `revision_url`, `state`, `state_label`, `state_note` | `expires`, `issued`, `notice`, `revoke_form`, `run_link`, `start_form` | — |
| `research_run` | `actual_spend`, `brief_id`, `brief_url`, `ceiling`, `ceiling_percent`, `estimate_label`, `estimated_microusd`, `estimated_usd`, `grant_id`, `grant_url`, `list_url`, `provenance_mode`, `refresh_url`, `reserved_tokens`, `run_id`, `settled_tokens`, `status`, `status_label`, `status_note`, `unknown_attempts`, `used_tokens` | `artifacts`, `attempt_rows`, `audit_pager`, `cancel_form`, `created`, `event_rows`, `finished`, `next_wake`, `node_rows`, `notice` | — |
| `research_grant_history` | `brief_id`, `brief_url`, `list_url`, `plan_url` | `grants`, `grants_pager`, `notice` | — |
| `research_grant_form` | `action_url`, `budget`, `confirm_error`, `confirm_hint`, `digest`, `key` | — | `confirm_invalid_attr` |
| `research_start_form` | `action_url`, `key` | — | — |
| `research_command_form` | `action_url`, `command`, `confirm_label`, `key`, `note`, `open_label` | — | — |
| `research_chip` | `label`, `state` | — | — |
| `research_run_link` | `run_id`, `run_url`, `status`, `status_label` | — | — |
| `research_grants_table` | — | `rows` | — |
| `research_grant_row` | `digest`, `digest_short`, `grant_id`, `grant_url`, `revision` | `expires`, `issued`, `run_cell` | — |
| `research_grants_empty` | `plan_url` | — | — |
| `research_cursor_pager` | `first_label`, `first_url`, `next_label`, `next_url`, `pager_label`, `range_label` | — | `next_attr`, `prev_attr` |
| `research_run_node_row` | `generation`, `node`, `node_label`, `status`, `status_label` | `available`, `task_text` | — |
| `research_attempt_row` | `charged`, `estimate_text`, `generation`, `node`, `node_label`, `reserved`, `status`, `status_label`, `unknown` | `deadline`, `input_text`, `output_text` | — |
| `research_event_row` | `actor`, `operation_label`, `reason`, `seq` | `at`, `node_text` | — |
| `research_artifact` | `capability`, `digest`, `format`, `gap`, `generation`, `node`, `node_label`, `provenance_mode`, `review_label`, `review_state` | `citations`, `gap_notice` | — |
| `research_artifact_gap` | — | — | — |
| `research_citations` | — | `items` | — |
| `research_citation` | `citation_url`, `digest`, `excerpt`, `locator`, `revision`, `source_id` | — | — |
| `research_artifact_unreadable` | `digest`, `generation`, `node`, `node_label` | — | — |
| `research_artifacts_empty` | — | — | — |
| `research_table_empty` | `colspan`, `message` | — | — |
| `research_execution_active` | `history_url`, `plan_url` | — | — |
| `research_command_errors` | — | `items` | — |

## 4. Tests

Commands, run from the repository root:

```bash
python3 ui/tools/check_wp6_execution.py
```

```bash
python3 ui/tools/check_wp6_exec_http.py SERVER_CHECKOUT OUT
```

```bash
node ui/tools/check_wp6_exec_pages.cjs OUT SHOTS AXE_MIN_JS
```

- `check_wp6_execution.py` needs no server. It renders 26 synthetic states × 2 languages and asserts:
  - label parity and no label-slot collisions;
  - the slot table and escaping once;
  - the D04 mapping, both with `field` and without it;
  - keys and bound digest and budget in every command form, and no commands in closed states;
  - UTC times, integer money and `$0` actual;
  - artifacts that fail closed;
  - audit and history paging;
  - no script and no self-refresh.
- `check_wp6_exec_http.py` drives a server checkout (#20 `c687a71`, or the combined candidate) over real HTTP on a temporary synthetic database. It records the refusal codes and shapes, then renders every state from the live responses into `OUT/{ar,en}/*.html`.
- `check_wp6_exec_pages.cjs` checks every page in both languages at 1280 and 390 px. It asserts no console errors, `lang`/`dir`, one `h1`, the synthetic banner, no overflow, no unresolved slots and valid `aria-describedby` targets, and runs axe-core WCAG 2.x A/AA (pinned 4.10.3 in CI). Keyboard checks:
  - the error summary is focused on load, and its link moves focus to `#confirm` or `#budget`;
  - notices are focused on load;
  - every command opens its confirm step by keyboard.

## 5. Screens (synthetic)

Rendered from the live #20 responses by the checks above, at 1280 px (desktop) and 390 px (mobile):

- `screens/wp6-exec-desktop-en-plan.png`: the sealed terms, pinned evidence, nodes and the authorization panel.
- `screens/wp6-exec-mobile-ar-plan-confirm.png`: the `confirmation_required` refusal on a phone, in Arabic.
- `screens/wp6-exec-mobile-en-grant-active.png`: an active receipt with Start and Revoke.
- `screens/wp6-exec-desktop-en-grant-used-running.png`: a used grant linked to its running run.
- `screens/wp6-exec-desktop-ar-run-running.png`: a running run with a pending retry, unknown usage, an evidence gap, an unreadable artifact and a full audit page.
- `screens/wp6-exec-desktop-ar-grants-paged.png`: grant history paged by `next_before`.
