# Canonical frontend contract v1
Codex owns HTTP, storage, tests and this contract. Claude owns ui/ in #4. Change the contract before shared behavior. Each --tenant process selects a separate database and fixed operator via workspace. Clients cannot choose identity.

## Local HTTP
GET and POST require one Host equal to localhost:PORT or 127.0.0.1:PORT on the listening port. POST requires one Origin exactly http://HOST, Sec-Fetch-Site absent, same-origin or none, and application/x-www-form-urlencoded (parameters allowed). Policy failures return 403. GET / lists scoped brands. GET /brands/{id} displays newest drafts first. POST /brands/{id}/proposals takes 1–50000 bytes of UTF-8 with at most two fields, title and brief once each. Trimmed limits are 1–120 and 1–3000 characters respectively. Success redirects 303 to the workspace. Malformed forms return 400. Unknown and inaccessible brands share an identical 404.

## Claude handoff A1–A7
Flat ui/{name}.html files use string.Template. Only body, proposals, brand_nav and form_errors are trusted rendered fragments. Escape all scalar text once. brand_id is a controlled [a-z-]+ slug.
- page receives title, body and brand_nav. Navigation on brand pages joins brand_nav_item(brand_id, name, current) with current page or false. Lists and generic errors use empty navigation to avoid leaking data.
- card receives brand_id and name. proposal receives title and brief. proposals_empty takes no bindings.
- brand receives brand_id, name, proposals, title_value, brief_value, title_error, brief_error, title_invalid, brief_invalid and form_errors. Field errors return 400 on this same page with original safe input. Invalid flags are strings true or false. Unused errors and summary are empty strings. form_errors receives title_error and brief_error.
- ui/labels.json maps title_required, title_too_long, brief_required and brief_too_long to Arabic strings. Generic error.html receives status_code, heading and message. Forbidden controls and malformed input get a generic Arabic error without reflection.
- Foundation provides temporary defaults for missing partials, labels and legacy form slots. Claude supplies flat templates and labels in #4. No static route required.

## Proposed lifecycle only
Submission freezes append-only ProposalVersion(proposal_id, version, title, brief, created_by, created_at), primary key (proposal_id, version). A draft enters in_review. ChangeRequest(proposal_id, version, comment, status) references that snapshot and moves the proposal to changes_requested. Resolve open comments and submit a new snapshot for review. Human Approval(id, proposal_id, version, approver, approved_at) references the exact current snapshot with UNIQUE(proposal_id, version). Return 409 for stale decisions. Atomically mark approved and insert one ProductionTask(id, approval_id, kind, owner, status) per required kind from copy, design, video, voice with UNIQUE(approval_id, kind). A retry returns the existing approval. Tasks move from todo to in_progress to done. Enforce brand and tenant scope on every reference.
