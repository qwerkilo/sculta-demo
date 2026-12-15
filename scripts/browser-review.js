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
  await page.waitForTimeout(1200);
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
  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });
  check('desktop-load', true, 'file:// page loaded');
  await waitReady(page);
  const info = await pageInfo(page);
  check('desktop-webgl-ready', info.webgl && !info.loading_fail && !!info.canvas,
    `${info.canvas ? `${info.canvas.width}x${info.canvas.height}` : 'no canvas'}; renderer=${info.renderer || 'n/a'}`);
  check('desktop-hotspot-count', info.hotspots === meta.hotspots, `${info.hotspots}/${meta.hotspots} hotspots`);
  check('desktop-gallery-count', info.gallery_images === meta.images, `${info.gallery_images}/${meta.images} gallery images`);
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
  return { info, hotspots, bucket };
}

async function runMobile(browser, shots) {
  const bucket = { page_errors: [], console_errors: [], external_requests: [], failed_requests: [] };
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true,
  });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  attachDiagnostics(page, bucket);
  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });
  await waitReady(page);
  const info = await pageInfo(page);
  check('mobile-webgl-ready', info.webgl && !info.loading_fail && !!info.canvas,
    `${info.canvas ? `${info.canvas.width}x${info.canvas.height}` : 'no canvas'}; renderer=${info.renderer || 'n/a'}`);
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
  await context.close();
  return { info, frame, bucket };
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
