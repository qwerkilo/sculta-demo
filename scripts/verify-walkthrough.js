#!/usr/bin/env node
/**
 * Headless page-seam smoke test for the first-person walkthrough page.
 *
 * Usage: node scripts/verify-walkthrough.js /absolute/path/to/walkthrough.html
 *
 * The walkthrough page is a second offline entry: it loads the shared
 * `assets/campus-viewer.bundle.js`, the baked `gzwpc-walk.compressed.glb` and
 * the build-time `walkthrough-collision.json`, starts at 1.6 m eye height inside
 * the north gate facing the campus axis, walks with WASD and mouse look (fixed
 * left joystick + right-half drag on touch), stops at the manifest's
 * buildings/walls/tree canopies, resets to the north gate, cycles the three
 * lighting presets (day/dusk/night) without reloading the GLB, and returns to
 * `index.html` in the same tab. The HUD hotspots belong to ticket 04.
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
  return {
    page_errors: [], console_errors: [], external_requests: [], failed_requests: [],
    glb_requests: [], manifest_requests: [],
  };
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
    if (/gzwpc-walk\.compressed\.glb(\?|$)/.test(url)) bucket.glb_requests.push(url);
    if (/walkthrough-collision\.json(\?|$)/.test(url)) bucket.manifest_requests.push(url);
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
      lighting_button: !!document.getElementById('walk-lighting'),
      lighting_label: (document.getElementById('walk-lighting-name')?.textContent || '').trim(),
      lighting_dataset: view?.dataset.lightingPreset || '',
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
  check(
    'walkthrough-lighting-button',
    state.lighting_button && state.lighting_label === '白天' && state.lighting_dataset === 'day',
    `button=${state.lighting_button}, label=${state.lighting_label || 'n/a'}, preset=${state.lighting_dataset || 'n/a'}`,
  );

  await context.close();
  return bucket;
}

async function openWalkPage(browser, options = {}) {
  const viewport = options.viewport || { width: 1440, height: 900 };
  const touch = !!options.touch;
  const bucket = makeBucket();
  const context = await browser.newContext({
    viewport,
    deviceScaleFactor: 1,
    hasTouch: touch,
    isMobile: touch,
  });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  page.setDefaultNavigationTimeout(60000);
  attachDiagnostics(page, bucket);
  await page.goto(pathToFileURL(pagePath).href + (options.query || ''), { waitUntil: 'load', timeout: 60000 });
  try {
    await page.waitForFunction(
      () => document.getElementById('walk-view')?.dataset.walkReady === 'true',
      { timeout: 30000 },
    );
  } catch (err) {
    // The caller reports readiness through the runtime stats.
  }
  return { context, page, bucket };
}

function readWalk(page) {
  return page.evaluate(() => {
    const api = window.walkthroughApi;
    const stats = api && typeof api.getRuntimeStats === 'function' ? api.getRuntimeStats() : null;
    return { stats, walk: (stats && stats.walk) || {}, camera: (stats && stats.camera) || {} };
  });
}

// Yaw is reported in (-180, 180], so a look across north wraps sign.
function headingDelta(after, before) {
  let delta = (Number(after) - Number(before)) % 360;
  if (delta > 180) delta -= 360;
  if (delta < -180) delta += 360;
  return Math.abs(delta);
}

function planDistance(a, b) {
  if (!a || !b) return null;
  return Math.hypot(Number(a[0]) - Number(b[0]), Number(b[2]) - Number(a[2]));
}

async function runWalkBehaviour(browser, metrics) {
  // Ticket 02: desktop WASD + mouse look, capsule collision against the
  // build-time AABB manifest, and the north-gate reset.
  const desktop = await openWalkPage(browser);
  try {
    const start = await readWalk(desktop.page);
    const collision = start.walk.collision || {};
    check(
      'walkthrough-collision-manifest',
      desktop.bucket.manifest_requests.length === 1
        && collision.available === true
        && Number(collision.boxes) > 190,
      `${desktop.bucket.manifest_requests.length} manifest request(s), available=${collision.available}, `
        + `boxes=${collision.boxes}, source=${collision.source || 'n/a'}`,
    );

    await desktop.page.keyboard.down('KeyW');
    await desktop.page.waitForTimeout(800);
    await desktop.page.keyboard.up('KeyW');
    const afterForward = await readWalk(desktop.page);
    const forwardZ = Number(afterForward.camera.position && afterForward.camera.position[2]);
    const startZ = Number(start.camera.position && start.camera.position[2]);
    const eyeY = Number(afterForward.camera.position && afterForward.camera.position[1]);
    const ground = Number(start.walk.groundY);
    check(
      'walkthrough-keyboard-forward',
      Number.isFinite(forwardZ) && forwardZ - startZ > 1.0
        && Math.abs(eyeY - (ground + 1.6)) < 0.02,
      `W for 800 ms: z ${startZ.toFixed(2)} -> ${forwardZ.toFixed(2)} (delta ${(forwardZ - startZ).toFixed(2)} m), `
        + `camera y ${eyeY.toFixed(2)} m`,
    );

    const beforeStrafe = (await readWalk(desktop.page)).camera.position;
    await desktop.page.keyboard.down('KeyD');
    await desktop.page.waitForTimeout(600);
    await desktop.page.keyboard.up('KeyD');
    const afterStrafe = (await readWalk(desktop.page)).camera.position;
    const strafeX = Math.abs(Number(afterStrafe[0]) - Number(beforeStrafe[0]));
    check(
      'walkthrough-keyboard-strafe',
      Number.isFinite(strafeX) && strafeX > 0.6,
      `D for 600 ms: x ${Number(beforeStrafe[0]).toFixed(2)} -> ${Number(afterStrafe[0]).toFixed(2)} `
        + `(delta ${strafeX.toFixed(2)} m)`,
    );

    const box = await desktop.page.locator('#walk-view canvas').boundingBox();
    const beforeLook = await readWalk(desktop.page);
    if (box) {
      await desktop.page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await desktop.page.mouse.down();
      await desktop.page.mouse.move(box.x + box.width / 2 + 220, box.y + box.height / 2 + 40, { steps: 12 });
      await desktop.page.mouse.up();
      await desktop.page.waitForTimeout(120);
    }
    const afterLook = await readWalk(desktop.page);
    const yawDelta = headingDelta(afterLook.walk.headingDeg, beforeLook.walk.headingDeg);
    const lookDrift = planDistance(beforeLook.camera.position, afterLook.camera.position);
    check(
      'walkthrough-mouse-look',
      yawDelta > 10 && lookDrift !== null && lookDrift < 0.05,
      `drag look: yaw ${Number(beforeLook.walk.headingDeg).toFixed(1)} -> `
        + `${Number(afterLook.walk.headingDeg).toFixed(1)} deg (delta ${yawDelta.toFixed(1)}), `
        + `plan drift ${lookDrift === null ? 'n/a' : lookDrift.toFixed(3)} m`,
    );

    await desktop.page.click('#walk-reset').catch(() => {});
    await desktop.page.waitForTimeout(150);
    const afterReset = await readWalk(desktop.page);
    const spawn = afterReset.walk.spawn || [];
    const resetX = Number(afterReset.camera.position[0]);
    const resetZ = Number(afterReset.camera.position[2]);
    check(
      'walkthrough-reset-north-gate',
      Math.abs(resetX - Number(spawn[0])) < 0.02
        && Math.abs(resetZ - Number(spawn[1])) < 0.02
        && Math.abs(Number(afterReset.walk.headingDeg) - 180) < 0.5,
      `reset: (${resetX.toFixed(1)}, ${resetZ.toFixed(1)}) vs gate spawn `
        + `(${Number(spawn[0]).toFixed(1)}, ${Number(spawn[1]).toFixed(1)}), yaw ${Number(afterReset.walk.headingDeg).toFixed(1)} deg`,
    );
  } finally {
    metrics.walk_desktop = desktop.bucket;
    await desktop.context.close();
  }

  // Deterministic collision probe: start 6 m in front of the hall and walk
  // straight at it. The capsule must stop outside the building's AABB.
  const probe = await openWalkPage(browser, { query: '?spawn=104,-190&yaw=0' });
  try {
    const before = await readWalk(probe.page);
    await probe.page.keyboard.down('KeyW');
    await probe.page.waitForTimeout(3000);
    await probe.page.keyboard.up('KeyW');
    const after = await readWalk(probe.page);
    const z = Number(after.camera.position[2]);
    const blocked = Number((after.walk.collision || {}).blocked);
    const stillInside = await probe.page.evaluate(() => {
      const stats = window.walkthroughApi.getRuntimeStats();
      return stats.walk.collision.inside;
    });
    check(
      'walkthrough-collision-blocks',
      Number.isFinite(z) && z > -196.15 && z < -195.0 && blocked > 0 && stillInside === 0,
      `walk into hall_body from (104, -190): z ${Number(before.camera.position[2]).toFixed(2)} -> ${z.toFixed(2)} `
        + `(wall at -196.40), blocked ${blocked} contact(s), inside=${stillInside}`,
    );
    metrics.walk_collision = probe.bucket;
  } finally {
    await probe.context.close();
  }

  // Mobile: fixed left joystick walks, right-half drag looks.
  const mobile = await openWalkPage(browser, {
    viewport: { width: 390, height: 844 },
    touch: true,
  });
  try {
    const before = await readWalk(mobile.page);
    await mobile.page.evaluate(() => {
      const canvas = document.querySelector('#walk-view canvas');
      const rect = canvas.getBoundingClientRect();
      const event = (type, x, y) => new PointerEvent(type, {
        bubbles: true,
        cancelable: true,
        pointerId: 11,
        pointerType: 'touch',
        isPrimary: true,
        buttons: type === 'pointerup' ? 0 : 1,
        clientX: x,
        clientY: y,
      });
      // The joystick is fixed 92 px from the left and bottom edges; push it
      // straight up from its centre so the walk is forward (+z at yaw 180).
      const x = rect.left + 144;
      const y = rect.top + rect.height - 144;
      canvas.dispatchEvent(event('pointerdown', x, y));
      window.dispatchEvent(event('pointermove', x, y - 70));
    });
    await mobile.page.waitForTimeout(900);
    const moved = await readWalk(mobile.page);
    await mobile.page.evaluate(() => {
      window.dispatchEvent(new PointerEvent('pointerup', {
        bubbles: true, cancelable: true, pointerId: 11, pointerType: 'touch', isPrimary: true,
        buttons: 0, clientX: 70, clientY: 0,
      }));
    });
    const walked = Number(moved.camera.position[2]) - Number(before.camera.position[2]);
    const joystick = (moved.walk.input || {}).joystick || {};
    check(
      'walkthrough-mobile-joystick',
      Number.isFinite(walked) && walked > 1.0 && joystick.active === true
        && Number(joystick.y) > 0.9,
      `left joystick 900 ms: z delta ${walked.toFixed(2)} m forward, `
        + `joystick=${joystick.active ? 'active' : 'idle'} (${Number(joystick.x || 0).toFixed(2)}, ${Number(joystick.y || 0).toFixed(2)})`,
    );

    const beforeLook = await readWalk(mobile.page);
    await mobile.page.evaluate(() => {
      const canvas = document.querySelector('#walk-view canvas');
      const rect = canvas.getBoundingClientRect();
      const event = (type, x, y) => new PointerEvent(type, {
        bubbles: true,
        cancelable: true,
        pointerId: 12,
        pointerType: 'touch',
        isPrimary: true,
        buttons: 1,
        clientX: x,
        clientY: y,
      });
      const x = rect.left + rect.width * 0.75;
      const y = rect.top + rect.height * 0.5;
      canvas.dispatchEvent(event('pointerdown', x, y));
      window.dispatchEvent(event('pointermove', x - 140, y));
      window.dispatchEvent(event('pointerup', x - 140, y));
    });
    await mobile.page.waitForTimeout(120);
    const afterLook = await readWalk(mobile.page);
    const yawDelta = headingDelta(afterLook.walk.headingDeg, beforeLook.walk.headingDeg);
    check(
      'walkthrough-mobile-look',
      yawDelta > 10,
      `right-half drag: yaw ${Number(beforeLook.walk.headingDeg).toFixed(1)} -> `
        + `${Number(afterLook.walk.headingDeg).toFixed(1)} deg (delta ${yawDelta.toFixed(1)})`,
    );

    const problems = [];
    if (mobile.bucket.page_errors.length) problems.push('page_errors');
    if (mobile.bucket.console_errors.length) problems.push('console_errors');
    if (mobile.bucket.external_requests.length) problems.push('external_requests');
    if (mobile.bucket.manifest_requests.length !== 1) problems.push('manifest requests');
    check(
      'walkthrough-mobile-offline',
      problems.length === 0,
      problems.length === 0
        ? 'mobile context: one local manifest request, no external requests or errors'
        : problems.join(', '),
    );
    metrics.walk_mobile = mobile.bucket;
  } finally {
    await mobile.context.close();
  }
}

async function runLighting(browser, metrics) {
  // Ticket 03: the page button cycles day/dusk/night. Switching a preset only
  // changes light colours, intensities and exposure; the GLB is loaded once and
  // must not be re-requested.
  const opened = await openWalkPage(browser);
  try {
    const read = () => opened.page.evaluate(() => {
      const api = window.walkthroughApi;
      const stats = api && typeof api.getRuntimeStats === 'function' ? api.getRuntimeStats() : null;
      const lighting = (stats && stats.lighting) || null;
      return {
        lighting,
        preset: (lighting && lighting.preset) || '',
        dataset: document.getElementById('walk-view')?.dataset.lightingPreset || '',
        label: (document.getElementById('walk-lighting-name')?.textContent || '').trim(),
        frames: (stats && stats.framesRendered) || 0,
      };
    });

    const samples = [await read()];
    for (let i = 0; i < 3; i += 1) {
      await opened.page.click('#walk-lighting');
      await opened.page.waitForTimeout(120);
      samples.push(await read());
    }

    const cycle = samples.slice(0, 4).map((item) => item.preset);
    const order = samples[0].lighting && Array.isArray(samples[0].lighting.order)
      ? samples[0].lighting.order
      : ['day', 'dusk', 'night'];
    const expected = [order[0], order[1], order[2], order[0]];
    check(
      'walkthrough-lighting-cycle',
      cycle.join(',') === expected.join(',')
        && samples.slice(0, 3).every((item) => item.dataset === item.preset),
      `cycle ${cycle.join(' -> ')} (expected ${expected.join(' -> ')}), dataset follows preset`,
    );

    const distinct = samples.slice(0, 3);
    const exposures = distinct.map((item) => Number(item.lighting && item.lighting.exposure));
    const keyIntensity = distinct.map((item) => Number(item.lighting && item.lighting.presets[item.preset].keyIntensity));
    const hemiIntensity = distinct.map((item) => Number(item.lighting && item.lighting.presets[item.preset].hemiIntensity));
    const labels = distinct.map((item) => item.label);
    const distinctExposure = new Set(exposures.map((value) => value.toFixed(3))).size;
    const distinctKey = new Set(keyIntensity.map((value) => value.toFixed(3))).size;
    const allLit = exposures.every((value) => Number.isFinite(value) && value > 0.5)
      && keyIntensity.every((value) => Number.isFinite(value) && value > 0.3);
    check(
      'walkthrough-lighting-distinct',
      distinctExposure === 3 && distinctKey === 3 && allLit
        && labels.join(',') === '白天,黄昏,夜晚',
      `exposure ${exposures.map((v) => v.toFixed(2)).join('/')}, key ${keyIntensity.map((v) => v.toFixed(2)).join('/')}, `
        + `hemi ${hemiIntensity.map((v) => v.toFixed(2)).join('/')}, labels ${labels.join('/')}`,
    );

    check(
      'walkthrough-lighting-no-reload',
      opened.bucket.glb_requests.length === 1 && opened.bucket.external_requests.length === 0,
      `${opened.bucket.glb_requests.length} GLB request(s), ${opened.bucket.external_requests.length} external request(s) across 3 switches`,
    );
    check(
      'walkthrough-lighting-renders',
      samples[samples.length - 1].frames >= samples[0].frames,
      `frames ${samples[0].frames} -> ${samples[samples.length - 1].frames} across preset switches`,
    );
    metrics.walk_lighting = opened.bucket;
  } finally {
    await opened.context.close();
  }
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
    await runWalkBehaviour(browser, metrics);
    await runLighting(browser, metrics);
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
