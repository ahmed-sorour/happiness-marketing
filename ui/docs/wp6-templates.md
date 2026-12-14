# WP6 research templates: named-slot contract (owner: Claude, `ui/`)

**Status: proposal for agreement with Codex.** The templates are inert until the server renders them. Every binding below was checked over real HTTP against Codex's integration candidate.

| | |
| --- | --- |
| Decision | WP6-D04 (Ahmed, [#17 comment](https://github.com/ahmed-sorour/happiness-marketing/pull/17#issuecomment-7695663321)): server-rendered HTML with named templates. The JSON API is preserved for integrations and mobile clients. |
| Base | `main` `cd3a0bc` (#17 merged) |
| Bound against | Draft #19 `0613027` (D04 listing, history and `{error, field}`) and Draft #22 `9fc2547` (D05 vocabulary, `evaluated_at`), which is stacked on #19 |
| Prototype for review | Draft #18 (unchanged) |

Codex owns HTTP, storage and `docs/FRONTEND_CONTRACTS.md`. Once the slots below are agreed, they replace the interim slot list in #19's D04 section (as D06 in #22 anticipates).

## 0. Integration sequence (avoiding the WP5 convergence branch)

WP5 needed a third converged branch (#15) because two drafts changed overlapping files in parallel. The same risk exists here:

- **The collision.** `server.render` reads `ui/{name}.html` whenever the file exists, and it substitutes strictly.
  - #19's interim slot set uses the names `research_briefs` and `research_source` (with `items`/`pagination` and `content`). This PR ships templates with those names that need the slots in §6.
  - If both landed unchanged, those HTML routes would fail with a missing-slot error instead of falling back.
  - Today the files do not overlap; only these names collide.
- **One integration candidate, built in one direction:**
  1. This PR changes only `ui/`. It is inert on `main`: nothing there renders `research_*`.
  2. **Recommended:** this PR merges first. Codex then updates #19 to fill the §6 slots instead of its interim `DEFAULTS` (port or call `ui/tools/research_view.py`) and rebases the stack on that `main`. #21's CI then runs against the real templates. The integration candidate is Codex's head (#22, or whichever head closes the stack).
  3. **The alternative:** Codex merges this PR's exact head into #19, and I stop pushing to `ui/research_*` until that candidate is reviewed.
  4. Either way, no backend file changes here, and no `ui/` file changes there apart from the `server.render` label rule (§1), which Codex owns.
- **Template fixes after wiring** come as `ui/`-only follow-up PRs, never as a parallel branch that also touches the server.

## 1. Rendering rules

- **Templates and escaping:** flat `ui/research_*.html`, rendered with `string.Template.substitute`, as with A1–A7, WP3 and WP5. Every scalar slot is HTML-escaped exactly once by the server.
- **Fragments:** only the **fragment** slots below carry rendered HTML. `*_attr` slots carry fixed attribute strings that the server chooses from a closed set (`""`, `' selected'`, `' checked'`, `' hidden'`, `' aria-invalid="true"'`, `' data-cited="true" data-focus'`), never user text. This is the same convention as WP5's `*_invalid_attr`.
- **Labels:**
  - **The change Codex makes:** for templates named `research_*`, catalog key `research.<a>.<b>` binds as `$l_<a>_<b>`. Dots and hyphens become `_`. This is the same rule `server.render` already applies to `director.` keys; `"research."` is nine characters long, like `"director."`.
  - **Where the labels live:** Arabic in `ui/labels.json`, English in `ui/labels.en.json`, with identical key sets.
  - **Value labels:** keys such as `research.market.AE`, `research.language.ar-AE`, `research.register.mixed`, `research.product.brand`, `research.category.offer` and `research.freshness.*` are looked up for value slots. An unknown value falls back to the raw code.
  - **D05 vocabulary:** dialect and intended-use labels are **not** in `ui/`. They come from the catalog's `vocabulary.options[].labels[en|ar]`, so they stay in step with the vocabulary revision.
- **Page composition:** the server composes each page as `page.html` with `title`, `body` and `brand_nav`. Page titles come from the `research.title.*` labels.
- **Focus:**
  - Notices and form-error summaries carry `data-focus`; the existing shell script focuses them on load.
  - The cited passage carries `data-focus` when the page is opened from a brief.
- **Reference renderer:** `ui/tools/research_view.py` is the executable form of this table. It builds every slot from the candidate's JSON (catalog, listing, history, preview, citation, `{error, field}`). Codex can port it or call it; the slot names are the contract.

## 2. Routes

The JSON API stays as it is for every request that does not ask for HTML. That covers #17's routes, #19's `briefs?page=N` listing and `briefs/{id}?page=N` history, and #22's catalog vocabulary. This matches #19's negotiation: `Accept: text/html` without `application/json`.

| Route | HTML (template) | Status on the candidate |
| --- | --- | --- |
| GET `.../research/briefs?page=N` | `research_briefs` | JSON served; HTML uses the interim slots |
| GET `.../research/briefs/{id}?page=N` | `research_brief` for the latest revision, with this history in `revisions` and `history_pager` | JSON served |
| GET `.../research/briefs/{id}/revisions/{n}` | `research_brief` for revision n, including the read-only preview (`#preview`) | **Needed** |
| GET `.../research/briefs/new` | `research_brief_form` (create) | **Needed** |
| POST `.../research/briefs` | Browser create, with `brief_id` in the body. 303 to the new revision; 400 re-renders the form. | **Needed** (a browser form cannot put a typed ID into the action URL) |
| GET `.../research/briefs/{id}/revise` | `research_brief_form` (revise; `expected_revision` = latest) | **Needed** |
| POST `.../research/briefs/{id}` | Browser revise when the body has no `document` field: 303, or the form again on 400/409 | JSON unchanged (`expected_revision` + `document`) |
| GET `.../research/sources/{s}/revisions/{n}[?from={brief}@{rev}]` | `research_source` (`from` adds the back link and the cited focus) | JSON served |

**Browser form fields:**
- `expected_revision`, `vocabulary_revision`, and `brief_id` (create only);
- `question`, `market`, `language`, `register`, `observed_from`, `observed_to`;
- `intended_use` (key), `intended_use_custom`, `dialect` (key), `dialect_custom`;
- `products`, repeated;
- `sources`, repeated as `source_id@revision`.

The server maps these to the D05 document:
- send `*_custom` only when the key is `other`;
- an empty `*_custom` with `other` is `invalid_*_custom`;
- an absent radio or select is `required`.

## 3. Errors

#19's JSON shape is adopted unchanged: `{"error": code, "field": name|null}`. The server reports the first failing field, so a 400 page shows one field error. The form and summary also handle several, if that ever changes.

| Refusal | HTML (`research_brief_form` again, all safe input retained) |
| --- | --- |
| 400 with a form field (`dialect`, `intended_use_custom`, `observed_to`, `sources`, `language`, ...) | `{field}_error` (localized), `{field}_invalid_attr`, and the `form_errors` summary linking to the field |
| 400 with `field: "document"` (`invalid_fields`, `invalid_text`, `duplicate_field`, `invalid_document`) | `notice` code `invalid`: nothing saved, check the fields |
| 400 with `field: "vocabulary_revision"` | `notice` code `outdated`: reload the form |
| 409 with `field: "expected_revision"` | `notice` code `conflict`, with a link to the current revision |
| 403 / 503 | `notice` code `refused` / `unavailable` |
| 404 | The generic page, identical for unknown and cross-scope IDs (verified in both representations) |

`research_view.errors_from()` implements this mapping. Messages are the labels `research.error.<field>.<code>`, falling back to `research.error.<code>` and then `research.error.required`.

## 4. Requests to Codex (not blocking agreement)

- **Q1 · `invalid_text` names no field.** `invalid_text` and `invalid_fields` map to `document`. For a browser form, the question text is the only free-text field left that can fail this way, so `field: "question"` would let the page point at it.
- **Q2 · Browser routes.** The HTML routes in §2 marked **Needed**, and the form-to-document mapping.
- **Q3 · Create conflict.** A create against an existing ID returns `revision_conflict` on `expected_revision`. The create form would rather show `brief_id_error` (label `research.error.brief_id.brief_exists`). `field: "brief_id"` on a create (`expected_revision: 0`) would be enough.
- **Q4 · Generic error headings** in `--lang en` are still Arabic (V6).
- **Resolved by the candidate:**
  - R9 (`evaluated_at` on catalog and preview);
  - B1 (listing and history with UTC `saved_at`; legacy rows are null and show "Not available");
  - B2's JSON shape;
  - R3 (D05 dialect and intended-use keys).

## 5. Increment 2 (prepared, not active)

- **What's there now:** `research_execution` appears on every brief revision page as an inactive panel. Its button is disabled, and the text says authorization and runs are not available yet.
- **What comes later:** Draft #20 publishes the Increment 2 JSON (execution plan, grants, runs) and proposes the names `research_execution_plan`, `research_grant_receipt`, `research_run` and `research_grant_history`.
  - I accept those names; none collides with this PR.
  - Their slots will follow the WP5 Director patterns (digest bound from the plan, command key retained across ambiguous writes, linked history).
  - They will be specified in a separate `ui/` PR once #20 is reviewed (Ahmed authorized local synthetic scope only).
- **Activation:** nothing becomes active before that contract is agreed and reviewed.

## 6. Slot table

Scalar slots are escaped once. Fragment slots carry rendered partials. Attribute slots carry fixed strings. `$l_*` labels are omitted. `ui/tools/check_wp6_templates.py` fails if this table and the templates differ.

| Template | Scalar slots | Fragment slots | Attribute slots |
| --- | --- | --- | --- |
| `research_back_link` | `back_url`, `brief_id` | — | — |
| `research_brief` | `brief_digest`, `brief_id`, `language`, `language_label`, `list_url`, `manifest_digest`, `market`, `market_label`, `observed_from`, `observed_to`, `preview_url`, `products_label`, `provenance_mode`, `question`, `register_label`, `revise_url`, `revision` | `dialect_display`, `evidence`, `execution`, `history_pager`, `intended_use_display`, `notice`, `preview`, `revisions` | — |
| `research_brief_form` | `cancel_url`, `dialect_custom_error`, `dialect_custom_hint`, `dialect_custom_max`, `dialect_custom_value`, `dialect_error`, `expected_revision`, `form_action`, `form_heading`, `form_mode`, `intended_use_custom_error`, `intended_use_custom_hint`, `intended_use_custom_max`, `intended_use_custom_value`, `intended_use_error`, `language_error`, `list_url`, `market_error`, `observed_from_error`, `observed_from_value`, `observed_to_error`, `observed_to_value`, `products_error`, `question_error`, `question_value`, `register_error`, `sources_error`, `submit_label`, `vocabulary_revision` | `brief_id_field`, `dialect_options`, `form_errors`, `intended_use_choices`, `language_options`, `market_options`, `notice`, `product_choices`, `register_choices`, `source_choices` | `dialect_custom_invalid_attr`, `dialect_invalid_attr`, `intended_use_custom_invalid_attr`, `intended_use_invalid_attr`, `language_invalid_attr`, `market_invalid_attr`, `observed_from_invalid_attr`, `observed_to_invalid_attr`, `products_invalid_attr`, `question_invalid_attr`, `register_invalid_attr`, `sources_invalid_attr` |
| `research_brief_id_fixed` | `brief_id`, `next_revision` | — | — |
| `research_brief_id_new` | `brief_id_error`, `brief_id_value` | — | `brief_id_invalid_attr` |
| `research_brief_row` | `brief_id`, `brief_url`, `language`, `language_label`, `market`, `market_label`, `observed_to`, `question`, `register_label`, `revision` | `saved_at` | — |
| `research_briefs` | `new_url` | `briefs`, `notice`, `pager` | — |
| `research_briefs_empty` | `new_url` | — | — |
| `research_briefs_table` | — | `rows` | — |
| `research_choice` | `choice_id`, `input_type`, `label`, `name`, `value` | — | `checked_attr` |
| `research_error_item` | `field_id`, `message` | — | — |
| `research_evidence_gap` | — | — | — |
| `research_evidence_table` | — | `rows` | — |
| `research_execution` | — | — | — |
| `research_form_errors` | — | `items` | — |
| `research_legacy_text` | `legacy_text` | — | — |
| `research_node` | `actor_label`, `capability`, `node_label`, `parents_label`, `position` | — | — |
| `research_notice` | `heading`, `message`, `notice_code`, `tone` | `action` | — |
| `research_notice_action` | `action_label`, `action_url` | — | — |
| `research_option` | `label`, `value` | — | `selected_attr` |
| `research_pager` | `next_url`, `page_label`, `pager_label`, `prev_url` | — | `next_attr`, `prev_attr` |
| `research_predecessor_row` | `predecessor`, `predecessor_url`, `source_id` | — | — |
| `research_preview` | `actual_spend`, `adapter_revision`, `authorization_label`, `max_nodes`, `max_tokens`, `plan_digest`, `provenance_mode`, `registry_revision`, `ttl_minutes` | `nodes` | — |
| `research_revision_item` | `current`, `digest_short`, `revision`, `revision_url` | `saved_at` | — |
| `research_source` | `category_label`, `citation_url`, `digest`, `evaluated_at`, `excerpt`, `family`, `freshness_label`, `freshness_note`, `freshness_state`, `ingested_at`, `language`, `language_label`, `list_url`, `locator`, `market`, `market_label`, `observed_from`, `observed_to`, `owner`, `policy_digest`, `policy_label`, `provenance_mode`, `published_on`, `revision`, `rights`, `source_id`, `valid_until` | `back_link`, `predecessor_row`, `superseded`, `value_row` | `cited_attr` |
| `research_source_choice` | `category_label`, `choice_id`, `freshness_label`, `freshness_state`, `revision`, `source_id`, `valid_until`, `value` | — | `checked_attr` |
| `research_source_row` | `category_label`, `citation_url`, `family`, `freshness_label`, `freshness_state`, `language`, `language_label`, `market`, `market_label`, `observed_from`, `observed_to`, `policy_label`, `revision`, `source_id`, `valid_until` | `value` | — |
| `research_superseded` | `newer_revision`, `newer_url`, `source_id` | — | — |
| `research_time` | `datetime`, `display` | — | — |
| `research_value` | `amount`, `unit` | — | — |
| `research_value_row` | `amount`, `coefficient`, `exponent`, `unit` | — | — |
| `research_vocab_value` | `custom_text`, `label` | — | `custom_attr` |

## 7. Tests

```
python3 ui/tools/check_wp6_templates.py
python3 ui/tools/check_wp6_http.py SERVER_CHECKOUT /tmp/wp6-pages
node ui/tools/check_wp6_pages.cjs /tmp/wp6-pages /tmp/wp6-shots path/to/axe.min.js
```

- **`check_wp6_templates.py`** (no server):
  - the slot table above equals the templates;
  - the fragment and attribute sets match the renderer;
  - the `research.*` label keys are identical in Arabic and English, Arabic strings are Arabic, and every `$l_*` resolves;
  - hostile text (`<script>`, `$`, quotes, mixed direction) in every scalar renders escaped exactly once;
  - every view renders in both languages.
- **`check_wp6_http.py`** (real HTTP):
  - starts `SERVER_CHECKOUT/server.py` unchanged (the integration candidate: #22's head, stacked on #19), in Arabic and English;
  - drives the JSON API: create, retry, revise, 409, five field refusals, a custom dialect with no evidence, listing, history, 26-brief paging, previews and citations;
  - renders every error state from the refusal the server actually returned;
  - asserts that JSON is preserved and that the scoped 404 is identical for unknown and cross-brand IDs;
  - reports which slot set the candidate's `Accept: text/html` responses use;
  - renders 19 page states per language from the live responses.
- **`check_wp6_pages.cjs`** (browser):
  - at 1280 and 390 px: `lang`/`dir`, one `h1`, no horizontal overflow, the synthetic banner, and no unresolved `$` slots;
  - axe WCAG 2.x A/AA;
  - keyboard: each error-summary link moves focus to its field, the notice is focused on load, the cited passage is focused when opened from a brief, the form's tab order is complete, and the disabled Increment 2 control is announced with its reason.

## 8. WP6-D05 vocabulary binding (for agreement)

Ahmed approved D05 ([decision record](https://github.com/ahmed-sorour/happiness-marketing/pull/18#issuecomment-7695882722)). Codex owns the schema, validation, API and canonical contract (#22). The UI owns the controls, localization, custom-input experience and accessibility.

**What the UI reads.** It reads `catalog.vocabulary` (`revision`, `custom_limits`, `options[field][]` with `key`, `labels.en|ar` and `primary_languages`) and nothing else.
- **Order:** the options render in array order, so the catalog order is the display order (`none` first, `other` last).
- **Extensible:** a key added by a later vocabulary revision renders without a template change. `check_wp6_templates.py` adds `maghrebi` and new limits to prove it.

**Controls:**

| Field | Control | Custom input |
| --- | --- | --- |
| `intended_use` | A radio group in a `fieldset` with a legend. Each choice's label comes from the catalog. | `intended_use_custom`, always present and labelled. `maxlength` and the hint come from `custom_limits.intended_use`. It is submitted only for `other`. |
| `dialect` | A `select` with a "Choose a dialect" prompt. An option with `primary_languages` states it in the page language, e.g. "Gulf Arabic — needs an Arabic language". | `dialect_custom`, bound the same way from `custom_limits.dialect` |

The page needs no script: the custom input is always visible, and its hint says when it applies.

**Market, language, dialect and register stay four separate controls.** The UI never derives one from another. The dialect hint says that a market never implies a dialect.

**Validation.** The server decides; the UI shows its `{error, field}` at that control:
- `invalid_dialect`: a named variety used with a language that isn't Arabic;
- `invalid_intended_use`;
- `invalid_dialect_custom` and `invalid_intended_use_custom`: the message states the catalog's limit;
- `invalid_vocabulary_revision`: the "this form is out of date" notice.

**Compatibility and migration, as the UI applies them:**
- **Structured revisions** (with `vocabulary_revision`) show the localized label, plus `: custom text` for `other`.
- **Legacy revisions** show their free text as historical text, marked "free text saved before the structured vocabulary". They are never relabelled.
- **Revising a legacy brief** prefills the form the way #22 migrates on append. A case-insensitive key match selects that key; anything else selects `other` with the text kept as custom text. The person sees exactly what will be saved.
- **Labels stay outside digests:** a label change never alters a stored revision.

**Labels.** I accept #22's keys and its English and Arabic labels as they stand, with one suggestion: Arabic `intended_use.other` would read "استخدام مقصود آخر", matching the field label "الاستخدام المقصود". The current "غرض آخر" is acceptable if Codex prefers it.

## 9. WP6-D06 hosted CI for the live scope (handoff to Codex)

Codex owns `.github/workflows/test.yml`. #21's `wp6-live` job drives #19's interim JSON-textarea form (`textarea[name="document"]`). Once the §6 slots are wired, that form no longer exists. These commands carry the live-template checks into mandatory CI with the pinned dependencies (`.github/wp3-browser/package-lock.json`: Playwright 1.58.2, axe-core 4.10.3). They run on the merged tree, so the checkout is `.`:

```bash
python ui/tools/check_wp6_templates.py
```
```bash
python ui/tools/check_wp6_http.py . "$RUNNER_TEMP/wp6"
```
```bash
NODE_PATH=.github/wp3-browser/node_modules node ui/tools/check_wp6_pages.cjs "$RUNNER_TEMP/wp6" "$RUNNER_TEMP/wp6-shots" .github/wp3-browser/node_modules/axe-core/axe.min.js
```

`check_wp6_pages.cjs` refuses to run without axe. #21's own end-to-end walk stays useful once it drives the §6 controls (`#question`, `#dialect`, `#intended_use-*`, `#form-errors a`) instead of the document textarea.

## 10. PR18 review findings carried into the live implementation

| Finding | Resolution here |
| --- | --- |
| PR18-01 · caller-remembered escaping in the prototype's `t()` | Live templates are flat `string.Template` files. `research_view.render()` escapes every scalar once; only listed fragments and closed-set `*_attr` slots pass through. `check_wp6_templates.py` renders hostile text through every scalar in both languages, and asserts it is escaped exactly once and never becomes markup. |
| PR18-02 · errors re-asserted after interactive flows; axe mandatory | `check_wp6_pages.cjs` requires the axe bundle argument. It collects console and page errors across the whole viewport pass, including the keyboard flows, and asserts none at the end of each pass. It was also run with the pinned axe-core 4.10.3. |
| PR18-03 · prototype fixture tokens | The live templates take tokens only from the server's JSON (`synthetic_fixture`; the `positioning`, `offer`, `audience` and `market` categories). `check_wp6_templates.py` fails if `synthetic-fixture` or `competitor_price` appears, and checks that labels cover every server category. |

Draft #18 stays as it is at `6258873`, under D06.
