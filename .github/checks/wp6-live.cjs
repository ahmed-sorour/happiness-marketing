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
    // Seed the actual HTTP error form with a same-origin POST. Correct the error
    // using the served controls so the test exercises their names and action.
    const invalid = {...document, observed_to: '2099-01-01'};
    const [refusal] = await Promise.all([
      page.waitForNavigation(),
      page.evaluate(({endpoint, invalid}) => {
        const f = window.document.createElement('form');
        f.method = 'POST';
        f.action = endpoint;
        for (const [name, value] of Object.entries({expected_revision:'0', document:JSON.stringify(invalid)})) {
          const input = window.document.createElement('input');
          input.name = name;
          input.value = value;
          f.appendChild(input);
        }
        window.document.body.appendChild(f);
        f.submit();
      }, {endpoint, invalid})
    ]);
    assert.equal(refusal.status(), 400);
    await inspect('localized retained form');
    const editor = page.locator('textarea[name="document"]');
    assert.deepEqual(JSON.parse(await editor.inputValue()), invalid);
    assert.equal(await page.getByRole('alert').count(), 1);
    await editor.fill(JSON.stringify(document));
    await editor.press('Tab');
    assert.equal(await page.locator('form button').evaluate(el => el === window.document.activeElement), true);
    const [saved] = await Promise.all([page.waitForNavigation(),page.keyboard.press('Enter')]);
    assert.equal(saved.status(), 200);
    await inspect('saved receipt');
    await visit(base + '/briefs', 'brief list');
    const history = page.locator('main a').filter({hasText: question});
    await history.click();
    assert.equal(new URL(page.url()).pathname, endpoint);
    await inspect('revision history');
    await page.locator('main a').filter({hasText: question}).click();
    assert.equal(new URL(page.url()).pathname, endpoint + '/revisions/1/preview');
    await inspect('sealed preview');
    assert.equal(await page.locator('fixture').count(), 0);
    await visit(base + '/sources/guide/revisions/1', 'source citation');
    assert.equal(scans, 7);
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
