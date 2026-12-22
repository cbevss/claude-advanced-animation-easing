/*
 * Play each emitted CSS easing in headless Chrome with the Web Animations API,
 * seek it, and read the computed position back.
 *
 *   node parity_chrome.mjs     reads out/cases.json, writes out/chrome.json
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { chromium } from 'playwright-core';

const file = (name) => new URL(`./out/${name}`, import.meta.url);
const { at, duration, cases } = JSON.parse(readFileSync(file('cases.json'), 'utf8'));

const browser = await chromium.launch({ channel: 'chrome', headless: true });
const page = await browser.newPage();
await page.setContent('<div id="box" style="position:absolute;width:10px;height:10px"></div>');
const results = { version: browser.version(), curves: {} };
for (const c of cases) {
  const easing = c.exports.css.cubic_bezier || c.exports.css.linear;
  const values = await page.evaluate(({ easing, ms, at }) => {
    const box = document.getElementById('box');
    const animation = box.animate([{ transform: 'translateX(0px)' }, { transform: 'translateX(1000px)' }],
      { duration: ms, easing, fill: 'both' });
    animation.pause();
    const out = at.map((p) => {
      animation.currentTime = p * ms;
      return new DOMMatrix(getComputedStyle(box).transform).m41 / 1000;
    });
    animation.cancel();
    return out;
  }, { easing, ms: duration * 1000, at });
  results.curves[c.name] = values.reduce((m, v, i) => Math.max(m, Math.abs(v - c.reference[i])), 0);
}
await browser.close();
writeFileSync(file('chrome.json'), JSON.stringify(results, null, 2));
console.log(JSON.stringify(results, null, 2));
