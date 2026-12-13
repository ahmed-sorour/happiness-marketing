/* Browser checks for rendered server pages (e.g. the output of render_wp3.py or render_preview.py).
   Usage: node ui/tools/check_pages.cjs PAGES_DIR SHOTS_DIR [axe.min.js]
   For every *.html in PAGES_DIR, at desktop (1280) and mobile (390):
   - Arabic RTL document; each h1-h3 with user text (<bdi>) is RTL and starts at the right edge;
   - no horizontal overflow;
   - a page with a [data-focus] notice puts keyboard focus on it on load;
   - on mobile, a sticky decision panel never covers more than 40% of the viewport;
   - axe-core WCAG 2.2 AA (when axe.min.js is given);
   and saves a full-page screenshot. Pages are served from a loopback HTTP server started here
   (file:// navigation is blocked in some browser policies); they are self-contained (inline CSS).
   Requires `playwright`. */
const fs = require("fs");
const http = require("http");
const path = require("path");
const { chromium } = require("playwright");

const [dir, shots, axePath] = process.argv.slice(2);
if (!dir || !shots) { console.error("usage: PAGES_DIR SHOTS_DIR [axe.min.js]"); process.exit(2); }
fs.mkdirSync(shots, { recursive: true });
const axe = axePath ? fs.readFileSync(axePath, "utf8") : null;
const files = fs.readdirSync(dir).filter((f) => f.endsWith(".html")).sort();
let failures = 0, passes = 0;
const check = (ok, msg) => { console.log((ok ? "PASS " : "FAIL ") + msg); ok ? passes++ : failures++; };

(async () => {
  const server = http.createServer((req, res) => {
    const name = decodeURIComponent(new URL(req.url, "http://x").pathname.slice(1));
    if (!files.includes(name)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(fs.readFileSync(path.join(dir, name)));
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const origin = `http://127.0.0.1:${server.address().port}/`;
  const browser = await chromium.launch();
  for (const [label, viewport] of [["desktop", { width: 1280, height: 900 }], ["mobile", { width: 390, height: 844 }]]) {
    const page = await browser.newPage({ viewport });
    for (const f of files) {
      await page.goto(origin + encodeURIComponent(f));
      const r = await page.evaluate(() => {
        const heads = [];
        for (const h of document.querySelectorAll("h1, h2, h3")) {
          const b = h.querySelector("bdi"); if (!b || !b.textContent.trim()) continue;
          const range = document.createRange(); range.selectNodeContents(b);
          const rects = [...range.getClientRects()];
          const right = Math.max(...rects.map((x) => x.right)), box = h.getBoundingClientRect();
          heads.push({ text: b.textContent.trim().slice(0, 40), rtl: getComputedStyle(h).direction === "rtl", gap: Math.round(box.right - right) });
        }
        const focusTarget = document.querySelector("[data-focus]");
        const panel = document.querySelector(".decision-panel");
        const ps = panel && getComputedStyle(panel);
        return {
          dir: document.documentElement.dir, lang: document.documentElement.lang, heads,
          overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          focusOk: !focusTarget || document.activeElement === focusTarget,
          sticky: ps ? ps.position === "sticky" : false,
          panelShare: panel ? panel.getBoundingClientRect().height / innerHeight : 0,
        };
      });
      const id = `${label} ${f}`;
      check(r.dir === "rtl" && r.lang.startsWith("ar"), `${id}: Arabic RTL document`);
      check(r.heads.every((h) => h.rtl && h.gap <= 2), `${id}: ${r.heads.length} headings with user text start at the right edge` +
        (r.heads.every((h) => h.rtl && h.gap <= 2) ? "" : " " + JSON.stringify(r.heads)));
      check(r.overflow <= 0, `${id}: no horizontal overflow (${r.overflow}px)`);
      check(r.focusOk, `${id}: notice receives focus on load`);
      if (label === "mobile") check(!r.sticky || r.panelShare <= 0.4, `${id}: sticky decision panel covers ${Math.round(r.panelShare * 100)}% of the viewport`);
      if (axe) {
        await page.addScriptTag({ content: axe });
        const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] })).violations
          .map((x) => `${x.id} (${x.nodes.length})`));
        check(!v.length, `${id}: axe WCAG 2.2 AA` + (v.length ? " " + v.join(", ") : ""));
      }
      await page.screenshot({ path: path.join(shots, `${label}-${f.replace(/\.html$/, "")}.png`), fullPage: true });
    }
    await page.close();
  }
  await browser.close();
  server.close();
  console.log(`\n${passes} passed, ${failures} failed`);
  process.exit(failures ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
