#!/usr/bin/env node
/**
 * Headless page-seam smoke test for the first-person walkthrough page.
 *
 * Usage: node scripts/verify-walkthrough.js /absolute/path/to/walkthrough.html
 *
 * The walkthrough page is a second offline entry: it loads the shared
 * `assets/campus-viewer.bundle.js` and the same `gzwpc.compressed.glb` as the
 * showcase page, starts at 1.6 m eye height inside the north gate facing the
 * campus axis, and returns to `index.html` in the same tab. Movement, baked
 * lighting and the HUD belong to later tickets and are not asserted here.
 *
 * Emits one JSON object on stdout (checks + metrics) and exits 1 if any check
 * fails. Chromium runs with --allow-file-access-from-files so a `file://` page
 * may read the sibling GLB; that flag is harness behaviour, not a page
 * requirement (the page states the limitation when it cannot load).
 */
'use strict';

const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');
const { chromiumLaunchArgs } = require('./chromium-launch.js');

const playwrightPath = process.env.PLAYWRIGHT_PATH || '/root/pw/node_modules/playwright';
let chromium;
try {
  ({ chromium } = require(playwrightPath));
} catch (err) {
  console.log(JSON.stringify({
    ok: false,
    checks: [{ name: 'runner', ok: false, detail: `cannot load Playwright from ${playwrightPath}: ${err.message}` }],
    metrics: {},
  }));
  process.exit(1);
}

const pageArg = process.argv.slice(2).find((arg) => !arg.startsWith('--'))
  || path.join(__dirname, '..', 'walkthrough.html');
const pagePath = path.resolve(pageArg);

const checks = [];
function check(name, ok, detail) {
  checks.push({ name, ok: !!ok, detail: String(detail == null ? '' : detail) });
}

function isLocalResourceUrl(rawUrl) {
  // Blob URLs are in-memory textures created by GLTFLoader from the embedded
  // GLB; they trigger no network access.
  if (/^(data|blob):/i.test(rawUrl)) return true;
  try {
    const parsed = new URL(rawUrl);
    return parsed.protocol === 'file:' && !parsed.hostname;
  } catch (err) {
    return false;
  }
}

function makeBucket() {
  return { page_errors: [], console_errors: [], external_requests: [], failed_requests: [], glb_requests: [] };
}

function attachDiagnostics(page, bucket) {
  page.on('pageerror', (err) => {
    bucket.page_errors.push(String((err && err.message) || err));
  });
  page.on('console', (msg) => {
    if (msg.type() === 'error') bucket.console_errors.push(msg.text());
  });
  page.on('request', (request) => {
    const url = request.url();
    if (!isLocalResourceUrl(url)) bucket.external_requests.push(url);
    if (/gzwpc\.compressed\.glb(\?|$)/.test(url)) bucket.glb_requests.push(url);
  });
  page.on('websocket', (ws) => {
    if (!isLocalResourceUrl(ws.url())) bucket.external_requests.push(ws.url());
  });
  page.on('requestfailed', (request) => {
    const failure = request.failure();
    bucket.failed_requests.push(`${request.url()} :: ${failure ? failure.errorText : 'failed'}`);
  });
}

