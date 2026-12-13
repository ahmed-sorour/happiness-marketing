# ui/ — Design and frontend (owner: Claude)

Per `docs/contract.ar.md`, this directory holds the templates and styling. Nothing here is a server, store, or auth system.

```
ui/
  *.html, labels.json  live server templates and field messages (canonical contract v1, read by server.py)
  docs/            information-architecture.md · user-journeys.md · design-system.md · decisions.md · integration.md
  static/          tokens.css (design tokens) · app.css (components; imports tokens.css)
  prototype/       clickable prototype of journey J1 (AR/EN, RTL/LTR) — synthetic data only
  prototype/wp5/   WP5 Marketing Director workspace prototype (AR/EN) on a fixture simulator of director.py — design only, not wired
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
Needs `playwright`; the axe and template-preview arguments are optional (`npm i axe-core` anywhere and pass `node_modules/axe-core/axe.min.js`).

## Status
- Server templates for A1–A7 are **live** in `ui/` (PR #1 merged to `main` as `4fc9326`). `server.py` takes none of its compatibility fallbacks; the server's own suite and the integration and parity checks pass (`docs/integration.md`).
- Prototype of J1 plus B1–B8 behaviours (incl. stale-version conflict and repeat-approval no-op; task kinds copy/design/video/voice): ready for product review. **All data is invented.**
- WP3 lifecycle screens (proposal page, change requests, approval, production tasks, 409 / 400 / 503 states): **wired** in `ui/{name}.html` and `ui/labels.json` on the C1–C8 contract and the M1–M7/C9 wiring agreement (PR #5, merged to `main` @ `8f1c582`); verified directly on the integrated server (`docs/wp3-wiring.md` §0). The brand page lists every proposal with its status and a detail link (C2).
- Other modules: IA and journeys documented; UI not started.

## WP5 Director workspace (design only)
The design and the binding findings on Draft #10 are in `docs/wp5-director-ux.md`. To view the prototype, serve `ui/` and open `http://localhost:8766/prototype/wp5/?s=retrying&lang=ar#/run`. Check it with:
```bash
node ui/tools/check_wp5.cjs http://localhost:8766 /tmp/wp5-shots path/to/axe.min.js
```
