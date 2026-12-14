// Public long screenshot: GET /api/shot?url=https://example.com -> {width, height, parts: [base64 JPEG]}, top to bottom.
// Runs a headless Chromium on Vercel (free Hobby plan); nothing is stored.
import chromium from '@sparticuz/chromium';
import puppeteer from 'puppeteer-core';
import { lookup } from 'node:dns/promises';
import net from 'node:net';

const MAX_BYTES = 4_200_000;          // base64 text; Vercel's response limit is 4.5 MB
const MAX_HEIGHT = 30_000;            // tallest page we capture, in CSS pixels
const BUDGET_MS = 200_000;            // stop adding parts after this, well inside the 300 s limit
const WALK_MS = 120_000;              // stop walking (lazy-load pass) after this, so the answer always returns

// One browser per server instance, one capture at a time: Vercel can run several requests in the
// same instance, and parallel launches fail (ETXTBSY) or run out of memory.
// Plain CPU drawing is much faster than emulated GPU for very tall screenshots; keep web security on.
const ARGS = chromium.args.filter(a => !/gpu|angle|swiftshader|disable-web-security|insecure-content/.test(a)).concat('--disable-gpu');
let browserPromise = null, queue = Promise.resolve();
async function getBrowser() {
  const b = browserPromise && await browserPromise.catch(() => null);
  if (b && b.connected) return b;
  browserPromise = (async () => puppeteer.launch({ args: ARGS, executablePath: await chromium.executablePath(), headless: true }))();
  return browserPromise;
}
const serial = fn => { const run = queue.then(fn, fn); queue = run.catch(() => {}); return run; };

function privateAddress(ip) {
  if (net.isIPv4(ip)) {
    const [a, b] = ip.split('.').map(Number);
    return a === 10 || a === 127 || a === 0 || (a === 169 && b === 254) || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168) || (a === 100 && b >= 64 && b <= 127) || a >= 224;
  }
  const v = ip.toLowerCase();
  return v === '::1' || v === '::' || v.startsWith('fc') || v.startsWith('fd') || v.startsWith('fe80') || v.startsWith('::ffff:') && privateAddress(v.slice(7));
}

