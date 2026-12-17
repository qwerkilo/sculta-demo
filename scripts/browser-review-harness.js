'use strict';
/**
 * Shared real-browser harness for the showcase and walkthrough review passes.
 *
 * Owns the Playwright load, context/page setup, console/network diagnostics,
 * the runtime rAF probe, idle and load timing measurement, canvas/touch
 * helpers, screenshot capture and path/URL normalisation.
 *
 * The headless walkthrough smoke (`verify-walkthrough.js`) imports the same
 * `createBucket`, `attachDiagnostics` and `openPage` helpers, so both runners
 * open pages, install the runtime probe and count requests the same way.
 *
 * It deliberately knows nothing about check names, report shapes or
 * thresholds: those stay with the scenario modules
 * (`browser-review-showcase.js`, `browser-review-walkthrough.js`) and the CLI
 * (`browser-review.js`).
 */

const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..');

/**
 * Load Playwright's Chromium driver. Defaults to the legacy Linux path; the
 * caller passes PLAYWRIGHT_PATH (or opts.playwrightPath) to override.
 */
function loadChromium(playwrightPath) {
  const target = playwrightPath || process.env.PLAYWRIGHT_PATH || '/root/pw/node_modules/playwright';
  return require(target).chromium;
}

// Committed evidence must not leak machine-specific absolute paths.
function reportPath(target) {
  const rel = path.relative(ROOT, target);
  if (rel && !rel.startsWith('..') && !path.isAbsolute(rel)) {
    return rel.split(path.sep).join('/');
  }
  return path.basename(target) || target;
}

function reportUrl(rawUrl) {
  try {
    const parsed = new URL(rawUrl);
    if (parsed.protocol === 'file:' && !parsed.hostname) {
      return reportPath(decodeURIComponent(parsed.pathname));
    }
  } catch (err) {
    // Not a URL; keep the caller's string.
  }
  return rawUrl;
}

function localUrl(rawUrl) {
  if (/^(data|blob):/i.test(rawUrl)) return true;
  try {
    const parsed = new URL(rawUrl);
    return parsed.protocol === 'file:' && !parsed.hostname;
  } catch (err) {
    return false;
  }
}

/**
 * A diagnostics bucket. The base arrays cover errors and network; `extraKeys`
 * adds empty arrays for scenario-specific request counters (the walkthrough
 * smoke counts the baked GLB and the collision manifest).
 */
function createBucket(extraKeys = []) {
  const bucket = { page_errors: [], console_errors: [], external_requests: [], failed_requests: [] };
  for (const key of extraKeys) bucket[key] = [];
  return bucket;
}

/**
 * Attach console/pageerror/network diagnostics to a page. `onRequest(url)` is
 * called for every request so a scenario can count specific local files
 * (for example the baked GLB or the collision manifest).
 */
function attachDiagnostics(page, bucket, onRequest) {
  page.on('pageerror', (err) => bucket.page_errors.push(String((err && err.message) || err)));
  page.on('console', (msg) => {
    if (msg.type() === 'error') bucket.console_errors.push(msg.text());
  });
  page.on('request', (request) => {
    const url = request.url();
    if (!localUrl(url)) bucket.external_requests.push(url);
    if (onRequest) onRequest(url);
  });
  page.on('websocket', (ws) => {
    if (!localUrl(ws.url())) bucket.external_requests.push(ws.url());
  });
  page.on('requestfailed', (request) => {
    const failure = request.failure();
    bucket.failed_requests.push(`${request.url()} :: ${failure ? failure.errorText : 'failed'}`);
  });
}

