// Urbi Smart PA albo (cloud.urbi.it): JavaScript wizard, driven with headless Chromium.
// Usage: node scrape_urbi.js   -> writes albo_urbi.json (merged into the page data by scrape.py)
const { chromium } = require('playwright');
const fs = require('fs');
const only = process.argv.slice(2);   // optional: comune names to (re)scrape; other comuni's rows are kept
const comuni = JSON.parse(fs.readFileSync('comuni.json', 'utf8')).filter(c => c.urbi_url && (!only.length || only.includes(c.nome)));
const slug = s => s.toLowerCase().replace(/[^a-z0-9]/g, '');
const YEAR = 2026, now = new Date();
const dmy = x => String(x.getDate()).padStart(2, '0') + '-' + String(x.getMonth() + 1).padStart(2, '0') + '-' + x.getFullYear();
const BLOCK = /Ente Mittente\s+(.*?)\s+Tipologia Atto\s+(.*?)\s+in pubblicazione dal\s+(\d\d-\d\d-\d{4})\s+al\s+(\d\d-\d\d-\d{4})\s+\(reg\.\s*(\d+)\/(\d{4})\)/g;
const slash = s => s.split('-').join('/');
(async () => {
  const b = await chromium.launch(); const all = [];
  const keep = (only.length && fs.existsSync('albo_urbi.json')) ? JSON.parse(fs.readFileSync('albo_urbi.json', 'utf8')).filter(r => !only.includes(r.comune)) : [];
  for (const c of comuni) {
    const p = await b.newPage({ viewport: { width: 1280, height: 1600 } });
    const seen = new Map();
    try {
      await p.goto(c.urbi_url, { waitUntil: 'networkidle', timeout: 60000 });
      await p.click('text=Ricerca pubblicazioni in corso e storiche'); await p.waitForTimeout(800);
      await p.fill('[name=DaData]', '01-01-' + YEAR); await p.fill('[name=AData]', dmy(now));
      await p.locator('button:has-text("Avanti")').first().click(); await p.waitForLoadState('networkidle'); await p.waitForTimeout(2500);
      let stale = 0;
      for (let page = 1; page < 1000; page++) {
        const text = await p.evaluate(() => document.body.innerText.replace(/\s+/g, ' '));
        let n = 0, m; BLOCK.lastIndex = 0;
        while ((m = BLOCK.exec(text))) {
          const reg = m[5] + '/' + m[6];
          if (!seen.has(reg)) n++;
          const act = (m[2].match(/\(([A-Z][A-Z .\/'-]*)\/\d{4}\/\d+\/[\d-]+\)/) || [])[1] || '';
          const head = m[2].replace(/^[^\/]*\//, '').replace(/\s*\([A-Z][^()]*\/\d{4}\/\d+\/[\d-]+\)(\s*\([^()]*\))?\s*$/, '');
          seen.set(reg, { id: slug(c.nome) + '/' + reg, numero: reg, mittente: m[1].trim(), tipo: act, oggetto: head.trim(),
            data_atto: '', inizio: slash(m[3]), fine: slash(m[4]), url: c.urbi_url, comune: c.nome, prov: c.prov, cratere: c.cratere, procom: c.procom });
        }
        if (page % 25 === 0) console.log(c.nome, 'page', page, seen.size);
        if (n === 0 && ++stale >= 2) break; else if (n) stale = 0;
        const next = p.locator('a:has-text("Successiva")').first();
        if (!(await next.count())) break;
        try { await next.click({ timeout: 15000 }); } catch (e) { break; }
        await p.waitForLoadState('networkidle'); await p.waitForTimeout(700);
      }
    } catch (e) { console.log(c.nome, 'ERR', String(e).slice(0, 120)); }
    const rows = [...seen.values()].filter(r => r.inizio.endsWith('/' + YEAR));
    all.push(...rows); console.log(c.nome, rows.length, 'rows');
    fs.writeFileSync('albo_urbi.json', JSON.stringify(keep.concat(all), null, 1));
    await p.close();
  }
  await b.close();
})();
