# Architecture and initial domain model
The local server renders HTML templates, validates form input and opens a SQLite transaction per write. One loopback process selects one fixture tenant database at startup. Each proposal references a brand. Database identity is checked before serving. This is a portable development foundation.

| Entity | Identity, relationships and invariants | Stage |
|---|---|---|
| Tenant | Fixture key identifies the database holding its brands | Local |
| User | Fixed synthetic operator bound to tenant at startup | Local |
| Membership | (user, tenant, role), optional brand grants; authorize each request | Proposed |
| Brand | Stable slug and display name within tenant | Local |
| Objective | Brand, metric, target and measurement window | Proposed |
| Strategy | Brand, objective, revision, evidence and market | Proposed |
| Campaign | Brand-bound proposal with title, brief and draft status; later references strategy and revision | Local draft |
| Creative task | Approved campaign revision, format, owner, status | Proposed |
| Approval | Immutable decision on a resource revision by a permitted human | Proposed |
| Execution record | Tenant, brand, approval, integration, idempotency key, outcome and timestamps | Proposed |

For a shared production database, every scoped reference must carry tenant and brand through foreign keys. Validate membership in the request boundary and enforce isolation in storage as a second check. Reconcile uncertain external outcomes before retrying. See DECISION_LOG.md for pending platform decisions.