async function runWalkthrough(browser, metrics) {
  const bucket = makeBucket();
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  page.setDefaultNavigationTimeout(60000);
  attachDiagnostics(page, bucket);

  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });
  check('walkthrough-load', true, 'file:// page loaded');

  let ready = false;
  try {
    await page.waitForFunction(
      () => document.getElementById('walk-view')?.dataset.walkReady === 'true',
      { timeout: 30000 },
    );
    ready = true;
  } catch (err) {
    ready = false;
  }

  const state = await page.evaluate(() => {
    const api = window.walkthroughApi;
    const stats = api && typeof api.getRuntimeStats === 'function' ? api.getRuntimeStats() : null;
    const view = document.getElementById('walk-view');
    const loading = document.getElementById('walk-loading');
    const back = document.querySelector('a[href="index.html"]');
    let config = null;
    try {
      config = JSON.parse(document.getElementById('walkthrough-config').textContent);
    } catch (err) {
      config = null;
    }
    return {
      ready: view?.dataset.walkReady === 'true',
      viewer_mode: view?.dataset.viewerMode || '',
      loading_done: !!loading?.classList.contains('done'),
      loading_text: (loading?.textContent || '').replace(/\s+/g, ' ').trim(),
      canvas: document.querySelectorAll('#walk-view canvas').length,
      stats,
      config,
      return_href: back ? back.getAttribute('href') : '',
      return_target: back ? (back.getAttribute('target') || '') : '',
      return_text: back ? (back.textContent || '').replace(/\s+/g, '').trim() : '',
      disclaimer: (document.body.innerText || '').includes('示意 · 非测绘'),
      resources: performance.getEntriesByType('resource').map((entry) => entry.name),
    };
  });
  metrics.state = state;
  metrics.walk = bucket;

  check(
    'walkthrough-webgl-ready',
    ready && state.canvas > 0 && state.loading_done && state.viewer_mode === 'walk',
    `ready=${state.ready}, canvas=${state.canvas}, loading-done=${state.loading_done}, mode=${state.viewer_mode || 'n/a'}`,
  );

  const stats = state.stats || {};
  const walk = stats.walk || {};
  const position = (stats.camera && stats.camera.position) || [];
  const ground = Number(state.config && state.config.groundY);
  const eye = Number(state.config && state.config.eyeHeight);
  const expectedY = ground + eye;
  check(
    'walkthrough-eye-height',
    stats.mode === 'walk'
      && Math.abs(Number(walk.eyeHeight) - 1.6) < 1e-9
      && position.length === 3
      && Math.abs(Number(position[1]) - expectedY) < 0.02,
    `mode=${stats.mode || 'n/a'}, eyeHeight=${walk.eyeHeight}, camera y=${position[1]}, expected ${expectedY.toFixed(2)} m`,
  );

  const spawn = (state.config && state.config.spawn) || {};
  check(
    'walkthrough-start-position',
    position.length === 3
      && Math.abs(Number(position[0]) - Number(spawn.x)) < 0.02
      && Math.abs(Number(position[2]) - Number(spawn.z)) < 0.02
      && stats.camera
      && stats.camera.target === null,
    `camera=(${position[0]}, ${position[1]}, ${position[2]}), spawn=(${spawn.x}, ${spawn.z}), orbit target=${stats.camera ? JSON.stringify(stats.camera.target) : 'n/a'}`,
  );

  const direction = (stats.camera && stats.camera.direction) || [];
  check(
    'walkthrough-facing-axis',
    direction.length === 3 && Number(direction[2]) > 0.98,
    `camera direction=(${direction.join(', ')}) should point down the +z campus axis`,
  );

  check(
    'walkthrough-glb-request',
    bucket.glb_requests.length === 1,
    bucket.glb_requests.length === 1
      ? `one local request: ${path.basename(bucket.glb_requests[0])}`
      : `${bucket.glb_requests.length} requests for the shared GLB`,
  );

  check(
    'walkthrough-no-external-requests',
    bucket.external_requests.length === 0,
    bucket.external_requests.length === 0
      ? 'only file:/data:/blob: requests'
      : bucket.external_requests.slice(0, 4).join(', '),
  );
  check(
    'walkthrough-no-failed-requests',
    bucket.failed_requests.length === 0,
    bucket.failed_requests.length === 0 ? '0 failed requests' : bucket.failed_requests.slice(0, 3).join(' | '),
  );
  check(
    'walkthrough-no-page-errors',
    bucket.page_errors.length === 0,
    bucket.page_errors.length === 0 ? '0 unhandled page errors' : bucket.page_errors.slice(0, 3).join(' | '),
  );
  check(
    'walkthrough-no-console-errors',
    bucket.console_errors.length === 0,
    bucket.console_errors.length === 0 ? '0 console errors' : bucket.console_errors.slice(0, 3).join(' | '),
  );

  check(
    'walkthrough-return-link',
    state.return_href === 'index.html' && state.return_target === '' && state.return_text.includes('返回展示页'),
    `href=${state.return_href || 'n/a'}, target=${state.return_target || 'same tab'}, text=${state.return_text || 'n/a'}`,
  );
  check(
    'walkthrough-disclaimer',
    state.disclaimer,
    state.disclaimer ? '示意 · 非测绘 kept on the page' : 'missing 示意 · 非测绘 statement',
  );

  await context.close();
  return bucket;
}

async function runFallback(browser, metrics) {
  const bucket = makeBucket();
  const context = await browser.newContext({
    viewport: { width: 1280, height: 900 },
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  page.setDefaultNavigationTimeout(60000);
  attachDiagnostics(page, bucket);

  await page.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (type, ...args) {
      if (typeof type === 'string' && type.toLowerCase().includes('webgl')) return null;
      return original.call(this, type, ...args);
    };
  });

  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });

  let message = '';
  let done = false;
  try {
    await page.waitForFunction(() => {
      const el = document.getElementById('walk-loading');
      return !!el && /失败|未载入|WebGL/.test(el.textContent || '');
    }, { timeout: 15000 });
  } catch (err) {
    // Keep the last readable message below.
  }
  const fallback = await page.evaluate(() => ({
    message: (document.getElementById('walk-loading')?.textContent || '').replace(/\s+/g, ' ').trim(),
    done: !!document.getElementById('walk-loading')?.classList.contains('done'),
    canvas: document.querySelectorAll('#walk-view canvas').length,
  }));
  message = fallback.message;
  done = fallback.done;
  metrics.fallback = fallback;

  check(
    'walkthrough-fallback-message',
    !done && /WebGL/i.test(message) && fallback.canvas === 0,
    message || 'no failure message',
  );
  check(
    'walkthrough-fallback-no-page-errors',
    bucket.page_errors.length === 0,
    bucket.page_errors.length === 0 ? '0 unhandled page errors' : bucket.page_errors.slice(0, 3).join(' | '),
  );

  await context.close();
  return bucket;
}

async function main() {
  const metrics = {
    page_path: pagePath,
    page_bytes: fs.existsSync(pagePath) ? fs.statSync(pagePath).size : 0,
  };
  if (!fs.existsSync(pagePath)) {
    check('load', false, `page not found: ${pagePath}`);
    return metrics;
  }

  let browser;
  try {
    browser = await chromium.launch({
      headless: true,
      // A file:// page may only read its sibling GLB with this flag; the page
      // itself stays offline either way.
      args: chromiumLaunchArgs(['--allow-file-access-from-files']),
    });
    await runWalkthrough(browser, metrics);
    await runFallback(browser, metrics);
  } catch (err) {
    check('runner', false, String((err && err.stack) || err));
  } finally {
    if (browser) await browser.close().catch(() => {});
  }
  return metrics;
}

main()
  .then((metrics) => {
    const ok = checks.length > 0 && checks.every((item) => item.ok);
    console.log(JSON.stringify({ ok, checks, metrics }));
    process.exit(ok ? 0 : 1);
  })
  .catch((err) => {
    console.log(JSON.stringify({
      ok: false,
      checks: [{ name: 'runner', ok: false, detail: String((err && err.message) || err) }],
      metrics: {},
    }));
    process.exit(1);
  });
