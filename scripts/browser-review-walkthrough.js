'use strict';
/**
 * Walkthrough page review: the real-browser evidence pass for walkthrough.html.
 *
 * Runs the entry link, desktop keyboard/collision/lighting/HUD, mobile
 * joystick/look, reduced motion, no-WebGL fallback, recorded thresholds and
 * diagnostics checks. Returns the report, its check list and the stdout
 * payload; the CLI owns walkthrough-report.json, stdout printing and the exit
 * code.
 */

const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');
const {
  loadWalkContract, advisoryChecks,
} = require('./walkthrough-contract.js');
const {
  ROOT, reportPath, reportUrl, createBucket, openPage, capture, collectLoadTiming,
} = require('./browser-review-harness.js');

function withinThreshold(spec, value) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return false;
  return spec.comparator === 'min' ? value >= spec.value : value <= spec.value;
}

async function runWalkthrough(browser, { walkthroughPath, outDir, enforce }) {
  const walkChecks = [];
  function walkCheck(name, ok, detail) {
    walkChecks.push({ name, ok: !!ok, detail: String(detail == null ? '' : detail) });
  }
  // Shared acceptance contract: which checks the review runner must emit, the
  // recorded thresholds (value + comparator) and the committed screenshot set.
  // Loaded once; a malformed contract aborts before any browser work.
  const walkContract = loadWalkContract();
  const walkThresholds = walkContract.thresholds;
  const walkEnforce = enforce;
  const walkAdvisory = new Set(advisoryChecks(walkContract));
  const shots = [];

  const WALK_SPOTS = ['gate', 'plaza', 'library', 'teaching', 'dorms', 'gym', 'track'];
  const WALK_SPOT_NAMES = ['北门', '扇形广场', '图书馆', '教学楼群', '宿舍群', '体育馆 / 泳池', '田径场'];

  function makeWalkBucket() {
    return { ...createBucket(), glb_requests: [], manifest_requests: [] };
  }

  function trackWalkRequests(bucket) {
    return (url) => {
      if (/gzwpc-walk\.compressed\.glb(\?|$)/.test(url)) bucket.glb_requests.push(reportUrl(url));
      if (/walkthrough-collision\.json(\?|$)/.test(url)) bucket.manifest_requests.push(reportUrl(url));
    };
  }

  async function openWalkPage(browser, {
    url,
    contextOptions = {},
    initScripts = [],
    bucket = makeWalkBucket(),
  }) {
    return openPage(browser, {
      url, contextOptions, initScripts, bucket, onRequest: trackWalkRequests(bucket),
    });
  }

  async function openWalkReviewPage(browser, {
    viewport = { width: 1440, height: 900 },
    touch = false,
    reducedMotion = null,
    query = '',
    initScripts = [],
  } = {}) {
    const bucket = makeWalkBucket();
    const options = { viewport, deviceScaleFactor: 1, hasTouch: touch, isMobile: touch };
    if (reducedMotion) options.reducedMotion = reducedMotion;
    const startedAt = Date.now();
    const { context, page } = await openWalkPage(browser, {
      url: pathToFileURL(walkthroughPath).href + query,
      contextOptions: options,
      initScripts,
      bucket,
    });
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
    const readyMs = Date.now() - startedAt;
    // The loading overlay fades out with a 0.45 s visibility transition; while it
    // is still hit-testable it would swallow the first touch (joystick).
    await page.waitForFunction(() => {
      const el = document.getElementById('walk-loading');
      return !el || getComputedStyle(el).visibility === 'hidden';
    }, { timeout: 5000 }).catch(() => {});
    await page.waitForTimeout(150);
    return { context, page, bucket, ready, readyMs };
  }

  async function walkShot(page, name, shots) {
    const file = path.join(outDir, name);
    const bytes = await capture(page.locator('#walk-stage'), file);
    shots.push({ name, bytes });
    return { file, bytes };
  }

  async function walkState(page) {
    return page.evaluate(() => {
      const api = window.walkthroughApi;
      const stats = api && typeof api.getRuntimeStats === 'function' ? api.getRuntimeStats() : null;
      const view = document.getElementById('walk-view');
      const loading = document.getElementById('walk-loading');
      const probe = window.__runtimeProbe || null;
      return {
        ready: !!view && view.dataset.walkReady === 'true',
        mode: view ? view.dataset.viewerMode : '',
        lighting: view ? view.dataset.lightingPreset : '',
        loading_done: !!loading && loading.classList.contains('done'),
        stats,
        walk: (stats && stats.walk) || {},
        camera: (stats && stats.camera) || {},
        frames: stats ? stats.framesRendered : null,
        probe: probe ? { scheduled: probe.rafScheduled, fired: probe.rafFired, offscreen: probe.offscreenBinds } : null,
        label: (document.getElementById('walk-lighting-name')?.textContent || '').trim(),
      };
    });
  }

  async function holdKeyUntil(page, key, predicate, deadlineMs = 60000) {
    await page.keyboard.down(key);
    const deadline = Date.now() + deadlineMs;
    let state = await walkState(page);
    while (Date.now() < deadline) {
      await page.waitForTimeout(200);
      state = await walkState(page);
      if (predicate(state)) break;
    }
    await page.keyboard.up(key);
    return state;
  }

  async function runWalkthroughReview(browser, shots) {
    const out = {};
    const buckets = {};

    // 1. Entry: the showcase head links to the walkthrough and stays in the tab.
    {
      const bucket = makeWalkBucket();
      buckets.entry = bucket;
      const { context, page } = await openWalkPage(browser, {
        url: pathToFileURL(path.join(ROOT, 'index.html')).href,
        contextOptions: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 },
        bucket,
      });
      page.setDefaultTimeout(20000);
      const entry = await page.evaluate(() => {
        const link = document.querySelector('a[href="walkthrough.html"]');
        return link ? {
          text: (link.textContent || '').replace(/\s+/g, '').trim(),
          label: link.getAttribute('aria-label') || '',
          target: link.getAttribute('target') || '',
          visible: link.getBoundingClientRect().width > 0 && link.getBoundingClientRect().height > 0,
        } : null;
      });
      const pagesBefore = context.pages().length;
      let navigated = false;
      let ready = false;
      let entryReadyMs = null;
      try {
        if (entry) {
          const startedAt = Date.now();
          await page.click('a[href="walkthrough.html"]');
          await page.waitForURL(/walkthrough\.html(\?|$)/, { timeout: 30000 });
          navigated = true;
          await page.waitForFunction(
            () => document.getElementById('walk-view')?.dataset.walkReady === 'true',
            { timeout: 30000 },
          );
          ready = true;
          entryReadyMs = Date.now() - startedAt;
        }
      } catch (err) {
        navigated = navigated || /walkthrough\.html/.test(page.url());
      }
      const sameTab = context.pages().length === pagesBefore;
      walkCheck('walkthrough-entry',
        !!entry && entry.visible && entry.target === '' && entry.text.includes('第一人称')
          && navigated && ready && sameTab,
        entry
          ? `head link "${entry.text}" (aria-label=${entry.label ? 'yes' : 'no'}, target=${entry.target || 'same tab'}); `
            + `click -> ${page.url().replace(/^file:\/\/\/.*\//, '')} in ${sameTab ? 'same tab' : 'new tab'}, `
            + `walk ready in ${entryReadyMs == null ? 'n/a' : `${entryReadyMs} ms`}`
          : 'index.html has no a[href="walkthrough.html"]');
      out.entry = { ...entry, navigated, ready, sameTab, entry_ready_ms: entryReadyMs, url: reportUrl(page.url()) };
      await context.close();
    }

    // 2. Desktop: spawn, eye height, HUD, lighting, keyboard, collision, reset, back.
    const desktop = await openWalkReviewPage(browser, {});
    try {
      const loadTiming = await collectLoadTiming(desktop.page, desktop.readyMs);
      const info = await desktop.page.evaluate(() => {
        const canvas = document.querySelector('#walk-view canvas');
        const gl = canvas ? (canvas.getContext('webgl2') || canvas.getContext('webgl')) : null;
        let renderer = '';
        if (gl) {
          const ext = gl.getExtension('WEBGL_debug_renderer_info');
          if (ext) renderer = gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) || '';
        }
        let config = null;
        try { config = JSON.parse(document.getElementById('walkthrough-config').textContent); } catch (err) { config = null; }
        return {
          title: document.title,
          canvas: canvas ? { width: canvas.width, height: canvas.height } : null,
          webgl: !!gl,
          renderer,
          config,
        };
      });
      walkCheck('walkthrough-load', true, 'file:// walkthrough.html loaded');
      walkCheck('walkthrough-webgl-ready',
        desktop.ready && info.webgl && !!info.canvas,
        `ready=${desktop.ready}, canvas=${info.canvas ? `${info.canvas.width}x${info.canvas.height}` : 'none'}, `
          + `renderer=${info.renderer || 'n/a'}, file:// ready in ${desktop.readyMs} ms`);

      const config = info.config || {};
      const first = await walkState(desktop.page);
      const pos = first.camera.position || [];
      const expectedY = Number(config.groundY) + Number(config.eyeHeight);
      walkCheck('walkthrough-eye-height',
        first.stats && first.stats.mode === 'walk' && Number(first.walk.eyeHeight) === 1.6
          && pos.length === 3 && Math.abs(Number(pos[1]) - expectedY) < 0.02,
        `mode=${first.stats ? first.stats.mode : 'n/a'}, eyeHeight=${first.walk.eyeHeight} m, `
          + `camera y=${pos[1]}, expected ${expectedY.toFixed(2)} m`);

      const spawn = config.spawn || {};
      const dir = first.camera.direction || [];
      walkCheck('walkthrough-start-gate',
        pos.length === 3 && Math.abs(Number(pos[0]) - Number(spawn.x)) < 0.02
          && Math.abs(Number(pos[2]) - Number(spawn.z)) < 0.02
          && dir.length === 3 && Number(dir[2]) > 0.98 && first.camera.target === null,
        `camera=(${pos[0]}, ${pos[1]}, ${pos[2]}) vs gate spawn (${spawn.x}, ${spawn.z}), `
          + `direction=(${dir.join(', ')}), orbit target=${JSON.stringify(first.camera.target)}`);

      const collision = first.walk.collision || {};
      walkCheck('walkthrough-collision-manifest',
        desktop.bucket.manifest_requests.length === 1 && collision.available === true
          && Number(collision.boxes) > 190,
        `${desktop.bucket.manifest_requests.length} local manifest request, available=${collision.available}, `
          + `boxes=${collision.boxes}, radius=${collision.radius} m, height=${collision.height} m, source=${collision.source || 'n/a'}`);

      const hud = await desktop.page.evaluate(() => {
        const spots = [...document.querySelectorAll('#walk-hotspots .walk-spot')];
        const panel = document.getElementById('walk-panel');
        const crosshair = document.getElementById('walk-crosshair');
        const hint = document.getElementById('walk-hint');
        const back = document.querySelector('a[href="index.html"]');
        const text = document.body.innerText || '';
        const absent = (selector) => !document.querySelector(selector);
        return {
          spots: spots.map((b) => ({
            key: b.dataset.landmark || '',
            label: b.getAttribute('aria-label') || '',
            pressed: b.getAttribute('aria-pressed') || '',
            controls: b.getAttribute('aria-controls') || '',
          })),
          crosshair: !!crosshair && crosshair.getAttribute('aria-hidden') === 'true',
          hint: (hint?.textContent || '').replace(/\s+/g, ' ').trim(),
          hint_visible: !!hint && !hint.hidden,
          panel: panel ? { hidden: panel.hidden, live: panel.getAttribute('aria-live'), atomic: panel.getAttribute('aria-atomic'), role: panel.getAttribute('role') } : null,
          lighting: !!document.getElementById('walk-lighting'),
          lighting_label: (document.getElementById('walk-lighting')?.getAttribute('aria-label') || '').trim(),
          reset: !!document.getElementById('walk-reset'),
          back: back ? { href: back.getAttribute('href'), target: back.getAttribute('target') || '', text: (back.textContent || '').replace(/\s+/g, '').trim() } : null,
          disclaimer: text.includes('示意 · 非测绘'),
          no_gallery: absent('.gallery-grid'),
          no_minimap: absent('[class*="minimap"]') && absent('[class*="compass"]') && absent('[class*="fps"]'),
          stage: !!document.getElementById('walk-stage'),
        };
      });
      const hudProblems = [];
      if (hud.spots.length !== WALK_SPOTS.length) hudProblems.push(`spots ${hud.spots.length}/${WALK_SPOTS.length}`);
      if (hud.spots.some((s, i) => s.key !== WALK_SPOTS[i] || s.label !== WALK_SPOT_NAMES[i]
        || s.pressed !== 'false' || s.controls !== 'walk-panel')) hudProblems.push('spot keys/labels/aria-pressed');
      if (!hud.crosshair) hudProblems.push('crosshair');
      if (!hud.hint_visible || !/WASD/.test(hud.hint)) hudProblems.push('control hint');
      if (!hud.panel || !hud.panel.hidden || hud.panel.live !== 'polite' || hud.panel.atomic !== 'true' || hud.panel.role !== 'region') {
        hudProblems.push('panel region/aria-live');
      }
      if (!hud.lighting || !hud.lighting_label.includes('当前白天')) hudProblems.push('lighting button');
      if (!hud.reset) hudProblems.push('reset button');
      if (!hud.back || hud.back.href !== 'index.html' || hud.back.target !== '' || !hud.back.text.includes('返回展示页')) {
        hudProblems.push('back link');
      }
      if (!hud.disclaimer) hudProblems.push('示意 · 非测绘');
      if (!hud.no_gallery || !hud.no_minimap) hudProblems.push('unexpected gallery/minimap/compass/fps panel');
      walkCheck('walkthrough-hud', hudProblems.length === 0,
        hudProblems.length === 0
          ? `crosshair + hint, ${hud.spots.length} bottom hotspots with aria-pressed, panel aria-live, `
            + `lighting/reset buttons, same-tab back link, 示意 · 非测绘, no gallery/minimap/compass/fps`
          : hudProblems.join('; '));

      const defaultShot = await walkShot(desktop.page, 'walkthrough-desktop-day.png', shots);
      walkCheck('walkthrough-render-nonblank', defaultShot.bytes > 20000,
        `walk-stage screenshot ${defaultShot.bytes} bytes`);

      // Three lighting presets: cycle by button, then by the L key. Presets only
      // change light colours/intensities/exposure; the GLB must load once.
      const samples = [first];
      const presetShots = [];
      const presetShotNames = ['walkthrough-desktop-dusk.png', 'walkthrough-desktop-night.png', null];
      for (let i = 0; i < 3; i += 1) {
        await desktop.page.click('#walk-lighting');
        await desktop.page.waitForTimeout(200);
        samples.push(await walkState(desktop.page));
        if (presetShotNames[i]) presetShots.push(await walkShot(desktop.page, presetShotNames[i], shots));
      }
      const cycle = samples.slice(0, 4).map((s) => s.lighting);
      const order = (first.stats && first.stats.lighting && first.stats.lighting.order) || ['day', 'dusk', 'night'];
      walkCheck('walkthrough-lighting-cycle',
        cycle.join(',') === [order[0], order[1], order[2], order[0]].join(',')
          && samples.slice(0, 3).every((s) => s.stats && s.stats.lighting.preset === s.lighting),
        `cycle ${cycle.join(' -> ')}, dataset follows preset, labels ${samples.slice(0, 3).map((s) => s.label).join('/')}`);

      const presets = samples.slice(0, 3).map((s) => (s.stats && s.stats.lighting) || {});
      const exposures = presets.map((p) => Number(p.exposure));
      const keys = presets.map((p) => Number(p.presets && p.presets[p.preset] && p.presets[p.preset].keyIntensity));
      walkCheck('walkthrough-lighting-distinct',
        new Set(exposures.map((v) => v.toFixed(3))).size === 3
          && new Set(keys.map((v) => v.toFixed(3))).size === 3
          && exposures.every((v) => Number.isFinite(v) && v > 0.5)
          && keys.every((v) => Number.isFinite(v) && v > 0.3)
          && samples.slice(0, 3).map((s) => s.label).join(',') === '白天,黄昏,夜晚',
        `exposure ${exposures.map((v) => v.toFixed(2)).join('/')}, key ${keys.map((v) => v.toFixed(2)).join('/')}, `
          + `labels ${samples.slice(0, 3).map((s) => s.label).join('/')}`);

      const distinctShots = [defaultShot, ...presetShots];
      const visualProblems = [];
      for (let i = 0; i < distinctShots.length; i += 1) {
        if (distinctShots[i].bytes <= 20000) visualProblems.push(`${path.basename(distinctShots[i].file)} blank`);
        for (let j = i + 1; j < distinctShots.length; j += 1) {
          if (fs.readFileSync(distinctShots[i].file).equals(fs.readFileSync(distinctShots[j].file))) {
            visualProblems.push(`${path.basename(distinctShots[i].file)} == ${path.basename(distinctShots[j].file)}`);
          }
        }
      }
      walkCheck('walkthrough-lighting-visuals', visualProblems.length === 0,
        visualProblems.length === 0
          ? `day/dusk/night screenshots are non-blank and pairwise different (${distinctShots.map((s) => s.bytes).join('/')} bytes)`
          : visualProblems.join('; '));

      const keyStart = await walkState(desktop.page);
      await desktop.page.keyboard.press('KeyL');
      await desktop.page.waitForTimeout(200);
      const keyAfter = await walkState(desktop.page);
      walkCheck('walkthrough-lighting-key',
        keyAfter.lighting !== keyStart.lighting && keyAfter.label !== keyStart.label,
        `L key: ${keyStart.lighting}/${keyStart.label} -> ${keyAfter.lighting}/${keyAfter.label}`);

      walkCheck('walkthrough-lighting-no-reload',
        desktop.bucket.glb_requests.length === 1 && desktop.bucket.external_requests.length === 0,
        `${desktop.bucket.glb_requests.length} baked-GLB request(s), ${desktop.bucket.external_requests.length} external `
          + 'request(s) across button + key preset switches');

      // Keyboard walk + interaction frame rate measured while walking forward.
      const walkStart = await walkState(desktop.page);
      const walkStartedAt = Date.now();
      const walkMid = await holdKeyUntil(desktop.page, 'KeyW', (state) => {
        const z = Number(state.camera.position && state.camera.position[2]);
        return z - Number(walkStart.camera.position[2]) > 1.0;
      });
      const walkMs = Math.max(1, Date.now() - walkStartedAt);
      const walkFrames = walkMid.frames - walkStart.frames;
      const walkFps = Number((walkFrames / (walkMs / 1000)).toFixed(2));
      const walkedZ = Number(walkMid.camera.position[2]) - Number(walkStart.camera.position[2]);
      walkCheck('walkthrough-keyboard-forward',
        Number.isFinite(walkedZ) && walkedZ > 1.0 && walkFps > 0,
        `W held ${walkMs} ms: z ${Number(walkStart.camera.position[2]).toFixed(2)} -> `
          + `${Number(walkMid.camera.position[2]).toFixed(2)} (delta ${walkedZ.toFixed(2)} m), `
          + `${walkFrames} frames (${walkFps} fps)`);

      const beforeStrafe = (await walkState(desktop.page)).camera.position;
      const afterStrafe = (await holdKeyUntil(desktop.page, 'KeyD', (state) => {
        const x = Number(state.camera.position && state.camera.position[0]);
        return Math.abs(x - Number(beforeStrafe[0])) > 0.6;
      })).camera.position;
      const strafe = Math.abs(Number(afterStrafe[0]) - Number(beforeStrafe[0]));
      walkCheck('walkthrough-keyboard-strafe',
        Number.isFinite(strafe) && strafe > 0.6,
        `D held until strafe: x ${Number(beforeStrafe[0]).toFixed(2)} -> ${Number(afterStrafe[0]).toFixed(2)} (delta ${strafe.toFixed(2)} m)`);

      // Ticket 07: Shift sprints (walk 3 m/s -> run 6 m/s, 0.3 s ramp). The
      // stats expose the speeds and the sprinting flag on the same walk object
      // the collision path reads. The 0.5 m distance floor keeps the check
      // frame-rate independent on a throttled page. The ramp may not complete
      // on a CPU-starved runner, so a speed above the pinned 3 m/s walk speed
      // proves the sprint engaged; runSpeed stays pinned at 6.
      const sprintStart = await walkState(desktop.page);
      await desktop.page.keyboard.down('ShiftLeft');
      const sprintState = await holdKeyUntil(desktop.page, 'KeyW', (state) => (
        Number(state.walk.currentSpeed) >= 5.9
      ), 10000);
      await desktop.page.keyboard.up('ShiftLeft');
      const sprintSpeed = Number(sprintState.walk.currentSpeed);
      const sprintDistance = Math.hypot(
        Number(sprintState.camera.position[0]) - Number(sprintStart.camera.position[0]),
        Number(sprintState.camera.position[2]) - Number(sprintStart.camera.position[2]),
      );
      walkCheck('walkthrough-keyboard-sprint',
        Number.isFinite(sprintSpeed) && sprintSpeed > 3.05
          && sprintState.walk.sprinting === true
          && Number(sprintState.walk.speed) === 3 && Number(sprintState.walk.runSpeed) === 6
          && Number.isFinite(sprintDistance) && sprintDistance > 0.5,
        `Shift+W: currentSpeed ${Number.isFinite(sprintSpeed) ? sprintSpeed.toFixed(2) : 'missing'} m/s `
          + `(walk ${sprintState.walk.speed} -> run ${sprintState.walk.runSpeed}), `
          + `sprinting=${sprintState.walk.sprinting}, moved ${Number.isFinite(sprintDistance) ? sprintDistance.toFixed(2) : 'n/a'} m`);

      const box = await desktop.page.locator('#walk-view canvas').boundingBox();
      const beforeLook = await walkState(desktop.page);
      if (box) {
        await desktop.page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
        await desktop.page.mouse.down();
        await desktop.page.mouse.move(box.x + box.width / 2 + 220, box.y + box.height / 2 + 40, { steps: 12 });
        await desktop.page.mouse.up();
        await desktop.page.waitForTimeout(150);
      }
      const afterLook = await walkState(desktop.page);
      let yawDelta = (Number(afterLook.walk.headingDeg) - Number(beforeLook.walk.headingDeg)) % 360;
      if (yawDelta > 180) yawDelta -= 360;
      if (yawDelta < -180) yawDelta += 360;
      walkCheck('walkthrough-mouse-look',
        Math.abs(yawDelta) > 10 && box !== null,
        `drag look: yaw ${Number(beforeLook.walk.headingDeg).toFixed(1)} -> `
          + `${Number(afterLook.walk.headingDeg).toFixed(1)} deg (delta ${yawDelta.toFixed(1)}), canvas drag ${box ? 'ok' : 'missing'}`);

      // Reset returns to the north gate and facing the axis.
      await desktop.page.click('#walk-reset');
      await desktop.page.waitForTimeout(200);
      const reset = await walkState(desktop.page);
      const resetPos = reset.camera.position || [];
      walkCheck('walkthrough-reset-north-gate',
        Math.abs(Number(resetPos[0]) - Number(spawn.x)) < 0.02
          && Math.abs(Number(resetPos[2]) - Number(spawn.z)) < 0.02
          && Math.abs(Number(reset.walk.headingDeg) - Number(config.yawDeg)) < 0.5,
        `reset: (${Number(resetPos[0]).toFixed(1)}, ${Number(resetPos[2]).toFixed(1)}) vs gate `
          + `(${spawn.x}, ${spawn.z}), yaw ${Number(reset.walk.headingDeg).toFixed(1)} deg`);

      // HUD hotspots: click each, then Enter/Space/Escape keyboard control.
      const spotAudit = [];
      for (let i = 0; i < WALK_SPOTS.length; i += 1) {
        const key = WALK_SPOTS[i];
        await desktop.page.locator(`#walk-hotspots .walk-spot[data-landmark="${key}"]`).click();
        await desktop.page.waitForTimeout(90);
        spotAudit.push(await desktop.page.evaluate((k) => ({
          key: k,
          index: (document.getElementById('walk-panel-index')?.textContent || '').trim(),
          name: (document.getElementById('walk-panel-name')?.textContent || '').trim(),
          hidden: document.getElementById('walk-panel')?.hidden,
          pressed: document.querySelectorAll(`#walk-hotspots .walk-spot[aria-pressed="true"]`).length,
          active: document.querySelector(`#walk-hotspots .walk-spot[data-landmark="${k}"]`)?.getAttribute('aria-pressed'),
        }), key));
      }
      const spotProblems = spotAudit.filter((item, i) => (
        item.index !== `SPOT ${String(i + 1).padStart(2, '0')} / 07`
        || !item.name || item.hidden !== false || item.pressed !== 1 || item.active !== 'true'
      ));
      walkCheck('walkthrough-hotspots',
        spotAudit.length === WALK_SPOTS.length && spotProblems.length === 0,
        spotProblems.length === 0
          ? `${spotAudit.length} bottom hotspots each open its panel (SPOT 01-07, one aria-pressed)`
          : spotProblems.map((item) => `${item.key}:${item.index}/${item.name}/${item.hidden}/${item.pressed}`).join('; '));

      const panelShot = await walkShot(desktop.page, 'walkthrough-desktop-panel.png', shots);
      await desktop.page.keyboard.press('Escape');
      await desktop.page.waitForTimeout(150);
      const keyboardAudit = await desktop.page.evaluate(() => {
        const panel = document.getElementById('walk-panel');
        const focusables = ['#walk-lighting', '#walk-reset', '.walk-spot', 'a[href="index.html"]'];
        return {
          panelHidden: panel.hidden,
          pressed: document.querySelectorAll('#walk-hotspots .walk-spot[aria-pressed="true"]').length,
          active: document.activeElement ? (document.activeElement.getAttribute('aria-label') || document.activeElement.textContent || '').trim().slice(0, 24) : '',
          focusable: focusables.every((selector) => {
            const el = document.querySelector(selector);
            return !!el && el.tabIndex >= 0 && !el.disabled;
          }),
          lightingTabindex: document.getElementById('walk-lighting')?.tabIndex,
          resetTabindex: document.getElementById('walk-reset')?.tabIndex,
        };
      });
      walkCheck('walkthrough-keyboard-controls',
        keyboardAudit.panelHidden && keyboardAudit.pressed === 0 && keyboardAudit.focusable
          && panelShot.bytes > 20000,
        `Esc closed the panel and returned focus to "${keyboardAudit.active}"; `
          + `lighting/reset/hotspots/back are tabbable (${keyboardAudit.lightingTabindex}/${keyboardAudit.resetTabindex})`);

      // Back link: same tab, lands on the showcase page.
      let backOk = false;
      let backDetail = '';
      try {
        await desktop.page.click('a[href="index.html"]');
        await desktop.page.waitForURL(/index\.html(\?|$)/, { timeout: 30000 });
        await desktop.page.waitForSelector('#stage', { timeout: 30000 });
        backOk = true;
        backDetail = `back link -> ${desktop.page.url().replace(/^file:\/\/\/.*\//, '')} (same tab, #stage present)`;
      } catch (err) {
        backDetail = `back link failed: ${String((err && err.message) || err).slice(0, 160)}`;
      }
      walkCheck('walkthrough-back-link', backOk, backDetail);

      walkCheck('walkthrough-no-external-requests', desktop.bucket.external_requests.length === 0,
        desktop.bucket.external_requests.length ? desktop.bucket.external_requests.slice(0, 4).join(', ') : 'only file:/data:/blob: requests');
      walkCheck('walkthrough-no-page-errors', desktop.bucket.page_errors.length === 0,
        desktop.bucket.page_errors.length ? desktop.bucket.page_errors.slice(0, 3).join(' | ') : '0 unhandled page errors');
      walkCheck('walkthrough-no-console-errors', desktop.bucket.console_errors.length === 0,
        desktop.bucket.console_errors.length ? desktop.bucket.console_errors.slice(0, 3).join(' | ') : '0 console errors');
      walkCheck('walkthrough-no-failed-requests', desktop.bucket.failed_requests.length === 0,
        desktop.bucket.failed_requests.length ? desktop.bucket.failed_requests.slice(0, 3).join(' | ') : '0 failed requests');

      out.desktop = {
        info,
        load_timing: loadTiming,
        performance: {
          load_ms: loadTiming.load_event_ms,
          walk_ready_ms: desktop.readyMs,
          interaction_ms: walkMs,
          interaction_frames: walkFrames,
          interaction_fps: walkFps,
        },
        walk: {
          eye_height_m: first.walk.eyeHeight,
          spawn: [Number(spawn.x), Number(spawn.z)],
          yaw_deg: Number(config.yawDeg),
          collision: {
            boxes: collision.boxes, radius: collision.radius, height: collision.height, source: collision.source,
          },
        },
        lighting: { cycle, exposures, key_intensity: keys, labels: samples.slice(0, 3).map((s) => s.label) },
        bucket: desktop.bucket,
      };
      buckets.desktop = desktop.bucket;
    } finally {
      await desktop.context.close();
    }

    // 3. Collision probe: walk straight into hall_body from a deep link.
    {
      const probe = await openWalkReviewPage(browser, { query: '?spawn=104,-195.6&yaw=0' });
      try {
        const before = await walkState(probe.page);
        await holdKeyUntil(probe.page, 'KeyW', (state) => {
          const collision = state.walk.collision || {};
          return Number(collision.blocked) > 0;
        });
        await probe.page.waitForTimeout(150);
        const finalState = await walkState(probe.page);
        const z = Number(finalState.camera.position[2]);
        const blocked = Number((finalState.walk.collision || {}).blocked);
        const inside = Number((finalState.walk.collision || {}).inside);
        const shot = await walkShot(probe.page, 'walkthrough-desktop-collision.png', shots);
        walkCheck('walkthrough-collision-blocks',
          Number.isFinite(z) && z > -196.15 && z < -195.0 && blocked > 0 && inside === 0 && shot.bytes > 20000,
          `walk into hall_body from (104, -195.6): z ${Number(before.camera.position[2]).toFixed(2)} -> ${z.toFixed(2)} `
            + `(wall at -196.40), blocked ${blocked} contact(s), inside=${inside}`);
        out.collision = { from_z: Number(before.camera.position[2]), to_z: z, blocked, inside, hit: finalState.walk.collision.hit };
        buckets.collision = probe.bucket;
      } finally {
        await probe.context.close();
      }
    }

    // 4. Mobile: left joystick walks, right-half drag looks.
    {
      const mobile = await openWalkReviewPage(browser, { viewport: { width: 390, height: 844 }, touch: true });
      try {
        const mobileLoad = await collectLoadTiming(mobile.page, mobile.readyMs);
        const before = await walkState(mobile.page);
        const cdp = await mobile.page.context().newCDPSession(mobile.page);
        const rect = await mobile.page.evaluate(() => {
          const r = document.querySelector('#walk-view canvas').getBoundingClientRect();
          const joy = document.querySelector('.walk-joystick');
          const jr = joy ? joy.getBoundingClientRect() : null;
          return {
            left: r.left, top: r.top, width: r.width, height: r.height,
            joy: jr && jr.width ? { x: jr.left + jr.width / 2, y: jr.top + jr.height / 2 } : null,
          };
        });
        const pt = (x, y, id = 1) => ({ x: Math.round(x), y: Math.round(y), id, radiusX: 4, radiusY: 4, force: 1 });
        const joyX = rect.joy ? rect.joy.x : rect.left + 144;
        const joyY = rect.joy ? rect.joy.y : rect.top + rect.height - 144;
        try {
          await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [pt(joyX, joyY)] });
          await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [pt(joyX, joyY - 70)] });
          const joystickDeadline = Date.now() + 60000;
          let moved = await walkState(mobile.page);
          let walked = Number(moved.camera.position[2]) - Number(before.camera.position[2]);
          while (Date.now() < joystickDeadline && walked <= 1.0) {
            await mobile.page.waitForTimeout(200);
            moved = await walkState(mobile.page);
            walked = Number(moved.camera.position[2]) - Number(before.camera.position[2]);
          }
          const joystick = (moved.walk.input || {}).joystick || {};
          await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
          walkCheck('walkthrough-mobile-joystick',
            Number.isFinite(walked) && walked > 1.0 && joystick.active === true && Number(joystick.y) > 0.9,
            `left joystick until forward: z delta ${walked.toFixed(2)} m, `
              + `joystick=${joystick.active ? 'active' : 'idle'} (${Number(joystick.x || 0).toFixed(2)}, ${Number(joystick.y || 0).toFixed(2)})`);

          // Ticket 07: the same joystick held at its edge (magnitude >= 0.85
          // for 0.35 s) engages the sprint; touch gets no extra button. As
          // with the keyboard sprint, a speed above the pinned 3 m/s walk
          // speed proves the ramp engaged on a CPU-starved runner.
          const mobileSprintStart = await walkState(mobile.page);
          await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [pt(joyX, joyY, 2)] });
          await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [pt(joyX, joyY - 70, 2)] });
          const mobileSprintDeadline = Date.now() + 10000;
          let mobileSprint = await walkState(mobile.page);
          let mobileSprintSpeed = Number(mobileSprint.walk.currentSpeed);
          while (Date.now() < mobileSprintDeadline && !(mobileSprintSpeed >= 5.9)) {
            await mobile.page.waitForTimeout(150);
            mobileSprint = await walkState(mobile.page);
            mobileSprintSpeed = Number(mobileSprint.walk.currentSpeed);
          }
          const mobileSprintJoystick = (mobileSprint.walk.input || {}).joystick || {};
          const mobileSprintMagnitude = Math.hypot(
            Number(mobileSprintJoystick.x || 0), Number(mobileSprintJoystick.y || 0),
          );
          await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
          const mobileSprintDistance = Math.hypot(
            Number(mobileSprint.camera.position[0]) - Number(mobileSprintStart.camera.position[0]),
            Number(mobileSprint.camera.position[2]) - Number(mobileSprintStart.camera.position[2]),
          );
          walkCheck('walkthrough-mobile-sprint',
            Number.isFinite(mobileSprintSpeed) && mobileSprintSpeed > 3.05
              && mobileSprint.walk.sprinting === true
              && Number(mobileSprint.walk.runSpeed) === 6
              && mobileSprintMagnitude >= 0.85
              && Number.isFinite(mobileSprintDistance) && mobileSprintDistance > 0.5,
            `edge joystick: currentSpeed ${Number.isFinite(mobileSprintSpeed) ? mobileSprintSpeed.toFixed(2) : 'missing'} m/s `
              + `(run ${mobileSprint.walk.runSpeed}), sprinting=${mobileSprint.walk.sprinting}, `
              + `magnitude ${mobileSprintMagnitude.toFixed(2)}, `
              + `moved ${Number.isFinite(mobileSprintDistance) ? mobileSprintDistance.toFixed(2) : 'n/a'} m`);

          const lookBefore = await walkState(mobile.page);
          const lookX = rect.left + rect.width * 0.75;
          const lookY = rect.top + rect.height * 0.5;
          await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [pt(lookX, lookY)] });
          for (let step = 1; step <= 8; step += 1) {
            await cdp.send('Input.dispatchTouchEvent', {
              type: 'touchMove',
              touchPoints: [pt(lookX - step * 18, lookY)],
            });
            await mobile.page.waitForTimeout(16);
          }
          await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
          await mobile.page.waitForTimeout(150);
          const lookAfter = await walkState(mobile.page);
          let lookYaw = (Number(lookAfter.walk.headingDeg) - Number(lookBefore.walk.headingDeg)) % 360;
          if (lookYaw > 180) lookYaw -= 360;
          if (lookYaw < -180) lookYaw += 360;
          walkCheck('walkthrough-mobile-look',
            Math.abs(lookYaw) > 10,
            `right-half drag: yaw ${Number(lookBefore.walk.headingDeg).toFixed(1)} -> `
              + `${Number(lookAfter.walk.headingDeg).toFixed(1)} deg (delta ${lookYaw.toFixed(1)})`);
        } finally {
          await cdp.detach().catch(() => {});
        }
        const shot = await walkShot(mobile.page, 'walkthrough-mobile-390x844.png', shots);
        const mobileProblems = [];
        if (mobile.bucket.page_errors.length) mobileProblems.push('page_errors');
        if (mobile.bucket.console_errors.length) mobileProblems.push('console_errors');
        if (mobile.bucket.external_requests.length) mobileProblems.push('external_requests');
        if (mobile.bucket.manifest_requests.length !== 1) mobileProblems.push('manifest requests');
        if (mobile.bucket.glb_requests.length !== 1) mobileProblems.push('baked-GLB requests');
        if (shot.bytes <= 20000) mobileProblems.push('blank screenshot');
        walkCheck('walkthrough-mobile-offline', mobileProblems.length === 0,
          mobileProblems.length === 0
            ? 'mobile context: one local GLB + one local manifest request, no external requests or errors'
            : mobileProblems.join(', '));
        out.mobile = {
          load_timing: mobileLoad,
          performance: { load_ms: mobileLoad.load_event_ms, walk_ready_ms: mobile.readyMs },
          bucket: mobile.bucket,
        };
        buckets.mobile = mobile.bucket;
      } finally {
        await mobile.context.close();
      }
    }

    // 5. Reduced motion: HUD transitions off, viewer follows the media query.
    {
      const opened = await openWalkReviewPage(browser, { reducedMotion: 'reduce' });
      try {
        const reduced = await opened.page.evaluate(() => {
          const view = document.getElementById('walk-view');
          const stats = window.walkthroughApi ? window.walkthroughApi.getRuntimeStats() : null;
          const durations = ['#walk-hotspots button', '#walk-lighting', '#walk-panel', '#walk-reset']
            .map((selector) => {
              const el = document.querySelector(selector);
              return el ? getComputedStyle(el).transitionDuration : '';
            });
          const crosshair = document.getElementById('walk-crosshair');
          return {
            matches: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
            dataset: view ? view.dataset.reducedMotion : '',
            stats: stats ? stats.reducedMotion : null,
            durations,
            crosshairAnimation: crosshair ? getComputedStyle(crosshair).animationName : '',
          };
        });
        await opened.page.emulateMedia({ reducedMotion: 'no-preference' });
        // Poll, not a fixed window: the media-query listener flips
        // dataset/stats asynchronously and can take >150 ms when the runner is
        // CPU-starved.
        let flipObserved = true;
        try {
          await opened.page.waitForFunction(
            () => {
              const view = document.getElementById('walk-view');
              const stats = window.walkthroughApi ? window.walkthroughApi.getRuntimeStats() : null;
              return !window.matchMedia('(prefers-reduced-motion: reduce)').matches
                && view?.dataset.reducedMotion === 'false'
                && stats?.reducedMotion === false;
            },
            { timeout: 3000 },
          );
        } catch (err) {
          flipObserved = false;
        }
        const live = await opened.page.evaluate(() => {
          const view = document.getElementById('walk-view');
          const stats = window.walkthroughApi ? window.walkthroughApi.getRuntimeStats() : null;
          return {
            matches: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
            dataset: view ? view.dataset.reducedMotion : '',
            stats: stats ? stats.reducedMotion : null,
          };
        });
        const noTransitions = reduced.durations.every((value) => value === '0s' || value === '');
        walkCheck('walkthrough-reduced-motion',
          flipObserved
            && reduced.matches && reduced.dataset === 'true' && reduced.stats === true && noTransitions
            && live.matches === false && live.dataset === 'false' && live.stats === false,
          `reduce: dataset=${reduced.dataset}, stats=${reduced.stats}, HUD transitions=${reduced.durations.join('/')}; `
            + `live change -> dataset=${live.dataset}, stats=${live.stats}`
            + `${flipObserved ? '' : ' (flip not observed within 3000 ms)'}`);
        out.reducedMotion = { ...reduced, live };
        buckets.reducedMotion = opened.bucket;
      } finally {
        await opened.context.close();
      }
    }

    // 6. No-WebGL fallback: a clear message, no canvas, no page errors.
    {
      const opened = await openWalkReviewPage(browser, {
        initScripts: [() => {
          const original = HTMLCanvasElement.prototype.getContext;
          HTMLCanvasElement.prototype.getContext = function (type, ...args) {
            if (typeof type === 'string' && type.toLowerCase().includes('webgl')) return null;
            return original.call(this, type, ...args);
          };
        }],
      });
      try {
        await opened.page.waitForFunction(() => {
          const el = document.getElementById('walk-loading');
          return !!el && /失败|未载入|WebGL/.test(el.textContent || '');
        }, { timeout: 15000 }).catch(() => {});
        const fallback = await opened.page.evaluate(() => ({
          message: (document.getElementById('walk-loading')?.textContent || '').replace(/\s+/g, ' ').trim(),
          done: !!document.getElementById('walk-loading')?.classList.contains('done'),
          canvas: document.querySelectorAll('#walk-view canvas').length,
        }));
        const shot = await walkShot(opened.page, 'walkthrough-fallback-no-webgl.png', shots);
        walkCheck('walkthrough-fallback-message',
          !fallback.done && /WebGL/i.test(fallback.message) && fallback.canvas === 0 && shot.bytes > 10000,
          `${fallback.message || 'no failure message'} (canvas=${fallback.canvas})`);
        walkCheck('walkthrough-fallback-no-page-errors', opened.bucket.page_errors.length === 0,
          opened.bucket.page_errors.length === 0 ? '0 unhandled page errors' : opened.bucket.page_errors.slice(0, 3).join(' | '));
        out.fallback = fallback;
        buckets.fallback = opened.bucket;
      } finally {
        await opened.context.close();
      }
    }

    // 7. Recorded acceptance thresholds: file:// load and interaction frame rate.
    const desktopPerf = out.desktop ? out.desktop.performance : {};
    const mobilePerf = out.mobile ? out.mobile.performance : {};
    const metricValues = {
      desktop_load_ms: desktopPerf.load_ms,
      desktop_walk_ready_ms: desktopPerf.walk_ready_ms,
      mobile_load_ms: mobilePerf.load_ms,
      mobile_walk_ready_ms: mobilePerf.walk_ready_ms,
      interaction_fps: desktopPerf.interaction_fps,
    };
    const thresholdResults = {};
    for (const [key, spec] of Object.entries(walkThresholds)) {
      const value = Object.prototype.hasOwnProperty.call(metricValues, key) ? metricValues[key] : null;
      thresholdResults[key] = {
        value,
        threshold: spec.value,
        comparator: spec.comparator,
        within: withinThreshold(spec, value),
      };
    }
    const perfPresent = Object.values(thresholdResults).every((item) => typeof item.value === 'number' && Number.isFinite(item.value));
    const perfWithin = Object.values(thresholdResults).every((item) => item.within);
    walkCheck('walkthrough-performance',
      perfPresent && perfWithin,
      `desktop load=${desktopPerf.load_ms} ms / walk-ready=${desktopPerf.walk_ready_ms} ms (<=${walkThresholds.desktop_load_ms.value}), `
        + `mobile load=${mobilePerf.load_ms} ms / walk-ready=${mobilePerf.walk_ready_ms} ms (<=${walkThresholds.mobile_load_ms.value}), `
        + `interaction=${desktopPerf.interaction_fps} fps (>=${walkThresholds.interaction_fps.value}); `
        + `thresholds ${walkEnforce ? 'enforced' : 'recorded/advisory'}, within=${perfWithin}`);
    out.thresholds = walkThresholds;
    out.threshold_results = thresholdResults;
    out.performance = { desktop: desktopPerf, mobile: mobilePerf };

    const diagProblems = [];
    for (const [name, bucket] of Object.entries(buckets)) {
      if (!bucket) continue;
      if (bucket.page_errors.length) diagProblems.push(`${name} page_errors`);
      // The no-WebGL context deliberately logs its own failure via console.error
      // (the page's fallback message); every other context must stay clean.
      if (name !== 'fallback' && bucket.console_errors.length) diagProblems.push(`${name} console_errors`);
      if (bucket.external_requests.length) diagProblems.push(`${name} external_requests`);
      if (bucket.failed_requests.length) diagProblems.push(`${name} failed_requests`);
    }
    out.diagnostics = Object.fromEntries(Object.entries(buckets).map(([name, bucket]) => [name, {
      page_errors: bucket.page_errors.length,
      console_errors: bucket.console_errors.length,
      external_requests: bucket.external_requests.length,
      failed_requests: bucket.failed_requests.length,
    }]));
    walkCheck('walkthrough-diagnostics', diagProblems.length === 0,
      diagProblems.length === 0
        ? `0 page/console/external/failed errors across ${Object.keys(buckets).length} walkthrough contexts`
        : diagProblems.join('; '));
    return out;
  }

  const report = {
    page: reportPath(walkthroughPath),
    outDir: reportPath(outDir),
    browserVersion: browser.version(),
    checks: walkChecks,
  };
  try {
    const walk = await runWalkthroughReview(browser, shots);
    Object.assign(report, walk);
  } catch (err) {
    walkCheck('walkthrough-exception', false, String((err && err.stack) || err).slice(0, 1200));
  }
  report.screenshots = shots;
  report.thresholds = walkContract.thresholds;
  report.ok = walkChecks.length > 0
    && walkChecks.every((item) => item.ok || (!walkEnforce && walkAdvisory.has(item.name)));
  return {
    report,
    checks: walkChecks,
    stdout: {
      ok: report.ok,
      page: report.page,
      browserVersion: report.browserVersion,
      checks: walkChecks,
      screenshots: shots,
    },
  };
}

module.exports = { runWalkthrough };
