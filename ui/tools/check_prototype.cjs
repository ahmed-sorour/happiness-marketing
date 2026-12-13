/* Prototype checks: i18n parity, journey J1 walk-through (AR + EN), axe-core scan, screenshots.
   Usage: node ui/tools/check_prototype.cjs BASE_URL OUT_DIR [AXE_JS_PATH] [TEMPLATE_PREVIEW_DIR]
   BASE_URL serves the ui/ directory (e.g. python3 -m http.server -d ui 8765 → http://localhost:8765).
   Requires the `playwright` package; axe scan runs only when AXE_JS_PATH is given. */
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const { chromium } = require("playwright");

const [base, out, axePath, tplDir] = process.argv.slice(2);
if (!base || !out) { console.error("usage: BASE_URL OUT_DIR [AXE_JS_PATH]"); process.exit(2); }
fs.mkdirSync(out, { recursive: true });
const failures = [];
const check = (cond, msg) => { if (!cond) failures.push(msg); console.log((cond ? "PASS " : "FAIL ") + msg); };

// 1. i18n parity
const ctx = { window: {} };
vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../prototype/i18n.js"), "utf8"), ctx);
const { ar, en } = ctx.window.HM_I18N;
const missing = Object.keys(ar).filter((k) => !(k in en)).concat(Object.keys(en).filter((k) => !(k in ar)));
check(missing.length === 0, "i18n keys match in ar/en" + (missing.length ? ": " + missing.join(",") : ""));

