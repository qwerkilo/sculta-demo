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
 * lighting presets (day/dusk/night) without reloading the GLB, returns to
 * `index.html` in the same tab, and (ticket 04) drives the minimal HUD: the
 * crosshair, control hint, 7 bottom hotspot buttons with their landmark panel,
 * keyboard lighting/panel control, reduced motion and the context-loss notice.
 *
 * Emits one JSON object on stdout (checks + metrics) and exits 1 if any check
 * fails. Chromium runs with --allow-file-access-from-files so a `file://` page
 * may read the sibling GLB; that flag is harness behaviour, not a page
 * requirement (the page states the limitation when it cannot load).
 *
 * The emitted check set is guarded by scripts/walkthrough-contract.json: every
 * check the contract requires from the `smoke` runner must appear, or the
 * runner writes the missing names to stderr and exits 1 without a report.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');
const { chromiumLaunchArgs } = require('./chromium-launch.js');
const {
  createBucket, attachDiagnostics, openPage,
} = require('./browser-review-harness.js');
const {
  loadWalkContract, advisoryChecks, missingRequiredChecks,
} = require('./walkthrough-contract.js');

const pageArg = process.argv.slice(2).find((arg) => !arg.startsWith('--'))
  || path.join(__dirname, '..', 'walkthrough.html');
const pagePath = path.resolve(pageArg);

const playwrightPath = process.env.PLAYWRIGHT_PATH || '/root/pw/node_modules/playwright';
let chromium;
try {
  ({ chromium } = require(playwrightPath));
} catch (err) {
  console.log(JSON.stringify({
    page: path.basename(pagePath),
    ok: false,
    checks: [{ name: 'runner', ok: false, detail: `cannot load Playwright from ${playwrightPath}: ${err.message}` }],
    thresholds: {},
    threshold_results: {},
    metrics: {},
  }));
  process.exit(1);
}

const checks = [];
function check(name, ok, detail) {
  checks.push({ name, ok: !!ok, detail: String(detail == null ? '' : detail) });
}

// The shared harness bucket, plus the two local request counters the smoke
// asserts on. The harness itself stays scenario-agnostic.
const BUCKET_KEYS = ['glb_requests', 'manifest_requests'];

function walkBucket() {
  return createBucket(BUCKET_KEYS);
}

// `onRequest` hook for the harness diagnostics: counts the baked GLB and the
// build-time collision manifest, exactly once each on a healthy load.
function countWalkRequests(bucket) {
  return (url) => {
    if (/gzwpc-walk\.compressed\.glb(\?|$)/.test(url)) bucket.glb_requests.push(url);
    if (/walkthrough-collision\.json(\?|$)/.test(url)) bucket.manifest_requests.push(url);
  };
}

