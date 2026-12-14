// Keyboard-only pass on a live WP5 server (started by check_wp5_http.py with its worker paused):
// authorize the plan, start the run, then cancel it through the confirmation step, using Tab, Space and Enter only.
// Usage: node ui/tools/check_wp5_live.cjs BASE_URL PLAN_PATH LANG
const { chromium } = require("playwright");
const [base, planPath, lang] = process.argv.slice(2);
let failures = 0;
const check = (ok, msg) => { console.log((ok ? "PASS " : "FAIL ") + msg); if (!ok) failures++; };

async function tabTo(page, test, limit = 120) {
  for (let i = 0; i < limit; i++) {
    await page.keyboard.press("Tab");
    if (await page.evaluate(test)) return true;
  }
  return false;
}
const focusVisible = (page) => page.evaluate(() => {
  const s = getComputedStyle(document.activeElement);
  return (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== "none";
});

(async () => {
  const browser = await chromium.launch();
  for (const [label, viewport] of [["desktop", { width: 1280, height: 900 }], ["mobile", { width: 390, height: 844 }]]) {
    const id = `${lang} ${label} live`;
    const page = await browser.newPage({ viewport });
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    await page.goto(base + planPath);
    check(await page.evaluate((l) => document.documentElement.lang === l, lang), `${id}: plan served in ${lang}`);
    const onBox = await tabTo(page, () => document.activeElement.id === "auth-confirm");
    check(onBox && await focusVisible(page), `${id}: Tab reaches the authorization confirmation with a visible focus ring`);
    await page.keyboard.press("Space");
    check(await page.evaluate(() => document.activeElement.checked), `${id}: Space checks it`);
    const onSubmit = await tabTo(page, () => document.activeElement.matches("form[action$='/execution-grants'] button"), 5);
    check(onSubmit, `${id}: next Tab stops reach the authorize button`);
    await Promise.all([page.waitForNavigation(), page.keyboard.press("Enter")]);
    check(/\/execution-grants\/\d+$/.test(page.url()) && await page.evaluate(() => document.querySelector('[data-grant-state="active"]') !== null),
      `${id}: Enter authorizes and lands on the active receipt`);
    const onStart = await tabTo(page, () => document.activeElement.matches("form[action$='/runs'] button"));
    check(onStart && await focusVisible(page), `${id}: Tab reaches Start with a visible focus ring`);
    await Promise.all([page.waitForNavigation(), page.keyboard.press("Enter")]);
    check(/\/execution-runs\/\d+$/.test(page.url()), `${id}: Enter starts the run`);
    const onCancel = await tabTo(page, () => document.activeElement.matches("details.confirm-step > summary") &&
      document.activeElement.closest("details").querySelector("form[action$='/cancel']") !== null);
    check(onCancel, `${id}: Tab reaches the cancel step`);
    await page.keyboard.press("Enter");
    check(await page.evaluate(() => document.activeElement.closest("details").open), `${id}: Enter opens the confirmation`);
    const onConfirm = await tabTo(page, () => document.activeElement.matches("form[action$='/cancel'] button"), 5);
    check(onConfirm, `${id}: Tab moves into the confirmation`);
    await Promise.all([page.waitForNavigation(), page.keyboard.press("Enter")]);
    const after = await page.evaluate(() => {
      const live = document.querySelector("#run-live");
      const shown = (s) => [...document.querySelectorAll(s)].filter((e) => e.getClientRects().length > 0).length;
      return { status: live && live.dataset.status, reason: live && live.dataset.closeReason, rc: shown(".rc-cancelled") };
    });
    check(after.status === "cancelled" && after.reason === "cancelled" && after.rc === 1, `${id}: confirming cancels the run and says so`);
    check(errors.length === 0, `${id}: no console or script errors (${errors.slice(0, 2).join(" | ")})`);
    await page.close();
  }
  await browser.close();
  process.exit(failures ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
