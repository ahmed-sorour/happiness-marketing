# WP4 · Deterministic Marketing Director and execution ledger

**Status.** Proposed backend contract for local synthetic work. Codex owns implementation, Gemini independently reviews it, and Ahmed authorizes merge. Implementation starts only after the approved WP3 contract lands on main. At drafting, main was `f257e01bccc564dbd7b560bd5e2f1bdcab87983f` and PR #5 was open at `6a7116649a54120809be19343f3f9a0b54c113ca`. Record the actual WP3 merge SHA and reconcile its schema and invariants before the first migration. This document uses the requested WP4 name for the deterministic adapter and ledger described in roadmap item 5. Ahmed's production policy decisions in roadmap item 4 remain separate.

**Outcome.** Given one approved version of a fictional campaign, a human can inspect the exact local work proposed, authorize it, and see how each synthetic artifact was produced. Replaying a successful request returns the same receipt. Proposal approval alone creates zero execution runs. A completed run delivers draft artifacts for human inspection. It confers no publishing, account access or spending authority.

## Director and authorization contract

The Director builds a plan from trusted configuration and the immutable approved snapshot. The execution service owns claims, authorization and writes. Workers call a pure adapter outside the SQLite transaction. These are application interfaces. HTTP routes, page design and runtime provider selection are outside this contract.

| Operation | Input from caller | Result and checks |
| --- | --- | --- |
| preview | scoped proposal ID, expected version, approval ID | Resolve the workspace from the process, then join brand → proposal → exact snapshot → approval → WP3 production tasks. Return an ordered plan, plan digest, synthetic usage ceiling and expiry proposal. Read-only. |
| authorize | preview digest, same references, client request key | A deliberate action by the workspace's human fixture operator. Under a write lock repeat preview and verify the current approved version, task membership, selected fixture, policy and limits. Persist an immutable grant for exactly one plan. Return grant ID, limits and expiry. |
| start | grant ID, request key | Recheck scope, approval, digest, expiry and revocation. In one transaction consume grant for one run, persist its nodes and edges, record the receipt and starting events. |
| step | server-selected scope and run ID | Claim one eligible node, invoke the registered adapter and finalize using that attempt's fence. Each call does bounded work. Empty eligibility returns the current state and earliest retry/lease deadline. |
| cancel | run ID, request key | Authorized human cancels pending work and fences active claims in one transaction. Return durable state. Revoking a grant also closes its active run. |
| inspect | scoped run ID, event cursor and page limit | Return a consistent snapshot of run, task outcomes, artifacts, usage and ordered events. Resume after the last sequence. Server supplies actor identities throughout. |

A grant binds tenant, brand, proposal/version, approval ID, sorted WP3 task IDs and kinds, adapter/registry/graph versions, canonical inputs, per-node attempt limits and the run token ceiling. Persist issue/expiry times and the grant digest. Grants are one use, including after cancellation or failure. A deliberate new run requires a fresh human grant. Recompute validity at claim and completion. A lost start response may be replayed after expiry to retrieve the existing scoped receipt; replay cannot restart work. The same local fixture operator may approve and authorize during synthetic tests. Shared users and separation of duties require a later identity decision.

Map inaccessible and unknown resources to identical 404s before revealing state. Return 403 for a visible operation outside policy, 409 for stale approval/digest, reused key with changed payload or invalid transition, 400 for malformed inputs and 503 for unavailable storage. A read of an existing receipt requires current read authority. Rejected authorization creates no grant, run, attempt or usage.

## Role registry, routing and fixture graph

The registry is versioned application configuration. A route resolves exactly one (role, capability, schema version, allowed adapter version). Unknown, ambiguous or disabled routes fail closed before authorization. The Director cannot register a role, widen a grant or use text in a brief to choose tools. All v1 outputs are bounded JSON containing text and scoped references.

| Role | Capability | Dependencies and result |
| --- | --- | --- |
| Marketing Director | plan | Coordinates the fixed graph and presents the human preview. No worker invocation. |
| Market and Performance Analyst | research.fixture | Reads the approved fixture brief. Returns a synthetic evidence summary with fixture provenance. |
| Creative Director | brief.fixture | Reads the approved snapshot and analyst output. Returns the creative brief for production. |
| Copy specialist | copy.draft | Reads the creative brief. Returns copy tied to the WP3 copy task. |
| Design specialist | design.draft | Reads the creative brief. Returns a design description tied to the design task. |
| Video specialist | video.draft | Reads the creative brief, copy and design. Returns a storyboard tied to the video task. |
| Voice specialist | voice.draft | Reads copy and the creative brief. Returns a script tied to the voice task. |
| Media Buying and Publishing | reserved | No executable capability in the synthetic registry. |