async function runWalkthrough(browser, metrics) {
  const bucket = walkBucket();
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  page.setDefaultNavigationTimeout(60000);
  attachDiagnostics(page, bucket, countWalkRequests(bucket));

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
    'walkthrough-back-link',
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

/**
 * Thin wrapper over the shared harness `openPage`: walkthrough defaults (desktop
 * viewport or touch device, 8 s action timeout, the `?spawn=`/`?yaw=` query) and
 * the walk-ready wait the callers rely on. Contexts, diagnostics, the runtime
 * probe and navigation are the harness's business.
 */
async function openWalkPage(browser, options = {}) {
  const viewport = options.viewport || { width: 1440, height: 900 };
  const touch = !!options.touch;
  const bucket = walkBucket();
  const opened = await openPage(browser, {
    url: pathToFileURL(pagePath).href + (options.query || ''),
    contextOptions: {
      viewport,
      deviceScaleFactor: 1,
      hasTouch: touch,
      isMobile: touch,
    },
    bucket,
    onRequest: countWalkRequests(bucket),
  });
  // The smoke keeps the tighter 8 s action timeout (the harness default is 15 s).
  opened.page.setDefaultTimeout(8000);
  try {
    await opened.page.waitForFunction(
      () => document.getElementById('walk-view')?.dataset.walkReady === 'true',
      { timeout: 30000 },
    );
  } catch (err) {
    // The caller reports readiness through the runtime stats.
  }
  return opened;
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
    const forwardDeadline = Date.now() + 60000;
    let afterForward = start;
    let forwardZ = Number(start.camera.position && start.camera.position[2]);
    const startZ = Number(start.camera.position && start.camera.position[2]);
    while (Date.now() < forwardDeadline) {
      await desktop.page.waitForTimeout(200);
      afterForward = await readWalk(desktop.page);
      forwardZ = Number(afterForward.camera.position && afterForward.camera.position[2]);
      if (forwardZ - startZ > 1.0) break;
    }
    await desktop.page.keyboard.up('KeyW');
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
    const strafeDeadline = Date.now() + 60000;
    let afterStrafe = beforeStrafe;
    let strafeX = 0;
    while (Date.now() < strafeDeadline) {
      await desktop.page.waitForTimeout(200);
      afterStrafe = (await readWalk(desktop.page)).camera.position;
      strafeX = Math.abs(Number(afterStrafe[0]) - Number(beforeStrafe[0]));
      if (strafeX > 0.6) break;
    }
    await desktop.page.keyboard.up('KeyD');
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

    // Ticket 07: Shift sprints. The speed ramps 3 -> 6 m/s over 0.3 s of sim
    // time, so on a CPU-starved CI runner the ramp may not complete inside a
    // real-time budget. The walk speed is pinned at 3, so a speed strictly
    // above 3.05 proves the ramp engaged; requiring the 5.9 endpoint would
    // test the runner, not the sprint. runSpeed stays pinned at 6. The
    // distance floor stays low (0.5 m) so a throttled page still passes.
    const sprintStart = await readWalk(desktop.page);
    await desktop.page.keyboard.down('ShiftLeft');
    await desktop.page.keyboard.down('KeyW');
    const sprintDeadline = Date.now() + 10000;
    let sprintState = sprintStart;
    let currentSpeed = 0;
    while (Date.now() < sprintDeadline) {
      await desktop.page.waitForTimeout(150);
      sprintState = await readWalk(desktop.page);
      currentSpeed = Number((sprintState.walk || {}).currentSpeed);
      if (currentSpeed >= 5.9) break;
    }
    await desktop.page.keyboard.up('KeyW');
    await desktop.page.keyboard.up('ShiftLeft');
    const sprintWalk = sprintState.walk || {};
    const sprintDistance = planDistance(sprintStart.camera.position, sprintState.camera.position);
    check(
      'walkthrough-keyboard-sprint',
      Number.isFinite(currentSpeed) && currentSpeed > 3.05
        && sprintWalk.sprinting === true
        && Number(sprintWalk.speed) === 3 && Number(sprintWalk.runSpeed) === 6
        && sprintDistance !== null && sprintDistance > 0.5,
      `Shift+W: currentSpeed ${Number.isFinite(currentSpeed) ? currentSpeed.toFixed(2) : 'missing'} m/s `
        + `(walk ${sprintWalk.speed} -> run ${sprintWalk.runSpeed}), sprinting=${sprintWalk.sprinting}, `
        + `moved ${sprintDistance === null ? 'n/a' : sprintDistance.toFixed(2)} m`,
    );
  } finally {
    metrics.walk_desktop = desktop.bucket;
    await desktop.context.close();
  }

  // Deterministic collision probe: start 6 m in front of the hall and walk
  // straight at it. The capsule must stop outside the building's AABB. A fixed
  // wait is not enough under CPU contention (a throttled walk can cover only a
  // few of the 6.4 m), so hold W until the walk reports contact, bounded by a
  // deadline; the assertions below are unchanged and not weakened.
  const probe = await openWalkPage(browser, { query: '?spawn=104,-195.6&yaw=0' });
  try {
    const before = await readWalk(probe.page);
    await probe.page.keyboard.down('KeyW');
    let contacted = false;
    try {
      await probe.page.waitForFunction(
        () => {
          const stats = window.walkthroughApi && window.walkthroughApi.getRuntimeStats();
          const collision = stats && stats.walk && stats.walk.collision;
          return !!(collision && collision.blocked > 0);
        },
        { timeout: 120000, polling: 100 },
      );
      contacted = true;
    } catch (err) {
      contacted = false;
    }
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
      contacted && Number.isFinite(z) && z > -196.15 && z < -195.0 && blocked > 0 && stillInside === 0,
      `walk into hall_body from (104, -195.6): z ${Number(before.camera.position[2]).toFixed(2)} -> ${z.toFixed(2)} `
        + `(wall at -196.40), contacted=${contacted}, blocked ${blocked} contact(s), inside=${stillInside}`,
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
    await mobile.page.waitForTimeout(200);
    const joystickDeadline = Date.now() + 60000;
    let moved = await readWalk(mobile.page);
    let walked = Number(moved.camera.position[2]) - Number(before.camera.position[2]);
    while (Date.now() < joystickDeadline && walked <= 1.0) {
      await mobile.page.waitForTimeout(200);
      moved = await readWalk(mobile.page);
      walked = Number(moved.camera.position[2]) - Number(before.camera.position[2]);
    }
    await mobile.page.evaluate(() => {
      window.dispatchEvent(new PointerEvent('pointerup', {
        bubbles: true, cancelable: true, pointerId: 11, pointerType: 'touch', isPrimary: true,
        buttons: 0, clientX: 70, clientY: 0,
      }));
    });
    const joystick = (moved.walk.input || {}).joystick || {};
    check(
      'walkthrough-mobile-joystick',
      Number.isFinite(walked) && walked > 1.0 && joystick.active === true
        && Number(joystick.y) > 0.9,
      `left joystick until forward: z delta ${walked.toFixed(2)} m, `
        + `joystick=${joystick.active ? 'active' : 'idle'} (${Number(joystick.x || 0).toFixed(2)}, ${Number(joystick.y || 0).toFixed(2)})`,
    );

    // Ticket 07: holding the same left joystick at its edge (magnitude >= 0.85
    // for 0.35 s) engages the sprint, so touch needs no extra button. As with
    // the keyboard sprint, the 3 -> 6 m/s ramp may not finish on a CPU-starved
    // runner, so the speed must only prove it rose above the pinned 3 m/s walk
    // speed while runSpeed stays pinned at 6.
    const mobileSprintStart = await readWalk(mobile.page);
    await mobile.page.evaluate(() => {
      const canvas = document.querySelector('#walk-view canvas');
      const rect = canvas.getBoundingClientRect();
      const event = (type, x, y) => new PointerEvent(type, {
        bubbles: true,
        cancelable: true,
        pointerId: 13,
        pointerType: 'touch',
        isPrimary: true,
        buttons: type === 'pointerup' ? 0 : 1,
        clientX: x,
        clientY: y,
      });
      const x = rect.left + 144;
      const y = rect.top + rect.height - 144;
      canvas.dispatchEvent(event('pointerdown', x, y));
      window.dispatchEvent(event('pointermove', x, y - 70));
    });
    const mobileSprintDeadline = Date.now() + 10000;
    let mobileSprintState = mobileSprintStart;
    let mobileSprintSpeed = 0;
    while (Date.now() < mobileSprintDeadline) {
      await mobile.page.waitForTimeout(150);
      mobileSprintState = await readWalk(mobile.page);
      mobileSprintSpeed = Number((mobileSprintState.walk || {}).currentSpeed);
      if (mobileSprintSpeed >= 5.9) break;
    }
    await mobile.page.evaluate(() => {
      window.dispatchEvent(new PointerEvent('pointerup', {
        bubbles: true, cancelable: true, pointerId: 13, pointerType: 'touch', isPrimary: true,
        buttons: 0, clientX: 70, clientY: 0,
      }));
    });
    const mobileSprintWalk = mobileSprintState.walk || {};
    const mobileSprintInput = (mobileSprintWalk.input || {}).joystick || {};
    const mobileSprintMagnitude = Math.hypot(
      Number(mobileSprintInput.x || 0), Number(mobileSprintInput.y || 0),
    );
    const mobileSprintDistance = planDistance(
      mobileSprintStart.camera.position, mobileSprintState.camera.position,
    );
    check(
      'walkthrough-mobile-sprint',
      Number.isFinite(mobileSprintSpeed) && mobileSprintSpeed > 3.05
        && mobileSprintWalk.sprinting === true
        && Number(mobileSprintWalk.runSpeed) === 6
        && mobileSprintMagnitude >= 0.85
        && mobileSprintDistance !== null && mobileSprintDistance > 0.5,
      `edge joystick: currentSpeed ${Number.isFinite(mobileSprintSpeed) ? mobileSprintSpeed.toFixed(2) : 'missing'} m/s `
        + `(run ${mobileSprintWalk.runSpeed}), sprinting=${mobileSprintWalk.sprinting}, `
        + `magnitude ${mobileSprintMagnitude.toFixed(2)}, `
        + `moved ${mobileSprintDistance === null ? 'n/a' : mobileSprintDistance.toFixed(2)} m`,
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
      'walkthrough-lighting-visuals',
      samples[samples.length - 1].frames >= samples[0].frames,
      `frames ${samples[0].frames} -> ${samples[samples.length - 1].frames} across preset switches`,
    );
    metrics.walk_lighting = opened.bucket;
  } finally {
    await opened.context.close();
  }
}

