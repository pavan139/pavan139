/**
 * Draws one machine of pavanmogili.com at given moments, as numbered PNG frames with transparency.
 *
 *   SITE=$PWD/site BENCH=http://127.0.0.1:5199/bench/ CHROME=/usr/bin/google-chrome \
 *     node frames.mjs <folder> "rig=plandesk&small=1&w=392&h=452&night=1&wall=0d1117" --dpr 2 --times 1,2.5
 *
 * The clock runs in fixed steps, so the same moment always comes out the same. render.py calls this.
 */
import { createRequire } from 'node:module';
import { linkSync, mkdirSync, writeFileSync } from 'node:fs';

const { chromium } = createRequire(`${process.env.SITE}/bench/`)('playwright-core');
const [out, query, ...rest] = process.argv.slice(2);
const opt = (name, other) => (rest.includes(`--${name}`) ? rest[rest.indexOf(`--${name}`) + 1] : other);
const q = new URLSearchParams(query);
mkdirSync(out, { recursive: true });

const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: Number(q.get('w')), height: Number(q.get('h')) }, deviceScaleFactor: Number(opt('dpr', 2)) });
page.setDefaultTimeout(240_000);
page.on('pageerror', (e) => console.error(String(e.stack ?? e)));
await page.goto(`${process.env.BENCH}?${query}&clear=1`);
await page.waitForFunction(() => window.bench);
const error = await page.evaluate(() => window.bench.error);
if (error) throw new Error(error);
await page.evaluate(() => {
  // a machine says so when nothing in it moved; such a frame looks like the one before it
  const { rig } = window.bench;
  const update = rig.update?.bind(rig);
  window.moved = true;
  if (update) rig.update = (f) => { const was = update(f); if (was !== false) window.moved = true; return was; };
});
const file = (i) => `${out}/${String(i).padStart(4, '0')}.png`;
for (const [i, t] of opt('times', '0').split(',').entries()) {
  const png = await page.evaluate(async ([t, first]) => {
    const b = window.bench;
    window.moved = first;
    while (b.frame.t < t - 1e-3) b.step(1 / 60);    // (the moments are rounded to four places)
    if (!window.moved) return null;
    b.draw();
    const blob = await new Promise((done) => document.querySelector('canvas').toBlob(done, 'image/png'));
    const bytes = new Uint8Array(await blob.arrayBuffer());
    let s = '';
    for (let i = 0; i < bytes.length; i += 32768) s += String.fromCharCode(...bytes.subarray(i, i + 32768));
    return btoa(s);
  }, [Number(t), i === 0]);
  if (png) writeFileSync(file(i), Buffer.from(png, 'base64'));
  else linkSync(file(i - 1), file(i));
}
await browser.close();
