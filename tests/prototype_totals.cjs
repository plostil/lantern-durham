// Loads raw CSV files into the real prototype and reads back its totals.
// Usage: node compare.cjs <index.html> <folder of CSV files> <output.json>
// The page is served from memory with one read-only line added, so squares can be checked too.
const fs = require('fs'), path = require('path'), { chromium } = require('playwright');
const [html, folder, out] = process.argv.slice(2);

(async () => {
  const src = fs.readFileSync(html, 'utf8'), mark = 'types();run();const ro=';
  if (src.split(mark).length !== 2) throw new Error('Prototype has changed: hook point not found.');
  const page0 = src.replace(mark, 'window.__counts=()=>({months:M,cells:C.map(v=>[...v])});' + mark);
  const files = fs.readdirSync(folder).filter(f => f.endsWith('.csv')).sort().map(f => path.join(folder, f));
  const browser = await chromium.launch(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM } : {});
  try {
    const page = await browser.newPage();
    await page.route('**/*', r => r.request().url() === 'http://lantern.test/'
      ? r.fulfill({ contentType: 'text/html', body: page0 }) : r.abort());
    await page.goto('http://lantern.test/');
    const idle = () => page.waitForFunction(() => !document.getElementById('srct').textContent.startsWith('Retraining'));
    await page.setInputFiles('#file', files);
    await page.waitForFunction(() => /^(Loaded|Found|No crimes|That file)/.test(document.getElementById('imsg').textContent));
    const message = await page.textContent('#imsg');
    if (!message.startsWith('Loaded')) throw new Error(message);
    await idle();
    await page.click('#br');
    // Totals come from the month label a visitor sees; squares come from the added line.
    const read = () => page.evaluate(() => {
      const s = document.getElementById('slide'), t = {}, k = window.__counts();
      k.months.forEach((m, i) => { s.value = i; s.dispatchEvent(new Event('input'));
        t[m] = +document.getElementById('slab').textContent.match(/: (\d+) incidents/)[1]; });
      return { totals: t, cells: k.cells };
    });
    const types = await page.$$eval('#cat option', o => o.map(e => e.value).filter(v => v !== 'all'));
    const result = { message, source: await page.textContent('#srct'), default: await read(), types: {} };
    for (const t of types) { await page.selectOption('#cat', t); await idle(); result.types[t] = await read(); }
    await page.selectOption('#cat', 'all'); await idle();
    await page.check('#pro'); await idle();
    result.all = await read();
    fs.writeFileSync(out, JSON.stringify(result));
  } finally { await browser.close(); }
})().catch(e => { console.error(e.message); process.exit(1); });