(async () => {
  const browser = await chromium.launch();
  const axeSrc = axePath ? fs.readFileSync(axePath, "utf8") : null;
  const axe = async (page, label) => {
    if (!axeSrc) return;
    await page.addScriptTag({ content: axeSrc });
    const r = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa", "best-practice"] })).violations
      .map((v) => `${v.impact} ${v.id} (${v.nodes.length}): ${v.nodes.slice(0, 2).map((n) => n.target.join(" ")).join(" | ")}`));
    check(r.length === 0, `axe ${label}` + (r.length ? "\n    " + r.join("\n    ") : ""));
  };
  const unknownKeys = async (page, label) => {
    // A missing translation renders its key (e.g. "mod.foo"): look for key-shaped text.
    const leaks = await page.evaluate(() => (document.body.innerText.match(/\b[a-z]+\.[a-z_]+(\.[a-z_]+)?\b/g) || []).filter((s) => !/^(e\.g|i\.e)$/.test(s)));
    check(leaks.length === 0, `no raw i18n keys ${label}` + (leaks.length ? ": " + leaks.slice(0, 5).join(",") : ""));
  };

  for (const lang of ["ar", "en"]) {
    for (const vp of [{ name: "desktop", width: 1366, height: 900 }, { name: "mobile", width: 390, height: 844 }]) {
      const page = await browser.newPage({ viewport: { width: vp.width, height: vp.height }, deviceScaleFactor: 1 });
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
      await page.goto(base + "/prototype/index.html#/");
      await page.evaluate(() => localStorage.clear());
      await page.reload();
      await page.click(`[data-lang="${lang}"]`);
      const tag = `${lang}-${vp.name}`;
      check((await page.getAttribute("html", "dir")) === (lang === "ar" ? "rtl" : "ltr"), `dir attribute ${tag}`);
      const shot = async (n) => page.screenshot({ path: path.join(out, `${tag}-${n}.png`), fullPage: vp.name === "desktop" });

      // Step 1: brands
      await shot("01-brands"); await axe(page, `${tag} brands`); await unknownKeys(page, `${tag} brands`);
      // Step 2: director workspace
      await page.click('a[href="#/b/royal-fit-hub"].stretched');
      await page.waitForSelector("#h-decide");
      await shot("02-director"); await axe(page, `${tag} director`);
      // Step 3: brand context
      await page.goto(base + "/prototype/index.html#/b/royal-fit-hub/intel");
      await page.waitForSelector("#i-offer");
      await shot("03-intel"); await axe(page, `${tag} intel`);
      // Step 4: proposal review
      await page.goto(base + "/prototype/index.html#/b/royal-fit-hub/p/101");
      await page.waitForSelector('[data-act="approve"]');
      await shot("04-proposal"); await axe(page, `${tag} proposal`); await unknownKeys(page, `${tag} proposal`);

      if (vp.name === "desktop") {
        // 5a: request changes — empty reason is rejected, then a reason is accepted
        await page.click('[data-act="changes"]');
        await page.click('#dlg-changes button[value="ok"]');
        check(await page.isVisible("#dlg-changes"), `${tag} empty reason keeps dialog open`);
        check((await page.textContent("#rev-err")).length > 0, `${tag} empty reason shows error`);
        await shot("05a-changes-error"); await axe(page, `${tag} changes dialog`);
        await page.fill("#rev-comment", "Clarify bundle pricing / وضّحوا تسعير الحزمة");
        await page.click('#dlg-changes button[value="ok"]');
        await page.waitForSelector('.chip[data-status="changes_requested"]');
        check(await page.isDisabled(".decision-panel button[disabled]"), `${tag} approve disabled while revision open`);
        await shot("05b-changes-requested");
        // Simulated producer resubmission → version 2 in review
        await page.click("#sim-revise");
        await page.waitForSelector('[data-act="approve"]');
        check((await page.textContent('[data-act="approve"]')).includes("2"), `${tag} approve button names version 2`);
        // B3: a newer version arrives while the reviewer is looking at version 2 -> conflict, nothing approved
        await page.click("#sim-stale");
        await page.click('[data-act="approve"]');
        await page.click('#dlg-approve button[value="ok"]');
        await page.waitForSelector('#action-error .alert[data-tone="warning"]');
        check(await page.isVisible('[data-act="approve"]'), `${tag} stale approval is rejected (409 state)`);
        await shot("05b2-stale-conflict"); await axe(page, `${tag} stale conflict`);
        await page.click('[data-act="reload"]');
        await page.waitForSelector('[data-act="approve"][data-version="3"]');
        check(true, `${tag} reload shows version 3 for approval`);
        // 5c: failed execution keeps state
        await page.evaluate(() => { document.querySelector("#controls details").open = true; });
        await page.check("#failnext");
        await page.click('[data-act="approve"]');
        await page.click('#dlg-approve button[value="ok"]');
        await page.waitForSelector("#action-error .alert");
        check(await page.isVisible('[data-act="approve"]'), `${tag} failure leaves proposal unapproved`);
        await shot("05c-failed"); await axe(page, `${tag} failed state`);
        // 5d: approve
        await page.click('[data-act="approve"]');
        await page.waitForSelector("#dlg-approve[open]");
        await shot("05d-approve-confirm");
        await page.click('#dlg-approve button[value="ok"]');
        await page.waitForSelector('.decision-panel .alert[data-tone="success"]');
        await shot("05e-approved");
        // Step 6: tasks — exactly one per kind
        await page.goto(base + "/prototype/index.html#/b/royal-fit-hub/tasks");
        await page.waitForSelector("table");
        check((await page.$$("tbody tr")).length === 4, `${tag} one task per kind (4)`);
        // B4: repeating the approval request creates no duplicate tasks
        await page.goto(base + "/prototype/index.html#/b/royal-fit-hub/p/101");
        await page.click("#sim-replay");
        await page.goto(base + "/prototype/index.html#/b/royal-fit-hub/tasks");
        await page.waitForSelector("table");
        check((await page.$$("tbody tr")).length === 4, `${tag} repeated approval adds no tasks`);
        await shot("06-tasks"); await axe(page, `${tag} tasks`);
        // Step 7: creative review (other brand has delivered assets)
        await page.goto(base + "/prototype/index.html#/b/maktab-almotakhasis/creative");
        await page.waitForSelector(".asset");
        await shot("07-creative"); await axe(page, `${tag} creative`);
        // Permission denied
        await page.goto(base + "/prototype/index.html#/b/royal-fit-hub/p/101");
        await page.evaluate(() => { document.querySelector("#controls details").open = true; });
        await page.selectOption("#role", "viewer");
        await page.goto(base + "/prototype/index.html#/b/maktab-almotakhasis/creative");
        check((await page.$$("[data-decision]")).length === 0, `${tag} viewer cannot decide on assets`);
        await page.goto(base + "/prototype/index.html#/states");
        await page.waitForSelector(".state");
        await shot("08-states"); await axe(page, `${tag} states`);
      } else {
        await page.click("#nav-toggle");
        await page.waitForTimeout(300);
        await shot("09-nav-drawer");
      }
      check(errors.length === 0, `${tag} no console errors` + (errors.length ? ": " + errors.join(" | ") : ""));
      await page.close();
    }
  }

  // Server templates, as rendered by `python3 ui/tools/render_preview.py TEMPLATE_PREVIEW_DIR`
  const tdir = tplDir && path.resolve(tplDir);
  if (tdir) {
    for (const f of fs.readdirSync(tdir).filter((x) => x.endsWith(".html"))) {
      for (const vp of [{ n: "desktop", w: 1366, h: 900 }, { n: "mobile", w: 390, h: 844 }]) {
        const page = await browser.newPage({ viewport: { width: vp.w, height: vp.h } });
        await page.goto("file://" + path.join(tdir, f));
        await page.screenshot({ path: path.join(out, `tpl-${vp.n}-${f.replace(".html", "")}.png`), fullPage: true });
        if (vp.n === "desktop") await axe(page, `template ${f}`);
        await page.close();
      }
    }
  }
  await browser.close();
  console.log(failures.length ? `\n${failures.length} FAILED` : "\nALL PASSED");
  process.exit(failures.length ? 1 : 0);
})();