Bind each production node to its matching WP3 task and approval. The two supporting nodes belong to the run only. Validate the four expected kinds, unique node keys, input schemas, same-run edges and acyclicity before issuing a grant. Resolve ties by ASCII node key. Run state is separate from WP3's human-managed todo/in_progress/done workflow. Execution reads WP3 records and leaves their status and ownership under the WP3 contract.

## Adapter, determinism and usage

`execute(request) → Result | TypedFailure` is provider-neutral. Request fields are operation/schema version, pinned adapter version, scoped approved snapshot reference, canonical fixture input, ordered dependency artifacts and hashes, deterministic seed, token ceiling and a service-enforced deadline. Result fields are schema version, typed artifact, input/output usage and adapter revision. Failures classify invalid input/output, policy denial, transient failure or deadline. Only transient failures and deadlines may retry. The adapter has no database handle, credentials, network, subprocess or grant-issuing interface. Validate returned schema, bounded size and types before persistence. Service code stamps authority, ownership, timestamps and cost.

The v1 allowlist contains one in-process fixture adapter. Bind seed, registry, fixture catalog and tariff revisions in preview. Canonicalize strings to NFC, serialize JSON with sorted keys, compact separators, UTF-8 and integers only. Order dependency references by node key. Hash canonical bytes with SHA-256. Exclude run IDs, attempt numbers and wall-clock times from artifact generation. For each role, select a versioned catalog response using the request digest, then insert only validated fixture values. For example, the copy fixture for fictional campaign “Cedar Launch” can yield `{"format":"copy.v1","headline":"Meet Cedar","synthetic":true}`. Failure injection uses a test-only attempt schedule outside generation. Retrying the same logical input must reproduce identical artifact bytes.

Define one simulated token as four UTF-8 bytes rounded up independently for canonical request content and artifact content. Record a versioned fictional tariff in integer micro-USD per million input/output tokens. Estimated micro-USD per completed attempt is ceiling((input tokens × input rate + output tokens × output rate) / 1,000,000). Example: 400 input bytes and 80 output bytes give 100 and 20 tokens. At fixture rates 100,000 and 200,000, the estimate is 14 micro-USD. Actual expenditure is always zero. Sum persisted attempt estimates, retaining tariff revision and currency. Report missing usage on abandoned attempts as unknown, separately from observed zero. Before a claim reserve its bounded token allowance under the run ceiling. On completion release unused reservation; on unknown outcome consume the full reservation for budget enforcement. Keep this conservative charge separate from measured usage. Explicit user authorization and a separate design would be required for any external adapter.

## Persistent model and transaction boundaries

One SQLite database per verified workspace. Foreign keys are enabled on every connection. All queries, including worker recovery and event reads, must establish workspace identity and scoped parentage before looking up descendant IDs. Store UTC times, explicit schema versions and bounded payloads. The following are proposed logical records; field names map to the approved merged WP3 schema during implementation.

| Record | Keys and invariants |
| --- | --- |
| ExecutionGrant | Primary grant_id, tenant/brand, WP3 approval and proposal/version, canonical plan plus digest, fixture/registry/tariff revisions, human actor, expiry and limits. Immutable terms. Revocation is a separate immutable record keyed by grant_id. |
| ExecutionRun | Primary run_id, unique grant_id, status, created/finished times, reserved/consumed budget and event sequence. Approval scope inherited through grant. |
| ExecutionNode / Dependency | Primary (run_id, node_key), role, capability, optional WP3 task ID, state, available_at, generation and attempts used. Unique (run_id, WP3 task ID) for production. Edge primary (run_id, parent_key, child_key) with both ends referencing nodes of that run. |
| ExecutionAttempt | Primary (run_id, node_key, generation), worker claim ID, lease_until, status, error class, input digest, reservation, observed usage and estimate. One active claim per node. Final outcomes immutable. |
| Artifact | Primary (run_id, node_key), FK to winning attempt, schema, canonical bytes and digest. A node can publish at most one accepted artifact. |
| CommandReceipt | Unique (tenant, brand, human actor, operation, request key), canonical request digest, result reference. Equal digest replays the receipt, differing digest returns conflict. Uniqueness of run.grant_id also handles concurrent starts using distinct keys. |
| AuditEvent | Append-only, server event ID, workspace scope, optional run/node/generation, per-run sequence, actor, operation, reason, correlation ID, UTC time and approved references. Unique (run_id, sequence) for run events. Denials before scope resolution omit supplied foreign identifiers. |

