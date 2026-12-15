#!/usr/bin/env node
/**
 * Real-browser WebGL evidence pass for the single-file showcase page.
 *
 * Opens the built page over file:// with WebGL enabled (Chromium/Playwright),
 * audits the embedded GLB texture/sign contract, checks all 7 hotspots, 5
 * gallery images, zero console/page errors and zero external network requests,
 * and writes screenshots + report.json.  It does not hide the canvas.
 *
 * Usage:
 *   PLAYWRIGHT_PATH=... node scripts/browser-review.js \
 *     [gzwpc-showcase.html] [--shots=DIR] [--meta=scripts/showcase-meta.json]
 *
 * Playwright path defaults to /root/pw/node_modules/playwright; override with
 * PLAYWRIGHT_PATH.  On Windows the shared launcher uses D3D11/ANGLE by default
 * (disable with SHOWCASE_DISABLE_D3D11=1 or extend with SHOWCASE_CHROMIUM_GPU_ARGS).
 */
'use strict';

const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');
const { chromiumLaunchArgs } = require('./chromium-launch.js');

const ROOT = path.join(__dirname, '..');
const rawArgs = process.argv.slice(2);
function option(name, fallback) {
  const hit = rawArgs.find((arg) => arg.startsWith(`--${name}=`));
  return hit ? hit.slice(name.length + 3) : fallback;
}
const pagePath = path.resolve(
  rawArgs.find((arg) => !arg.startsWith('--')) || path.join(ROOT, 'gzwpc-showcase.html'),
);
const outDir = path.resolve(option('shots', path.join(ROOT, '.verify', 'browser')));
const metaPath = path.resolve(option('meta', path.join(__dirname, 'showcase-meta.json')));
const meta = JSON.parse(fs.readFileSync(metaPath, 'utf8'));
const assetsDir = path.join(ROOT, 'assets', 'signs');
const SIGN_NAMES = [
  'sign_activity_vertical', 'sign_gate_cn', 'sign_gym_cn',
  'sign_library_vertical', 'sign_training_vertical',
  'sign_zong_left_cn', 'sign_zong_right_cn',
];

function numericOption(name, envName, fallback) {
  const env = process.env[envName];
  const fromArg = option(name, env !== undefined ? env : '');
  const parsed = Number(fromArg);
  return fromArg !== '' && Number.isFinite(parsed) ? parsed : fallback;
}

// Thresholds are recorded in report.json and configurable via CLI/env.
// They are advisory by default because headless GPU timings vary; pass
// --enforce-thresholds=1 (or SHOWCASE_REVIEW_ENFORCE_THRESHOLDS=1) to fail on them.
const thresholds = {
  load_ms: numericOption('max-load-ms', 'SHOWCASE_REVIEW_MAX_LOAD_MS', 5000),
  viewer_ready_ms: numericOption('max-viewer-ready-ms', 'SHOWCASE_REVIEW_MAX_READY_MS', 10000),
  idle_fps_max: numericOption('max-idle-fps', 'SHOWCASE_REVIEW_MAX_IDLE_FPS', 0.5),
  interaction_fps_min: numericOption('min-interaction-fps', 'SHOWCASE_REVIEW_MIN_INTERACTION_FPS', 30),
  enforce: option('enforce-thresholds', process.env.SHOWCASE_REVIEW_ENFORCE_THRESHOLDS || '0') === '1',
};

const playwrightPath = process.env.PLAYWRIGHT_PATH || '/root/pw/node_modules/playwright';
let chromium;
try {
  ({ chromium } = require(playwrightPath));
} catch (err) {
  console.log(JSON.stringify({
    ok: false,
    checks: [{ name: 'runner', ok: false, detail: `cannot load Playwright from ${playwrightPath}: ${err.message}` }],
  }, null, 2));
  process.exit(1);
}