function installRuntimeProbe() {
  const probe = { rafScheduled: 0, rafFired: 0, offscreenBinds: 0 };
  Object.defineProperty(window, '__runtimeProbe', { value: probe, configurable: true });
  const raf = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = (cb) => {
    probe.rafScheduled += 1;
    return raf((ts) => {
      probe.rafFired += 1;
      return cb(ts);
    });
  };
  const wrapBindFramebuffer = (proto) => {
    if (!proto || typeof proto.bindFramebuffer !== 'function') return;
    const orig = proto.bindFramebuffer;
    proto.bindFramebuffer = function (target, framebuffer) {
      if (framebuffer) probe.offscreenBinds += 1;
      return orig.apply(this, arguments);
    };
  };
  wrapBindFramebuffer(window.WebGL2RenderingContext && window.WebGL2RenderingContext.prototype);
  wrapBindFramebuffer(window.WebGLRenderingContext && window.WebGLRenderingContext.prototype);
}

async function runtimeSnapshot(page) {
  return page.evaluate(() => {
    const probe = window.__runtimeProbe || null;
    const viewer = window.viewerApi || window.walkthroughApi;
    const container = document.getElementById('viewer3d');
    const canvas = container ? container.querySelector('canvas') : null;
    return {
      rafScheduled: probe ? probe.rafScheduled : null,
      rafFired: probe ? probe.rafFired : null,
      offscreenBinds: probe ? probe.offscreenBinds : null,
      stats: viewer && typeof viewer.getRuntimeStats === 'function' ? viewer.getRuntimeStats() : null,
      dataset: container ? { ...container.dataset } : null,
      canvas: canvas ? {
        width: canvas.width,
        height: canvas.height,
        clientWidth: canvas.clientWidth,
        clientHeight: canvas.clientHeight,
      } : null,
    };
  });
}

async function waitUntilIdle(page, timeout = 30000) {
  const deadline = Date.now() + timeout;
  let lastFired = null;
  let stable = 0;
  let snap = await runtimeSnapshot(page);
  while (Date.now() < deadline) {
    const quiet = snap.rafScheduled === snap.rafFired && snap.rafFired === lastFired;
    if (quiet) {
      stable += 1;
      if (stable >= 2) return snap;
    } else {
      stable = 0;
    }
    lastFired = snap.rafFired;
    await page.waitForTimeout(500);
    snap = await runtimeSnapshot(page);
  }
  return snap;
}

async function measureIdle(page, { settle = false, windowMs = 800 } = {}) {
  if (settle) await waitUntilIdle(page);
  const start = await runtimeSnapshot(page);
  await page.waitForTimeout(windowMs);
  const end = await runtimeSnapshot(page);
  const delta = (a, b) => (typeof a === 'number' && typeof b === 'number' ? b - a : null);
  const scheduled = delta(start.rafScheduled, end.rafScheduled);
  const fired = delta(start.rafFired, end.rafFired);
  const frames = start.stats && end.stats
    ? end.stats.framesRendered - start.stats.framesRendered
    : null;
  const fps = frames == null ? null : Number((frames / (windowMs / 1000)).toFixed(2));
  return { start, end, scheduled, fired, frames, fps, windowMs };
}

async function collectLoadTiming(page, viewerReadyMs) {
  const timing = await page.evaluate(() => {
    const nav = performance.getEntriesByType('navigation')[0] || null;
    const paints = performance.getEntriesByType('paint') || [];
    const firstPaint = paints.find((entry) => entry.name === 'first-paint');
    const firstContentful = paints.find((entry) => entry.name === 'first-contentful-paint');
    return {
      dom_content_loaded_ms: nav ? Math.round(nav.domContentLoadedEventEnd) : null,
      load_event_ms: nav ? Math.round(nav.loadEventEnd) : null,
      response_end_ms: nav ? Math.round(nav.responseEnd) : null,
      first_paint_ms: firstPaint ? Math.round(firstPaint.startTime) : null,
      first_contentful_paint_ms: firstContentful ? Math.round(firstContentful.startTime) : null,
    };
  });
  return {
    ...timing,
    viewer_ready_ms: viewerReadyMs == null ? null : Math.round(viewerReadyMs),
  };
}

/**
 * Canvas hit-testing helpers. The stage/canvas selectors are parameters so the
 * same mechanics serve any page.
 */
