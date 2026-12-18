/* Checks for the WP6 Market Intelligence prototype (ui/prototype/wp6/).
 *
 *   node ui/tools/check_wp6.cjs BASE_URL SHOTS_DIR path/to/axe.min.js
 *
 * BASE_URL serves ui/ (python3 -m http.server -d ui 8766 → http://127.0.0.1:8766).
 * Synthetic data only; the prototype makes no network calls besides loading its own files.
 *   1. i18n: the same keys in both languages; Arabic strings are Arabic.
 *   2. Every view × scenario × language at 1280 and 390 px: no console errors or external requests, one h1,
 *      lang/dir, synthetic banner and mode chip, no horizontal overflow, no unresolved placeholders, h1 and first
 *      table header at the reading start, no two headings with the same text, a stage note on every feature view.
 *   3. Evidence rules: comparison gap and no ranking, contested references, unknown never 0, regulated block,
 *      translation fallback, inert embedded instruction, identical not-found for unknown and cross-brand IDs.
 *   4. Keyboard flows: brief form errors and save; citation drill-down and return; claim review with
 *      contested rationale; stale dossier digest; reconfirmation dialog; supersession; mobile menu.
 *   5. axe-core WCAG 2.2 AA on every view in both languages and widths, plus error, dialog and receipt states.
 */
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const [base, shots, axePath] = process.argv.slice(2);
if (!base || !shots) { console.error("usage: node ui/tools/check_wp6.cjs BASE_URL SHOTS_DIR [axe.min.js]"); process.exit(2); }
fs.mkdirSync(shots, { recursive: true });
const AXE = axePath ? fs.readFileSync(axePath, "utf8") : null;
const UI = path.resolve(__dirname, "..");
let pass = 0; const fails = [];
function check(ok, msg) { if (ok) { pass++; } else { fails.push(msg); console.log("FAIL " + msg); } }

const VIEWS = ["", "briefs", "briefs/new", "brief/rb-1", "brief/rb-2", "sources", "source/catalog-a/2", "source/forum-digest/1",
  "wp/brand", "wp/competitors", "wp/audience", "wp/market", "claim/c-bi-3", "claim/c-ci-2", "claim/c-ci-3", "claim/c-au-2", "claim/c-mr-3",
  "review", "freshness", "states", "brief/rb-404", "payload", "payload/source/catalog/1", "payload/source/catalog/2", "payload/brief/rb-ar", "payload/brief/rb-gap", "payload/brief/rb-en"];
const SCENARIOS = ["discovery", "review", "decided", "corrected", "stale_digest"];
const WIDTHS = { desktop: { width: 1280, height: 900 }, mobile: { width: 390, height: 844 } };

