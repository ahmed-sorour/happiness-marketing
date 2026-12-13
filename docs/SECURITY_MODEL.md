# Security boundaries
Local users who can reach the loopback process act as its fixture operator. The database marker prevents accidentally mounting another tenant’s database. Per-brand queries and foreign keys separate draft data. Pilot operators can access both pilot brands. HTTP writes check the host and browser origin; SQL uses bound values and template text is escaped.

Before shared access: implement authenticated sessions, tenant membership and brand grants, request-level authorization, CSRF protection, rate limits, secret storage, deletion and audit policy. Require denial tests across users and tenants, including background jobs. Approvals must bind to immutable revisions. Recheck authority at execution time. Gemini reviews these controls before external pilots.