async function canvasPoints(page, mode, stageSelector = '#stage') {
  return page.evaluate(({ selector, m }) => {
    const stageEl = document.querySelector(selector);
    if (!stageEl) return null;
    const rect = stageEl.getBoundingClientRect();
    const pointAt = ([fx, fy]) => ({ x: rect.left + rect.width * fx, y: rect.top + rect.height * fy });
    const isCanvas = (p) => {
      const el = document.elementFromPoint(p.x, p.y);
      return !!el && el.tagName === 'CANVAS';
    };
    if (m === 'drag') {
      const candidates = [
        [0.18, 0.25], [0.82, 0.25], [0.18, 0.78], [0.82, 0.78],
        [0.5, 0.25], [0.5, 0.75], [0.18, 0.22], [0.82, 0.22],
      ];
      for (const frac of candidates) {
        const point = pointAt(frac);
        if (isCanvas(point)) return [point];
      }
      return null;
    }
    if (m === 'pinch') {
      const candidates = [
        [0.22, 0.25], [0.78, 0.25], [0.22, 0.75], [0.78, 0.75],
        [0.5, 0.25], [0.5, 0.75], [0.3, 0.5], [0.7, 0.5],
      ].map(pointAt);
      for (let i = 0; i < candidates.length; i += 1) {
        for (let j = i + 1; j < candidates.length; j += 1) {
          const a = candidates[i];
          const b = candidates[j];
          if (Math.hypot(a.x - b.x, a.y - b.y) > 60 && isCanvas(a) && isCanvas(b)) return [a, b];
        }
      }
    }
    return null;
  }, { selector: stageSelector, m: mode });
}

async function findCanvasDragPoint(page, stageSelector = '#stage') {
  const points = await canvasPoints(page, 'drag', stageSelector);
  if (points && points[0]) return points[0];
  return page.evaluate((selector) => {
    const stageEl = document.querySelector(selector);
    if (!stageEl) return null;
    const rect = stageEl.getBoundingClientRect();
    return { x: rect.left + rect.width * 0.18, y: rect.top + rect.height * 0.22 };
  }, stageSelector);
}

function cameraMetrics(stats) {
  if (!stats || !stats.camera || !Array.isArray(stats.camera.position)) return null;
  const pos = stats.camera.position;
  const target = stats.camera.target || [0, 0, 0];
  const positionDelta = (a, b) => (a && b ? Math.hypot(
    b.position[0] - a.position[0],
    b.position[1] - a.position[1],
    b.position[2] - a.position[2],
  ) : null);
  const distance = (cam) => Math.hypot(
    cam.position[0] - (cam.target ? cam.target[0] : target[0]),
    cam.position[1] - (cam.target ? cam.target[1] : target[1]),
    cam.position[2] - (cam.target ? cam.target[2] : target[2]),
  );
  return { camera: stats.camera, distance: distance(stats.camera), positionDelta };
}

