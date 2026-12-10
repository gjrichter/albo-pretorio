// Halley cloud ("halleyegov.it") albo: the page is built by JavaScript, so drive it with headless Chromium.
// Usage: node scrape_egov.js   -> writes albo_egov.json (merged into the page data by scrape.py)
const { chromium } = require('playwright');
const fs = require('fs');
const only = process.argv.slice(2);   // optional: comune names to (re)scrape
const comuni = JSON.parse(fs.readFileSync('comuni.json', 'utf8')).filter(c => c.egov_host && (!only.length || only.includes(c.nome)));
const YEAR = 2026;
const d = s => s.split('-').join('/');           // 04-12-2026 -> 04/12/2026
const BLOCK = /PUBBLICAZIONE N\. (\d+)\s+([\s\S]*?)Mittente:\s*(.*?)\s*Tipo:\s*(.*?)\s*(?=Atto n\.|Registro generale|Pubblicazione dal)([\s\S]*?)Pubblicazione dal\s*(\d\d-\d\d-\d{4})\s*al\s*(\d\d-\d\d-\d{4})/g;   // 'Atto n.' is optional (some comuni only print 'Registro generale')
(async () => {
  const b = await chromium.launch();
  const out = [], report = [];
  for (const c of comuni) {
    const base = 'https://' + c.egov_host;
    const url = c.egov_url || (base + '/redirect.html?F=MC09');   // egov_url: some comuni only work with the full EGHOMEPAGE.HBL address
    const p = await b.newPage();
    const seen = new Map();
    try {
      await p.goto(url, { waitUntil: 'networkidle', timeout: 60000 });
      await p.waitForSelector('#annpubb', { timeout: 20000 });
      await p.fill('#annpubb', String(YEAR));
      await p.evaluate(() => MC03());
      await p.waitForTimeout(2500);
      for (let page = 0; page < 400; page++) {
        const text = await p.evaluate(() => document.getElementById('main_container').innerText.replace(/[ \t]+/g, ' '));
        let n = 0, m;
        BLOCK.lastIndex = 0;
        while ((m = BLOCK.exec(text))) {
          const id = m[1];
          if (!seen.has(id)) n++;
          seen.set(id, { id: c.egov_host + '/' + id, numero: id, mittente: m[3].trim(), tipo: m[4].trim(), oggetto: m[2].replace(/\s+/g, ' ').trim(),
            data_atto: ((m[5].match(/Atto n\.\s*\S*\s*del\s*(\d\d-\d\d-\d{4})/) || [])[1] || '').split('-').join('/'), inizio: d(m[6]), fine: d(m[7]), url,
            comune: c.nome, prov: c.prov, cratere: c.cratere, procom: c.procom });
        }
        if (n === 0) break;                              // no new publications: end of list
        await p.evaluate(() => PMC02());                 // next page
        await p.waitForTimeout(1200);
      }
      const rows = [...seen.values()].filter(r => r.inizio.endsWith('/' + YEAR));
      out.push(...rows); report.push([c.nome, rows.length]); console.log(c.nome, rows.length);
    } catch (e) { report.push([c.nome, 'ERR ' + String(e).slice(0, 80)]); }
    await p.close();
  }
  await b.close();
  let all = out;
  if (only.length && fs.existsSync('albo_egov.json')) {     // partial run: keep the other comuni's rows
    const names = new Set(comuni.map(c => c.nome));
    all = JSON.parse(fs.readFileSync('albo_egov.json', 'utf8')).filter(r => !names.has(r.comune)).concat(out);
  }
  fs.writeFileSync('albo_egov.json', JSON.stringify(all, null, 1));
  console.log(out.length + ' rows'); report.forEach(r => console.log(r.join('\t')));
})();
