# Canonical frontend contract v1
Codex owns HTTP, storage, tests and this contract. Claude owns ui/ in #4. Change the contract before shared behavior. Each --tenant process selects a separate database and fixed operator via workspace. Clients cannot choose identity.

## Local HTTP
GET and POST require one Host equal to localhost:PORT or 127.0.0.1:PORT on the listening port. POST requires one Origin exactly http://HOST, Sec-Fetch-Site absent, same-origin or none, and application/x-www-form-urlencoded (parameters allowed). Policy failures return 403. GET / lists scoped brands. GET /brands/{id} displays all proposals newest first. POST /brands/{id}/proposals takes 1–50000 bytes of UTF-8 with at most two fields, title and brief once each. Trimmed limits are 1–120 and 1–3000 characters respectively. Success redirects 303 to the workspace. Malformed forms return 400. Unknown and inaccessible brands share an identical 404.

## Claude handoff A1–A7
Flat ui/{name}.html files use string.Template. Only body, proposals, brand_nav and form_errors are trusted rendered fragments. Escape all scalar text once. brand_id is a controlled [a-z-]+ slug.
- page receives title, body and brand_nav. Navigation on brand pages joins brand_nav_item(brand_id, name, current) with current page or false. Lists and generic errors use empty navigation to avoid leaking data.
- card receives brand_id and name. proposal receives title and brief. proposals_empty takes no bindings.
- brand receives brand_id, name, proposals, title_value, brief_value, title_error, brief_error, title_invalid, brief_invalid and form_errors. Field errors return 400 on this same page with original safe input. Invalid flags are strings true or false. Unused errors and summary are empty strings. form_errors receives title_error and brief_error.
- ui/labels.json maps title_required, title_too_long, brief_required and brief_too_long to Arabic strings. Generic error.html receives status_code, heading and message. Forbidden controls and malformed input get a generic Arabic error without reflection.
- Foundation provides temporary defaults for missing partials, labels and legacy form slots. Claude supplies flat templates and labels in #4. No static route required.

## WP3 local lifecycle
Submission freezes append-only ProposalVersion(proposal_id, version, title, brief, created_by, created_at), primary key (proposal_id, version). A draft enters in_review. ChangeRequest(proposal_id, version, comment, requested_by, status, created_at) references that snapshot and moves the proposal to changes_requested. Resolve open comments and submit a new snapshot for review. Human Approval(id, proposal_id, version, approver, approved_at) references the exact current snapshot with UNIQUE(proposal_id, version). Return 409 for stale decisions. Atomically mark approved and insert one ProductionTask(id, approval_id, kind, owner, status) per required kind from copy, design, video, voice with UNIQUE(approval_id, kind). A retry returns the existing approval. Tasks move from todo to in_progress to done. Enforce brand and tenant scope on every reference.

All writes use the existing local POST policy. Under
`/brands/{brand}/proposals/{id}/versions/{version}/`, the version is the
expected current revision (0 for an unsubmitted draft). The workspace's fixed
synthetic operator records each manual action. Clients cannot supply actors.

| POST action | Form fields | Success |
| --- | --- | --- |
| submit | none for version 0 | Freeze the saved draft as version 1 |
| request-changes | comment (1–3000 trimmed characters) | Record an open comment against the reviewed version |
| resubmit | title, brief (draft limits) | Resolve that version's open request and freeze the revised text as the next version |
| approve | none | Record the human decision and four local todo tasks (copy, design, video, voice), assigned to the fixture operator |
| tasks/{kind}/advance | status (in_progress or done) | Advance that approved version's task one step |

With Accept: application/json success returns HTTP 200 JSON containing the resulting version and proposal
status, plus approval_id for approval and its retries. A stale revision or
invalid transition returns 409, invalid fields return 400, and an out-of-scope
proposal returns the generic 404. A storage failure rolls back and returns 503.

## C1–C8 proposal reads and browser writes

