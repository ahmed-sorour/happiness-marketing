# WP5 proposal · Marketing Director application and frontend contract

**Review baseline.** The WP4 application service in draft #8 at `863d53d1ba48e54e468e7cc60c73c2d9c6659ac9` and the wired proposal screens in draft #6 at `d8b277c023e9eda592d87cd59b4d344fd7b3628a` are design inputs. Before wiring, pin their actual approved merge SHAs and reconcile any changed signatures with Claude. This proposal adds no routes to the running server. [Service source](https://github.com/ahmed-sorour/happiness-marketing/blob/863d53d1ba48e54e468e7cc60c73c2d9c6659ac9/director.py) · [WP4 architecture](WP4_DIRECTOR_LEDGER.md)

## Operator journey and request contract

Use the existing loopback Host policy and same-origin form POST checks from the [frontend contract](FRONTEND_CONTRACTS.md). Derive tenant and operator from the verified workspace. Validate brand and every child reference before returning data. Browser reads are side-effect free, including refresh, back navigation and audit pagination. All writes use POST and redirect 303 after durable success.

| Proposed route under /brands/{brand} | Input | Contract |
| --- | --- | --- |
| GET /proposals/{id}/execution-plan | expected version, approval ID, proposed token ceiling | Call preview. Show the immutable snapshot reference, six ordered nodes, role/capability and dependencies, four WP3 task references, pinned adapter/catalog/tariff and retry limits, proposed ceiling and grant lifetime. Changing the ceiling obtains a new digest. |
| POST /proposals/{id}/execution-grants | version, approval, ceiling, preview digest, request key | Human confirms exactly the displayed plan. Recompute under the service lock. Return a grant receipt and redirect to its scoped read page. A stale preview requires a fresh human decision. |
| GET /execution-grants/{id} | scoped grant ID | Present approval/version, human actor, exact limits, UTC expiry, revocation and linked run if started. Offer start only while eligible. This read presenter is a WP5 addition. |
| POST /execution-grants/{id}/runs | request key | Call start and redirect to the original or newly created run. Replaying the same accepted key can recover the receipt after closure. An unseen key after closure returns 409. |
| GET /execution-runs/{id} | optional event cursor and page limit (1–100) | Call inspect; join back through grant and scoped approval for the plan summary. Return the run snapshot plus one ordered audit page and next cursor. |
| POST /execution-runs/{id}/cancel | request key | Confirm the run ID and affected unfinished nodes, call cancel, redirect to durable state. Preserve prior accepted artifacts and usage. |
| POST /execution-grants/{id}/revoke | request key | Confirm the grant ID. Revocation prevents new work and closes its active run. Display the resulting durable state. |

The proposal detail page links to preview for the current approved version and to prior scoped grants/runs. Codex must add a paginated, read-only lookup through workspace → brand → proposal → approval → grant → run, ordered by descending grant ID, so recovery does not depend on browser history. Request keys are server-generated opaque values assigned to each form intent; preserve them across ambiguous writes. Editing inputs starts a new intent. Reusing a key with different content returns 409. Map out-of-scope and unknown records to the same generic 404, malformed inputs to 400, denied policy to 403, stale/conflicting commands to 409 and unavailable storage to 503. For a lost response or 503, offer scoped receipt recovery or same-key retry. Keep keys and internal claim handles out of logs and displayed audit text.

## Views and bindings for Claude

Codex builds allowlisted presentation models. Claude owns flat templates, labels, accessible notices and fixtures. Escape scalars once, including artifact text, actor labels and localized substitutions. Only server-rendered partials enter fragment slots. Proposed page bodies are director_plan, director_grant and director_run within the existing scoped brand navigation.

