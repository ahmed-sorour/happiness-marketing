/* Browser checks for the WP6 Increment 2 execution views rendered by check_wp6_exec_http.py.
 *
 *   node ui/tools/check_wp6_exec_pages.cjs PAGES_DIR SHOTS_DIR AXE_MIN_JS
 *
 * AXE_MIN_JS is required; in CI use the pinned axe-core from .github/wp3-browser/package-lock.json.
 * PAGES_DIR holds {ar,en}/<state>.html (26 states each).
 *   1. Every page × language at 1280 and 390 px: no console errors, lang/dir, one h1, synthetic banner, no horizontal
 *      overflow, no unresolved $slot, every aria-describedby target exists, axe-core WCAG 2.x A/AA.
 *   2. Keyboard: on refusal pages the error summary is focused and its link moves focus to the field the server named
 *      (#confirm or #budget), which is described by its error; notices are focused on load; each confirm step (revoke,
 *      cancel) opens from the keyboard and its submit button is then reachable; no page refreshes itself.
 */
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const [dir, shots, axePath] = process.argv.slice(2);
if (!dir || !shots || !axePath) { console.error("usage: node ui/tools/check_wp6_exec_pages.cjs PAGES_DIR SHOTS_DIR AXE_MIN_JS"); process.exit(2); }
fs.mkdirSync(shots, { recursive: true });
const AXE = fs.readFileSync(axePath, "utf8");
let pass = 0; const fails = [];
function check(ok, msg) { if (ok) pass++; else { fails.push(msg); console.log("FAIL " + msg); } }
const WIDTHS = { desktop: { width: 1280, height: 900 }, mobile: { width: 390, height: 844 } };
const STATES = 26;
const SHOTS = ["plan", "plan-confirm", "grant-active", "grant-used-running", "run-running", "grants-paged"];
const REFUSED = { "plan-confirm": "confirm", "plan-confirm-nofield": "confirm", "plan-budget": "budget" };
const NOTICES = { "plan-stale": "stale_preview", "plan-key-conflict": "key_conflict", "grant-authorized": "authorized", "grant-revoked": "revoked",
  "grant-closed": "closed", "run-running": "started", "run-cancelled": "cancelled", "run-finished": "finished" };
const CONFIRM_STEPS = { "grant-active": "revoke", "grant-used-running": "revoke", "run-running": "cancel" };