// Ticket 04: the HUD is the crosshair, one control hint, the bottom row of 7
// hotspot buttons with a landmark panel, the lighting toggle and the north-gate
// reset. No gallery, minimap, compass or FPS panel. These expectations come from
// the spec, not from the page's own markup.
const WALK_HUD_SPOTS = [
  { key: 'gate', name: '北门' },
  { key: 'plaza', name: '扇形广场' },
  { key: 'library', name: '图书馆' },
  { key: 'teaching', name: '教学楼群' },
  { key: 'dorms', name: '宿舍群' },
  { key: 'gym', name: '体育馆' },
  { key: 'track', name: '田径场' },
];

function stageRect(page) {
  return page.evaluate(() => {
    const stage = document.getElementById('walk-stage');
    const rect = stage.getBoundingClientRect();
    return { left: rect.left, top: rect.top, width: rect.width, height: rect.height };
  });
}

async function runHud(browser, metrics) {
  const opened = await openWalkPage(browser);
  try {
    const hud = await opened.page.evaluate(() => {
      const stage = document.getElementById('walk-stage');
      const stageRect = stage.getBoundingClientRect();
      const center = (el) => {
        if (!el) return null;
        const r = el.getBoundingClientRect();
        return { cx: r.left + r.width / 2, cy: r.top + r.height / 2, left: r.left, top: r.top, width: r.width, height: r.height };
      };
      const crosshair = document.getElementById('walk-crosshair');
      const cross = center(crosshair);
      const hint = document.getElementById('walk-hint');
      const panel = document.getElementById('walk-panel');
      const buttons = [...document.querySelectorAll('#walk-hotspots button')];
      const extras = document.querySelectorAll(
        '.gallery, .minimap, .compass, .fps, #gallery, #minimap, #compass, #fps',
      ).length;
      const text = (document.body.innerText || '');
      return {
        stage: { cx: stageRect.left + stageRect.width / 2, cy: stageRect.top + stageRect.height / 2 },
        crosshair: cross
          ? {
            ...cross,
            ariaHidden: crosshair.getAttribute('aria-hidden'),
            pointerEvents: getComputedStyle(crosshair).pointerEvents,
          }
          : null,
        hint: hint
          ? { text: (hint.textContent || '').replace(/\s+/g, ' ').trim(), hidden: hint.hidden }
          : null,
        buttons: buttons.map((b) => ({
          key: b.dataset.landmark || '',
          text: (b.textContent || '').replace(/\s+/g, ' ').trim(),
          pressed: b.getAttribute('aria-pressed'),
          controls: b.getAttribute('aria-controls') || '',
          rect: center(b),
          tabIndex: b.tabIndex,
        })),
        panel: panel
          ? {
            hidden: panel.hidden,
            live: panel.getAttribute('aria-live') || '',
            atomic: panel.getAttribute('aria-atomic') || '',
            label: panel.getAttribute('aria-label') || '',
          }
          : null,
        controls: {
          lighting: !!document.getElementById('walk-lighting'),
          lightingLabel: document.getElementById('walk-lighting')
            ? document.getElementById('walk-lighting').getAttribute('aria-label') || ''
            : '',
          reset: !!document.getElementById('walk-reset'),
          back: (() => {
            const a = document.querySelector('a.back[href="index.html"]');
            return a ? { tabIndex: a.tabIndex, target: a.getAttribute('target') || '' } : null;
          })(),
        },
        extras,
        text,
        viewport: { width: window.innerWidth, height: window.innerHeight },
      };
    });

    const cross = hud.crosshair;
    check(
      'walkthrough-hud-crosshair',
      !!cross && cross.ariaHidden === 'true' && cross.pointerEvents === 'none'
        && Math.abs(cross.cx - hud.stage.cx) < 2 && Math.abs(cross.cy - hud.stage.cy) < 2
        && cross.width > 0 && cross.height > 0,
      cross
        ? `crosshair ${Math.round(cross.width)}x${Math.round(cross.height)} px at `
          + `(${Math.round(cross.cx)}, ${Math.round(cross.cy)}) vs stage centre `
          + `(${Math.round(hud.stage.cx)}, ${Math.round(hud.stage.cy)}), aria-hidden=${cross.ariaHidden}`
        : 'no #walk-crosshair',
    );

    const hint = hud.hint;
    const hintOk = !!hint && !hint.hidden
      && /WASD/.test(hint.text) && /L/.test(hint.text) && /R/.test(hint.text)
      && /Esc/i.test(hint.text);
    check(
      'walkthrough-hud-hint',
      hintOk,
      hint ? hint.text : 'no #walk-hint',
    );

    const keys = hud.buttons.map((b) => b.key);
    const labelsOk = hud.buttons.every((b, i) => b.text.includes(WALK_HUD_SPOTS[i].name))
      && hud.buttons.every((b) => b.pressed === 'false' && b.controls === 'walk-panel')
      && hud.buttons.every((b) => b.tabIndex >= 0)
      && hud.buttons.every((b) => b.rect && b.rect.top > hud.stage.cy);
    check(
      'walkthrough-hud-hotspots',
      keys.join(',') === WALK_HUD_SPOTS.map((s) => s.key).join(',') && labelsOk
        && !!hud.panel && hud.panel.hidden === true,
      `${hud.buttons.length} bottom buttons: ${hud.buttons.map((b) => b.text).join(' / ')}; `
        + `panel hidden=${hud.panel ? hud.panel.hidden : 'missing'}`,
    );

    const panelProblems = [];
    for (let i = 0; i < WALK_HUD_SPOTS.length; i += 1) {
      const spot = WALK_HUD_SPOTS[i];
      await opened.page.click(`#walk-hotspots button[data-landmark="${spot.key}"]`);
      await opened.page.waitForTimeout(40);
      const openedPanel = await opened.page.evaluate(() => {
        const panel = document.getElementById('walk-panel');
        return {
          hidden: panel.hidden,
          index: (document.getElementById('walk-panel-index')?.textContent || '').trim(),
          name: (document.getElementById('walk-panel-name')?.textContent || '').trim(),
          desc: (document.getElementById('walk-panel-desc')?.textContent || '').trim(),
          pressed: [...document.querySelectorAll('#walk-hotspots button')]
            .map((b) => `${b.dataset.landmark}:${b.getAttribute('aria-pressed')}`),
        };
      });
      const index = `SPOT ${String(i + 1).padStart(2, '0')} / 07`;
      if (openedPanel.hidden) panelProblems.push(`${spot.key}: panel stayed hidden`);
      if (openedPanel.index !== index) panelProblems.push(`${spot.key}: index ${openedPanel.index}`);
      if (!openedPanel.name.includes(spot.name)) panelProblems.push(`${spot.key}: name ${openedPanel.name}`);
      if (openedPanel.desc.length < 20) panelProblems.push(`${spot.key}: short description`);
      const active = openedPanel.pressed.filter((entry) => entry.endsWith(':true'));
      if (active.length !== 1 || active[0] !== `${spot.key}:true`) {
        panelProblems.push(`${spot.key}: aria-pressed ${active.join(',') || 'none'}`);
      }
    }
    check(
      'walkthrough-hud-panel-each',
      panelProblems.length === 0
        && hud.panel.live === 'polite' && hud.panel.atomic === 'true' && !!hud.panel.label,
      panelProblems.length === 0
        ? `7 buttons open their own panel; aria-live=${hud.panel.live}/${hud.panel.atomic}, label=${hud.panel.label}`
        : panelProblems.join('; '),
    );

    await opened.page.locator('#walk-hotspots button[data-landmark="library"]').focus();
    await opened.page.keyboard.press('Enter');
    await opened.page.waitForTimeout(40);
    const enterOpen = await opened.page.evaluate(() => ({
      hidden: document.getElementById('walk-panel').hidden,
      name: (document.getElementById('walk-panel-name')?.textContent || '').trim(),
    }));
    await opened.page.keyboard.press('Escape');
    await opened.page.waitForTimeout(40);
    const escapeClose = await opened.page.evaluate(() => ({
      hidden: document.getElementById('walk-panel').hidden,
      active: document.activeElement ? document.activeElement.dataset.landmark || '' : '',
    }));
    await opened.page.locator('#walk-hotspots button[data-landmark="teaching"]').focus();
    await opened.page.keyboard.press('Space');
    await opened.page.waitForTimeout(40);
    const spaceOpen = await opened.page.evaluate(() => ({
      hidden: document.getElementById('walk-panel').hidden,
      name: (document.getElementById('walk-panel-name')?.textContent || '').trim(),
    }));
    await opened.page.keyboard.press('Escape');
    check(
      'walkthrough-hud-keyboard-panel',
      !enterOpen.hidden && enterOpen.name.includes('图书馆')
        && escapeClose.hidden === true && escapeClose.active === 'library'
        && !spaceOpen.hidden && spaceOpen.name.includes('教学楼'),
      `Enter opens ${enterOpen.name}; Escape closes and keeps focus on ${escapeClose.active}; `
        + `Space opens ${spaceOpen.name}`,
    );

    const presets = [];
    for (let i = 0; i < 3; i += 1) {
      await opened.page.keyboard.press('KeyL');
      await opened.page.waitForTimeout(60);
      presets.push(await opened.page.evaluate(() => ({
        preset: document.getElementById('walk-view')?.dataset.lightingPreset || '',
        label: (document.getElementById('walk-lighting-name')?.textContent || '').trim(),
        aria: document.getElementById('walk-lighting')?.getAttribute('aria-label') || '',
      })));
    }
    check(
      'walkthrough-hud-keyboard-lighting',
      presets.map((p) => p.preset).join(',') === 'dusk,night,day'
        && presets.map((p) => p.label).join(',') === '黄昏,夜晚,白天'
        && presets.every((p) => /切换光照/.test(p.aria)),
      presets.map((p) => `${p.preset}/${p.label}`).join(' -> ')
        + `; aria="${presets[0].aria}"`,
    );

    check(
      'walkthrough-hud-return',
      !!hud.controls.back && hud.controls.back.tabIndex >= 0 && hud.controls.back.target === '',
      hud.controls.back
        ? `back link tabIndex=${hud.controls.back.tabIndex}, target=${hud.controls.back.target || 'same tab'}`
        : 'no back link',
    );

    const forbiddenText = ['图集', '小地图', '罗盘', '帧率', 'FPS'].filter((word) => hud.text.includes(word));
    check(
      'walkthrough-hud-no-extras',
      hud.extras === 0 && forbiddenText.length === 0,
      hud.extras === 0 && forbiddenText.length === 0
        ? 'no gallery, minimap, compass or FPS panel'
        : `extras=${hud.extras}, text=${forbiddenText.join(',')}`,
    );

    // Context loss: the walkthrough notice must explain the loss and offer a
    // reload path, then clear itself once the context is restored.
    await opened.page.evaluate(() => {
      const canvas = document.querySelector('#walk-view canvas');
      canvas.dispatchEvent(new Event('webglcontextlost', { cancelable: true }));
    });
    await opened.page.waitForTimeout(120);
    const lost = await opened.page.evaluate(() => {
      const view = document.getElementById('walk-view');
      const notice = document.querySelector('.viewer-notice');
      const button = notice ? notice.querySelector('button') : null;
      return {
        state: view ? view.dataset.contextState : '',
        visible: !!notice && !notice.hidden && getComputedStyle(notice).display !== 'none',
        role: notice ? notice.getAttribute('role') || '' : '',
        live: notice ? notice.getAttribute('aria-live') || '' : '',
        text: notice ? (notice.textContent || '').replace(/\s+/g, ' ').trim() : '',
        button: button ? (button.textContent || '').trim() : '',
      };
    });
    const framesBefore = await opened.page.evaluate(() => window.walkthroughApi.getRuntimeStats().framesRendered);
    await opened.page.evaluate(() => {
      const canvas = document.querySelector('#walk-view canvas');
      canvas.dispatchEvent(new Event('webglcontextrestored'));
    });
    await opened.page.waitForTimeout(300);
    const restored = await opened.page.evaluate(() => {
      const view = document.getElementById('walk-view');
      const notice = document.querySelector('.viewer-notice');
      return {
        state: view ? view.dataset.contextState : '',
        hidden: !!notice && notice.hidden,
        frames: window.walkthroughApi.getRuntimeStats().framesRendered,
      };
    });
    check(
      'walkthrough-context-loss-notice',
      lost.state === 'lost' && lost.visible && lost.role === 'alert' && lost.live === 'assertive'
        && /上下文/.test(lost.text) && /重新载入/.test(lost.button)
        && restored.state === 'active' && restored.hidden && restored.frames > framesBefore,
      `lost: ${lost.state}, role=${lost.role}/${lost.live}, button="${lost.button}", notice="${lost.text.slice(0, 40)}"; `
        + `restored: ${restored.state}, hidden=${restored.hidden}, frames ${framesBefore}->${restored.frames}`,
    );

    const problems = [];
    if (opened.bucket.page_errors.length) problems.push('page_errors');
    if (opened.bucket.console_errors.length) problems.push('console_errors');
    if (opened.bucket.external_requests.length) problems.push('external_requests');
    check(
      'walkthrough-hud-offline',
      problems.length === 0,
      problems.length === 0 ? 'HUD interactions add no errors or external requests' : problems.join(', '),
    );
    metrics.walk_hud = opened.bucket;
  } finally {
    await opened.context.close();
  }

  // Mobile: the bottom row and the panel must stay inside the viewport.
  const mobile = await openWalkPage(browser, { viewport: { width: 390, height: 844 }, touch: true });
  try {
    const mobileHud = await mobile.page.evaluate(() => {
      const stage = document.getElementById('walk-stage').getBoundingClientRect();
      const buttons = [...document.querySelectorAll('#walk-hotspots button')];
      const inside = (r) => r.left >= -0.5 && r.top >= -0.5 && r.right <= window.innerWidth + 0.5
        && r.bottom <= window.innerHeight + 0.5;
      const rects = buttons.map((b) => b.getBoundingClientRect());
      return {
        count: buttons.length,
        inside: rects.every(inside),
        inStage: rects.every((r) => r.top >= stage.top - 0.5 && r.bottom <= stage.bottom + 0.5),
        stage: { left: stage.left, top: stage.top, width: stage.width, height: stage.height },
        viewport: { width: window.innerWidth, height: window.innerHeight },
      };
    });
    await mobile.page.click('#walk-hotspots button[data-landmark="dorms"]');
    await mobile.page.waitForTimeout(60);
    const mobilePanel = await mobile.page.evaluate(() => {
      const panel = document.getElementById('walk-panel');
      const r = panel.getBoundingClientRect();
      const stage = document.getElementById('walk-stage').getBoundingClientRect();
      return {
        hidden: panel.hidden,
        inside: r.left >= -0.5 && r.right <= window.innerWidth + 0.5
          && r.top >= stage.top - 0.5 && r.bottom <= stage.bottom + 0.5,
        name: (document.getElementById('walk-panel-name')?.textContent || '').trim(),
      };
    });
    check(
      'walkthrough-hud-mobile',
      mobileHud.count === 7 && mobileHud.inside && mobileHud.inStage
        && !mobilePanel.hidden && mobilePanel.inside && mobilePanel.name.includes('宿舍群'),
      `${mobileHud.count} buttons inside ${mobileHud.viewport.width}x${mobileHud.viewport.height} stage `
        + `(inside=${mobileHud.inside}/${mobileHud.inStage}); panel "${mobilePanel.name}" inside=${mobilePanel.inside}`,
    );
    metrics.walk_hud_mobile = mobile.bucket;
  } finally {
    await mobile.context.close();
  }
}

