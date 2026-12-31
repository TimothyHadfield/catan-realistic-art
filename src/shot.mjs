// screenshots of the mock-up in Safari's engine: phone 393 px (3x) and laptop 1440 px, base board and expansion pieces
import { webkit } from 'playwright';
import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
mkdirSync('shots', { recursive: true });
const url = pathToFileURL(resolve('mock/index.html')).href;
const b = await webkit.launch();
let bad = 0;
try {
  for (const [name, w, h, s] of [['phone', 393, 852, 3], ['laptop', 1440, 900, 1.5]]) {
    const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: s });
    p.on('pageerror', e => { bad++; console.log('PAGE ERROR', e.message); });
    p.on('requestfailed', r => console.log('MISSING', r.url().split('/').pop()));
    for (const [q, t] of [['', 'base'], ['?x', 'expansions'], ['?flat', 'flat']]) {
      await p.goto(url + q, { waitUntil: 'load' }); await p.waitForTimeout(700);
      await p.screenshot({ path: `shots/${name}-${t}.png`, fullPage: true });
      const wide = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      console.log(name, t, 'sideways overflow', wide, JSON.stringify(await p.evaluate(() => window.SHOWN || null)));
    }
    await p.close();
  }
} finally { await b.close(); }
process.exit(bad ? 1 : 0);