const checks = [];
function check(name, ok, detail) {
  checks.push({ name, ok: !!ok, detail: String(detail == null ? '' : detail) });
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

function attachDiagnostics(page, bucket) {
  page.on('pageerror', (err) => bucket.page_errors.push(String((err && err.message) || err)));
  page.on('console', (msg) => {
    if (msg.type() === 'error') bucket.console_errors.push(msg.text());
  });
  page.on('request', (request) => {
    if (!localUrl(request.url())) bucket.external_requests.push(request.url());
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

async function waitUntilIdle(page, timeout = 6000) {
  const deadline = Date.now() + timeout;
  let lastFired = null;
  let snap = await runtimeSnapshot(page);
  while (Date.now() < deadline) {
    if (lastFired !== null && snap.rafFired === lastFired) return snap;
    lastFired = snap.rafFired;
    await page.waitForTimeout(200);
    snap = await runtimeSnapshot(page);
  }
  return snap;
}

async function runtimeSnapshot(page) {
  return page.evaluate(() => {
    const probe = window.__runtimeProbe || null;
    const viewer = window.viewerApi;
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

function embeddedGlbAudit() {
  const html = fs.readFileSync(pagePath, 'utf8');
  const match = html.match(/<script id="glb-base64" type="text\/plain">([^<]*)<\/script>/);
  if (!match) return { ok: false, detail: 'glb-base64 block missing' };
  const bytes = Buffer.from(match[1].replace(/\s+/g, ''), 'base64');
  if (bytes.length < 20) return { ok: false, detail: 'embedded GLB too short' };
  const jsonLength = bytes.readUInt32LE(12);
  const jsonType = bytes.readUInt32LE(16);
  if (jsonType !== 0x4e4f534a || 20 + jsonLength > bytes.length) {
    return { ok: false, detail: 'bad embedded GLB JSON chunk' };
  }
  let doc;
  try {
    doc = JSON.parse(bytes.subarray(20, 20 + jsonLength).toString('utf8'));
  } catch (err) {
    return { ok: false, detail: `embedded GLB JSON parse failed: ${err.message}` };
  }
  const images = doc.images || [];
  const textures = doc.textures || [];
  const materials = doc.materials || [];
  const matNames = materials.map((m) => m.name || '');
  const imageNames = images.map((image) => image.name || '');
  const signImages = imageNames.filter((name) => name.startsWith('tex_sign_'));
  let uvPrimitives = 0;
  const usedSignMaterials = new Set();
  for (const mesh of doc.meshes || []) {
    for (const prim of mesh.primitives || []) {
      if (!prim.attributes || !('TEXCOORD_0' in prim.attributes)) continue;
      uvPrimitives += 1;
      const material = matNames[prim.material];
      if (SIGN_NAMES.includes(material)) usedSignMaterials.add(material);
    }
  }
  const signProblems = [];
  for (const name of SIGN_NAMES) {
    const material = materials.find((item) => item.name === name);
    if (!material) {
      signProblems.push(`${name}: missing material`);
      continue;
    }
    const pbr = material.pbrMetallicRoughness || {};
    const textureRef = pbr.baseColorTexture || {};
    const texture = textures[textureRef.index];
    const image = texture ? images[texture.source] : null;
    if (!image || image.name !== `tex_${name}`) {
      signProblems.push(`${name}: texture ${image ? image.name : 'missing'}`);
    }
    if (material.alphaMode !== 'BLEND' || !material.doubleSided) {
      signProblems.push(`${name}: alpha/doubleSided`);
    }
    if (!usedSignMaterials.has(name)) signProblems.push(`${name}: no sign UV primitive`);
    const assetPath = path.join(assetsDir, `tex_${name}.png`);
    if (!fs.existsSync(assetPath)) {
      signProblems.push(`${name}: missing assets/signs PNG`);
    } else if (image && typeof image.bufferView === 'number') {
      // BIN chunk starts after the padded JSON chunk.
      const jsonPadded = 20 + ((jsonLength + 3) & ~3);
      if (jsonPadded + 8 <= bytes.length) {
        const binLength = bytes.readUInt32LE(jsonPadded);
        const binType = bytes.readUInt32LE(jsonPadded + 4);
        const binStart = jsonPadded + 8;
        const bv = (doc.bufferViews || [])[image.bufferView];
        if (binType === 0x004e4942 && bv && binStart + (bv.byteOffset || 0) + bv.byteLength <= bytes.length) {
          const start = binStart + (bv.byteOffset || 0);
          const embedded = bytes.subarray(start, start + bv.byteLength);
          if (!embedded.equals(fs.readFileSync(assetPath))) {
            signProblems.push(`${name}: embedded PNG differs from assets/signs`);
          }
        } else {
          signProblems.push(`${name}: bad bufferView for PNG audit`);
        }
      }
    }
  }
  const stats = {
    bytes: bytes.length,
    textures: textures.length,
    images: images.length,
    tile_textures: imageNames.length - signImages.length,
    sign_textures: signImages.length,
    uv_primitives: uvPrimitives,
    sign_materials_with_uv: usedSignMaterials.size,
  };
  const countsOk = stats.textures === meta.textures
    && stats.images === meta.textures
    && stats.tile_textures === meta.tile_textures
    && stats.sign_textures === meta.sign_textures
    && stats.uv_primitives === meta.uv_primitives
    && stats.sign_materials_with_uv === SIGN_NAMES.length;
  return {
    ok: countsOk && signProblems.length === 0,
    stats,
    signProblems,
    detail: `${stats.textures} textures (${stats.tile_textures} tile + ${stats.sign_textures} sign), `
      + `${stats.uv_primitives} UV primitives, ${stats.sign_materials_with_uv} sign materials; `
      + (signProblems.length ? `problems: ${signProblems.slice(0, 4).join('; ')}` : 'sign PNG bytes match assets/signs'),
  };
}

async function waitReady(page) {
  await page.waitForFunction(() => {
    const el = document.getElementById('loading');
    return !!el && el.classList.contains('done');
  }, { timeout: 60000 });
  const readyAt = await page.evaluate(() => performance.now());
  await page.waitForTimeout(1200);
  return readyAt;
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

async function findCanvasDragPoint(page) {
  return page.evaluate(() => {
    const stageEl = document.getElementById('stage');
    if (!stageEl) return null;
    const rect = stageEl.getBoundingClientRect();
    for (const [fx, fy] of [[0.18, 0.22], [0.82, 0.22], [0.18, 0.78], [0.82, 0.78]]) {
      const x = rect.left + rect.width * fx;
      const y = rect.top + rect.height * fy;
      const hit = document.elementFromPoint(x, y);
      if (hit && hit.tagName === 'CANVAS') return { x, y };
    }
    return { x: rect.left + rect.width * 0.18, y: rect.top + rect.height * 0.22 };
  });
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

async function touchGesture(page, kind) {
  await page.locator('#viewer3d canvas').scrollIntoViewIfNeeded().catch(() => {});
  await page.waitForTimeout(150);
  const points = await page.evaluate((gestureKind) => {
    const stage = document.getElementById('stage');
    if (!stage) return null;
    const rect = stage.getBoundingClientRect();
    const isCanvas = (x, y) => {
      const el = document.elementFromPoint(x, y);
      return !!el && el.tagName === 'CANVAS';
    };
    if (gestureKind === 'drag') {
      for (const [fx, fy] of [[0.18, 0.25], [0.82, 0.25], [0.18, 0.78], [0.82, 0.78], [0.5, 0.25], [0.5, 0.75]]) {
        const x = rect.left + rect.width * fx;
        const y = rect.top + rect.height * fy;
        if (isCanvas(x, y)) return [{ x, y }];
      }
      return null;
    }
    const candidates = [
      [0.22, 0.25], [0.78, 0.25], [0.22, 0.75], [0.78, 0.75],
      [0.5, 0.25], [0.5, 0.75], [0.3, 0.5], [0.7, 0.5],
    ];
    for (let i = 0; i < candidates.length; i += 1) {
      for (let j = i + 1; j < candidates.length; j += 1) {
        const a = { x: rect.left + rect.width * candidates[i][0], y: rect.top + rect.height * candidates[i][1] };
        const b = { x: rect.left + rect.width * candidates[j][0], y: rect.top + rect.height * candidates[j][1] };
        if (Math.hypot(a.x - b.x, a.y - b.y) > 60 && isCanvas(a.x, a.y) && isCanvas(b.x, b.y)) return [a, b];
      }
    }
    return null;
  }, kind);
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

async function pageInfo(page) {
  return page.evaluate(() => {
    const canvas = document.querySelector('#viewer3d canvas');
    const gl = canvas ? (canvas.getContext('webgl2') || canvas.getContext('webgl')) : null;
    let renderer = '';
    let vendor = '';
    if (gl) {
      const ext = gl.getExtension('WEBGL_debug_renderer_info');
      if (ext) {
        renderer = gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) || '';
        vendor = gl.getParameter(ext.UNMASKED_VENDOR_WEBGL) || '';
      }
    }
    return {
      title: document.title,
      canvas: canvas ? {
        width: canvas.width, height: canvas.height,
        clientWidth: canvas.clientWidth, clientHeight: canvas.clientHeight,
      } : null,
      webgl: !!gl,
      renderer,
      vendor,
      loading_fail: !!document.querySelector('.loading-fail'),
      hotspots: document.querySelectorAll('.hotspot').length,
      gallery_images: [...document.querySelectorAll('.gallery-grid img')].filter((img) => img.complete && img.naturalWidth > 0).length,
      stats: [...document.querySelectorAll('.stats .stat b')].map((el) => el.textContent.trim()),
      scroll_width: document.documentElement.scrollWidth,
      inner_width: window.innerWidth,
    };
  });
}

async function auditHotspots(page) {
  const results = [];
  const keys = ['gate', 'plaza', 'library', 'teaching', 'dorms', 'gym', 'track'];
  for (let i = 0; i < keys.length; i += 1) {
    const key = keys[i];
    await page.locator(`.hotspot[data-landmark="${key}"]`).click();
    await page.waitForTimeout(120);
    const state = await page.evaluate((k) => ({
      index: (document.querySelector('.lm-index')?.textContent || '').trim(),
      name: (document.querySelector('.lm-name')?.textContent || '').trim(),
      activeHotspot: document.querySelectorAll(`.hotspot.active[data-landmark="${k}"]`).length,
      activeLegend: document.querySelectorAll(`.lm-btn.on[data-landmark="${k}"]`).length,
    }), key);
    results.push({
      key, ...state,
      expectedIndex: `SPOT ${String(i + 1).padStart(2, '0')} / ${String(meta.hotspots).padStart(2, '0')}`,
    });
  }
  await page.locator('#reset-view').click();
  await page.waitForTimeout(400);
  return results;
}

async function runDesktop(browser, shots) {
  const bucket = { page_errors: [], console_errors: [], external_requests: [], failed_requests: [] };
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  attachDiagnostics(page, bucket);
  await page.addInitScript(installRuntimeProbe);
  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });
  check('desktop-load', true, 'file:// page loaded');
  const desktopReadyMs = await waitReady(page);
  const loadTiming = await collectLoadTiming(page, desktopReadyMs);
  await page.waitForTimeout(300);
  const info = await pageInfo(page);
  check('desktop-webgl-ready', info.webgl && !info.loading_fail && !!info.canvas,
    `${info.canvas ? `${info.canvas.width}x${info.canvas.height}` : 'no canvas'}; renderer=${info.renderer || 'n/a'}`);
  check('desktop-hotspot-count', info.hotspots === meta.hotspots, `${info.hotspots}/${meta.hotspots} hotspots`);
  check('desktop-gallery-count', info.gallery_images === meta.images, `${info.gallery_images}/${meta.images} gallery images`);

  const idleStart = await waitUntilIdle(page);
  await page.waitForTimeout(800);
  const idleEnd = await runtimeSnapshot(page);
  const idleScheduled = idleEnd.rafScheduled - idleStart.rafScheduled;
  const idleFired = idleEnd.rafFired - idleStart.rafFired;
  const idleFramesRendered = idleStart.stats && idleEnd.stats
    ? idleEnd.stats.framesRendered - idleStart.stats.framesRendered
    : null;
  const idleFps = idleFramesRendered == null ? null : Number((idleFramesRendered / 0.8).toFixed(2));
  check('desktop-on-demand-idle',
    idleStart.rafScheduled !== null && idleScheduled === 0 && idleFired === 0,
    `idle 800 ms: rAF scheduled +${idleScheduled}, fired +${idleFired}`);
  const desktopStats = idleEnd.stats;
  const desktopCanvas = idleEnd.canvas;
  const desktopQualityOk = !!desktopStats && !!desktopCanvas
    && desktopStats.quality.mode === 'high'
    && desktopStats.quality.maxPixelRatio === 2
    && desktopStats.quality.shadowMapSize === 2048
    && desktopStats.pixelRatio <= 2
    && Math.abs(desktopCanvas.width - desktopCanvas.clientWidth * desktopStats.pixelRatio) <= 1;
  check('desktop-adaptive-quality', desktopQualityOk,
    desktopStats && desktopCanvas
      ? `mode=${desktopStats.quality.mode}, dpr=${desktopStats.pixelRatio}/${desktopStats.quality.maxPixelRatio}, `
        + `shadow=${desktopStats.quality.shadowMapSize}, canvas=${desktopCanvas.width}x${desktopCanvas.height}`
      : 'runtime stats unavailable');

  const stage = page.locator('#stage');
  const stagePath = path.join(outDir, 'desktop-stage-default.png');
  await stage.screenshot({ path: stagePath });
  const stageBytes = fs.existsSync(stagePath) ? fs.statSync(stagePath).size : 0;
  shots.push({ name: 'desktop-stage-default.png', bytes: stageBytes });
  check('desktop-render-nonblank', stageBytes > 20000, `stage screenshot ${stageBytes} bytes`);
  const fullPath = path.join(outDir, 'desktop-1440x900-full.png');
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: fullPath, fullPage: true });
  shots.push({ name: 'desktop-1440x900-full.png', bytes: fs.statSync(fullPath).size });

  await stage.scrollIntoViewIfNeeded();
  await page.waitForTimeout(150);
  const dragPoint = await findCanvasDragPoint(page);
  const interactionStartedAt = Date.now();
  const beforeOrbit = await runtimeSnapshot(page);
  if (dragPoint) {
    await page.mouse.move(dragPoint.x, dragPoint.y);
    await page.mouse.down();
    for (let step = 1; step <= 8; step += 1) {
      await page.mouse.move(dragPoint.x + step * 12, dragPoint.y + step * 5);
      await page.waitForTimeout(16);
    }
    await page.mouse.up();
  }
  await page.waitForTimeout(250);
  const afterOrbit = await waitUntilIdle(page);
  const interactionMs = Math.max(1, Date.now() - interactionStartedAt);
  const interactionFramesRendered = beforeOrbit.stats && afterOrbit.stats
    ? afterOrbit.stats.framesRendered - beforeOrbit.stats.framesRendered
    : null;
  const interactionFps = interactionFramesRendered == null
    ? null
    : Number((interactionFramesRendered / (interactionMs / 1000)).toFixed(2));
  const orbitScheduled = afterOrbit.rafScheduled - beforeOrbit.rafScheduled;
  const orbitFired = afterOrbit.rafFired - beforeOrbit.rafFired;
  const orbitShadowDelta = afterOrbit.offscreenBinds - beforeOrbit.offscreenBinds;
  check('desktop-interaction-renders',
    orbitScheduled > 0 && orbitFired > 0,
    `orbit drag scheduled +${orbitScheduled} rAF, fired +${orbitFired} rAF callbacks`);
  await page.waitForTimeout(800);
  const afterOrbitIdle = await runtimeSnapshot(page);
  const orbitIdleScheduled = afterOrbitIdle.rafScheduled - afterOrbit.rafScheduled;
  const orbitIdleFired = afterOrbitIdle.rafFired - afterOrbit.rafFired;
  check('desktop-interaction-settles-idle',
    orbitIdleScheduled === 0 && orbitIdleFired === 0,
    `post-damping idle 800 ms (settled in ${orbitFired} frames): rAF scheduled +${orbitIdleScheduled}, fired +${orbitIdleFired}`);
  const orbitPath = path.join(outDir, 'desktop-stage-orbit.png');
  await stage.screenshot({ path: orbitPath });
  const orbitBuf = fs.readFileSync(orbitPath);
  const defaultBuf = fs.readFileSync(stagePath);
  check('desktop-interaction-visual',
    orbitBuf.length > 20000 && !orbitBuf.equals(defaultBuf),
    `orbit screenshot ${orbitBuf.length} bytes, ${orbitBuf.equals(defaultBuf) ? 'identical to' : 'differs from'} default ${defaultBuf.length} bytes`);
  shots.push({ name: 'desktop-stage-orbit.png', bytes: orbitBuf.length });
  check('desktop-static-shadows',
    idleEnd.offscreenBinds > 0 && orbitShadowDelta === 0,
    `initial shadow pass = ${idleEnd.offscreenBinds} offscreen framebuffer binds; orbit/idle delta +${orbitShadowDelta}`);
  const settledShadowDelta = afterOrbitIdle.offscreenBinds - afterOrbit.offscreenBinds;
  check('desktop-static-shadows-settled', settledShadowDelta === 0,
    `post-interaction idle shadow binds +${settledShadowDelta}`);

  await page.locator('#reset-view').click();
  await page.waitForTimeout(250);
  await waitUntilIdle(page);
  const beforeRefresh = await runtimeSnapshot(page);
  await page.evaluate(() => window.viewerApi.refreshShadows());
  await page.waitForTimeout(200);
  const afterRefresh = await runtimeSnapshot(page);
  const refreshBindDelta = afterRefresh.offscreenBinds - beforeRefresh.offscreenBinds;
  const refreshFrameDelta = afterRefresh.rafFired - beforeRefresh.rafFired;
  check('desktop-shadow-refresh',
    refreshBindDelta > 0 && refreshFrameDelta > 0,
    `refreshShadows: +${refreshFrameDelta} rAF callbacks, +${refreshBindDelta} offscreen shadow binds`);

  const beforeVisibility = await runtimeSnapshot(page);
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await page.waitForTimeout(200);
  const afterVisibility = await runtimeSnapshot(page);
  const visibilityFired = afterVisibility.rafFired - beforeVisibility.rafFired;
  check('desktop-visibility-resume', visibilityFired > 0,
    `visibilitychange resume fired +${visibilityFired} rAF callbacks`);

  const beforeResize = await runtimeSnapshot(page);
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.waitForTimeout(300);
  const afterResize = await runtimeSnapshot(page);
  const resizeFired = afterResize.rafFired - beforeResize.rafFired;
  const resizeCanvasOk = !!afterResize.canvas && !!afterResize.stats
    && Math.abs(afterResize.canvas.width - afterResize.canvas.clientWidth * afterResize.stats.pixelRatio) <= 1
    && Math.abs(afterResize.canvas.height - afterResize.canvas.clientHeight * afterResize.stats.pixelRatio) <= 1
    && (afterResize.canvas.width !== beforeResize.canvas.width
      || afterResize.canvas.height !== beforeResize.canvas.height);
  check('desktop-resize-renders', resizeFired > 0 && resizeCanvasOk,
    `1280x800 resize fired +${resizeFired} rAF callbacks; canvas ${beforeResize.canvas.width}x${beforeResize.canvas.height} -> ${afterResize.canvas.width}x${afterResize.canvas.height}`);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.waitForTimeout(250);

  const hotspots = await auditHotspots(page);
  const hotspotProblems = hotspots.filter((item) => (
    item.index !== item.expectedIndex || !item.name || item.activeHotspot !== 1 || item.activeLegend !== 1
  ));
  check('desktop-hotspots', hotspots.length === meta.hotspots && hotspotProblems.length === 0,
    hotspots.map((item) => `${item.key}:${item.index}`).join(', '));
  check('desktop-no-external-requests', bucket.external_requests.length === 0,
    bucket.external_requests.length ? bucket.external_requests.slice(0, 4).join(', ') : 'only file:/data:/blob: URLs');
  check('desktop-no-page-errors', bucket.page_errors.length === 0,
    bucket.page_errors.length ? bucket.page_errors.slice(0, 3).join(' | ') : '0 page errors');
  check('desktop-no-console-errors', bucket.console_errors.length === 0,
    bucket.console_errors.length ? bucket.console_errors.slice(0, 3).join(' | ') : '0 console errors');
  check('desktop-no-failed-requests', bucket.failed_requests.length === 0,
    bucket.failed_requests.length ? bucket.failed_requests.slice(0, 3).join(' | ') : '0 failed requests');
  await context.close();
  return {
    info, hotspots, bucket,
    load_timing: loadTiming,
    performance: {
      idle_fps: idleFps,
      idle_frames_rendered: idleFramesRendered,
      idle_window_ms: 800,
      interaction_fps: interactionFps,
      interaction_frames_rendered: interactionFramesRendered,
      interaction_ms: interactionMs,
    },
    runtime: {
      idle: { scheduled: idleScheduled, fired: idleFired },
      orbit: {
        scheduled: orbitScheduled, fired: orbitFired, shadow_delta: orbitShadowDelta,
        settled_scheduled: orbitIdleScheduled, settled_fired: orbitIdleFired,
      },
      visibility: { fired: visibilityFired },
      resize: { fired: resizeFired, canvas: afterResize.canvas },
      refresh: { shadow_delta: refreshBindDelta, frame_delta: refreshFrameDelta },
      stats: afterRefresh.stats,
      dataset: afterRefresh.dataset,
    },
  };
}

async function runMobile(browser, shots) {
  const bucket = { page_errors: [], console_errors: [], external_requests: [], failed_requests: [] };
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true,
  });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  attachDiagnostics(page, bucket);
  await page.addInitScript(installRuntimeProbe);
  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });
  const mobileReadyMs = await waitReady(page);
  const mobileLoadTiming = await collectLoadTiming(page, mobileReadyMs);
  await page.waitForTimeout(300);
  const info = await pageInfo(page);
  check('mobile-webgl-ready', info.webgl && !info.loading_fail && !!info.canvas,
    `${info.canvas ? `${info.canvas.width}x${info.canvas.height}` : 'no canvas'}; renderer=${info.renderer || 'n/a'}`);
  const mobileIdleStart = await runtimeSnapshot(page);
  await page.waitForTimeout(800);
  const mobileIdleEnd = await runtimeSnapshot(page);
  const mobileIdleScheduled = mobileIdleEnd.rafScheduled - mobileIdleStart.rafScheduled;
  const mobileIdleFired = mobileIdleEnd.rafFired - mobileIdleStart.rafFired;
  check('mobile-on-demand-idle',
    mobileIdleStart.rafScheduled !== null && mobileIdleScheduled === 0 && mobileIdleFired === 0,
    `idle 800 ms: rAF scheduled +${mobileIdleScheduled}, fired +${mobileIdleFired}`);
  const mobileStats = mobileIdleEnd.stats;
  const mobileQualityOk = !!mobileStats
    && mobileStats.quality.mode === 'low'
    && mobileStats.quality.maxPixelRatio === 1.5
    && mobileStats.quality.shadowMapSize === 1024
    && mobileStats.pixelRatio <= 1.5;
  check('mobile-adaptive-quality', mobileQualityOk,
    mobileStats
      ? `mode=${mobileStats.quality.mode}, dpr=${mobileStats.pixelRatio}/${mobileStats.quality.maxPixelRatio}, `
        + `shadow=${mobileStats.quality.shadowMapSize}`
      : 'runtime stats unavailable');
  const stagePath = path.join(outDir, 'mobile-stage-default.png');
  await page.locator('#stage').screenshot({ path: stagePath });
  const stageBytes = fs.existsSync(stagePath) ? fs.statSync(stagePath).size : 0;
  shots.push({ name: 'mobile-stage-default.png', bytes: stageBytes });
  check('mobile-render-nonblank', stageBytes > 15000, `stage screenshot ${stageBytes} bytes`);
  const frame = await page.evaluate(() => {
    const stage = document.getElementById('stage')?.getBoundingClientRect();
    const spots = [...document.querySelectorAll('.hotspot')].map((el) => el.getBoundingClientRect());
    return {
      inside: !!stage && spots.length === 7 && spots.every((r) => (
        r.left >= stage.left && r.right <= stage.right && r.top >= stage.top && r.bottom <= stage.bottom
      )),
      scroll_width: document.documentElement.scrollWidth,
      inner_width: window.innerWidth,
    };
  });
  check('mobile-hotspots-inside-stage', frame.inside, `${info.hotspots} hotspots inside stage`);
  check('mobile-no-horizontal-scroll', frame.scroll_width <= frame.inner_width,
    `${frame.scroll_width}/${frame.inner_width}`);
  check('mobile-no-external-requests', bucket.external_requests.length === 0,
    bucket.external_requests.length ? bucket.external_requests.slice(0, 4).join(', ') : 'only file:/data:/blob: URLs');
  check('mobile-no-page-errors', bucket.page_errors.length === 0,
    bucket.page_errors.length ? bucket.page_errors.slice(0, 3).join(' | ') : '0 page errors');
  check('mobile-no-console-errors', bucket.console_errors.length === 0,
    bucket.console_errors.length ? bucket.console_errors.slice(0, 3).join(' | ') : '0 console errors');
  const touchDrag = await touchGesture(page, 'drag');
  const touchPinch = await touchGesture(page, 'pinch');
  const touchShotPath = path.join(outDir, 'mobile-stage-touch-pinch.png');
  await page.locator('#stage').screenshot({ path: touchShotPath });
  shots.push({ name: 'mobile-stage-touch-pinch.png', bytes: fs.statSync(touchShotPath).size });
  await context.close();
  return {
    info, frame, bucket,
    load_timing: mobileLoadTiming,
    touch: { drag: touchDrag, pinch: touchPinch },
    runtime: {
      idle: { scheduled: mobileIdleScheduled, fired: mobileIdleFired },
      stats: mobileStats,
      dataset: mobileIdleEnd.dataset,
    },
  };
}

async function runMobileDprCap(browser) {
  const bucket = { page_errors: [], console_errors: [], external_requests: [], failed_requests: [] };
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true,
  });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  attachDiagnostics(page, bucket);
  await page.addInitScript(installRuntimeProbe);
  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });
  await waitReady(page);
  await page.waitForTimeout(300);
  const snap = await runtimeSnapshot(page);
  const stats = snap.stats;
  const canvas = snap.canvas;
  const ok = !!stats && !!canvas
    && stats.quality.mode === 'low'
    && Math.abs(stats.pixelRatio - 1.5) < 0.01
    && canvas.width <= Math.ceil(canvas.clientWidth * 1.5)
    && canvas.width >= Math.floor(canvas.clientWidth * 1.4);
  check('mobile-dpr-cap', ok,
    stats && canvas
      ? `devicePixelRatio 3 capped to ${stats.pixelRatio} (limit ${stats.quality.maxPixelRatio}); `
        + `canvas=${canvas.width}x${canvas.height} vs client=${canvas.clientWidth}x${canvas.clientHeight}`
      : 'runtime stats unavailable');
  check('mobile-dpr-no-page-errors', bucket.page_errors.length === 0 && bucket.console_errors.length === 0,
    bucket.page_errors.length || bucket.console_errors.length
      ? [...bucket.page_errors, ...bucket.console_errors].slice(0, 3).join(' | ')
      : '0 page/console errors');
  await context.close();
  return { stats, canvas, bucket };
}

