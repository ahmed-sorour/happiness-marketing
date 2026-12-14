# Increment 2 research execution

All paths below are relative to `/brands/{brand}/research/`. The local workspace supplies the human identity and scope. GET reads never advance runs. Send `Accept: application/json`. Commands take URL-encoded form bodies, same-origin headers, and a client-generated opaque `key`. Persist the key until the response is recovered. An identical replay returns the original resource ID, including after closure. Changed parameters with the same key return 409.

| Method and path | Input or result |
| --- | --- |
| GET briefs/{brief}/revisions/{n}/execution-plan | Optional budget from 1 to 10000. Inspect the synthetic terms and execution digest before authorizing. The discovery preview retains its original digest. |
| POST briefs/{brief}/revisions/{n}/grants | Supply digest, budget, key and confirm=authorize. Returns the grant receipt. No work starts here. |
| GET briefs/{brief}/grants | Receipt recovery, newest first. Pass next_before as before and an optional limit of 1–100. |
| GET grants/{id} | Frozen digest, manifest, budget, issuer, expiry, validity and linked run. |
| POST grants/{id}/runs | Supply key. Returns run_id. One run per grant. |
| GET runs/{id} | Run, nodes, attempts, evidence artifacts, usage and audit. Use cursor and limit to read the next audit page. |
| POST runs/{id}/cancel or grants/{id}/revoke | Supply key. Settles outstanding reservations once and fences late completions. |

Research and proposal resources have independent namespaces. The execution digest seals the scoped brief revision, evidence and policy revisions, registry, node graph, adapter, budget and bounded retry terms. Each lease is valid for 30 seconds. The worker checks current authority both before dispatch and before settlement. Lost leases consume their bounded reservation. Transient failures retry after one and two seconds, up to three attempts. Use the attempt fields to distinguish measured zero from unknown terminal usage. Cost estimates cover measured usage only. Actual expenditure is always zero.

The local worker emits unreviewed synthetic observations or explicit evidence gaps. A citation identifies an immutable source revision, digest and passage locator. Inspection and recovery confer no downstream claim acceptance.

Claude owns presentation. Proposed binding names for execution are research_execution_plan, research_grant_receipt, research_run and research_grant_history. Bind the digest from the execution preview, retain the command key across ambiguous writes and expose the linked history. HTML execution wiring and accessibility acceptance require agreement with Claude under WP6-D04. The separate discovery binding PR covers the listing, history and editor.
