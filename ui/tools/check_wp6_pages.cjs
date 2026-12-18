/* Browser checks for WP6 research pages rendered by check_wp6_http.py from live #17 responses.
 *
 *   node ui/tools/check_wp6_pages.cjs PAGES_DIR SHOTS_DIR AXE_MIN_JS
 *
 * AXE_MIN_JS is required (PR18-02); in CI use the pinned axe-core from .github/wp3-browser/package-lock.json.
 *
 * PAGES_DIR holds {ar,en}/*.html (full pages: page.html shell + research_* templates), from check_wp6_http.py.
 *   1. Every page × language at 1280 and 390 px: no console errors, lang/dir, one h1, synthetic banner,
 *      no horizontal overflow, no unresolved $slot, every aria-describedby target exists.
 *   2. axe-core WCAG 2.x A/AA on every page, both languages and widths.
 *   3. Keyboard: on every refusal page the error summary is focused on load and its link moves focus to the field the
 *      server named; that field is described by its error; conflict and unavailable notices focused; cited passage focused when opened from
 *      a brief; every form control reachable by Tab in DOM order; the Increment 2 control is disabled with a reason.
 */
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const [dir, shots, axePath] = process.argv.slice(2);
if (!dir || !shots || !axePath) { console.error("usage: node ui/tools/check_wp6_pages.cjs PAGES_DIR SHOTS_DIR AXE_MIN_JS"); process.exit(2); }
fs.mkdirSync(shots, { recursive: true });
const AXE = fs.readFileSync(axePath, "utf8");
let pass = 0; const fails = [];
function check(ok, msg) { if (ok) pass++; else { fails.push(msg); console.log("FAIL " + msg); } }
const WIDTHS = { desktop: { width: 1280, height: 900 }, mobile: { width: 390, height: 844 } };
const SHOTS = ["briefs", "brief-new-errors", "brief-new-custom", "brief", "brief-gap", "source", "brief-revise-conflict"];
// refusal page → the control the server's {error, field} names (radio groups link to their first choice)
const REFUSED = { "brief-new-errors": "dialect", "brief-new-custom": "intended_use_custom", "brief-new-future": "observed_to",
  "brief-new-superseded": "sources", "brief-new-language": "language" };