GET /brands/{brand}/proposals/{id} renders the scoped proposal, latest-first snapshots and change requests, approval and ordered tasks. The brand list links to every proposal. Draft version and count start at zero. Reads of related records use one SQLite read transaction. New comments carry a UTC timestamp; records predating this field have an unknown timestamp (empty display). Browser POST success redirects 303 to detail. Explicit application/json clients keep the JSON write receipt.

Flat templates proposal_page, version_item, change_request_item, task_item, notice and actions_{submit,review,resubmit} override backend defaults. All scalar bindings are HTML-escaped once. proposal.html receives title, brief, brand_id, proposal_id, status, status_label, version and detail_url. Detail receives these plus version_count, approval_id, approved_version, approver, approved_at and rendered fragments versions, change_requests, tasks, actions, notice. Items receive their snapshot or request fields. Task items receive kind, kind_label, owner, task_status, task_status_label, next_status and rendered advance_form. Action templates receive action_base (current version URL), version, comment_value, title_value, brief_value and corresponding *_error messages. Action button labels submit_label, approve_label, request_changes_label and resubmit_label identify the retry after a failed action. Notice receives conflict, current_version, message and retained input fragment retained. Read status.*, task_status.*, kind.*, conflict.*, failure and comment_* from ui/labels.json over Arabic defaults.

Scoped field errors return 400 with field codes and retained safe input. Stale and invalid actions return 409 with stale_version or invalid_transition and current version/status. A failed write returns 503 with a failure notice when scoped data can be read after rollback. HTML errors render detail with current actions; input for a superseded action remains available read-only. Explicit JSON clients receive version, status, conflict, field_errors, notice and values for these scoped errors. Unknown or inaccessible resources share the generic 404. Malformed or unsafe input uses the generic 400 without reflection. Workspace read failures use generic 503.

### Frontend wiring agreement for M1–M7 and C9

| Item | Backend bindings for Claude's flat templates |
| --- | --- |
| M1 | Each action form receives comment_invalid, title_invalid and brief_invalid as the literal strings true or false. Bind the relevant value to aria-invalid and connect aria-describedby to the matching field error. |
| M2 | task_item keeps advance_form. The optional task_advance.html renders its contents. Both receive advance_url, next_status, next_status_label (destination state), kind_label and advance_label (localized action including kind). Terminal tasks get empty advance bindings and form. Use advance_label as the button name. Override advance.in_progress, advance.done and advance.retry with captions containing {kind}. |
| M3 | Retained comment/title/brief textareas are read-only, use dir="auto" and take their accessible name from field.comment, field.title or field.brief. Machine task status is omitted from retained prose. |
| M4 | Successful and scoped error detail pages receive the same tenant-scoped brand switcher as the brand page, marking the proposal's brand current. Generic error pages keep empty navigation. |
| M5 | change_request_item receives status_label from cr_status.open or cr_status.resolved in addition to the stored status token. |
| M6 | created_at and approved_at render as UTC YYYY-MM-DDTHH:MM:SSZ. Unknown legacy timestamps render empty. Localized date and digit presentation awaits D-004. |
| M7 | Override action.submit, action.approve (with {version}), action.request-changes and action.resubmit in ui/labels.json. Existing retry copy still applies to failed proposal decisions. |
| C9 | version_item.created_by_label, change_request_item.requested_by_label, proposal_page.approver_label and task_item.owner_label are escaped display names from actor.<fixture-id>. Existing actor bindings keep the stored identifier. An absent approval has an empty approver_label. |

Claude owns the final flat templates and wording in ui/. The backend supplies Arabic defaults until wiring. Actor display labels are presentation-only. Persisted actors, timestamps and decision semantics are unchanged.

## WP6-D04 · Research representation and template handoff