(async () => {
  const src = fs.readFileSync(path.join(UI, "prototype/wp6/i18n.js"), "utf8");
  const win = {}; new Function("window", src)(win);
  const I = win.HM_WP6_I18N, ar = Object.keys(I.ar), en = Object.keys(I.en);
  check(ar.length === en.length && ar.every(k => k in I.en), `i18n: same keys in ar and en (ar ${ar.length}, en ${en.length}; missing in en: ${ar.filter(k => !(k in I.en))}; missing in ar: ${en.filter(k => !(k in I.ar))})`);
  check(Object.values(I.ar).filter(v => /[؀-ۿ]/.test(v)).length > ar.length * 0.9, "i18n: Arabic strings are Arabic");
  check(Object.values(I.en).every(v => !/[؀-ۿ]/.test(v) || /العربية/.test(v)), "i18n: English strings carry no Arabic");

  const browser = await chromium.launch();
  for (const [wname, vp] of Object.entries(WIDTHS)) {
    const ctx = await browser.newContext({ viewport: vp, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    const errors = [];
    page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
    page.on("pageerror", e => errors.push(String(e)));
    page.on("request", r => { const u = r.url(); if (!u.startsWith(base) && !u.startsWith("data:")) errors.push("external request " + u); });
    async function open(sc, lang, view, brand) {
      await page.goto(`${base}/prototype/wp6/?s=${sc}&lang=${lang}${brand ? "&b=" + brand : ""}#/${view}`);
      await page.waitForSelector("h1");
    }
    async function axe(tag) {
      if (!AXE) return;
      if (!(await page.evaluate(() => !!window.axe))) await page.addScriptTag({ content: AXE });
      const r = await page.evaluate(async () => (await window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } })).violations.map(v => v.id + " (" + v.nodes.length + "): " + v.nodes.slice(0, 2).map(n => n.target.join(" ")).join(" | ")));
      check(r.length === 0, `axe ${tag}: ${r.join("; ")}`);
    }
    const txt = async (sel) => page.innerText(sel || "main");
    const focused = () => page.evaluate(() => document.activeElement && (document.activeElement.id || document.activeElement.tagName));

    // 2. every view × scenario × language
    for (const sc of SCENARIOS) for (const lang of ["ar", "en"]) for (const view of VIEWS) {
      const tag = `${wname} ${lang} ${sc} #/${view}`;
      errors.length = 0;
      await open(sc, lang, view);
      const info = await page.evaluate(() => {
        const de = document.documentElement, main = document.querySelector("main"), h1s = document.querySelectorAll("h1");
        const h1 = h1s[0].getBoundingClientRect(), mr = main.getBoundingClientRect(), cs = getComputedStyle(main);
        const th = [...document.querySelectorAll("main thead th")].find(x => x.getBoundingClientRect().width > 1);
        const thr = th ? th.getBoundingClientRect() : null, tw = th ? th.closest(".table-wrap").getBoundingClientRect() : null;
        const heads = [...document.querySelectorAll("main h1, main h2, main h3")].map(h => h.textContent.replace(/\s+/g, " ").trim());
        return { h1: h1s.length, h1Text: h1s[0].textContent, lang: de.lang, dir: de.dir, banner: document.getElementById("banner").textContent.trim().length,
          chip: document.getElementById("mode-chip").textContent, overflow: de.scrollWidth - de.clientWidth, text: document.body.innerText,
          h1Right: mr.right - parseFloat(cs.paddingRight) - h1.right, h1Left: h1.left - mr.left - parseFloat(cs.paddingLeft),
          thStart: th ? (de.dir === "rtl" ? tw.right - thr.right : thr.left - tw.left) : 0,
          dupHeads: heads.filter((h, i) => heads.indexOf(h) !== i), stage: document.querySelectorAll("main .stage-note").length,
          cards: document.querySelectorAll("main .claim-card").length, cardsSynthetic: document.querySelectorAll('main .claim-card [data-token="synthetic"]').length };
      });
      check(errors.length === 0, `${tag}: no console errors or external requests (${errors.join(" | ")})`);
      check(info.h1 === 1 && info.h1Text.trim().length > 0, `${tag}: exactly one non-empty h1`);
      check(info.lang === lang && info.dir === (lang === "ar" ? "rtl" : "ltr"), `${tag}: lang/dir ${info.lang}/${info.dir}`);
      check(info.banner > 20 && /research-fixture-v1/.test(info.chip), `${tag}: synthetic banner and mode chip`);
      check(info.overflow <= 1, `${tag}: no horizontal page overflow (${info.overflow}px)`);
      check(!/\{[a-z]+\}|undefined|NaN|\bnull\b/.test(info.text), `${tag}: no unresolved placeholders, undefined, NaN or null`);
      check(lang === "ar" ? info.h1Right < 2 : info.h1Left < 2, `${tag}: h1 at the reading start`);
      check(info.thStart < 40, `${tag}: first table header at the reading start (${info.thStart})`);
      check(info.dupHeads.length === 0, `${tag}: no repeated heading text (${info.dupHeads})`);
      check(info.cards === info.cardsSynthetic, `${tag}: every claim card carries the Synthetic marker (${info.cardsSynthetic}/${info.cards})`);
      if (!["", "states", "brief/rb-404"].includes(view) && !info.h1Text.includes(I[lang]["st.notfound.title"])) check(info.stage >= 1, `${tag}: stage note (Increment 1 or prototype-only) present`);
      if (lang === "ar") check(/[؀-ۿ]/.test(info.h1Text), `${tag}: Arabic h1`);
    }

    // 3. evidence rules
    await open("review", "en", "wp/competitors");
    check((await txt(".gap-note")).includes(I.en["cmp.noranking"]) && (await page.$$(".compare-table .contested-cell")).length === 1, `${wname} competitors: incompatible units give no ranking; contested price cell marked`);
    check((await page.$$eval(".compare-table tbody tr", r => r[2].querySelectorAll("a.cite").length)) === 2 && (await txt(".compare-table")).includes(I.en["cmp.same_family"]), `${wname} competitors: contested cell cites both sources; syndicated copy counted once`);
    await open("review", "ar", "wp/audience");
    const row2 = await page.innerText('.segment-table tr[data-claim="c-au-2"]');
    check(row2.includes(I.ar["unknown"]) && !/(^|\s)0(\s|%|$)/.test(row2), `${wname} audience: missing count shown as unknown, never 0`);
    check((await txt('.segment-table tr[data-claim="c-au-1"]')).includes("471") && (await txt('.segment-table tr[data-claim="c-au-1"]')).includes("1,240"), `${wname} audience: denominator shown`);
    await open("review", "en", "wp/market");
    check((await txt()).includes(I.en["reg.needs_primary"]) && (await txt()).includes(I.en["fd.alt"]), `${wname} market: regulated claim flagged; competing explanations shown`);
    await open("review", "en", "claim/c-ci-2");
    check(await page.$eval("h1 + p.lead span[lang]", e => e.getAttribute("lang") === "ar-EG") && (await txt()).includes(I.en["tr.missing"]), `${wname} claim: missing translation shows the original, marked ar-EG, with a fallback label`);
    check((await page.$$('.evidence[data-rel="contradicts"]')).length === 1 && (await page.$$(".evidence")).length === 2 && (await txt()).includes(I.en["contested.title"]), `${wname} claim: contested shows both references, one contradicting`);
    await open("review", "en", "claim/c-ci-3");
    check((await txt()).includes(I.en["calc.none"]) && (await txt()).includes(I.en["block.gap"]), `${wname} claim: calculation without a cited conversion stays a gap`);
    await open("review", "en", "claim/c-mr-3");
    check((await txt()).includes(I.en["reg.body.missing"]), `${wname} claim: regulated claim without a primary source cannot be accepted`);
    await open("review", "en", "source/forum-digest/1");
    check((await txt()).includes(I.en["src.injection.title"]) && (await page.$$eval(".passage blockquote", b => b.every(x => x.children.length === 0))), `${wname} source: embedded instruction shown as inert quoted text`);
    await open("review", "en", "source/nope/1", "dar-al-mizan"); const unknown = await txt();
    await open("review", "en", "source/peer-north-list/1", "dar-al-mizan"); const cross = await txt();
    check(unknown === cross && cross.includes(I.en["st.notfound.title"]), `${wname} scope: another brand's source reads exactly like an unknown one`);
    await open("review", "en", "source/catalog-a/1", "dar-al-mizan");
    check((await txt()).includes("services/vat-filing") && !(await txt()).includes("spring/core/price"), `${wname} scope: overlapping local ID catalog-a resolves within the selected brand`);
    await open("discovery", "en", "wp/brand");
    check((await txt()).includes(I.en["st.nodossier.title"]), `${wname} discovery: dossier views show no dossier, not fabricated claims`);
    check((await page.$$eval("#sidenav .nav-stage", n => n.length)) === 6, `${wname} nav: future-stage views marked as prototype`);
    await open("review", "en", "brief/rb-1");
    check(await page.$eval("#au-h ~ p button", b => b.disabled) && (await txt()).includes(I.en["pv.off"]), `${wname} brief: research authorization shown as an inactive prototype`);
    check(!!(await page.$('section.future .stage-note[data-stage="future2"]')) && !(await page.$('[data-preview="readonly"] .stage-note[data-stage="future2"]')), `${wname} brief: authorization labelled Increment 2 prototype; read-only preview is Increment 1`);
    const pv = await txt('[data-preview="readonly"]');
    check(pv.includes("research-registry-v1") && pv.includes("local-research-v1") && pv.includes("synthetic_fixture") && pv.includes("$0") && (await page.$$('[data-preview="readonly"] .steps li')).length === 4, `${wname} brief: read-only preview shows digests, registry, adapter, limits, zero spend, provenance and 4 ordered nodes`);
    check((await page.$$(".evidence-table tbody tr")).length > 0 && !(await page.$('[data-gap="evidence"]')), `${wname} brief: pinned evidence listed with expiry and freshness`);
    // Increment 1 payloads captured from #17 (b288930)
    await open("review", "ar", "payload/brief/rb-ar");
    check(await page.$eval("h1 + p.lead bdi", e => e.getAttribute("dir") === "auto" && e.children.length === 0 && e.textContent.includes("<b>x</b>")), `${wname} payload: question with markup and Latin text rendered inert with automatic direction`);
    check((await txt()).includes("خليجية") && (await txt()).includes(I.ar["pl.freetext"]) && (await txt()).includes("ar-AE") && (await txt()).includes(I.ar["register.mixed"]), `${wname} payload: dialect free text, language tag and register shown`);
    check((await page.$$('[data-preview="readonly"] .steps li')).length === 2 && (await txt('[data-preview="readonly"]')).includes("$0.00"), `${wname} payload: preview nodes from graph and zero actual spend`);
    await open("review", "en", "payload/brief/rb-gap");
    check(!!(await page.$('[data-gap="evidence"]')) && !(await page.$(".ct-table")), `${wname} payload: empty sources render the explicit evidence gap`);
    await open("review", "en", "payload/source/catalog/2");
    check((await txt()).includes("40.00") && (await txt()).includes("fixture-currency/pack") && await page.$eval('blockquote', b => b.getAttribute("lang") === "en" && b.getAttribute("dir") === "auto"), `${wname} payload: fixed-point 4000e-2 shown as 40.00 with unit; excerpt marked with its language`);
    await open("review", "en", "payload/source/catalog/1");
    check((await txt()).includes(I.en["fresh.superseded"]) && !!(await page.$('a[href="#/payload/source/catalog/2"]')), `${wname} payload: superseded revision derived from the catalog and linked to the newer one`);
    await open("review", "en", "payload/source/catalog/9");
    check((await txt()).includes(I.en["st.notfound.title"]), `${wname} payload: unknown revision gives not found`);
    await open("corrected", "en", "freshness");
    check((await txt('tr[data-claim="c-bi-1"]')).includes(I.en["fr.revise"]) && !(await page.$("#reconfirm-c-bi-1")) && !!(await page.$("#reconfirm-c-bi-2")), `${wname} corrected: changed substance needs a revised claim; unchanged substance can be reconfirmed`);
    await open("decided", "en", "review");
    const facts = await page.$$eval(".fact-list li", l => l.map(x => x.dataset.claim));
    check(facts.join() === "c-bi-1,c-bi-2,c-bi-3,c-au-1" && (await txt(".fact-list")).includes(I.en["kind.hypothesis"]), `${wname} decided: only accepted eligible claims enter the fact set; stale c-ci-1 excluded; hypothesis labelled (${facts})`);

    // 4. keyboard flows
    await open("review", "ar", "briefs/new");
    await page.focus("#brief-form button[type=submit]"); await page.keyboard.press("Enter");
    await page.waitForSelector("#form-summary");
    check((await focused()) === "form-summary" && (await page.$$("#form-summary li")).length === 5, `${wname} brief form: empty submit focuses a summary of 5 errors`);
    await page.focus('#form-summary a[data-jump="market"]'); await page.keyboard.press("Enter");
    check((await focused()) === "market" && await page.$eval("#market", e => e.getAttribute("aria-invalid") === "true" && e.getAttribute("aria-describedby").includes("market-error")), `${wname} brief form: summary link moves focus to the invalid field`);
    await page.fill("#question", "ما الأدلة على طلب التدريب الصباحي في الرياض؟");
    await page.focus("#fp-audience"); await page.keyboard.press("Space");
    await page.selectOption("#market", "SA"); await page.fill("#from", "2026-01-01"); await page.fill("#to", "2026-03-30");
    await page.selectOption("#lang-tag", "en"); await page.selectOption("#dialect", "gulf"); await page.fill("#brief-id", "rb-1");
    await page.focus("#brief-form button[type=submit]"); await page.keyboard.press("Enter"); await page.waitForSelector("#form-summary");
    check((await page.$$("#form-summary li")).length === 3 && (await txt("#brief-id-error")) === I.ar["err.id.taken"], `${wname} brief form: an ID already used in the brand is refused`);
    await page.fill("#brief-id", "Rb 3"); await page.focus("#brief-form button[type=submit]"); await page.keyboard.press("Enter"); await page.waitForSelector("#form-summary");
    check((await txt("#brief-id-error")) === I.ar["err.id"], `${wname} brief form: a non-slug ID is refused`);
    await page.fill("#brief-id", "rb-3");
    for (const cb of await page.$$('input[name="sources"]:checked')) await cb.uncheck();
    await page.focus("#brief-form button[type=submit]"); await page.keyboard.press("Enter"); await page.waitForSelector("#form-summary");
    check((await page.$$("#form-summary li")).length === 2 && (await txt("#to-error")).length > 5 && (await txt("#dialect-error")).length > 5, `${wname} brief form: future window end and English with a dialect are refused`);
    await page.fill("#to", "2026-03-14"); await page.selectOption("#lang-tag", "ar-SA");
    await page.focus("#fr-colloquial"); await page.keyboard.press("Space");
    await page.focus("#brief-form button[type=submit]"); await page.keyboard.press("Enter");
    await page.waitForFunction(() => location.hash === "#/brief/rb-3" && /rb-3/.test((document.querySelector("h1") || {}).textContent || "") && document.activeElement && document.activeElement.id === "page-title");
    check((await focused()) === "page-title" && (await txt()).includes(I.ar["bstatus.draft"]) && (await txt()).includes("ar-SA") && (await txt()).includes(I.ar["register.colloquial"]), `${wname} brief form: saved as revision 1 draft with market, language and register`);
    check(!!(await page.$('[data-gap="evidence"]')) && (await page.$$(".evidence-table")).length === 0, `${wname} brief form: no pinned source records an explicit evidence gap`);
    await page.goto(`${base}/prototype/wp6/?s=review&lang=ar#/briefs`).catch(() => {});
    await open("review", "en", "claim/c-ci-1");
    await page.focus("#ref-1"); await page.keyboard.press("Enter");
    await page.waitForFunction(() => location.hash.startsWith("#/source/peer-north-mirror/1/c-ci-1/1") && document.activeElement && document.activeElement.classList.contains("passage"), null, { timeout: 3000 }).catch(() => {});
    check(await page.evaluate(() => document.activeElement.classList.contains("passage") && document.activeElement.dataset.cited === "true"), `${wname} citation: drill-down focuses the cited passage`);
    await page.focus("#back-to-claim"); await page.keyboard.press("Enter");
    await page.waitForFunction(() => location.hash === "#/claim/c-ci-1/1" && document.activeElement && document.activeElement.id === "ref-1", null, { timeout: 3000 }).catch(() => {});
    check((await focused()) === "ref-1", `${wname} citation: return lands on the referring evidence link`);
    await open("review", "en", "review");
    check(await page.$eval('input[name="d-c-ci-3"][value="accepted"]', e => e.disabled) && await page.$eval('input[name="d-c-au-2"][value="accepted"]', e => e.disabled) && await page.$eval('input[name="d-c-mr-3"][value="accepted"]', e => e.disabled), `${wname} review: accept disabled for gap, insufficient and regulated claims`);
    await page.check('input[name="d-c-bi-1"][value="accepted"]'); await page.check('input[name="d-c-ci-2"][value="accepted"]'); await page.check('input[name="d-c-mr-2"][value="rejected"]');
    await page.focus("#review-form button[type=submit]"); await page.keyboard.press("Enter"); await page.waitForSelector("#review-summary");
    check((await focused()) === "review-summary" && await page.$eval("#why-c-ci-2", e => e.getAttribute("aria-invalid") === "true") && await page.$eval('input[name="d-c-bi-1"][value="accepted"]', e => e.checked), `${wname} review: contested acceptance without rationale refused; choices kept`);
    await page.fill("#why-c-ci-2", "Rely on the dated flyer; the offer page is a one-week promotion.");
    await page.focus("#review-form button[type=submit]"); await page.keyboard.press("Enter"); await page.waitForSelector("#dr-h");
    check((await txt()).includes("2 accepted · 1 rejected · 8 undecided") && (await focused()) === "page-title", `${wname} review: partial decision recorded and bound to the dossier digest`);
    await open("stale_digest", "en", "review");
    await page.check('input[name="d-c-bi-1"][value="accepted"]');
    await page.focus("#review-form button[type=submit]"); await page.keyboard.press("Enter"); await page.waitForSelector("#notice");
    check((await focused()) === "notice" && await page.$eval("#notice", e => e.getAttribute("role") === "alert") && await page.$eval('input[name="d-c-bi-1"][value="accepted"]', e => e.checked), `${wname} stale digest: refusal is a focused alert; choices kept`);
    await page.click("#reload-dossier");
    check((await txt(".dossier-meta")).includes("r2") && !(await page.$("#notice")), `${wname} stale digest: reviewing the new revision clears the notice`);
    await open("decided", "en", "freshness");
    await page.focus("#reconfirm-c-ci-1"); await page.keyboard.press("Enter");
    check(await page.evaluate(() => document.getElementById("confirm").open && document.activeElement.value === "keep"), `${wname} reconfirm: dialog opens on the safe choice`);
    await page.click("#dialog-ok");
    check(await page.evaluate(() => document.getElementById("confirm").open && document.activeElement.id === "dialog-check"), `${wname} reconfirm: attestation required`);
    await page.keyboard.press("Space"); await page.click("#dialog-ok");
    await page.waitForFunction(() => !document.getElementById("reconfirm-c-ci-1"));
    check((await txt('tr[data-claim="c-ci-1"]')).includes(I.en["fresh.reconfirmed"]), `${wname} reconfirm: appended reconfirmation makes the claim reusable`);
    if (wname === "mobile") {
      await open("review", "ar", "review");
      await page.click("#nav-toggle");
      check(await page.evaluate(() => document.getElementById("sidenav").dataset.open === "true" && !!document.activeElement.closest("#sidenav")), `${wname} nav: menu opens with focus inside`);
      await page.keyboard.press("Escape");
      check(await page.evaluate(() => document.getElementById("sidenav").dataset.open === "false" && document.activeElement.id === "nav-toggle"), `${wname} nav: Escape closes and returns focus`);
    }

    // 5. axe + screenshots
    for (const lang of ["ar", "en"]) for (const view of VIEWS) { await open("review", lang, view); await axe(`${wname} ${lang} review #/${view}`); }
    for (const sc of ["discovery", "decided", "corrected"]) for (const view of ["", "wp/brand", "review", "freshness", "sources"]) { await open(sc, "ar", view); await axe(`${wname} ar ${sc} #/${view}`); }
    await open("review", "ar", "briefs/new"); await page.click("#brief-form button[type=submit]"); await page.waitForSelector("#form-summary"); await axe(`${wname} ar brief form errors`);
    await open("review", "ar", "review"); await page.check('input[name="d-c-ci-2"][value="accepted"]'); await page.click("#review-form button[type=submit]"); await page.waitForSelector("#review-summary"); await axe(`${wname} ar review errors`);
    await open("stale_digest", "ar", "review"); await page.click("#review-form button[type=submit]"); await page.waitForSelector("#notice"); await axe(`${wname} ar stale digest notice`);
    await open("decided", "ar", "freshness"); await page.click("#reconfirm-c-ci-1"); await axe(`${wname} ar reconfirm dialog`); await page.keyboard.press("Escape");
    await open("review", "ar", "", "dar-al-mizan"); await axe(`${wname} ar dar-al-mizan overview`);
    const SHOTS = [["review", "ar", ""], ["review", "ar", "briefs/new"], ["review", "ar", "brief/rb-1"], ["review", "ar", "sources"], ["review", "ar", "source/forum-digest/1"],
      ["review", "ar", "wp/competitors"], ["review", "ar", "wp/audience"], ["review", "ar", "claim/c-ci-2"], ["review", "ar", "review"], ["decided", "ar", "review"],
      ["decided", "ar", "freshness"], ["review", "en", "wp/market"], ["review", "en", "claim/c-ci-2"]];
    for (const [sc, lang, view] of SHOTS) {
      await open(sc, lang, view);
      await page.screenshot({ path: path.join(shots, `wp6-${wname}-${lang}-${sc}-${(view || "overview").replace(/\//g, "-")}.png`), fullPage: true });
    }
    await ctx.close();
  }
  await browser.close();
  console.log(`\n${pass} passed, ${fails.length} failed`);
  process.exit(fails.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
