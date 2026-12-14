/* Browser checks for the WP5 Director fixture pages written by render_wp5.py (Arabic and English).
   Usage: node ui/tools/check_wp5_pages.cjs OUT_DIR SHOTS_DIR [axe.min.js]
   OUT_DIR holds ar/*.html and en/*.html. For every page, at desktop (1280) and mobile (390):
   - the document language and direction match its folder (ar → rtl, en → ltr);
   - no horizontal overflow, and no script errors;
   - a page with a [data-focus] notice puts keyboard focus on it on load;
   - Director pages show the synthetic-mode banner;
   - run pages: the dependency graph is drawn from the steps table (one box per step, one edge per dependency),
     boxes never overlap, the first step sits at the reading start (right in RTL, left in LTR) on desktop,
     and the graph turns vertical on phones; artifact text is dir=auto;
     run, receipt and notice pages show exactly the copy for their state (closure reason, grant state, notice kind);
   - two-step confirmations (cancel, revoke) open from the keyboard and reveal their confirming button;
   - on mobile, the decision panel is not sticky and stacked tables keep their data-label captions;
   - axe-core WCAG 2.2 AA (when axe.min.js is given);
   and saves a full-page screenshot. Pages are served from a loopback HTTP server started here. Requires `playwright`. */
const fs = require("fs");
const http = require("http");
const path = require("path");
const { chromium } = require("playwright");

const [root, shots, axePath] = process.argv.slice(2);
if (!root || !shots) { console.error("usage: OUT_DIR SHOTS_DIR [axe.min.js]"); process.exit(2); }
fs.mkdirSync(shots, { recursive: true });
const axe = axePath ? fs.readFileSync(axePath, "utf8") : null;
const pages = [];
for (const lang of ["ar", "en"]) {
  const dir = path.join(root, lang);
  if (!fs.existsSync(dir)) continue;
  for (const f of fs.readdirSync(dir).filter((x) => x.endsWith(".html")).sort()) pages.push(`${lang}/${f}`);
}
let failures = 0, passes = 0;
const check = (ok, msg) => { console.log((ok ? "PASS " : "FAIL ") + msg); ok ? passes++ : failures++; };