Use scoped foreign keys where possible and transactional joins for invariants crossing WP3 tables. Insert grant/receipt/event atomically. For distinct start keys on an already consumed grant, return the original run with a receipt for that command. Commit terminal attempt, artifact, usage, node state, readiness of dependents and audit events together. Only respond after commit. Protect finalized artifacts, grants and event rows against update, delete and SQLite replacement. A database administrator is outside the fixture's trust boundary. Events cover authorization, denial, replay, start, claim, retry, expiry, cancellation, rejection of stale completion and final outcome. A denial/replay event may be appended without duplicating business state. If the ledger cannot record a new authorization or claim, fail closed. Log bounded reason codes and hashes; keep fixture content in its scoped artifact store.

## State, crash recovery and races

1. Start creates root nodes ready and others waiting. A node moves waiting → ready only when every parent succeeded. A retry moves running → retry_wait → ready after its persisted deadline. Terminal states are succeeded, failed, skipped and cancelled.
2. Claim uses a short immediate transaction. Check authority, remaining budget, readiness and retry time, increment the generation, reserve capacity, insert the leased attempt and append its event. Commit before executing. Concurrent workers may claim different ready nodes. Version 1 proposes three total attempts per node, backoff of 1 then 2 seconds and a 30-second lease; pin these fixture settings in the plan.
3. Finalization compares run/node/generation, active lease, expiry, grant and dependency hashes. A late result produces no artifact or measured usage. On restart, expire abandoned leases under the same write lock, account for unknown usage, then retry or fail once. A failure after commit but before acknowledgment replays the receipt. Invocation can repeat after a crash; artifact acceptance occurs once.
4. Exhausted attempts, invalid output or insufficient budget fail the node. Transitively skip dependent nodes and allow unrelated branches to finish. The run succeeds when every node succeeds, or fails when all nodes are terminal and any failed/skipped. Empty queues with live leases or scheduled retries are nonterminal.
5. Cancellation, expiry or revocation serializes with finalization. If closure wins, fence claims, conservatively settle outstanding reservations, cancel unfinished nodes and reject late output. If completion wins, retain the committed artifact and usage. A terminal run cannot be reopened. Cancel retries return its durable terminal state. A later human may inspect partial results but cannot use them to authorize publishing.

## Threat model

| Threat and boundary | Enforcement and residual risk |
| --- | --- |
| Cross-brand references, guessed IDs or tenant DB swap | Verify workspace marker, scoped approval join and same-run edge/artifact membership at every command, claim and read. Return identical scoped 404s. Local filesystem access remains privileged. |
| Stale approval, fabricated actor, altered brief or grant replay | Resolve actor server-side; bind immutable approved content, task set and limits in digest; require current human authorization. Never accept a caller-supplied approved flag or adapter capability. |
| Instructions embedded in evidence or adapter output | Treat both as bounded data. Registry controls routing; schema validation rejects extra tool or destination fields. Escape content on display. |
| Concurrent claims, crash, cancellation race, forged completion | Unique constraints, atomic commits, leases and generation checks. Retry only deterministic work. Persist a single winning artifact. |
| Budget exhaustion, endless graph or audit leakage | Fixed finite DAG, capped input and attempts, atomic reservations, scoped pagination, reason codes and synthetic-only storage. Disk quotas and real-data retention require separate deployment decisions. |
| Unauthorized external effect | Fixture-only routing and workers without external capabilities. Output is locally reviewable. Provider onboarding, production identity, sensitive data and spend require separate human decisions. |

## Acceptance criteria and test matrix

All acceptance evidence must use fresh synthetic databases and a controllable clock. Tests inspect durable rows and externally visible receipts after reopening the database.

