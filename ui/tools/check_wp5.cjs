/* Checks for the WP5 Marketing Director workspace prototype (ui/prototype/wp5/).
 *
 *   node ui/tools/check_wp5.cjs BASE_URL SHOTS_DIR path/to/axe.min.js
 *
 * BASE_URL serves ui/ (python3 -m http.server -d ui 8766 → http://localhost:8766).
 * Synthetic data only; the prototype makes no network calls besides loading its own files.
 *   1. i18n: every key in both languages.
 *   2. Every view × scenario × language at 1280 and 390 px: no console errors, one h1, lang/dir,
 *      synthetic banner + mode chip, no horizontal page overflow, no unresolved {placeholders}.
 *   3. RTL: Arabic headings and table headers start at the right; English at the left.
 *   4. Content rules: Estimate vs Actual labels, actual spend $0, "unknown" usage never shown as 0,
 *      run/graph states match the simulator, graph has a text alternative and switches orientation.
 *   5. Flows by keyboard: authorize without confirmation → error + focus; confirm → grant; start → run;
 *      cancel dialog → cancelled run; revoke; stale plan notice focused.
 *   6. axe-core WCAG 2.2 AA on every view (both languages, both widths) for three scenarios, and on
 *      the run, graph and usage views for all scenarios.
 */
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const [base, shots, axePath] = process.argv.slice(2);
if (!base || !shots) { console.error("usage: node ui/tools/check_wp5.cjs BASE_URL SHOTS_DIR [axe.min.js]"); process.exit(2); }
fs.mkdirSync(shots, { recursive: true });
const AXE = axePath ? fs.readFileSync(axePath, "utf8") : null;
const UI = path.resolve(__dirname, "..");
let pass = 0; const fails = [];
function check(ok, msg) { if (ok) { pass++; } else { fails.push(msg); console.log("FAIL " + msg); } }

const VIEWS = ["", "plan", "grant", "run", "graph", "artifacts", "artifacts/copy", "history", "usage", "agents", "states"];
const SCENARIOS = ["preview", "authorized", "running", "retrying", "succeeded", "partial", "cancelled", "expired", "stale", "budget"];
const WIDTHS = { desktop: { width: 1280, height: 900 }, mobile: { width: 390, height: 844 } };