Ahmed approved server-rendered named templates and a stable JSON integration API. The shell selects Arabic RTL or English LTR. Claude owns UI wiring after agreement on these slots. Codex owns scope, escaping, handlers and status mapping. [Owner decision](https://github.com/ahmed-sorour/happiness-marketing/pull/17#issuecomment-7695663321)

- Under a scoped brand’s research root, GET `briefs?page=N` lists latest revisions and GET `briefs/{id}?page=N` lists history. Pages start at 1 and contain up to 25 rows ordered by save time descending, revision descending, then ID. The response has `items`, `page` and nullable `next_page`. Each row carries ID, revision, digest, question, market, language, register, observed_to and UTC saved_at. Legacy timestamps remain null. Preview and catalog report the deterministic evaluation date outside the sealed plan.
- HTML discovery uses Claude’s reviewed [named template and slot contract](../ui/docs/wp6-templates.md). The brand page links to briefs. The new and revise routes show structured controls; successful form submissions redirect to the immutable revision URL. The latest detail combines a pinned preview, evidence citations and paged history. Citation return links identify the originating brief revision. JSON listing, preview and document write routes remain available.
- API errors carry stable error codes and nullable field identifiers. The structured browser form retains submitted values and exposes a localized field summary or page notice on refusal. Older document forms retain their escaped document and revision for retry. Hidden and unknown records share a response within each representation.
- The integrated detail links to the execution plan and grant history. Execution JSON retains UTC epoch seconds and serialized research-observations-v1 artifacts. Browser commands use opaque server-generated keys, explicit grant confirmation and 303 redirects. A retry after an ambiguous write retains its key. Full bespoke execution templates remain a separate Claude handoff.

### WP6-D05 structured research vocabulary

The scoped research catalog exposes `vocabulary.revision`, `custom_limits` and `options` for dialect and intended_use. Each option carries a stable key, labels indexed by en/ar, and a primary_languages array (empty applies to every supported language). The catalog supplies the labels for live controls. Keys retain their meaning across translations.

| Field | Key | English | العربية |
|---|---|---|---|
| dialect | none | No specific dialect | دون لهجة محددة |
| dialect | msa | Modern Standard Arabic | العربية الفصحى المعاصرة |
| dialect | gulf | Gulf Arabic | اللهجة الخليجية |
| dialect | egyptian | Egyptian Arabic | اللهجة المصرية |
| dialect | levantine | Levantine Arabic | اللهجة الشامية |
| dialect | other | Other dialect | لهجة أخرى |
| intended_use | pre_proposal | Pre-proposal research | بحث قبل إعداد المقترح |
| intended_use | discovery | Discovery | بحث استكشافي |
| intended_use | proposal_support | Proposal support | دعم المقترح |
| intended_use | other | Other intended use | غرض آخر |

Submit integer `vocabulary_revision: 1` with both selected keys inside the existing document. For each `other` selection, include its sibling `dialect_custom` or `intended_use_custom`. Omit that sibling for preset choices. After trimming and NFC normalization, custom text must have 1–64 or 1–240 Unicode code points respectively. Control, surrogate and format characters are rejected. Use the returned field name for accessible feedback. Preserve the submitted choice and supplementary text after a failed save.

The four named Arabic varieties require primary language ar. Any supported language accepts none or an explicitly described other dialect. Market, language, dialect and register remain independently supplied; a market never implies a dialect. Register retains formal, colloquial and mixed. Intended use imposes no geographic or language restriction.

Old revisions retain their exact JSON, digests and preview semantics. Old receipts replay with the original request. No rows are backfilled. When an old client appends a revision, legacy text matching a canonical key case-insensitively becomes that key; other text becomes an explicit other choice. The literal old text “other” is preserved as custom text. The previous non-Arabic legacy dialect rule still applies. Overlong custom text on a new append returns 400 for correction. Read legacy strings as historical text. New revisions seal the vocabulary revision, keys and applicable custom text; labels stay outside the digest. Future key-set or compatibility changes need a new revision and continued decoding of prior revisions.

### WP6-D06 design evidence

Drafts #18 at `6258873aa026b0b9c8bb64374f1163694793df56` and #11 are design references. Claude owns the separately reviewed live templates, selection controls and accessible custom-input flow. Confirm these slots, labels and validation bindings with Claude before wiring.
