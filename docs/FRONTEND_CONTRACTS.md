# Frontend contract v1
Claude owns ui/. Codex owns HTTP handlers, data access, tests and CI. Coordinate changes to paths, fields, errors or template bindings in a contract-first commit and request Claude's review before merge.

The browser inherits the local server's fixed synthetic identity. GET / lists its brands only. GET /brands/{id} returns the scoped workspace or 404. Unknown and inaccessible brands share the same response. POST /brands/{id}/proposals accepts URL-encoded title (1–120 characters) and brief (1–3000), trimmed. Success is 303 to the brand page; invalid fields return 400. Cross-origin browser submissions are rejected. Tenant and user identifiers are never accepted as authority from the client.

Templates receive escaped scalar text. page.html receives title and rendered body; card.html receives brand_id and name; brand.html receives brand_id and rendered proposals; proposal.html receives title and brief. IDs are application-controlled slugs. Keep the Arabic RTL experience and both existing pilot URLs. No public JSON API has been versioned.