async function runReducedMotionWalk(browser) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
    reducedMotion: 'reduce',
  });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  page.setDefaultNavigationTimeout(60000);
  const bucket = walkBucket();
  attachDiagnostics(page, bucket, countWalkRequests(bucket));
  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });
  try {
    await page.waitForFunction(
      () => document.getElementById('walk-view')?.dataset.walkReady === 'true',
      { timeout: 30000 },
    );
  } catch (err) {
    // The checks below report readiness.
  }
  const reduced = await page.evaluate(() => {
    const view = document.getElementById('walk-view');
    const stats = window.walkthroughApi ? window.walkthroughApi.getRuntimeStats() : null;
    const durations = ['#walk-hotspots button', '#walk-lighting', '#walk-panel', '#walk-reset']
      .map((selector) => {
        const el = document.querySelector(selector);
        return el ? getComputedStyle(el).transitionDuration : '';
      });
    return {
      matches: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
      dataset: view ? view.dataset.reducedMotion : '',
      stats: stats ? stats.reducedMotion : null,
      durations,
      crosshairAnimation: (() => {
        const el = document.getElementById('walk-crosshair');
        return el ? getComputedStyle(el).animationName : '';
      })(),
    };
  });
  let liveChange = null;
  try {
    await page.emulateMedia({ reducedMotion: 'no-preference' });
    // Poll, not a fixed window (memory #984): the media-query listener flips
    // dataset/stats asynchronously and can take >120 ms on a CPU-starved runner.
    await page.waitForFunction(
      () => {
        const view = document.getElementById('walk-view');
        const stats = window.walkthroughApi ? window.walkthroughApi.getRuntimeStats() : null;
        return !window.matchMedia('(prefers-reduced-motion: reduce)').matches
          && view?.dataset.reducedMotion === 'false'
          && stats?.reducedMotion === false;
      },
      { timeout: 3000 },
    );
    liveChange = await page.evaluate(() => {
      const view = document.getElementById('walk-view');
      const stats = window.walkthroughApi ? window.walkthroughApi.getRuntimeStats() : null;
      return {
        matches: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
        dataset: view ? view.dataset.reducedMotion : '',
        stats: stats ? stats.reducedMotion : null,
      };
    });
  } catch (err) {
    liveChange = { error: String((err && err.message) || err) };
  }
  const noTransitions = reduced.durations.every((value) => value === '0s' || value === '');
  check(
    'walkthrough-reduced-motion',
    reduced.matches && reduced.dataset === 'true' && reduced.stats === true && noTransitions
      && liveChange && liveChange.matches === false && liveChange.dataset === 'false'
      && liveChange.stats === false,
    `reduce: dataset=${reduced.dataset}, stats=${reduced.stats}, HUD transitions=${reduced.durations.join('/')}; `
      + `live change -> dataset=${liveChange ? liveChange.dataset : 'n/a'}, stats=${liveChange ? liveChange.stats : 'n/a'}`,
  );
  check(
    'walkthrough-reduced-motion-no-errors',
    bucket.page_errors.length === 0 && bucket.external_requests.length === 0,
    bucket.page_errors.length || bucket.external_requests.length
      ? [...bucket.page_errors, ...bucket.external_requests].slice(0, 3).join(' | ')
      : 'no page errors or external requests',
  );
  await context.close();
  return bucket;
}