/** Synthetic CDP touch drag/pinch over the viewer canvas. */
async function touchGesture(page, kind, { stageSelector = '#stage', canvasSelector = '#viewer3d canvas' } = {}) {
  await page.locator(canvasSelector).scrollIntoViewIfNeeded().catch(() => {});
  await page.waitForTimeout(150);
  const points = await canvasPoints(page, kind, stageSelector);
  if (!points) return { ok: false, kind, reason: 'no canvas touch points' };
  const cdp = await page.context().newCDPSession(page);
  const before = await runtimeSnapshot(page);
  const startedAt = Date.now();
  const pt = (p, id) => ({ x: Math.round(p.x), y: Math.round(p.y), id, radiusX: 4, radiusY: 4, force: 1 });
  try {
    if (kind === 'drag') {
      const [p] = points;
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [pt(p, 1)] });
      for (let step = 1; step <= 10; step += 1) {
        await cdp.send('Input.dispatchTouchEvent', {
          type: 'touchMove',
          touchPoints: [pt({ x: p.x + step * 9, y: p.y + step * 3 }, 1)],
        });
        await page.waitForTimeout(16);
      }
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    } else {
      const [a, b] = points;
      const dx = a.x - b.x;
      const dy = a.y - b.y;
      const len = Math.hypot(dx, dy) || 1;
      const ux = dx / len;
      const uy = dy / len;
      const endA = { x: a.x + ux * 42, y: a.y + uy * 42 };
      const endB = { x: b.x - ux * 42, y: b.y - uy * 42 };
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [pt(a, 1), pt(b, 2)] });
      for (let step = 1; step <= 8; step += 1) {
        const t = step / 8;
        await cdp.send('Input.dispatchTouchEvent', {
          type: 'touchMove',
          touchPoints: [
            pt({ x: a.x + (endA.x - a.x) * t, y: a.y + (endA.y - a.y) * t }, 1),
            pt({ x: b.x + (endB.x - b.x) * t, y: b.y + (endB.y - b.y) * t }, 2),
          ],
        });
        await page.waitForTimeout(16);
      }
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    }
  } finally {
    await cdp.detach().catch(() => {});
  }
  await page.waitForTimeout(250);
  const after = await waitUntilIdle(page, 3000).catch(() => runtimeSnapshot(page));
  const elapsedMs = Math.max(1, Date.now() - startedAt);
  const beforeCam = cameraMetrics(before.stats);
  const afterCam = cameraMetrics(after.stats);
  const framesDelta = before.stats && after.stats
    ? after.stats.framesRendered - before.stats.framesRendered
    : null;
  const positionDelta = beforeCam && afterCam
    ? beforeCam.positionDelta(beforeCam.camera, afterCam.camera)
    : null;
  const distanceDelta = beforeCam && afterCam ? afterCam.distance - beforeCam.distance : null;
  return {
    ok: true,
    kind,
    points: points.map((p) => ({ x: Math.round(p.x), y: Math.round(p.y) })),
    elapsed_ms: elapsedMs,
    frames_rendered_delta: framesDelta,
    camera_position_delta: positionDelta == null ? null : Number(positionDelta.toFixed(3)),
    camera_distance_before: beforeCam ? Number(beforeCam.distance.toFixed(3)) : null,
    camera_distance_after: afterCam ? Number(afterCam.distance.toFixed(3)) : null,
    camera_distance_delta: distanceDelta == null ? null : Number(distanceDelta.toFixed(3)),
    before_camera: beforeCam ? beforeCam.camera : null,
    after_camera: afterCam ? afterCam.camera : null,
  };
}

/**
 * Create a context/page with diagnostics, the runtime probe and any init
 * scripts, then navigate to `url` (waitUntil load). Readiness and settling are
 * the scenario's business.
 */
async function openPage(browser, {
  url,
  contextOptions = {},
  initScripts = [],
  bucket = createBucket(),
  onRequest = null,
}) {
  const context = await browser.newContext(contextOptions);
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  page.setDefaultNavigationTimeout(60000);
  attachDiagnostics(page, bucket, onRequest);
  await page.addInitScript(installRuntimeProbe);
  for (const script of initScripts) await page.addInitScript(script);
  await page.goto(url, { waitUntil: 'load', timeout: 60000 });
  return { context, page, bucket };
}

/** Screenshot a page or locator to `file`; returns the written byte size. */
async function capture(target, file, { fullPage = false } = {}) {
  await target.screenshot({ path: file, fullPage });
  return fs.existsSync(file) ? fs.statSync(file).size : 0;
}

module.exports = {
  ROOT,
  loadChromium,
  reportPath,
  reportUrl,
  createBucket,
  attachDiagnostics,
  installRuntimeProbe,
  runtimeSnapshot,
  waitUntilIdle,
  measureIdle,
  collectLoadTiming,
  canvasPoints,
  findCanvasDragPoint,
  cameraMetrics,
  touchGesture,
  openPage,
  capture,
};