(async () => {
  // 1. i18n parity
  const src = fs.readFileSync(path.join(UI, "prototype/wp5/i18n.js"), "utf8");
  const win = {}; new Function("window", src)(win);
  const I = win.HM_WP5_I18N, ar = Object.keys(I.ar), en = Object.keys(I.en);
  check(ar.length === en.length && ar.every(k => k in I.en), `i18n: same keys in ar and en (ar ${ar.length}, en ${en.length}, missing in en: ${ar.filter(k => !(k in I.en)).join(",")}, missing in ar: ${en.filter(k => !(k in I.ar)).join(",")})`);
  check(Object.values(I.ar).filter(v => /[؀-ۿ]/.test(v)).length > ar.length * 0.8, "i18n: Arabic strings are Arabic");

  const browser = await chromium.launch();
  for (const [wname, vp] of Object.entries(WIDTHS)) {
    const ctx = await browser.newContext({ viewport: vp, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    const errors = [];
    page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
    page.on("pageerror", e => errors.push(String(e)));
    page.on("request", r => { const u = r.url(); if (!u.startsWith(base) && !u.startsWith("data:")) errors.push("external request " + u); });

    async function open(sc, lang, view) {
      await page.goto(`${base}/prototype/wp5/?s=${sc}&lang=${lang}#/${view}`);
      await page.waitForSelector("h1");
    }
    async function axe(tag) {
      if (!AXE) return;
      if (!(await page.evaluate(() => !!window.axe))) await page.addScriptTag({ content: AXE });
      const r = await page.evaluate(async () => (await window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } })).violations.map(v => v.id + " (" + v.nodes.length + "): " + v.nodes.slice(0, 2).map(n => n.target.join(" ")).join(" | ")));
      check(r.length === 0, `axe ${tag}: ${r.join("; ")}`);
    }

    // 2–3. every view × scenario × language
    for (const sc of SCENARIOS) for (const lang of ["ar", "en"]) for (const view of VIEWS) {
      const tag = `${wname} ${lang} ${sc} #/${view}`;
      errors.length = 0;
      await open(sc, lang, view);
      const info = await page.evaluate(() => {
        const h1s = document.querySelectorAll("h1");
        const de = document.documentElement;
        const main = document.querySelector("main");
        const h1 = h1s[0].getBoundingClientRect(), mr = main.getBoundingClientRect();
        const cs = getComputedStyle(main);
        const th = document.querySelector("main thead th");
        const thr = th ? th.getBoundingClientRect() : null, tw = th ? th.closest(".table-wrap").getBoundingClientRect() : null;
        return {
          h1: h1s.length, lang: de.lang, dir: de.dir, banner: document.getElementById("banner").textContent.trim().length,
          chip: document.getElementById("mode-chip").textContent, overflow: de.scrollWidth - de.clientWidth,
          text: document.body.innerText, h1Right: mr.right - parseFloat(cs.paddingRight) - h1.right, h1Left: h1.left - mr.left - parseFloat(cs.paddingLeft),
          thStart: th ? (de.dir === "rtl" ? tw.right - thr.right : thr.left - tw.left) : 0,
          h1Text: h1s[0].textContent
        };
      });
      check(errors.length === 0, `${tag}: no console errors / external requests (${errors.join(" | ")})`);
      check(info.h1 === 1 && info.h1Text.trim().length > 0, `${tag}: exactly one non-empty h1`);
      check(info.lang === lang && info.dir === (lang === "ar" ? "rtl" : "ltr"), `${tag}: lang/dir ${info.lang}/${info.dir}`);
      check(info.banner > 20 && /fixture-v1/.test(info.chip), `${tag}: synthetic banner and mode chip`);
      check(info.overflow <= 1, `${tag}: no horizontal page overflow (${info.overflow}px)`);
      check(!/\{[a-z]+\}|undefined|NaN|\bnull\b/.test(info.text), `${tag}: no unresolved placeholders / undefined / NaN`);
      check(lang === "ar" ? info.h1Right < 2 : info.h1Left < 2, `${tag}: h1 starts at the ${lang === "ar" ? "right" : "left"} (${lang === "ar" ? info.h1Right : info.h1Left})`);
      check(info.thStart < 40, `${tag}: first table header at the reading start (${info.thStart})`);
      if (lang === "ar") check(/[؀-ۿ]/.test(info.h1Text), `${tag}: Arabic h1`);
    }

    // 4. content rules
    await open("partial", "ar", "usage");
    let txt = await page.innerText("main");
    check(txt.includes(I.ar["prov.estimate"]) && txt.includes(I.ar["prov.actual"]) && /\$0(?!\.)/.test(txt), `${wname} usage: Estimate and Actual labelled; actual $0`);
    await open("cancelled", "en", "usage");
    txt = await page.innerText("main");
    const unknownRow = await page.$$eval("tbody tr", rows => rows.filter(r => r.innerText.includes("Unknown")).map(r => r.innerText));
    check(unknownRow.length === 1 && txt.includes(I.en["use.unknown.note"].slice(0, 30)), `${wname} usage: abandoned attempt shows Unknown, with the note (${unknownRow.length})`);
    check(!unknownRow.some(r => /\t0\t/.test(r)), `${wname} usage: unknown usage never rendered as 0`);
    check(txt.includes(I.en["use.partial"]) && txt.includes(I.en["use.active"]) && txt.includes(I.en["use.settled"]), `${wname} usage: partial estimate labelled; settled and active reservations shown apart`);
    await open("succeeded", "en", "usage");
    check((await page.innerText("main")).includes(I.en["use.partial"]), `${wname} usage: a run with a transient (unreported) attempt is a partial estimate`);
    await open("running", "en", "usage");
    check(!(await page.innerText("main")).includes(I.en["use.partial"]), `${wname} usage: estimate with all usage reported is not labelled partial`);
    await open("partial", "en", "history");
    check((await page.$$eval("thead th", h => h.length)) === 5 && !(await page.$("#hist-node")), `${wname} audit: five columns, no correlation reference, no client-only filter`);
    const actors = await page.$$eval("tbody tr", rows => rows.map(r => [r.cells[3].innerText, r.cells[2].innerText]));
    check(actors.some(([w, a]) => w === "Authorized the plan" || a.includes("Pilot operator")) && actors.filter(([w]) => /attempt/i.test(w)).every(([, a]) => a.includes("System (local worker)")), `${wname} audit: human decisions and worker actions have distinct actors`);
    const firstSeq = await page.$eval("tbody tr td", e => e.textContent);
    check(firstSeq === "1" && !(await page.$("#hist-prev")) && !!(await page.$("#hist-next")), `${wname} audit: oldest first from ordinal 1, next link only`);
    const seen = [];
    for (let i = 0; i < 10; i++) {
      seen.push(...await page.$$eval("tbody tr td:first-child", c => c.map(x => +x.textContent)));
      if (!(await page.$("#hist-next"))) break;
      await page.focus("#hist-next"); await page.keyboard.press("Enter");
    }
    const total = await page.evaluate(() => HM_WP5_APP.sim().inspect().events.length);
    check(seen.length === total && seen.every((v, i) => v === i + 1), `${wname} audit: pages are contiguous with no gaps or duplicates (${seen.length}/${total})`);
    check(!!(await page.$("#hist-end")) && !!(await page.$("#hist-start")) && await page.evaluate(() => document.activeElement.id === "hist-range"), `${wname} audit: last page says caught up, offers the start, focus on the page range`);
    await page.click("#hist-prev");
    check((await page.$eval("tbody tr td", e => +e.textContent)) === Math.max(1, seen.length - (seen.length % 12 || 12) - 11), `${wname} audit: previous goes back one page`);
    for (const [sc, want] of [["running", "running"], ["succeeded", "succeeded"], ["partial", "failed"], ["cancelled", "cancelled"], ["expired", "cancelled"]]) {
      await open(sc, "en", "run");
      const st = await page.$eval(".card .chip[data-token]", e => e.dataset.token);
      check(st === want, `${wname} run ${sc}: run status ${st} == ${want}`);
    }
    await open("partial", "en", "run");
    const nodeStates = await page.$$eval("tbody tr", rows => Object.fromEntries(rows.map(r => [r.dataset.node, r.querySelector("td .chip").dataset.token])));
    check(nodeStates.design === "failed" && nodeStates.video === "skipped" && nodeStates.voice === "succeeded", `${wname} partial: design failed, video skipped, voice succeeded (${JSON.stringify(nodeStates)})`);
    check((await page.innerText('tr[data-node="video"]')).includes(I.en["run.blocked_by"].replace("{step}", I.en["node.design"])), `${wname} partial: skipped step names its failed prerequisite`);
    check((await page.innerText("#run-alert")).includes(I.en["run.rerun.go"]), `${wname} partial: rerun means a new plan, not a retry`);
    await open("budget", "en", "run");
    check((await page.innerText("#run-alert")).includes(I.en["run.failed.budget"].replace("{step}", I.en["node.brief"]).slice(0, 40)) && (await page.innerText('tr[data-node="brief"]')).includes(I.en["ev.deny.budget"]), `${wname} budget: refused step shows the budget reason without an attempt`);
    check((await page.innerText('tr[data-node="voice"]')).includes(I.en["run.blocked_by"].replace("{step}", I.en["node.brief"])), `${wname} budget: dependents name the refused step`);
    await open("running", "en", "grant"); await page.click("#revoke");
    check((await page.innerText("#confirm")).includes(I.en["grant.revoke.running"].replace("{id}", "9")), `${wname} revoke while running: dialog says the run stops too`);
    await page.keyboard.press("Escape");
    await open("expired", "en", "run");
    check((await page.innerText("main")).includes(I.en["run.closed.expired"]), `${wname} expired: closure reason explained`);
    await open("retrying", "ar", "graph");
    const g = await page.evaluate(() => { const s = document.querySelector(".graph-wrap svg"); return { title: s.querySelector("title").textContent, role: s.getAttribute("role"), o: s.dataset.orientation, nodes: s.querySelectorAll(".graph-node").length, edges: s.querySelectorAll(".graph-edge").length, retry: s.querySelector('[data-node="design"]').dataset.tone }; });
    check(g.role === "img" && g.title.length > 40 && g.nodes === 6 && g.edges === 8, `${wname} graph: img with text alternative, 6 nodes, 8 edges`);
    check(g.o === (wname === "mobile" ? "vertical" : "horizontal"), `${wname} graph: ${g.o} layout`);
    check(g.retry === "warning", `${wname} graph: retrying node marked`);
    for (const lang of ["ar", "en"]) {
      await open("retrying", lang, "graph");
      const bad = await page.evaluate(() => {
        const svg = document.querySelector(".graph-wrap svg"), vb = svg.viewBox.baseVal, out = [];
        const r = [...svg.querySelectorAll(".graph-node rect")].map(e => ({ k: e.parentNode.dataset.node, b: e.getBBox() }));
        for (const a of r) {
          if (a.b.x < 0 || a.b.y < 0 || a.b.x + a.b.width > vb.width || a.b.y + a.b.height > vb.height) out.push(a.k + " outside");
          for (const c of r) if (a.k < c.k && a.b.x < c.b.x + c.b.width && c.b.x < a.b.x + a.b.width && a.b.y < c.b.y + c.b.height && c.b.y < a.b.y + a.b.height) out.push(a.k + "/" + c.k);
        }
        const svgBox = svg.getBoundingClientRect(), wrap = svg.closest(".graph-wrap").getBoundingClientRect();
        if (svgBox.width > wrap.width + 1) out.push("svg wider than its frame");
        return out;
      });
      check(bad.length === 0, `${wname} ${lang} graph: nodes do not overlap and fit the frame ${bad.join(", ")}`);
    }
    await open("retrying", "ar", "graph");
    check((await page.$$("main table tbody tr")).length === 6, `${wname} graph: dependency table alternative has six rows`);
    await open("succeeded", "en", "artifacts/copy");
    txt = await page.innerText("main");
    check(txt.includes(I.en["art.not_published"]) && (await page.$eval(".artifact-text", e => e.getAttribute("dir"))) === "auto", `${wname} artifact: not-published notice; text dir=auto`);
    check((await page.$eval("pre.raw", e => JSON.parse(e.textContent).synthetic)) === true, `${wname} artifact: raw content says synthetic:true`);
    await open("preview", "ar", "artifacts/copy");
    check((await page.innerText("main")).includes(I.ar["art.missing"]), `${wname} artifact: missing output state`);

    // 5. flows by keyboard
    await open("preview", "ar", "plan");
    await page.focus("#auth-form button[type=submit]"); await page.keyboard.press("Enter");
    check(await page.evaluate(() => document.activeElement.id === "auth-confirm" && document.activeElement.getAttribute("aria-invalid") === "true"), `${wname} authorize: unconfirmed submit focuses the checkbox, aria-invalid`);
    check((await page.innerText("#auth-error")).length > 5, `${wname} authorize: error text linked`);
    await page.keyboard.press("Space"); await page.focus("#auth-form button[type=submit]"); await page.keyboard.press("Enter");
    await page.waitForFunction(() => location.hash === "#/grant" && document.getElementById("start"));
    check(await page.evaluate(() => document.activeElement.id === "page-title") && await page.isVisible("#start") && await page.isVisible("#revoke"), `${wname} authorize: receipt page focused, with start and revoke`);
    await page.focus("#start"); await page.keyboard.press("Enter"); await page.waitForSelector("#cancel-run");
    check(page.url().endsWith("#/run"), `${wname} start: navigates to the run monitor`);
    await page.focus("#cancel-run"); await page.keyboard.press("Enter");
    check(await page.evaluate(() => document.getElementById("confirm").open && document.activeElement.value === "keep"), `${wname} cancel: dialog opens, focus on the safe choice`);
    await page.keyboard.press("Escape");
    check(await page.isVisible("#cancel-run"), `${wname} cancel: Escape keeps the run`);
    await page.click("#cancel-run"); await page.click("#confirm button[value=ok]");
    await page.waitForFunction(() => !document.getElementById("cancel-run"));
    check((await page.$eval(".card .chip[data-token]", e => e.dataset.token)) === "cancelled", `${wname} cancel: run stopped`);
    await open("authorized", "en", "grant");
    await page.click("#revoke"); await page.click("#confirm button[value=ok]"); await page.waitForFunction(() => !document.getElementById("start"));
    check((await page.innerText("main")).includes(I.en["grant.revoked"]) && (await page.$eval("main .card .chip[data-token]", e => e.dataset.token)) === "revoked", `${wname} revoke: receipt shows revoked, no start offered`);
    await open("authorized", "en", "plan");
    check(!(await page.$("#ceiling-form")) && (await page.innerText("aside")).length > 0 && !!(await page.$('aside a[href="#/grant"]')), `${wname} plan: authorized plan is read-only and links to its receipt`);
    await open("preview", "ar", "plan");
    const d0 = await page.$eval("#scope-h + dl code", e => e.textContent);
    await page.fill("#ceiling", "abc"); await page.focus("#ceiling"); await page.keyboard.press("Enter");
    check(await page.evaluate(() => document.activeElement.id === "ceiling" && document.activeElement.getAttribute("aria-invalid") === "true" && document.getElementById("ceiling-error").textContent.length > 5), `${wname} ceiling: invalid value keeps focus, aria-invalid, error linked`);
    await page.fill("#ceiling", "٥٠٠٠٠"); await page.keyboard.press("Enter");
    const d1 = await page.$eval("#scope-h + dl code", e => e.textContent);
    check(d1 !== d0 && (await page.$eval("#ceiling", e => e.value)) === "50000" && !(await page.$eval("#ceiling", e => e.hasAttribute("aria-invalid"))), `${wname} ceiling: Arabic-Indic digits accepted; new fingerprint (${d0} → ${d1})`);
    await open("stale", "ar", "plan");
    check(await page.evaluate(() => document.activeElement.id === "notice" && document.activeElement.getAttribute("role") === "alert"), `${wname} stale: notice is an alert and has focus`);
    if (wname === "mobile") {
      await open("running", "ar", "run");
      await page.click("#nav-toggle");
      check(await page.evaluate(() => document.getElementById("sidenav").dataset.open === "true" && document.activeElement.closest("#sidenav")), `${wname} nav: menu opens with focus inside`);
      await page.keyboard.press("Escape");
      check(await page.evaluate(() => document.getElementById("sidenav").dataset.open === "false" && document.activeElement.id === "nav-toggle"), `${wname} nav: Escape closes and returns focus`);
    }

    // 6. axe + screenshots
    for (const sc of ["preview", "retrying", "partial"]) for (const lang of ["ar", "en"]) for (const view of VIEWS) {
      await open(sc, lang, view); await axe(`${wname} ${lang} ${sc} #/${view}`);
    }
    for (const sc of SCENARIOS) for (const view of ["run", "graph", "usage"]) { await open(sc, "ar", view); await axe(`${wname} ar ${sc} #/${view}`); }
    await open("preview", "ar", "plan"); await page.click("#auth-form button[type=submit]"); await axe(`${wname} ar authorize error`);
    await open("running", "ar", "run"); await page.click("#cancel-run"); await axe(`${wname} ar cancel dialog`); await page.keyboard.press("Escape");
    await open("preview", "ar", "plan"); await page.fill("#ceiling", "0"); await page.click("#ceiling-form button"); await axe(`${wname} ar ceiling error`);
    for (const sc of SCENARIOS) { await open(sc, "ar", "grant"); await axe(`${wname} ar ${sc} #/grant`); }
    const SHOTS = [["preview", "ar", "plan"], ["authorized", "ar", "plan"], ["authorized", "ar", "grant"], ["retrying", "ar", "run"], ["partial", "ar", "run"], ["retrying", "ar", "graph"],
      ["succeeded", "ar", "artifacts/video"], ["partial", "ar", "history"], ["cancelled", "ar", "usage"], ["running", "ar", "agents"], ["running", "ar", ""],
      ["partial", "en", "run"], ["retrying", "en", "graph"], ["stale", "ar", "plan"], ["running", "ar", "states"]];
    for (const [sc, lang, view] of SHOTS) {
      await open(sc, lang, view);
      await page.screenshot({ path: path.join(shots, `wp5-${wname}-${lang}-${sc}-${(view || "overview").replace("/", "-")}.png`), fullPage: true });
    }
    await ctx.close();
  }
  await browser.close();
  console.log(`\n${pass} passed, ${fails.length} failed`);
  process.exit(fails.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
