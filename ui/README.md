# ui/ — Design and frontend (owner: Claude)

Per `docs/contract.ar.md`, this directory holds the templates and styling. Nothing here is a server, store, or auth system.

```
ui/
  *.html, labels.json  live server templates and field messages (canonical contract v1, read by server.py)
  docs/            information-architecture.md · user-journeys.md · design-system.md · decisions.md · integration.md
  static/          tokens.css (design tokens) · app.css (components; imports tokens.css)
  prototype/       clickable prototype of journey J1 (AR/EN, RTL/LTR) — synthetic data only
  tools/           render_preview.py (contract composition + checks, --write-css) · check_server_integration.py (real server + its suite) · check_server_parity.cjs (prototype vs server.py) · check_prototype.cjs (UI + axe)
```

## Preview
```bash
python3 -m http.server -d ui 8765
```
Open `http://localhost:8765/prototype/` for the prototype, and `http://localhost:8765/prototype/#/server/` for the server pages rendered exactly as `server.py` composes them, from the live `ui/*.html`. Render the server templates with fixtures (and run their contract checks):
```bash
python3 ui/tools/render_preview.py /tmp/ui-preview
```
After editing `ui/static/*.css`, refresh the CSS inlined into `page.html`:
```bash
python3 ui/tools/render_preview.py --write-css
```

## Checks
WP3 lifecycle screens on synthetic fixtures, then browser checks (RTL headings, focus, overflow, mobile panel, axe) on any directory of rendered pages:
```bash
python3 ui/tools/render_wp3.py /tmp/ui-wp3
```
```bash
node ui/tools/check_pages.cjs /tmp/ui-wp3 /tmp/ui-wp3-shots path/to/axe.min.js
```
Run the WP3 screens on the integrated server (the tree is copied as it is so the database stays out of it; its suite, then the whole lifecycle over HTTP):
```bash
python3 ui/tools/check_wp3_server.py . /tmp/ui-wp3-server
```
```bash
node ui/tools/check_prototype.cjs http://localhost:8765 /tmp/ui-shots path/to/axe.min.js /tmp/ui-preview
```
Run the real server against these templates (its own suite plus HTTP checks), and compare the prototype's server pages with it byte for byte:
```bash
python3 ui/tools/check_server_integration.py --direct . /tmp/ui-server
```
```bash
python3 server.py --db /tmp/parity.sqlite3 --port 3101
```
```bash
node ui/tools/check_server_parity.cjs http://localhost:8765 http://localhost:3101
```
WP5 Director pages (plan, grant, run) on the merged WP4 service with synthetic fixtures, in Arabic and English, with contract checks, then browser checks (direction, focus, overflow, graph, keyboard confirmations, unknown usage, axe):
```bash
python3 ui/tools/render_wp5.py /tmp/ui-wp5
```
```bash
node ui/tools/check_wp5_pages.cjs /tmp/ui-wp5 /tmp/ui-wp5-shots path/to/axe.min.js
```
```bash
node ui/tools/check_pages.cjs /tmp/ui-wp5/ar /tmp/ui-wp5-ar-shots path/to/axe.min.js
```
Run the same templates on the served WP5 application (a checkout of Draft #12; `--label-fields` stands in for the label binding requested there):
```bash
python3 ui/tools/check_wp5_server.py PATH/TO/pr12-checkout /tmp/ui-wp5-served --ui ui --label-fields
```

Drive every WP5 workflow over HTTP on a combined checkout (#12's backend with this `ui/`), in Arabic and English, with the real server and worker thread. Then run a keyboard-only pass in Chromium and the browser checks on the saved pages:
```bash
python3 ui/tools/check_wp5_http.py PATH/TO/combined-checkout /tmp/ui-wp5-http
node ui/tools/check_wp5_pages.cjs /tmp/ui-wp5-http /tmp/ui-wp5-http-shots path/to/axe.min.js
```
Needs `playwright`; the axe and template-preview arguments are optional (`npm i axe-core` anywhere and pass `node_modules/axe-core/axe.min.js`).

## Status
- Server templates for A1–A7 are **live** in `ui/` (PR #1 merged to `main` as `4fc9326`). `server.py` takes none of its compatibility fallbacks; the server's own suite and the integration and parity checks pass (`docs/integration.md`).
- Prototype of J1 plus B1–B8 behaviours (incl. stale-version conflict and repeat-approval no-op; task kinds copy/design/video/voice): ready for product review. **All data is invented.**
- WP3 lifecycle screens (proposal page, change requests, approval, production tasks, 409 / 400 / 503 states): **wired** in `ui/{name}.html` and `ui/labels.json` on the C1–C8 contract and the M1–M7/C9 wiring agreement (PR #5, merged to `main` @ `8f1c582`); verified directly on the integrated server (`docs/wp3-wiring.md` §0). The brand page lists every proposal with its status and a detail link (C2).
- WP5 Director templates (`ui/director_*.html`, `ui/execution_item.html`, Arabic and English labels): **wired**. They are merged to `main` with the Director app in PR #15 (`bc0905e`) and served in Arabic and English. CI job `wp5-closure` runs the bilingual HTTP, browser and axe checks. Status and the remaining item (R5) are in `docs/wp5-templates.md` §0. Synthetic mode is always shown.
- WP6 research workspace templates (`ui/research_*.html`, the `research.*` Arabic and English labels, and the WP6 block in `app.css`): **prepared but inert**. They are written against the API merged in PR #17 (`cd3a0bc`) and the server-rendered named-template architecture (WP6-D04), but nothing serves them yet. Wiring waits on the HTML routes, B1 (listing) and B2 (field-level form errors and the JSON error contract), all owned by Codex. Increment 2 (authorization and run) is shown disabled. The slot contract, integration sequence and gaps are in `docs/wp6-templates.md`. The static prototype is in Draft PR #18.
- WP6 Increment 2 execution views (`research_execution_plan`, `research_grant_receipt`, `research_run`, `research_grant_history` and their partials, `research.*` labels for plan, grant, run, usage, audit and notices): **prepared but inert**, written against #20 `c687a71` and the bindings agreed with Codex on #23 (D04 error/field pairs, server-minted hidden keys with replay and 303 receipts, UTC epoch seconds, `research-observations-v1` artifacts). They reach `main` only through the combined WP6-D07 candidate. Open item for that draft: #20's reviewed head returns `{error}` without `field`; the builder falls back to the agreed pairs. Contract: `docs/wp6-execution-templates.md`.
- Other modules: IA and journeys documented; UI not started.
