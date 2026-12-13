# ui/ — Design and frontend (owner: Claude)

Per `docs/contract.ar.md`, this directory holds the templates and styling. Nothing here is a server, store, or auth system.

```
ui/
  docs/            information-architecture.md · user-journeys.md · design-system.md · decisions.md · integration.md
  static/          tokens.css (design tokens) · app.css (components; imports tokens.css)
  templates/       staged server templates (final flat names) + labels.json, per canonical contract v1
  prototype/       clickable prototype of journey J1 (AR/EN, RTL/LTR) — synthetic data only
  tools/           render_preview.py (contract composition + checks, --write-css) · check_server_integration.py (real server, overlaid templates) · check_prototype.cjs (UI + axe)
```

## Preview
```bash
python3 -m http.server -d ui 8765
```
Open `http://localhost:8765/prototype/` for the prototype, and `http://localhost:8765/prototype/#/server/` for the server pages rendered exactly as PR #1's `server.py` composes them (`?tpl=live` reads `ui/*.html` instead of `ui/templates/`). Render the server templates with fixtures (and run their contract checks):
```bash
python3 ui/tools/render_preview.py /tmp/ui-preview
```
After editing `ui/static/*.css`, refresh the CSS inlined into `page.html`:
```bash
python3 ui/tools/render_preview.py --write-css
```

## Checks
```bash
node ui/tools/check_prototype.cjs http://localhost:8765 /tmp/ui-shots path/to/axe.min.js /tmp/ui-preview
```
Compare that renderer with PR #1's real server (see `docs/integration.md` §2):
```bash
node ui/tools/check_server_parity.cjs http://localhost:8765 http://localhost:3101 staged
```
Needs `playwright`; the axe and template-preview arguments are optional (`npm i axe-core` anywhere and pass `node_modules/axe-core/axe.min.js`).

## Status
- Server templates for A1–A7 are staged in `ui/templates/`, aligned to the canonical contract on PR #1 @ b839f47 (`docs/integration.md`). They pass the server's own suite and the integration checks. **Wiring waits only on PR #1 reaching `main`.**
- Prototype of J1 plus B1–B8 behaviours (incl. stale-version conflict and repeat-approval no-op; task kinds copy/design/video/voice): ready for product review. **All data is invented.**
- Other modules: IA and journeys documented; UI not started.