(async () => {
  const browser = await chromium.launch();
  for (const [wname, vp] of Object.entries(WIDTHS)) {
    const page = await browser.newPage({ viewport: vp });
    let errors = []; const passErrors = [];
    page.on("console", m => { if (m.type() === "error") { errors.push(m.text()); passErrors.push(m.text()); } });
    page.on("pageerror", e => { errors.push(e.message); passErrors.push(e.message); });
    let navigations = 0;
    page.on("framenavigated", f => { if (f === page.mainFrame()) navigations++; });
    const open = async (lang, name) => { errors = []; await page.goto("file://" + path.resolve(dir, lang, name + ".html")); await page.waitForTimeout(50); };
    const focused = () => page.evaluate(() => document.activeElement && document.activeElement.id);
    for (const lang of ["ar", "en"]) {
      const names = fs.readdirSync(path.join(dir, lang)).filter(f => f.endsWith(".html")).map(f => f.slice(0, -5)).sort();
      check(names.length === STATES, `${wname} ${lang}: ${STATES} pages present (${names.length})`);
      for (const name of names) {
        const tag = `${wname} ${lang} ${name}`;
        await open(lang, name);
        const info = await page.evaluate(() => ({
          lang: document.documentElement.lang, dir: document.documentElement.dir, h1: document.querySelectorAll("h1").length,
          banner: !!document.querySelector(".research .synthetic-banner"), overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          slots: (document.body.innerHTML.match(/\$[a-z_][a-z0-9_]*/g) || []),
          describedby: [...document.querySelectorAll("[aria-describedby]")].flatMap(e => e.getAttribute("aria-describedby").split(/\s+/)).filter(id => !document.getElementById(id)),
          keys: [...document.querySelectorAll('form[method="post"]')].every(f => { const k = f.querySelector('input[type=hidden][name="key"]'); return k && k.value.length >= 32; }),
        }));
        check(errors.length === 0, `${tag}: no console errors (${errors.join(" | ")})`);
        check(info.lang === lang && info.dir === (lang === "ar" ? "rtl" : "ltr"), `${tag}: lang/dir`);
        check(info.h1 === 1, `${tag}: one h1`);
        check(info.banner, `${tag}: synthetic banner`);
        check(info.overflow <= 1, `${tag}: no horizontal overflow (${info.overflow}px)`);
        check(info.slots.length === 0, `${tag}: no unresolved slots (${info.slots})`);
        check(info.describedby.length === 0, `${tag}: aria-describedby targets exist (${info.describedby})`);
        check(info.keys, `${tag}: every command form carries a minted key`);
        await page.addScriptTag({ content: AXE });
        const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } })).violations.map(x => x.id + " (" + x.nodes.length + "): " + x.nodes.slice(0, 2).map(n => n.target.join(" ")).join(" | ")));
        check(v.length === 0, `${tag}: axe WCAG A/AA (${v.join("; ")})`);
        if (SHOTS.includes(name)) await page.screenshot({ path: path.join(shots, `wp6-exec-${wname}-${lang}-${name}.png`), fullPage: true });
      }
      for (const [name, field] of Object.entries(REFUSED)) {
        const tag = `${wname} ${lang} ${name}`;
        await open(lang, name);
        check((await focused()) === "form-errors", `${tag}: summary focused on load`);
        const links = await page.$$eval("#form-errors a", a => a.map(x => x.getAttribute("href").slice(1)));
        check(links.length === 1 && links[0] === field, `${tag}: one summary link, to #${field} (${links})`);
        await page.focus(`#form-errors a[href="#${field}"]`); await page.keyboard.press("Enter"); await page.waitForTimeout(20);
        check((await focused()) === field, `${tag}: the link moves focus to #${field} (${await focused()})`);
        const inv = await page.$$eval('[aria-invalid="true"]', els => els.map(e => { const d = (e.getAttribute("aria-describedby") || "").split(/\s+/).map(i => document.getElementById(i)); return { id: e.id, ok: d.some(x => x && x.classList.contains("field-error") && x.textContent.trim().length > 3) }; }));
        check(inv.length === 1 && inv[0].id === field && inv[0].ok, `${tag}: only #${field} invalid, described by its error (${JSON.stringify(inv)})`);
        check(await page.$eval("#confirm", e => !e.checked), `${tag}: confirm not pre-checked`);
      }
      await open(lang, "plan-budget");
      check(await page.$eval("#budget", e => e.value === "0" && e.form.method === "get"), `${wname} ${lang} plan-budget: typed budget retained in the GET form`);
      for (const [name, kind] of Object.entries(NOTICES)) {
        await open(lang, name);
        check((await focused()) === "notice" && await page.$eval("#notice", (e, k) => e.dataset.notice === k, kind), `${wname} ${lang} ${name}: ${kind} notice focused`);
      }
      await open(lang, "plan-stale");
      check(!!(await page.$('#notice a[href$="/execution-plan"]')), `${wname} ${lang} plan-stale: link to the current plan`);
      for (const [name, command] of Object.entries(CONFIRM_STEPS)) {
        const tag = `${wname} ${lang} ${name}`;
        await open(lang, name);
        const sel = `details[data-command="${command}"]`;
        check(await page.$eval(`${sel} button`, b => !b.checkVisibility()), `${tag}: ${command} submit hidden until the step opens`);
        await page.focus(`${sel} > summary`); await page.keyboard.press("Enter"); await page.waitForTimeout(20);
        check(await page.$eval(sel, d => d.open), `${tag}: ${command} step opens by keyboard`);
        await page.keyboard.press("Tab");
        check(await page.evaluate(s => document.activeElement === document.querySelector(`${s} button`), sel), `${tag}: Tab reaches the ${command} submit`);
      }
      await open(lang, "run-running");
      const before = navigations; await page.waitForTimeout(2500);
      check(navigations === before, `${wname} ${lang} run-running: no self-refresh`);
      check(await page.$eval("#run-status", e => e.getAttribute("role") === "status" && e.textContent.trim().length > 5) && !!(await page.$('#run-refresh[href$="/runs/1"]')), `${wname} ${lang} run-running: status region and manual refresh`);
      check(await page.$$eval('.artifact[data-review="unreviewed"] .citations a', a => a.length >= 1 && a.every(x => /\/sources\/[^/]+\/revisions\/\d+$/.test(x.getAttribute("href")))), `${wname} ${lang} run-running: citations link source revisions`);
    }
    check(passErrors.length === 0, `${wname}: no console or page errors across the whole pass (${passErrors.join(" | ")})`);
    await page.close();
  }
  await browser.close();
  console.log(`${pass} passed, ${fails.length} failed`);
  process.exit(fails.length ? 1 : 0);
})();
