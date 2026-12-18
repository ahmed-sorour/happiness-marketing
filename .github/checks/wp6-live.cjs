// Run against two isolated local workspaces started by the workflow.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const axe = require.resolve('axe-core/axe.min.js');
const base = '/brands/royal-fit-hub/research';

async function exercise(browser, origin, lang, width) {
  const context = await browser.newContext({ viewport: { width, height: 900 } });
  try {
    await context.route('**/*', route => new URL(route.request().url()).origin === origin
      ? route.continue() : route.abort());
    const page = await context.newPage();
    const brief = 'ci-' + (width === 390 ? 'mobile' : 'desktop');
    const endpoint = base + '/briefs/' + brief;
    const question = 'Synthetic <fixture> ' + brief;
    const document = {
      question, intended_use: 'Fixture planning', market: 'AE', language: 'ar-AE',
      dialect: 'Gulf', register: 'formal', observed_from: '2026-12-01',
      observed_to: '2026-12-02', products: ['brand'], sources: [{source_id:'guide', revision:1}]
    };
    const faults = [];
    page.on('pageerror', err => faults.push(err.message));
    page.on('console', msg => { if (msg.type() === 'error' && !msg.text().startsWith('Failed to load resource:')) faults.push(msg.text()); });
    let scans = 0;
    async function inspect(name) {
      assert.equal(await page.locator('html').getAttribute('lang'), lang);
      assert.equal(await page.locator('html').getAttribute('dir'), lang === 'ar' ? 'rtl' : 'ltr');
      assert.equal(await page.locator('main h1').count(), 1);
      assert.ok(await page.evaluate(() => window.document.documentElement.scrollWidth <= innerWidth),
        name + ' has horizontal overflow');
      await page.addScriptTag({ path: axe });
      const violations = await page.evaluate(async () => (await window.axe.run(document, {
        runOnly: { type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa'] }
      })).violations.map(v => v.id + ': ' + v.nodes.map(n => n.target).join(', ')));
      assert.deepEqual(violations, [], name + ' WCAG violations: ' + violations.join('; '));
      scans++;
    }
    async function visit(path, name) {
      const response = await page.goto(origin + path);
      assert.equal(response.status(), 200);
      await inspect(name);
    }
    await visit(base + '/catalog', 'catalog');
    await visit(base + '/briefs/new', 'structured create');
    const form = page.locator('form').filter({has: page.locator('[name="vocabulary_revision"]')});
    await form.locator('[name="brief_id"]').fill(brief);
    await form.locator('[name="question"]').fill(question);
    await form.locator('[name="intended_use"][value="other"]').check();
    await form.locator('[name="intended_use_custom"]').fill('Synthetic <custom>');
    await form.locator('[name="products"][value="brand"]').check();
    await form.locator('[name="market"]').selectOption('AE');
    await form.locator('[name="language"]').selectOption('ar-AE');
    await form.locator('[name="dialect"]').selectOption('gulf');
    await form.locator('[name="register"][value="formal"]').check();
    await form.locator('[name="observed_from"]').fill('2026-12-01');
    await form.locator('[name="observed_to"]').fill('2099-01-01');
    await form.locator('[name="sources"][value="guide@1"]').check();
    async function submit() {
      return (await Promise.all([page.waitForNavigation(), form.locator('button[type="submit"]').press('Enter')]))[0];
    }
    assert.equal((await submit()).status(), 400);
    assert.equal(await page.locator('#form-errors').evaluate(el=>el===window.document.activeElement),true);
    await page.keyboard.press('Tab');
    await page.keyboard.press('Enter');
    assert.equal(await page.locator('#observed_to').evaluate(el=>el===window.document.activeElement),true);
    await inspect('structured refusal');
    assert.equal(await form.locator('[name="question"]').inputValue(), question);
    assert.equal(await form.locator('[name="observed_to"]').getAttribute('aria-invalid'),'true');
    await form.locator('[name="observed_to"]').fill('2026-12-02');
    assert.equal((await submit()).status(), 200);
    assert.equal(new URL(page.url()).pathname, endpoint+'/revisions/1');
    await inspect('created revision');
    assert.equal(await page.locator('fixture,custom').count(),0);
    await visit(base + '/briefs','brief list');
    await page.locator('a[href="'+endpoint+'"]').first().click();
    await inspect('latest detail and history');
    await page.locator('a[href="'+endpoint+'/revise"]').click();
    await inspect('prefilled revision');
    assert.equal(await form.locator('[name="intended_use_custom"]').inputValue(),'Synthetic <custom>');
    await form.locator('[name="question"]').fill(question+' revised');
    assert.equal((await submit()).status(),200);
    assert.equal(new URL(page.url()).pathname, endpoint+'/revisions/2');
    await page.locator('a[href*="sources/guide/revisions/1"]').first().click();
    await inspect('pinned citation');
    assert.equal(await page.locator('[data-cited="true"]').count(),1);
    assert.deepEqual(faults,[]);
    console.log(lang + ' ' + width + 'px: ' + scans + ' live axe scans passed');
  } finally {
    await context.close();
  }
}

(async () => {
  const browser = await chromium.launch();
  try {
    for (const [lang,port] of [['ar',8781],['en',8782]]) {
      for (const width of [1280,390]) await exercise(browser,'http://127.0.0.1:'+port,lang,width);
    }
  } finally {
    await browser.close();
  }
})().catch(err => { console.error(err); process.exitCode=1; });