(async () => {
  const server = http.createServer((req, res) => {
    const name = decodeURIComponent(new URL(req.url, "http://x").pathname.slice(1));
    if (!pages.includes(name)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(fs.readFileSync(path.join(root, name)));
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const origin = `http://127.0.0.1:${server.address().port}/`;
  const browser = await chromium.launch();
  for (const [label, viewport] of [["desktop", { width: 1280, height: 900 }], ["mobile", { width: 390, height: 844 }]]) {
    const page = await browser.newPage({ viewport });
    let errors = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    for (const p of pages) {
      errors = [];
      const lang = p.slice(0, 2), id = `${label} ${p}`;
      await page.goto(origin + p);
      const r = await page.evaluate(() => {
        const q = (s) => document.querySelector(s);
        const focusTarget = q("[data-focus]");
        const panel = q(".decision-panel");
        const banner = q(".synthetic-banner");
        const out = {
          dir: document.documentElement.dir, lang: document.documentElement.lang,
          overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          focusOk: !focusTarget || document.activeElement === focusTarget,
          director: !!q(".page.director"),
          banner: !!banner && banner.getBoundingClientRect().height > 0,
          panelSticky: panel ? getComputedStyle(panel).position === "sticky" : false,
          run: !!q('[data-view="run"]'),
        };
        if (out.run) {
          const rows = [...document.querySelectorAll("#steps-table tbody tr[data-node]")];
          const edges = rows.reduce((n, r) => n + (r.dataset.needs ? r.dataset.needs.split(" ").length : 0), 0);
          const svg = q("[data-graph] svg");
          const boxes = svg ? [...svg.querySelectorAll(".graph-node")].map((g) => ({ key: g.dataset.node, state: g.dataset.state, r: g.querySelector("rect").getBoundingClientRect() })) : [];
          const fits = svg ? [...svg.querySelectorAll(".graph-node")].every((g) => { const t = g.querySelector(".g-title").getBoundingClientRect(), b = g.querySelector("rect").getBoundingClientRect(); return t.left >= b.left - 0.5 && t.right <= b.right + 0.5; }) : false;
          let overlap = 0;
          for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
            const a = boxes[i].r, b = boxes[j].r;
            if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) overlap++;
          }
          const byKey = Object.fromEntries(boxes.map((b) => [b.key, b]));
          const states = rows.every((r) => byKey[r.dataset.node] && byKey[r.dataset.node].state === r.dataset.state);
          const first = byKey.analyst && byKey.analyst.r, others = boxes.filter((b) => b.key !== "analyst").map((b) => b.r);
          const rtl = document.documentElement.dir === "rtl";
          out.graph = {
            fits, rows: rows.length, nodes: boxes.length, edges, drawn: svg ? svg.querySelectorAll(".graph-edge").length : 0, overlap, states,
            orientation: svg && svg.getAttribute("data-orientation"), label: svg && svg.getAttribute("role") === "img" && !!svg.getAttribute("aria-label"),
            start: first ? (rtl ? others.every((o) => o.right <= first.right + 1) : others.every((o) => o.left >= first.left - 1)) : false,
            top: first ? others.every((o) => o.top >= first.top - 1) : false,
          };
          out.artifactsAuto = [...document.querySelectorAll(".artifact-text")].every((e) => e.getAttribute("dir") === "auto");
          out.labelled = [...document.querySelectorAll(".node-table td, .audit-table td, .usage-table td")].every((td) => td.dataset.label);
          out.audit = [...document.querySelectorAll(".audit-table tbody tr[data-seq]")].map((t) => +t.dataset.seq);
          out.caughtUp = [...document.querySelectorAll(".audit-end")].some((e) => e.getClientRects().length > 0);
        }
        const shown = (sel) => [...document.querySelectorAll(sel)].filter((e) => e.getClientRects().length > 0).length;
        const live = q("#run-live"), grantView = q('[data-view="grant"]'), noticeView = q('[data-view="notice"]');
        if (live) {
          const status = live.dataset.status, reason = live.dataset.closeReason;
          out.notices = { status, reason, rn: shown(".rn"), rc: shown(".rc"),
            want: status === "running" ? 0 : 1, wantRc: status === "cancelled" ? 1 : 0 };
        }
        if (grantView) out.grantNotes = { state: grantView.dataset.grantState, shown: shown(".if-revoked, .if-expired"), used: shown(".if-used") };
        if (noticeView) out.noticeTexts = shown(".nk");
        out.emptyLinks = shown('a[href=""]');
        const norm = (e) => e.textContent.replace(/\s+/g, " ").trim();
        const h1s = [...document.querySelectorAll("h1")];
        out.headings = { h1: h1s.length, repeats: (() => { const t = [...document.querySelectorAll("h1, h2, h3, h4, h5, h6")].map(norm); return t.length - new Set(t).size; })() };
        return out;
      });
      check(r.dir === (lang === "ar" ? "rtl" : "ltr") && r.lang === lang, `${id}: ${lang} document is ${lang === "ar" ? "RTL" : "LTR"}`);
      check(r.overflow <= 0, `${id}: no horizontal overflow (${r.overflow}px)`);
      check(r.focusOk, `${id}: notice receives focus on load`);
      if (r.director) check(r.banner, `${id}: synthetic-mode banner visible`);
      if (r.grantNotes) check(r.grantNotes.shown === (["revoked", "expired"].includes(r.grantNotes.state) ? 1 : 0) && (r.grantNotes.used === 0 || r.grantNotes.state === "used"),
        `${id}: receipt shows the note for its state (${r.grantNotes.state})`);
      if (r.noticeTexts !== undefined) check(r.noticeTexts === 1, `${id}: notice page shows exactly one message for its kind`);
      check(r.emptyLinks === 0, `${id}: no visible link without a destination`);
      check(r.headings.h1 === 1 && r.headings.repeats === 0, `${id}: one h1, no repeated heading (${r.headings.h1} h1, ${r.headings.repeats} repeats)`);
      if (label === "mobile") check(!r.panelSticky, `${id}: decision panel is not sticky on phones`);
      if (r.run) {
        const g = r.graph;
        check(g.nodes === g.rows && g.rows === 6 && g.drawn === g.edges && g.edges === 8 && g.label,
          `${id}: graph drawn from the table (${g.nodes} steps, ${g.drawn}/${g.edges} edges, role=img)`);
        check(g.overlap === 0 && g.states, `${id}: graph boxes do not overlap and carry each step's state`);
        check(g.fits, `${id}: every step name fits inside its graph box`);
        if (label === "desktop") check(g.orientation === "horizontal" && g.start, `${id}: graph flows from the reading start (${r.dir})`);
        else check(g.orientation === "vertical" && g.top, `${id}: graph is vertical on phones, first step on top`);
        const n = r.notices;
        check(n.rn === n.want && n.rc === n.wantRc, `${id}: one outcome notice per terminal run, closure reason "${n.reason}" shown (${n.rn} outcome, ${n.rc} reason)`);
        check(r.artifactsAuto, `${id}: artifact text uses dir=auto`);
        check(r.labelled, `${id}: every table cell has a data-label for stacked phones`);
        // A page past the last event (the server offers "next" after any full page, for a live log) must say it is caught up.
        check((r.audit.length > 0 || r.caughtUp) && r.audit.every((s, i) => i === 0 || s === r.audit[i - 1] + 1),
          `${id}: audit page is ascending and contiguous (${r.audit.length ? r.audit[0] + "–" + r.audit[r.audit.length - 1] : "empty, caught up"})`);
      }
      // Two-step confirmations: keyboard opens the step and reveals the confirming submit.
      for (const sel of [".confirm-step"]) {
        const n = await page.locator(sel).count();
        for (let i = 0; i < n; i++) {
          const d = page.locator(sel).nth(i);
          await d.locator("summary").focus();
          await page.keyboard.press("Enter");
          const ok = await d.evaluate((e) => e.open && e.querySelector("button[type=submit]").getBoundingClientRect().height > 0 && !!e.querySelector('input[name="request_key"]').value);
          check(ok, `${id}: confirmation ${i + 1} opens from the keyboard with its request key`);
          await page.keyboard.press("Tab");
          const reach = await page.evaluate(() => document.activeElement && document.activeElement.closest(".confirm-body") !== null);
          check(reach, `${id}: Tab reaches the confirming button`);
          await d.evaluate((e) => { e.open = false; });
        }
      }
      if (axe) {
        await page.addScriptTag({ content: axe });
        const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] })).violations
          .map((x) => `${x.id} (${x.nodes.length}: ${x.nodes.slice(0, 2).map((n) => n.target.join(" ")).join(" | ")})`));
        check(!v.length, `${id}: axe WCAG 2.2 AA` + (v.length ? " " + v.join(", ") : ""));
      }
      check(!errors.length, `${id}: no script errors` + (errors.length ? " " + errors.join(" | ") : ""));
      await page.screenshot({ path: path.join(shots, `${label}-${p.replace("/", "-").replace(/\.html$/, "")}.png`), fullPage: true });
    }
    await page.close();
  }
  await browser.close();
  server.close();
  console.log(`\n${pages.length} pages, ${passes} passed, ${failures} failed`);
  process.exit(failures ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