async function runQualityOverride(browser, shots) {
  const bucket = { page_errors: [], console_errors: [], external_requests: [], failed_requests: [] };
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2,
  });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  attachDiagnostics(page, bucket);
  await page.addInitScript(installRuntimeProbe);
  await page.addInitScript(() => { window.CAMPUS_VIEWER_QUALITY = 'low'; });
  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });
  await waitReady(page);
  await page.waitForTimeout(300);
  const snap = await runtimeSnapshot(page);
  const stats = snap.stats;
  const canvas = snap.canvas;
  const ok = !!stats && !!canvas
    && stats.quality.mode === 'low'
    && stats.quality.maxPixelRatio === 1.5
    && stats.quality.shadowMapSize === 1024
    && Math.abs(stats.pixelRatio - 1.5) < 0.01
    && canvas.width <= Math.ceil(canvas.clientWidth * 1.5);
  check('quality-override-low', ok,
    stats && canvas
      ? `CAMPUS_VIEWER_QUALITY=low: dpr=${stats.pixelRatio}/${stats.quality.maxPixelRatio}, `
        + `shadow=${stats.quality.shadowMapSize}, canvas=${canvas.width}x${canvas.height}`
      : 'runtime stats unavailable');
  const stagePath = path.join(outDir, 'desktop-quality-override-low.png');
  await page.locator('#stage').screenshot({ path: stagePath });
  const stageBytes = fs.existsSync(stagePath) ? fs.statSync(stagePath).size : 0;
  shots.push({ name: 'desktop-quality-override-low.png', bytes: stageBytes });
  check('quality-override-render-nonblank', stageBytes > 20000, `stage screenshot ${stageBytes} bytes`);
  check('quality-override-no-page-errors', bucket.page_errors.length === 0 && bucket.console_errors.length === 0,
    bucket.page_errors.length || bucket.console_errors.length
      ? [...bucket.page_errors, ...bucket.console_errors].slice(0, 3).join(' | ')
      : '0 page/console errors');
  await context.close();
  return { stats, canvas, bucket };
}