| View or partial | Bindings and behavior |
| --- | --- |
| Plan and authorization | proposal_id, approved_version, approval_id, digest, ceiling_tokens, lifetime_seconds, attempt_limit, node_rows, authorize_form. State that authorizing permits one local synthetic run. Show the separate start action on the receipt. |
| Run header | run_id, grant_id, proposal_id, approved_version, status, status_label, created_at, finished_at, can_cancel, next_wake. Show pending, terminal and empty states in Arabic RTL. Use absolute UTC machine timestamps with accessible visible labels. |
| Node and attempt list | node_key, role_label, dependency_labels, task_id when applicable, state_label, attempt_number, max_attempts, available_at, deadline, failure_reason. Distinguish waiting on parents, ready, running, retry_wait, succeeded, failed, skipped and cancelled. Link skipped work to its failed prerequisite when derivable. |
| Artifacts | node_key, generation, schema, digest, synthetic marker, escaped text. Render accepted artifacts even in a partially completed run. Treat embedded text and URLs as inert content. |
| Audit | Per-run ordinal, timestamp, localized action/reason, scoped actor display label, node and generation. “Load more” uses the returned cursor and deduplicates by ordinal. An empty page means caught up. Suppress internal correlation or capability tokens. |
| Usage | Show grant ceiling, active reservations, settled charged tokens, measured input/output, unknown-attempt count, tariff revision, estimated micro-USD and actual micro-USD (zero). Compute reserved from running attempts only. An unknown attempt may consume its full reservation. Label a partial estimate when any usage is unknown. Use integers for sums and deterministic decimal formatting at display time. |

A local worker calls step for eligible runs outside the browser request. Codex must add scoped active-run discovery and schedule immediate work for ready nodes, then wake on retry, lease or expiry deadlines. Recheck scope after restart. Read-only polling may refresh the view without driving the worker. Automatic retries show attempt count, bound and next eligible time. An exhausted or cancelled run stays terminal. A deliberate rerun begins a new preview and human grant. Command receipt retries do not consume a worker attempt.

Use mixed-direction isolation for identifiers and artifact text, localized verb-and-object button names, keyboard-accessible focus on validation or conflict feedback, and role/status text alongside color. On refresh preserve keyboard focus; announce status changes without rereading the whole ledger. Keep audit paging available without JavaScript.

## Integration and acceptance sequence

1. Codex and Claude agree field names, receipt recovery and fixture states on the contract PR. Reconcile the merged WP3/WP4 interfaces. Codex owns workflow changes, Claude owns ui/. Each changed head gets independent review.
2. Implement scoped discovery, read presenters and preview first. Verify no writes on GET, including repeated polling. Compare unknown/cross-brand 404 bodies and exercise overlapping IDs in separate tenant databases.
3. Wire authorize/start/cancel/revoke and the local worker. Exercise duplicate submits, stale approvals, expiry, restart, late completions and cancellation races. Require original receipts and one run per grant. Denied requests produce no artifacts or usage.
4. Overlay Claude's templates against the served application. Include active retries, skipped dependencies, terminal partial outputs, unknown usage, fractional-dollar estimates, stale forms, unavailable storage and multiple audit pages. Assert accessible labels, RTL, focus, mobile overflow and escaped untrusted text.
5. Run unit, direct HTTP, render and pinned browser/axe CI on the final integrated SHA. Record review scope and remaining gaps before Ahmed's decision.

## Future sandbox sequence

First run a second **offline** test double through the same versioned adapter interface. Compare canonical inputs, deadlines, output byte limits, reported versus unknown usage, reservations, stale claim rejection and typed failures. Add a fake ambiguous completion and prove reconciliation by idempotency key before considering any non-deterministic adapter.

Then prepare a separate review document with a sandbox-only capability allowlist, scoped identity, permitted synthetic fields, destination restrictions, credential lifecycle, rate and spend ceilings, provider-side deduplication or reconciliation, cancellation semantics and audit retention. Assess how provider-reported usage maps to the ledger and how an unknown external outcome blocks unsafe retries. Obtain independent review and Ahmed's explicit authorization for the specific scope before any network trial. Publishing, production access and real customer data require their own decisions.