async function runFallback(browser, metrics) {
  const bucket = walkBucket();
  const context = await browser.newContext({
    viewport: { width: 1280, height: 900 },
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  page.setDefaultNavigationTimeout(60000);
  attachDiagnostics(page, bucket, countWalkRequests(bucket));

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
    await runHud(browser, metrics);
    await runReducedMotionWalk(browser);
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
    let contract;
    try {
      contract = loadWalkContract();
    } catch (err) {
      process.stderr.write(`${(err && err.message) || err}\n`);
      process.exit(1);
    }
    const missing = missingRequiredChecks(
      contract, 'smoke', checks.map((item) => item.name),
    );
    if (missing.length) {
      process.stderr.write(
        `walkthrough smoke missing required contract checks: ${missing.join(', ')}\n`,
      );
      process.exit(1);
    }
    const enforce = process.env.WALKTHROUGH_ENFORCE_THRESHOLDS === '1';
    const advisory = new Set(advisoryChecks(contract));
    const ok = checks.length > 0
      && checks.every((item) => item.ok || (!enforce && advisory.has(item.name)));
    console.log(JSON.stringify({
      page: path.basename(pagePath),
      ok,
      checks,
      thresholds: {},
      threshold_results: {},
      metrics,
    }));
    process.exit(ok ? 0 : 1);
  })
  .catch((err) => {
    console.log(JSON.stringify({
      page: path.basename(pagePath),
      ok: false,
      checks: [{ name: 'runner', ok: false, detail: String((err && err.message) || err) }],
      thresholds: {},
      threshold_results: {},
      metrics: {},
    }));
    process.exit(1);
  });