async function runContextLoss(browser, shots) {
  const bucket = { page_errors: [], console_errors: [], external_requests: [], failed_requests: [] };
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  attachDiagnostics(page, bucket);
  await page.addInitScript(installRuntimeProbe);
  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });
  await waitReady(page);
  await page.waitForTimeout(300);
  const stage = page.locator('#stage');
  const baselineBuf = await stage.screenshot();
  const preLoss = await runtimeSnapshot(page);
  const lossRequest = await page.evaluate(() => {
    const canvas = document.querySelector('#viewer3d canvas');
    const gl = canvas ? (canvas.getContext('webgl2') || canvas.getContext('webgl')) : null;
    const ext = gl ? gl.getExtension('WEBGL_lose_context') : null;
    if (!ext) return { ok: false, reason: 'WEBGL_lose_context unavailable' };
    window.__loseContextExt = ext;
    ext.loseContext();
    return { ok: true };
  });
  let lostState = null;
  try {
    await page.waitForFunction(() => {
      const container = document.getElementById('viewer3d');
      const notice = document.querySelector('.viewer-notice');
      return !!container && container.dataset.contextState === 'lost' && !!notice && !notice.hidden;
    }, { timeout: 5000 });
    lostState = await page.evaluate(() => {
      const container = document.getElementById('viewer3d');
      const notice = document.querySelector('.viewer-notice');
      const button = notice ? notice.querySelector('button') : null;
      return {
        state: container ? container.dataset.contextState : '',
        noticeVisible: !!notice && !notice.hidden && getComputedStyle(notice).display !== 'none',
        role: notice ? notice.getAttribute('role') || '' : '',
        live: notice ? notice.getAttribute('aria-live') || '' : '',
        text: notice ? (notice.textContent || '').replace(/\s+/g, ' ').trim() : '',
        button: button ? {
          text: (button.textContent || '').trim(),
          type: button.type,
          disabled: button.disabled,
        } : null,
      };
    });
  } catch (err) {
    lostState = { error: String((err && err.message) || err) };
  }
  const lostPauseStart = await runtimeSnapshot(page);
  await page.waitForTimeout(500);
  const lostPauseEnd = await runtimeSnapshot(page);
  const lostScheduled = lostPauseEnd.rafScheduled - lostPauseStart.rafScheduled;
  const lostFired = lostPauseEnd.rafFired - lostPauseStart.rafFired;
  const lostPath = path.join(outDir, 'desktop-context-lost.png');
  await stage.screenshot({ path: lostPath });
  const lostBytes = fs.existsSync(lostPath) ? fs.statSync(lostPath).size : 0;
  shots.push({ name: 'desktop-context-lost.png', bytes: lostBytes });
  check('context-loss-notice',
    lossRequest.ok && !!lostState && lostState.noticeVisible
      && lostState.state === 'lost'
      && lostState.role === 'alert' && lostState.live === 'assertive'
      && /上下文/.test(lostState.text)
      && !!lostState.button
      && lostState.button.text.includes('重新载入')
      && lostState.button.type === 'button'
      && !lostState.button.disabled,
    lossRequest.ok && lostState && !lostState.error
      ? `state=${lostState.state}, role=${lostState.role}/${lostState.live}, button="${lostState.button ? lostState.button.text : 'missing'}", `
        + `notice=${lostState.text.slice(0, 48)}`
      : `loss=${lossRequest.reason || 'failed'}, state=${JSON.stringify(lostState)}`);
  check('context-loss-pauses-frames',
    lossRequest.ok && lostScheduled === 0 && lostFired === 0,
    `lost 500 ms: rAF scheduled +${lostScheduled}, fired +${lostFired}`);
  check('context-loss-notice-visible', lostBytes > 10000, `stage screenshot ${lostBytes} bytes`);

  let restoredState = null;
  try {
    await page.evaluate(() => {
      if (window.__loseContextExt) window.__loseContextExt.restoreContext();
    });
    await page.waitForFunction(() => {
      const container = document.getElementById('viewer3d');
      const notice = document.querySelector('.viewer-notice');
      return !!container && container.dataset.contextState === 'active'
        && !!notice && notice.hidden;
    }, { timeout: 10000 });
    await page.waitForTimeout(600);
    const snap = await runtimeSnapshot(page);
    const restoredPath = path.join(outDir, 'desktop-context-restored.png');
    await stage.screenshot({ path: restoredPath });
    const restoredBuf = fs.readFileSync(restoredPath);
    shots.push({ name: 'desktop-context-restored.png', bytes: restoredBuf.length });
    restoredState = await page.evaluate(() => {
      const container = document.getElementById('viewer3d');
      const notice = document.querySelector('.viewer-notice');
      return {
        state: container ? container.dataset.contextState : '',
        noticeHidden: !!notice && notice.hidden,
      };
    });
    const statsAfter = snap.stats;
    const baselineLen = Buffer.from(baselineBuf).length;
    const restoredCloseToBaseline = baselineLen > 0
      && Math.abs(restoredBuf.length - baselineLen) / baselineLen < 0.05;
    const restoredOk = !!statsAfter && !!restoredState && restoredState.state === 'active' && restoredState.noticeHidden
      && statsAfter.contextLost === false
      && statsAfter.contextRestores >= 1
      && statsAfter.framesRendered > preLoss.stats.framesRendered
      && restoredBuf.length > 20000
      && restoredCloseToBaseline
      && !restoredBuf.equals(fs.readFileSync(lostPath));
    check('context-loss-restores',
      restoredOk,
      statsAfter
        ? `state=${restoredState.state}, restores=${statsAfter.contextRestores}, `
          + `frames ${preLoss.stats.framesRendered}->${statsAfter.framesRendered}, `
          + `restored shot ${restoredBuf.length} B vs baseline ${baselineLen} B, `
          + `offscreen binds +${snap.offscreenBinds - preLoss.offscreenBinds}`
        : 'runtime stats unavailable after restore');
  } catch (err) {
    check('context-loss-restores', false, String((err && err.message) || err).slice(0, 400));
    restoredState = { error: String((err && err.message) || err) };
  }
  const unexpectedConsole = bucket.console_errors.filter((text) => !/CONTEXT_LOST_WEBGL|WebGL context/i.test(text));
  check('context-loss-no-page-errors',
    bucket.page_errors.length === 0 && unexpectedConsole.length === 0 && bucket.external_requests.length === 0,
    bucket.page_errors.length || unexpectedConsole.length || bucket.external_requests.length
      ? [...bucket.page_errors, ...unexpectedConsole, ...bucket.external_requests].slice(0, 3).join(' | ')
      : `0 page errors, 0 unexpected console errors, 0 external requests (console context-loss notes: ${bucket.console_errors.length})`);
  await context.close();
  return { lostState, restoredState, bucket, lostBytes };
}