async function publicUrl(raw) {
  let url;
  try { url = new URL(/^[a-z]+:\/\//i.test(raw) ? raw : 'https://' + raw); } catch { return null; }
  if (!['http:', 'https:'].includes(url.protocol) || !url.hostname || url.username || url.password) return null;
  const addrs = await lookup(url.hostname, { all: true }).catch(() => []);
  if (!addrs.length || addrs.some(a => privateAddress(a.address))) return null;
  return url;
}

// Runs inside the page: waits until scroll reveals, fades, transitions and images have finished (up to maxMs).
// Infinite animations (spinners) are ignored so they cannot hold the wait open.
const SETTLE = `async (maxMs) => {
  const t0 = performance.now(), sleep = ms => new Promise(r => setTimeout(r, ms));
  if (document.fonts) { try { await Promise.race([document.fonts.ready, sleep(1500)]); } catch (e) {} }
  let quietSince = null;
  while (performance.now() - t0 < maxMs) {
    const running = document.getAnimations().some(a => a.playState === 'running' && a.effect && a.effect.getComputedTiming().endTime !== Infinity);
    const loading = [...document.images].some(i => !i.complete && i.currentSrc);
    if (!running && !loading) { if (quietSince === null) quietSince = performance.now(); if (performance.now() - quietSince >= 250) return true; }
    else quietSince = null;
    await sleep(50);
  }
  return false;
}`;
const pageHeight = page => page.evaluate(() => Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0));
const settle = (page, ms = 1000) => page.evaluate(`(${SETTLE})(${ms})`).catch(() => false);
const scrollTo = (page, y) => page.evaluate(y => window.scrollTo({ top: y, behavior: 'instant' }), y);

export default function handler(req, res) { return serial(() => capture(req, res)); }

async function capture(req, res) {
  const url = await publicUrl(String(req.query.url || '').trim());
  if (!url) return res.status(400).json({ error: 'Enter a public website address, for example example.com' });
  const width = Math.min(1920, Math.max(360, parseInt(req.query.width, 10) || 1440));
  let page; const t0 = Date.now(), ms = {};
  const mark = k => { ms[k] = Date.now() - t0; };
  try {
    const browser = await getBrowser();
    mark('launch');
    page = await browser.newPage();
    await page.setViewport({ width, height: 900 });
    // Block requests to private networks (redirects or page resources).
    await page.setRequestInterception(true);
    page.on('request', r => {
      let host = '';
      try { host = new URL(r.url()).hostname.replace(/^\[|\]$/g, ''); } catch {}
      if (/^(localhost|.*\.local|.*\.internal)$/i.test(host) || (net.isIP(host) && privateAddress(host))) r.abort(); else r.continue();
    });
    await page.goto(url.href, { waitUntil: 'networkidle2', timeout: 30_000 }).catch(e => { if (!/timeout/i.test(e.message)) throw e; });
    mark('load');
    // Walk the whole page once so lazy images and scroll reveals load. Each step waits until the page
    // settles, and the bottom is re-measured every time: content that appears late extends the walk.
    let y = 0, walkDone = false;
    for (let guard = 0; guard < 2000; guard++) {
      // Stop the walk early enough to answer inside the 300 s limit; the result is then marked as cut.
      if (Date.now() - t0 > WALK_MS) break;  // walkDone stays false: the answer is marked cut
      await scrollTo(page, y); await settle(page, 1200);
      const total = await pageHeight(page);
      if (y + page.viewport().height >= Math.min(MAX_HEIGHT, total)) {
        await new Promise(r => setTimeout(r, 400)); await settle(page, 1200);
        if (await pageHeight(page) === total) { walkDone = true; break; }
      }
      y += Math.floor(page.viewport().height * 0.8);
    }
    await scrollTo(page, 0); await settle(page, 2000); await new Promise(r => setTimeout(r, 200));
    mark('scroll');
    const full = await pageHeight(page);
    const height = Math.min(MAX_HEIGHT, full);
    // Capture the page in viewport-sized steps (fast: no relayout of the whole page per shot).
    // Fixed and sticky bars are shown once, in the first step, then hidden so they don't repeat.
    const STEP = 2000;
    await page.setViewport({ width, height: Math.min(STEP, height) });
    const grab = async (quality, y) => {
      await scrollTo(page, y); await settle(page, 1200);
      const h = Math.min(STEP, height - y);
      return page.screenshot({ type: 'jpeg', quality, clip: { x: 0, y, width, height: h }, captureBeyondViewport: false, encoding: 'base64' });  // clip is in page coordinates
    };
    // Pick the JPEG quality from the first step so the whole answer fits in one response.
    let quality = 80, first = await grab(quality, 0);
    const estimate = first.length * height / Math.min(STEP, height);
    if (estimate > MAX_BYTES * 0.9) { quality = Math.max(25, Math.floor(80 * MAX_BYTES / estimate * 0.6)); first = await grab(quality, 0); }
    mark('first');
    await page.evaluate(() => { for (const el of document.querySelectorAll('body *')) { const p = getComputedStyle(el).position; if (p === 'fixed' || p === 'sticky') el.style.setProperty('visibility', 'hidden', 'important'); } });
    const parts = [first];
    let done = Math.min(STEP, height);
    for (let y = STEP; y < height && Date.now() - t0 < BUDGET_MS; y += STEP) { parts.push(await grab(quality, y)); done = Math.min(y + STEP, height); }
    mark('parts');
    const bytes = parts.reduce((n, p) => n + p.length, 0);
    if (bytes > MAX_BYTES) return res.status(413).json({ error: 'This page is too long to send in one go. Use the LongShot app for it.' });
    res.setHeader('Cache-Control', 'no-store');
    res.status(200).json({ url: url.href, width, height: done, cut: full > done || !walkDone, ms, parts });
  } catch (e) {
    res.status(502).json({ error: 'Could not capture this website: ' + String(e.message || e).split('\n')[0].slice(0, 160), ms });
  } finally {
    if (page) await page.close().catch(() => {});
  }
}
