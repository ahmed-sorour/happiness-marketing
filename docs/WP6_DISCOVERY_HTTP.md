# Synthetic discovery bindings · Increment 1

The loopback workspace selects the tenant. The path selects the brand. All responses from successful research routes are JSON. The frontend can render these in Arabic or English, preserving the original language and direction of the evidence text. Both a missing revision and an inaccessible brand produce the same workspace 404. A workspace mismatch or storage failure yields 503.

| Method and path under `/brands/{brand}/research` | Binding |
| --- | --- |
| GET `/catalog` | Lists the allowed work-product keys and brand-scoped synthetic source revisions, including stable citation links. |
| POST `/briefs/{brief_id}` | Same-origin URL-encoded form with exactly `expected_revision` and `document`. Revision zero creates the brief. Use a stable lowercase ASCII slug of up to 48 characters as the brief ID. The JSON receipt contains the brief ID, revision, brief digest and manifest digest. An identical retry returns the original receipt; competing edits return 409. Invalid documents return 400. |
| GET `/briefs/{brief_id}/revisions/{revision}/preview` | Renders an immutable brief revision with its evidence and deterministic execution plan. The response has `plan` and its SHA-256 `digest`. Reads create no grants, runs, ledger events or usage. |
| GET `/sources/{source_id}/revisions/{revision}` | Resolves the citation in the same workspace/brand to the exact source, locator, excerpt, digest, observation dates, fixture policy revision and exclusive validity end date. |

Example form document (serialize as UTF-8 JSON before URL encoding):

```json
{"question":"Which synthetic offer should we compare?","intended_use":"Fixture strategy preview","market":"AE","language":"ar-AE","dialect":"Gulf","register":"formal","observed_from":"2026-12-01","observed_to":"2026-12-02","products":["competitors","market"],"sources":[{"source_id":"catalog","revision":2}]}
```

The UI should display the question, intended use, market, language, dialect, register and observation window. Language accepts a lowercase primary tag with optional title-case script and uppercase region or numeric territory. Register accepts formal, colloquial or mixed. Products are selected from brand, competitors, audience and market. An empty sources array is an explicit evidence gap. Render each excerpt as inert text with automatic direction and link only the server-provided scoped citation URL. The synthetic marker applies to every source and preview, including fixed-point values. A coefficient of 4000 and exponent of −2 denotes 40.00 original fixture units. Preserve integer fields through serialization.

Preview exposes the brief and manifest digests, ordered nodes and dependencies, adapter and registry revisions, limits, provenance mode and the separate human authorization requirement. The TTL is a proposed grant duration in seconds. This increment stops before issuance. Claim acceptance, downstream strategy reuse and external source admission are later gates.