async function runAccessibility(browser, shots) {
  const bucket = { page_errors: [], console_errors: [], external_requests: [], failed_requests: [] };
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  attachDiagnostics(page, bucket);
  await page.addInitScript(installRuntimeProbe);
  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });
  await waitReady(page);
  await page.waitForTimeout(200);

  const a11y = await page.evaluate(() => {
    const viewer = document.getElementById('viewer3d');
    const canvas = viewer ? viewer.querySelector('canvas') : null;
    const layer = document.querySelector('.hotspot-layer');
    const panel = document.getElementById('landmark-copy');
    const dialog = document.getElementById('lightbox');
    const labelledby = dialog ? dialog.getAttribute('aria-labelledby') || '' : '';
    const close = document.getElementById('lightbox-close');
    return {
      viewer: viewer ? {
        role: viewer.getAttribute('role') || '',
        label: (viewer.getAttribute('aria-label') || '').trim(),
        describedby: viewer.getAttribute('aria-describedby') || '',
      } : null,
      canvas: canvas ? {
        role: canvas.getAttribute('role') || '',
        label: (canvas.getAttribute('aria-label') || '').trim(),
      } : null,
      layer: layer ? {
        role: layer.getAttribute('role') || '',
        label: (layer.getAttribute('aria-label') || '').trim(),
      } : null,
      hotspots: [...document.querySelectorAll('.hotspot')].map((b) => ({
        landmark: b.dataset.landmark || '',
        label: (b.getAttribute('aria-label') || '').trim(),
        pressed: b.getAttribute('aria-pressed'),
        type: b.type,
      })),
      legend: [...document.querySelectorAll('.lm-btn')].map((b) => ({
        landmark: b.dataset.landmark || '',
        pressed: b.getAttribute('aria-pressed'),
      })),
      panel: panel ? {
        role: panel.getAttribute('role') || '',
        live: panel.getAttribute('aria-live') || '',
        atomic: panel.getAttribute('aria-atomic') || '',
      } : null,
      shots: [...document.querySelectorAll('.shot')].map((fig) => ({
        tabindex: fig.getAttribute('tabindex'),
        role: fig.getAttribute('role') || '',
        haspopup: fig.getAttribute('aria-haspopup') || '',
        label: (fig.getAttribute('aria-label') || '').trim(),
      })),
      dialog: dialog ? {
        role: dialog.getAttribute('role') || '',
        modal: dialog.getAttribute('aria-modal') || '',
        labelledby,
        labelTargetExists: !!labelledby && !!document.getElementById(labelledby),
        tabindex: dialog.getAttribute('tabindex'),
      } : null,
      close: close ? {
        label: (close.getAttribute('aria-label') || '').trim(),
        type: close.type,
      } : null,
    };
  });

  const hotspotKeys = ['gate', 'plaza', 'library', 'teaching', 'dorms', 'gym', 'track'];
  await page.locator('#viewer').scrollIntoViewIfNeeded().catch(() => {});
  await page.locator('#toggle-hotspots').focus();
  const tabOrder = [];
  for (let i = 0; i < hotspotKeys.length; i += 1) {
    await page.keyboard.press('Tab');
    tabOrder.push(await page.evaluate(() => {
      const el = document.activeElement;
      if (el && el.classList && el.classList.contains('hotspot')) return el.dataset.landmark || '';
      return el ? `${el.tagName.toLowerCase()}${el.id ? `#${el.id}` : ''}` : '';
    }));
  }
  const readHotspot = (key) => page.evaluate((k) => {
    const panel = document.getElementById('landmark-copy');
    return {
      index: (document.querySelector('.lm-index')?.textContent || '').trim(),
      name: (document.querySelector('.lm-name')?.textContent || '').trim(),
      hotspotPressed: document.querySelector(`.hotspot[data-landmark="${k}"]`)?.getAttribute('aria-pressed'),
      legendPressed: document.querySelector(`.lm-btn[data-landmark="${k}"]`)?.getAttribute('aria-pressed'),
      panelLive: panel ? panel.getAttribute('aria-live') : '',
      panelText: (panel?.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 80),
    };
  }, key);

  await page.locator('.hotspot[data-landmark="library"]').focus();
  await page.keyboard.press('Enter');
  await page.waitForTimeout(150);
  const enterLibrary = await readHotspot('library');
  await page.locator('.hotspot[data-landmark="teaching"]').focus();
  await page.keyboard.press('Space');
  await page.waitForTimeout(150);
  const spaceTeaching = await readHotspot('teaching');
  const keyboardHotspots = {
    tabOrder,
    expectedTabOrder: hotspotKeys,
    enterLibrary,
    spaceTeaching,
  };

  await page.locator('#gallery').scrollIntoViewIfNeeded().catch(() => {});
  const firstShot = page.locator('.shot').first();
  await firstShot.focus();
  const openerActive = await page.evaluate(() => {
    const active = document.activeElement;
    return !!active && active.classList && active.classList.contains('shot')
      && active === document.querySelector('.shot');
  });
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => (
    document.getElementById('lightbox')?.classList.contains('open')
  ), { timeout: 3000 }).catch(() => {});
  const opened = await page.evaluate(() => {
    const box = document.getElementById('lightbox');
    const active = document.activeElement;
    const labelledby = box ? box.getAttribute('aria-labelledby') || '' : '';
    const img = document.getElementById('lightbox-img');
    return {
      open: !!box && box.classList.contains('open'),
      activeId: active ? active.id : '',
      activeTag: active ? active.tagName : '',
      activeInside: !!box && box.contains(active),
      caption: (document.getElementById('lightbox-cap')?.textContent || '').trim(),
      imgAlt: (img && img.getAttribute('alt')) || '',
      labelledby,
      accessibleLabel: labelledby ? ((document.getElementById(labelledby)?.textContent || '').trim()) : '',
      role: box ? box.getAttribute('role') || '' : '',
      modal: box ? box.getAttribute('aria-modal') || '' : '',
    };
  });
  const lightboxShot = path.join(outDir, 'desktop-lightbox-open.png');
  await page.screenshot({ path: lightboxShot });
  shots.push({ name: 'desktop-lightbox-open.png', bytes: fs.statSync(lightboxShot).size });
  await page.keyboard.press('Tab');
  const afterTab = await page.evaluate(() => {
    const box = document.getElementById('lightbox');
    const active = document.activeElement;
    return { activeInside: !!box && box.contains(active), activeId: active ? active.id : '' };
  });
  await page.keyboard.press('Shift+Tab');
  const afterShiftTab = await page.evaluate(() => {
    const box = document.getElementById('lightbox');
    const active = document.activeElement;
    return { activeInside: !!box && box.contains(active), activeId: active ? active.id : '' };
  });
  await page.keyboard.press('Escape');
  await page.waitForTimeout(150);
  const afterEscape = await page.evaluate(() => {
    const box = document.getElementById('lightbox');
    const active = document.activeElement;
    return {
      open: !!box && box.classList.contains('open'),
      focusReturned: active === document.querySelector('.shot'),
      activeTag: active ? active.tagName : '',
    };
  });

  const secondShot = page.locator('.shot').nth(1);
  await secondShot.focus();
  await page.keyboard.press('Space');
  await page.waitForTimeout(150);
  const openedSecond = await page.evaluate(() => {
    const box = document.getElementById('lightbox');
    return {
      open: !!box && box.classList.contains('open'),
      caption: (document.getElementById('lightbox-cap')?.textContent || '').trim(),
      activeInside: !!box && box.contains(document.activeElement),
    };
  });
  await page.locator('#lightbox-close').click();
  await page.waitForTimeout(150);
  const afterCloseButton = await page.evaluate(() => {
    const active = document.activeElement;
    return {
      open: !!document.getElementById('lightbox')?.classList.contains('open'),
      focusReturned: active === document.querySelectorAll('.shot')[1],
    };
  });
  const lightbox = {
    openerActive,
    opened,
    afterTab,
    afterShiftTab,
    afterEscape,
    openedSecond,
    afterCloseButton,
    focusReturned: afterEscape.focusReturned && afterCloseButton.focusReturned,
  };
  await context.close();
  return { a11y, keyboardHotspots, lightbox, bucket };
}