| ID | Scenario | Required observation |
| --- | --- | --- |
| A1 | Draft, in-review, stale version, wrong approval or modified preview digest | Denied before execution. No new grant/run, attempt, artifact or usage. |
| A2 | Valid approval, preview only, then explicit authorization and start | Preview has no writes. Exactly one grant/run, six nodes, four correctly bound WP3 tasks. WP3 snapshots and task states remain intact. |
| A3 | Two fixture tenants with overlapping IDs, two brands, mixed parent edges, wrong DB marker | No cross-scope detail or existence leak; invalid edges fail atomically. Repeat for workers, inspect and cancel. |
| A4 | Unknown route, duplicate kind, cycle, missing dependency, malformed output | Plan defects reject authorization. Output defects fail that attempt without an artifact or downstream execution. |
| A5 | Same seed/content across processes and retries, different wall clocks | Identical artifact bytes, digest, routing and simulated usage. Changing pinned catalog version changes plan identity. |
| A6 | Concurrent duplicate authorize/start, same key with changed payload, lost acknowledgment | Stable original receipts, one run per grant, conflicting payload gets 409. Every committed mutation has its event. |
| A7 | Workers contend for one node; independent ready nodes run concurrently | One active generation per node. Video waits for both input artifacts. Failed design skips video while eligible voice can finish. |
| A8 | Inject crash before claim commit, after claim, after adapter return and after final commit | Rollback leaves no partial claim. Expiry recovers committed claims. Fenced worker cannot publish. One accepted artifact and consistent usage totals. |
| A9 | Retry twice, exhaust cap; race cancellation/revocation/expiry against completion | Backoff and cap survive restart. Terminal states stay terminal. Closed grant cannot authorize new work. |
| A10 | Simultaneous reservations near cap; valid, invalid and unknown usage | Cap never exceeded. Verify 14-micro-USD vector, release/consume accounting and zero real expenditure. |
| A11 | Inject storage failure during grant, artifact, event and usage writes | 503; reopening reveals all or none of each transaction. No success receipt for rolled-back work. |
| A12 | Run without credentials or network; inject instruction-like fixture text and a destination field | Simulated success offline; malformed control data rejected. No outbound call, publication or change to WP3 approval. |
| A13 | Upgrade a populated WP3 fixture twice and replay a run after restart | Migration preserves legacy drafts, approvals, task IDs and snapshots. Immutable ledger rows reject replacement. |

## Implementation sequence and review gates

1. After WP3 approval and merge, pin its main SHA, rerun WP3 regressions and map scope, approval and task foreign keys. Reconcile discrepancies before schema work.
2. Add additive migrations and immutable ledger constraints. Demonstrate upgrade, rollback and snapshot preservation (A3, A11, A13).
3. Implement pure registry, graph builder, canonicalizer, fake adapter and accounting vectors. Exercise A4, A5, A10 and A12 without network access.
4. Implement preview, human grant and idempotent start. Prove denied/replayed requests and tenant isolation (A1–A3, A6).
5. Implement claims, completion, recovery and cancellation under a fake clock. Exercise A7–A11 with multiple connections and forced failures.
6. Demonstrate denied, replayed and successful runs end to end, including a scoped audit read after restart. Publish the pinned commit, fixtures, test results and gaps for Gemini's independent review and Ahmed's merge decision. A later sandbox or provider proposal needs its own authorization.

Version 1's graph, synthetic tariff and retry defaults are reversible design proposals. Production tenancy, identity, retention, provider choice and real spending limits remain Ahmed's decisions and do not block this architecture draft.

### Repository references

- [WP3 canonical frontend and lifecycle contract](FRONTEND_CONTRACTS.md)
- [AI architecture](AI_ARCHITECTURE.md)
- [Security model](SECURITY_MODEL.md)
- [Integration register](INTEGRATIONS.md)
- [Development roadmap](DEVELOPMENT_ROADMAP.md)

### Local implementation notes

The migration is based on WP3 merge `8f1c5829511f04fca1ebe4c23d323614f10e206b`. The fixture service is `director.Director`; construct it with a trusted SQLite path, configured tenant and scoped brand after `store.initialize`. Use the digest returned by `preview` for explicit `authorize`. Pass the returned grant ID to `start`. A worker calls `step` with the run ID; `inspect` returns bounded audit pages, task state, attempt usage and artifacts. These application interfaces are local only.

WP4-03 refines distinct-key convergence: an unseen start key may converge on an active run only while the grant is valid. A new key for a terminal run returns 409 even before expiry. A matching prior key still retrieves its original scoped receipt.
