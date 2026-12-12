# ui/ — Design and frontend (owner: Claude)

Per `docs/contract.ar.md`, this directory holds the templates and styling. Nothing here is a server, store, or auth system.

```
ui/
  docs/            information-architecture.md · user-journeys.md · design-system.md · decisions.md · integration.md
  static/          tokens.css (design tokens) · app.css (components; imports tokens.css)
  templates/       server-rendered Arabic templates for contract v1 routes + labels.ar.json
  prototype/       clickable prototype of journey J1 (AR/EN, RTL/LTR) — synthetic data only
  tools/           render_preview.py (template contract reference + preview) · check_prototype.cjs (UI checks)
```

## Preview
```bash
python3 -m http.server -d ui 8765
```
Then open `http://localhost:8765/prototype/` (prototype) or render the server templates:
```bash
python3 ui/tools/render_preview.py /tmp/ui-preview
```

## Checks
```bash
node ui/tools/check_prototype.cjs http://localhost:8765 /tmp/ui-shots path/to/axe.min.js
```
Needs `playwright`; the axe argument is optional (`npm i axe-core` anywhere and pass `node_modules/axe-core/axe.min.js`).

## Status
- Templates for `GET /`, `GET /brands/{id}`, 400 re-render, 404: ready, waiting on integration requests R1–R4 (`docs/integration.md`).
- Prototype of J1 (select brand → context → review proposal → request changes / approve → tasks → creative): ready for product review. **All data is invented.**
- Other modules: IA and journeys documented; UI not started.