async function runReducedMotion(browser, shots) {
  const bucket = { page_errors: [], console_errors: [], external_requests: [], failed_requests: [] };
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, reducedMotion: 'reduce',
  });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  attachDiagnostics(page, bucket);
  await page.addInitScript(installRuntimeProbe);
  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });
  await waitReady(page);
  await page.waitForTimeout(200);
  const reduced = await page.evaluate(() => {
    const readStyle = (selector) => {
      const el = document.querySelector(selector);
      if (!el) return null;
      const cs = getComputedStyle(el);
      return {
        transition_duration: cs.transitionDuration,
        transition_property: cs.transitionProperty,
        animation_name: cs.animationName,
        animation_duration: cs.animationDuration,
        scroll_behavior: cs.scrollBehavior,
        transform: cs.transform,
      };
    };
    const viewer = document.getElementById('viewer3d');
    const stats = window.viewerApi && typeof window.viewerApi.getRuntimeStats === 'function'
      ? window.viewerApi.getRuntimeStats()
      : null;
    return {
      matches: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
      html: readStyle('html'),
      v_btn: readStyle('.v-btn'),
      loading: readStyle('.loading'),
      spinner: readStyle('.loading .spinner'),
      hotspot: readStyle('.hotspot'),
      shot_img: readStyle('.shot img'),
      stats,
      dataset: viewer ? { ...viewer.dataset } : null,
    };
  });

  await page.locator('#stage').scrollIntoViewIfNeeded().catch(() => {});
  await page.waitForTimeout(150);
  const dragPoint = await findCanvasDragPoint(page);
  const before = await runtimeSnapshot(page);
  const startedAt = Date.now();
  if (dragPoint) {
    await page.mouse.move(dragPoint.x, dragPoint.y);
    await page.mouse.down();
    for (let step = 1; step <= 8; step += 1) {
      await page.mouse.move(dragPoint.x + step * 12, dragPoint.y + step * 5);
      await page.waitForTimeout(16);
    }
    await page.mouse.up();
  }
  await page.waitForTimeout(120);
  const after = await waitUntilIdle(page, 3000).catch(() => runtimeSnapshot(page));
  const manualMs = Math.max(1, Date.now() - startedAt);
  const beforeCam = cameraMetrics(before.stats);
  const afterCam = cameraMetrics(after.stats);
  const cameraDelta = beforeCam && afterCam ? beforeCam.positionDelta(beforeCam.camera, afterCam.camera) : null;
  const framesDelta = before.stats && after.stats
    ? after.stats.framesRendered - before.stats.framesRendered
    : null;
  const shotPath = path.join(outDir, 'desktop-reduced-motion.png');
  await page.locator('#stage').screenshot({ path: shotPath });
  shots.push({ name: 'desktop-reduced-motion.png', bytes: fs.statSync(shotPath).size });

  let liveChange = null;
  try {
    await page.emulateMedia({ reducedMotion: 'no-preference' });
    await page.waitForTimeout(120);
    liveChange = await page.evaluate(() => {
      const viewer = document.getElementById('viewer3d');
      const stats = window.viewerApi && typeof window.viewerApi.getRuntimeStats === 'function'
        ? window.viewerApi.getRuntimeStats()
        : null;
      return {
        matches: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
        reduced_motion: stats ? stats.reducedMotion : null,
        damping: stats ? stats.damping : null,
        dataset: viewer ? viewer.dataset.reducedMotion : null,
      };
    });
  } catch (err) {
    liveChange = { error: String((err && err.message) || err) };
  }
  await context.close();
  return {
    ...reduced,
    interaction: {
      manual_ms: manualMs,
      frames_rendered_delta: framesDelta,
      camera_position_delta: cameraDelta == null ? null : Number(cameraDelta.toFixed(3)),
      drag_point: dragPoint ? { x: Math.round(dragPoint.x), y: Math.round(dragPoint.y) } : null,
    },
    live_change: liveChange,
    bucket,
  };
}