(async () => {
  const browser = await chromium.launch();
  for (const [wname, vp] of Object.entries(WIDTHS)) {
    const page = await browser.newPage({ viewport: vp });
    let errors = [];
    const passErrors = [];  // PR18-02: every error in this viewport pass, including the keyboard flows below
    page.on("console", m => { if (m.type() === "error") { errors.push(m.text()); passErrors.push(m.text()); } });
    page.on("pageerror", e => { errors.push(e.message); passErrors.push(e.message); });
    const open = async (lang, name) => { errors = []; await page.goto("file://" + path.resolve(dir, lang, name + ".html")); await page.waitForTimeout(50); };
    for (const lang of ["ar", "en"]) {
      const names = fs.readdirSync(path.join(dir, lang)).filter(f => f.endsWith(".html")).map(f => f.slice(0, -5)).sort();
      check(names.length === 19, `${wname} ${lang}: 19 pages present (${names.length})`);
      for (const name of names) {
        const tag = `${wname} ${lang} ${name}`;
        await open(lang, name);
        const info = await page.evaluate(() => ({
          lang: document.documentElement.lang, dir: document.documentElement.dir, h1: document.querySelectorAll("h1").length,
          banner: !!document.querySelector(".research .synthetic-banner"), overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          slots: (document.body.innerHTML.match(/\$[a-z_][a-z0-9_]*/g) || []).filter(s => s !== "$total" && s !== "$x"),
          describedby: [...document.querySelectorAll("[aria-describedby]")].flatMap(e => e.getAttribute("aria-describedby").split(/\s+/)).filter(id => !document.getElementById(id)),
        }));
        check(errors.length === 0, `${tag}: no console errors (${errors.join(" | ")})`);
        check(info.lang === lang && info.dir === (lang === "ar" ? "rtl" : "ltr"), `${tag}: lang/dir`);
        check(info.h1 === 1, `${tag}: one h1`);
        check(info.banner, `${tag}: synthetic banner`);
        check(info.overflow <= 1, `${tag}: no horizontal overflow (${info.overflow}px)`);
        check(info.slots.length === 0, `${tag}: no unresolved slots (${info.slots})`);
        check(info.describedby.length === 0, `${tag}: aria-describedby targets exist (${info.describedby})`);
        {
          await page.addScriptTag({ content: AXE });
          const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } })).violations.map(x => x.id + " (" + x.nodes.length + "): " + x.nodes.slice(0, 2).map(n => n.target.join(" ")).join(" | ")));
          check(v.length === 0, `${tag}: axe WCAG A/AA (${v.join("; ")})`);
        }
        if (SHOTS.includes(name)) await page.screenshot({ path: path.join(shots, `wp6-tpl-${wname}-${lang}-${name}.png`), fullPage: true });
      }

      // keyboard flows
      const focused = () => page.evaluate(() => document.activeElement && document.activeElement.id);
      for (const [name, field] of Object.entries(REFUSED)) {
        const tag = `${wname} ${lang} ${name}`;
        await open(lang, name);
        check((await focused()) === "form-errors", `${tag}: summary focused on load`);
        const links = await page.$$eval("#form-errors a", a => a.map(x => x.getAttribute("href").slice(1)));
        check(links.length === 1 && links[0] === field, `${tag}: one summary link, to #${field} (${links})`);
        await page.focus(`#form-errors a[href="#${field}"]`); await page.keyboard.press("Enter"); await page.waitForTimeout(20);
        check((await focused()) === field, `${tag}: the link moves focus to #${field} (${await focused()})`);
        const inv = await page.$$eval('[aria-invalid="true"]', els => els.map(e => { const d = (e.getAttribute("aria-describedby") || "").split(/\s+/).map(i => document.getElementById(i)); return { id: e.id, ok: d.some(x => x && x.classList.contains("field-error") && x.textContent.trim().length > 3) }; }));
        check(inv.length === 1 && inv[0].id === field && inv[0].ok, `${tag}: only #${field} is invalid, described by its error (${JSON.stringify(inv)})`);
        check(await page.$eval("#question", e => e.value.length > 5) && await page.$eval("#brief_id", e => e.value === "rb-new"), `${tag}: input retained`);
      }
      await open(lang, "brief-new-custom");
      check(await page.$eval("#intended_use-other", e => e.checked) && await page.$eval("#intended_use_custom", e => e.value === ""), `${wname} ${lang} custom: "other" stays chosen and its description is asked for`);
      check(await page.$eval('input[name="vocabulary_revision"]', e => e.value === "1"), `${wname} ${lang} form: vocabulary revision carried`);
      check(await page.$eval("#dialect", s => [...s.options].some(o => o.value === "gulf") && [...s.options].every(o => o.textContent.trim().length > 1)), `${wname} ${lang} form: dialect choices labelled from the catalog`);

      await open(lang, "brief-new");
      const order = await page.$$eval("form.research-form input:not([type=hidden]), form.research-form select, form.research-form textarea, form.research-form button, form.research-form a[href]", els => els.map(e => e.id || e.textContent.trim()));
      // date inputs hold several tab stops (segments) and a radio group is one stop (the checked radio): collapse both
      // each radio group is one stop: its checked radio, else its first
      const radioStops = await page.evaluate(() => [...new Set([...document.querySelectorAll("form.research-form input[type=radio]")].map(r => r.name))]
        .map(n => (document.querySelector(`form.research-form input[name="${n}"]:checked`) || document.querySelector(`form.research-form input[name="${n}"]`)).id));
      const radios = await page.$$eval("form.research-form input[type=radio]", r => r.map(x => x.id));
      const expected = order.filter(x => !radios.includes(x) || radioStops.includes(x));
      await page.focus("#brief_id"); const seen = ["brief_id"];
      for (let i = 0; i < 80; i++) {
        await page.keyboard.press("Tab");
        const cur = await page.evaluate(() => document.activeElement.closest("form.research-form") ? (document.activeElement.id || document.activeElement.textContent.trim()) : null);
        if (cur === null) break;
        if (seen[seen.length - 1] !== cur) seen.push(cur);
      }
      check(JSON.stringify(seen) === JSON.stringify(expected), `${wname} ${lang} form: Tab reaches every control in DOM order (${seen.join(" ")})`);

      await open(lang, "brief-revise-conflict");
      check((await focused()) === "notice" && !!(await page.$('#notice a[href*="/revisions/2"]')), `${wname} ${lang} conflict: notice focused with a link to the current revision`);
      check(await page.$eval('input[name="expected_revision"]', e => e.value === "1") && !(await page.$("#brief_id")), `${wname} ${lang} conflict: revise form keeps the stale expected revision and a fixed brief ID`);
      await open(lang, "brief-unavailable");
      check((await focused()) === "notice" && await page.$eval("#notice", e => e.dataset.notice === "unavailable"), `${wname} ${lang} 503: unavailable notice focused`);
      await open(lang, "source");
      check((await focused()) === "passage" && !!(await page.$("#back-to-brief")), `${wname} ${lang} source: cited passage focused; back link to the brief`);
      check(await page.$eval("blockquote", b => b.getAttribute("dir") === "auto" && b.getAttribute("lang") === "en" && b.children.length === 0), `${wname} ${lang} source: excerpt inert with its language`);
      await open(lang, "source-superseded");
      check(!!(await page.$('[data-superseded="true"] a[href$="/catalog/revisions/2"]')) && await page.$eval(".research", e => e.dataset.freshness === "superseded"), `${wname} ${lang} source: superseded revision links the current one`);
      await open(lang, "brief");
      check(await page.$eval('[data-stage="increment-2"] button', b => b.disabled && document.getElementById(b.getAttribute("aria-describedby")).textContent.length > 10), `${wname} ${lang} brief: Increment 2 control disabled with its reason`);
      check(await page.$eval("li[data-revision='2'] time", t => /Z$/.test(t.getAttribute("datetime"))), `${wname} ${lang} brief: history shows UTC save times`);
      check(await page.$eval(".research-evidence-table", t => t.querySelectorAll("tbody tr").length === 3) && !!(await page.$('#preview[data-preview="readonly"]')), `${wname} ${lang} brief: pinned evidence and read-only preview`);
      check((await page.$$('.timeline a[aria-current="page"]')).length === 1, `${wname} ${lang} brief: current revision marked in history`);
      await open(lang, "brief-gap");
      check(!!(await page.$('[data-gap="evidence"]')) && !(await page.$(".research-evidence-table")), `${wname} ${lang} gap: explicit evidence gap, no table`);
      await open(lang, "briefs-paged");
      check(await page.$eval('.pager a[rel="prev"]', a => !a.hidden && a.getAttribute("href").endsWith("?page=1")) && await page.$eval('.pager a[rel="next"]', a => a.hidden), `${wname} ${lang} pager: last page links back only`);
      await open(lang, "briefs-empty");
      check(!!(await page.$('.state[data-state="empty"] a.btn')), `${wname} ${lang} empty list: call to create a brief`);
    }
    check(passErrors.length === 0, `${wname}: no console or page errors across the whole pass, keyboard flows included (${passErrors.join(" | ")})`);
    await page.close();
  }
  await browser.close();
  console.log(`${pass} passed, ${fails.length} failed`);
  process.exit(fails.length ? 1 : 0);
})();