(async () => {
  fs.mkdirSync(outDir, { recursive: true });
  if (!fs.existsSync(pagePath)) {
    console.log(JSON.stringify({ ok: false, checks: [{ name: 'page', ok: false, detail: `not found: ${pagePath}` }] }, null, 2));
    process.exit(1);
  }
  const embedded = embeddedGlbAudit();
  check('embedded-glb-textures-signs', embedded.ok, embedded.detail);
  const browser = await chromium.launch({ headless: true, args: chromiumLaunchArgs() });
  const shots = [];
  const report = { page: pagePath, outDir, browserVersion: browser.version(), embedded, checks };
  try {
    report.desktop = await runDesktop(browser, shots);
    report.mobile = await runMobile(browser, shots);
    report.mobileDprCap = await runMobileDprCap(browser);
    report.qualityOverride = await runQualityOverride(browser, shots);
    report.contextLoss = await runContextLoss(browser, shots);

    const accessibility = await runAccessibility(browser, shots);
    const reducedMotion = await runReducedMotion(browser, shots);
    report.accessibility = accessibility.a11y;
    report.keyboard = accessibility.keyboardHotspots;
    report.lightbox = accessibility.lightbox;
    report.reducedMotion = reducedMotion;
    report.touch = report.mobile.touch;

    const a11y = accessibility.a11y;
    const semanticsProblems = [];
    if (!a11y.viewer || a11y.viewer.role !== 'region' || !a11y.viewer.label) {
      semanticsProblems.push(`viewer role=${a11y.viewer ? a11y.viewer.role : 'missing'} label=${a11y.viewer ? !!a11y.viewer.label : false}`);
    }
    if (!a11y.viewer || a11y.viewer.describedby !== 'stage-hint') semanticsProblems.push('viewer describedby');
    if (!a11y.canvas || a11y.canvas.role !== 'img' || !a11y.canvas.label) semanticsProblems.push('canvas role/label');
    if (!a11y.layer || a11y.layer.role !== 'group' || !a11y.layer.label) semanticsProblems.push('hotspot layer group/label');
    if (!a11y.panel || a11y.panel.live !== 'polite' || a11y.panel.atomic !== 'true') semanticsProblems.push('panel aria-live/atomic');
    if (a11y.hotspots.length !== meta.hotspots) semanticsProblems.push(`hotspots ${a11y.hotspots.length}/${meta.hotspots}`);
    if (!a11y.hotspots.every((b) => b.label && b.type === 'button' && (b.pressed === 'true' || b.pressed === 'false'))) {
      semanticsProblems.push('hotspot names/states');
    }
    if (a11y.hotspots.filter((b) => b.pressed === 'true').length !== 1) semanticsProblems.push('one active hotspot');
    if (!a11y.legend.length || !a11y.legend.every((b) => b.pressed === 'true' || b.pressed === 'false')) {
      semanticsProblems.push('legend pressed states');
    }
    if (a11y.legend.filter((b) => b.pressed === 'true').length !== 1) semanticsProblems.push('one active legend');
    if (a11y.shots.length !== meta.images) semanticsProblems.push(`shots ${a11y.shots.length}/${meta.images}`);
    if (!a11y.shots.every((s) => s.tabindex === '0' && s.role === 'button'
      && s.haspopup === 'dialog' && s.label.includes('放大查看'))) {
      semanticsProblems.push('gallery figure roles/labels');
    }
    if (!a11y.dialog || a11y.dialog.role !== 'dialog' || a11y.dialog.modal !== 'true'
      || !a11y.dialog.labelTargetExists || a11y.dialog.tabindex !== '-1') {
      semanticsProblems.push('lightbox dialog semantics');
    }
    if (!a11y.close || !a11y.close.label || a11y.close.type !== 'button') semanticsProblems.push('lightbox close label');
    check('desktop-a11y-semantics', semanticsProblems.length === 0,
      semanticsProblems.length === 0
        ? `viewer region/canvas/layer labels, ${a11y.hotspots.length} hotspots with aria-pressed, `
          + `aria-live panel, ${a11y.shots.length} gallery buttons, dialog naming`
        : semanticsProblems.join('; '));

    const kh = accessibility.keyboardHotspots;
    const hotProblems = [];
    if (JSON.stringify(kh.tabOrder) !== JSON.stringify(kh.expectedTabOrder)) {
      hotProblems.push(`tab order ${kh.tabOrder.join(',')}`);
    }
    if (!kh.enterLibrary.index.includes('03') || !kh.enterLibrary.name.includes('图书馆')
      || kh.enterLibrary.hotspotPressed !== 'true' || kh.enterLibrary.legendPressed !== 'true'
      || kh.enterLibrary.panelLive !== 'polite') {
      hotProblems.push('Enter library activation');
    }
    if (!kh.spaceTeaching.index.includes('04') || !kh.spaceTeaching.name.includes('教学')
      || kh.spaceTeaching.hotspotPressed !== 'true' || kh.spaceTeaching.legendPressed !== 'true') {
      hotProblems.push('Space teaching activation');
    }
    check('desktop-keyboard-hotspots', hotProblems.length === 0,
      hotProblems.length === 0
        ? `Tab reaches ${kh.tabOrder.length} hotspots (${kh.tabOrder.join('>')}); `
          + `Enter opens ${kh.enterLibrary.index}, Space opens ${kh.spaceTeaching.index}, `
          + 'aria-pressed/legend synced'
        : hotProblems.join('; '));

    const lb = accessibility.lightbox;
    const lbProblems = [];
    if (!lb.openerActive) lbProblems.push('shot focusable');
    if (!lb.opened.open || !lb.opened.activeInside || lb.opened.activeId !== 'lightbox-close') {
      lbProblems.push('focus enters dialog');
    }
    if (lb.opened.role !== 'dialog' || lb.opened.modal !== 'true'
      || lb.opened.labelledby !== 'lightbox-cap' || !lb.opened.accessibleLabel
      || lb.opened.accessibleLabel !== lb.opened.caption) {
      lbProblems.push('dialog accessible naming');
    }
    if (!(lb.opened.imgAlt || '').trim()) lbProblems.push('dialog image alt');
    if (!lb.afterTab.activeInside || !lb.afterShiftTab.activeInside) lbProblems.push('Tab trap');
    if (lb.afterEscape.open || !lb.afterEscape.focusReturned) lbProblems.push('Escape close/focus return');
    if (!lb.openedSecond.open || !lb.openedSecond.activeInside || !/总平面/.test(lb.openedSecond.caption)) {
      lbProblems.push('Space opens second gallery item');
    }
    if (lb.afterCloseButton.open || !lb.afterCloseButton.focusReturned) lbProblems.push('close button focus return');
    check('desktop-lightbox-focus', lbProblems.length === 0,
      lbProblems.length === 0
        ? `Enter/Space open gallery; focus enters dialog (${lb.opened.activeId}), Tab/Shift+Tab contained, `
          + `Escape closes, focus returned to opener (${lb.focusReturned ? 'both paths' : 'partial'})`
        : lbProblems.join('; '));

    const touchDrag = report.mobile.touch.drag;
    check('mobile-touch-drag',
      touchDrag.ok && touchDrag.frames_rendered_delta > 0 && touchDrag.camera_position_delta > 0.01,
      touchDrag.ok
        ? `touch drag ${Math.round(touchDrag.elapsed_ms)} ms: frames +${touchDrag.frames_rendered_delta}, `
          + `camera position delta ${touchDrag.camera_position_delta}`
        : `touch drag failed: ${touchDrag.reason}`);
    const touchPinch = report.mobile.touch.pinch;
    check('mobile-touch-pinch',
      touchPinch.ok && touchPinch.frames_rendered_delta > 0
        && Math.abs(touchPinch.camera_distance_delta) > 0.5,
      touchPinch.ok
        ? `touch pinch ${Math.round(touchPinch.elapsed_ms)} ms: frames +${touchPinch.frames_rendered_delta}, `
          + `camera distance ${touchPinch.camera_distance_before} -> ${touchPinch.camera_distance_after} `
          + `(delta ${touchPinch.camera_distance_delta})`
        : `touch pinch failed: ${touchPinch.reason}`);

    const rm = reducedMotion;
    const timeZero = (value) => String(value || '').split(',').every((part) => {
      const parsed = parseFloat(part);
      return Number.isFinite(parsed) && parsed === 0;
    });
    const rmProblems = [];
    if (!rm.matches) rmProblems.push('prefers-reduced-motion emulation');
    if (!rm.html || rm.html.scroll_behavior !== 'auto') rmProblems.push('scroll-behavior');
    for (const [label, style] of [['.v-btn', rm.v_btn], ['loading', rm.loading], ['hotspot', rm.hotspot], ['.shot img', rm.shot_img]]) {
      if (!style || !timeZero(style.transition_duration)) rmProblems.push(`${label} transition`);
    }
    if (!rm.spinner || rm.spinner.animation_name !== 'none') rmProblems.push('spinner animation');
    if (!rm.stats || rm.stats.reducedMotion !== true || rm.stats.damping !== false) {
      rmProblems.push('viewer reducedMotion/damping');
    }
    if (!rm.dataset || rm.dataset.reducedMotion !== 'true') rmProblems.push('viewer dataset');
    if (!rm.interaction || !(rm.interaction.frames_rendered_delta > 0)
      || !(rm.interaction.camera_position_delta > 0.01)) {
      rmProblems.push('manual drag interaction');
    }
    check('desktop-reduced-motion', rmProblems.length === 0,
      rmProblems.length === 0
        ? `emulated reduce: CSS transitions/animations off, damping=${rm.stats.damping}, `
          + `dataset=${rm.dataset.reducedMotion}, manual drag rendered `
          + `+${rm.interaction.frames_rendered_delta} frames (camera delta ${rm.interaction.camera_position_delta})`
        : rmProblems.join('; '));

    const desktopPerf = report.desktop.performance || {};
    const desktopLoad = report.desktop.load_timing || {};
    const mobileLoad = report.mobile.load_timing || {};
    const thresholdResults = {
      load_ms: {
        value: desktopLoad.load_event_ms,
        threshold: thresholds.load_ms,
        within: typeof desktopLoad.load_event_ms === 'number' && desktopLoad.load_event_ms <= thresholds.load_ms,
      },
      viewer_ready_ms: {
        value: desktopLoad.viewer_ready_ms,
        threshold: thresholds.viewer_ready_ms,
        within: typeof desktopLoad.viewer_ready_ms === 'number' && desktopLoad.viewer_ready_ms <= thresholds.viewer_ready_ms,
      },
      idle_fps: {
        value: desktopPerf.idle_fps,
        threshold: thresholds.idle_fps_max,
        within: typeof desktopPerf.idle_fps === 'number' && desktopPerf.idle_fps <= thresholds.idle_fps_max,
      },
      interaction_fps: {
        value: desktopPerf.interaction_fps,
        threshold: thresholds.interaction_fps_min,
        within: typeof desktopPerf.interaction_fps === 'number' && desktopPerf.interaction_fps >= thresholds.interaction_fps_min,
      },
    };
    report.thresholds = thresholds;
    report.threshold_results = thresholdResults;
    report.performance = {
      desktop: { load_timing: desktopLoad, ...desktopPerf },
      mobile: { load_timing: mobileLoad },
      thresholds,
      threshold_results: thresholdResults,
    };
    const perfPresent = [
      desktopLoad.load_event_ms, desktopLoad.viewer_ready_ms,
      desktopPerf.idle_fps, desktopPerf.interaction_fps,
    ].every((value) => typeof value === 'number' && Number.isFinite(value));
    const perfWithin = Object.values(thresholdResults).every((item) => item.within);
    check('desktop-performance-metrics', perfPresent && (!thresholds.enforce || perfWithin),
      `load=${desktopLoad.load_event_ms}ms (<=${thresholds.load_ms}, within=${thresholdResults.load_ms.within}), `
      + `viewer_ready=${desktopLoad.viewer_ready_ms}ms (<=${thresholds.viewer_ready_ms}, within=${thresholdResults.viewer_ready_ms.within}), `
      + `idle_fps=${desktopPerf.idle_fps} (<=${thresholds.idle_fps_max}, within=${thresholdResults.idle_fps.within}), `
      + `interaction_fps=${desktopPerf.interaction_fps} (>=${thresholds.interaction_fps_min}, within=${thresholdResults.interaction_fps.within}); `
      + `thresholds ${thresholds.enforce ? 'enforced' : 'recorded/advisory'}`);

    const buckets = {
      desktop: report.desktop.bucket,
      mobile: report.mobile.bucket,
      mobileDprCap: report.mobileDprCap.bucket,
      qualityOverride: report.qualityOverride.bucket,
      accessibility: accessibility.bucket,
      reducedMotion: reducedMotion.bucket,
    };
    const diagProblems = [];
    for (const [name, bucket] of Object.entries(buckets)) {
      if (!bucket) continue;
      if (bucket.page_errors.length) diagProblems.push(`${name} page_errors`);
      if (bucket.console_errors.length) diagProblems.push(`${name} console_errors`);
      if (bucket.external_requests.length) diagProblems.push(`${name} external_requests`);
      if (bucket.failed_requests.length) diagProblems.push(`${name} failed_requests`);
    }
    report.diagnostics = Object.fromEntries(Object.entries(buckets).map(([name, bucket]) => [name, {
      page_errors: bucket ? bucket.page_errors.length : null,
      console_errors: bucket ? bucket.console_errors.length : null,
      external_requests: bucket ? bucket.external_requests.length : null,
      failed_requests: bucket ? bucket.failed_requests.length : null,
    }]));
    check('review-context-diagnostics', diagProblems.length === 0,
      diagProblems.length === 0
        ? `0 page/console/external/failed errors across ${Object.keys(buckets).length} contexts`
        : diagProblems.join('; '));
  } catch (err) {
    check('exception', false, String((err && err.stack) || err).slice(0, 1200));
  } finally {
    await browser.close().catch(() => {});
  }
  report.screenshots = shots;
  report.ok = checks.length > 0 && checks.every((item) => item.ok);
  fs.writeFileSync(path.join(outDir, 'report.json'), JSON.stringify(report, null, 2));
  console.log(JSON.stringify({
    ok: report.ok,
    browserVersion: report.browserVersion,
    embedded: embedded.stats,
    checks,
    screenshots: shots,
  }, null, 2));
  process.exit(report.ok ? 0 : 1);
})().catch((err) => {
  console.log(JSON.stringify({ ok: false, checks: [{ name: 'runner', ok: false, detail: String((err && err.stack) || err) }] }, null, 2));
  process.exit(1);
});
