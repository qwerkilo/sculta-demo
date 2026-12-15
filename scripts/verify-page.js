#!/usr/bin/env node
/**
 * Headless page-seam smoke test for the built campus showcase page.
 *
 * Usage: node scripts/verify-page.js /absolute/path/to/page.html \
 *          [--parts=N] [--insts=N] [--glb-kb=KB] [--source-glb-kb=KB]
 *
 * Expected counts/hotspots/images default to scripts/showcase-meta.json (the
 * same source used by build-showcase.py and rebuild.py); the Python harness
 * passes the freshly evaluated counts explicitly, so these flags are optional
 * overrides rather than example literals that can go stale. Emits one JSON
 * object on stdout (checks + metrics) and exits 1 if any check fails.
 *
 * Three passes:
 *   desktop   1440x900  content, interactions, layout, screenshots
 *   mobile    390x844   single column, >=44px targets, no horizontal scroll,
 *                       touch interactions, readable gallery/about
 *   fallback  WebGL disabled: clear viewer-failure message + usable gallery
 *
 * Screenshots are written to .verify/screenshots (or $SCREENSHOT_DIR). The
 * 3D canvas is hidden before capture because headless SwiftShader cannot
 * reliably capture WebGL; layout and hotspot positions remain visible.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');
const { chromiumLaunchArgs } = require('./chromium-launch.js');

const metaPath = path.join(__dirname, 'showcase-meta.json');
let meta = {};
try {
  meta = JSON.parse(fs.readFileSync(metaPath, 'utf8'));
} catch (err) {
  meta = {};
}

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

const rawArgs = process.argv.slice(2);
function option(name, fallback) {
  const hit = rawArgs.find((arg) => arg.startsWith(`--${name}=`));
  return hit ? hit.slice(name.length + 3) : fallback;
}

const pageArg = rawArgs.find((arg) => !arg.startsWith('--'))
  || path.join(__dirname, '..', '.verify', 'gzwpc-showcase.html');
const pagePath = path.resolve(pageArg);
const expectParts = Number(option('parts', String(meta.parts ?? 0)));
const expectInsts = Number(option('insts', String(meta.insts ?? 0)));
// The page embeds the compressed GLB; meta.glb_kb is the uncompressed source.
// glb_compressed_kb is required: falling back to the source size would silently
// accept an uncompressed page, so a stale/missing key is a hard runner failure.
if (typeof meta.glb_compressed_kb !== 'number' || meta.glb_compressed_kb <= 0) {
  console.log(JSON.stringify({
    ok: false,
    checks: [{
      name: 'runner',
      ok: false,
      detail: `${metaPath} is missing glb_compressed_kb; run scripts/rebuild.py to refresh the metadata`,
    }],
    metrics: {},
  }));
  process.exit(1);
}
const expectGlbKb = Number(option('glb-kb', String(meta.glb_compressed_kb)));
const expectSourceKb = Number(option('source-glb-kb', String(meta.glb_kb ?? 0)));
const expectHotspots = Number(option('hotspots', String(meta.hotspots ?? 0)));
const expectImages = Number(option('images', String(meta.images ?? 0)));
if (![expectParts, expectInsts, expectGlbKb, expectSourceKb, expectHotspots, expectImages].every((value) => value > 0)) {
  console.log(JSON.stringify({
    ok: false,
    checks: [{ name: 'runner', ok: false, detail: `cannot read expectations from ${metaPath}` }],
    metrics: {},
  }));
  process.exit(1);
}
const shotDir = process.env.SCREENSHOT_DIR
  || path.join(process.cwd(), '.verify', 'screenshots');

const checks = [];
function check(name, ok, detail) {
  checks.push({ name, ok: !!ok, detail: String(detail == null ? '' : detail) });
}

async function readPanel(page) {
  return page.evaluate(() => ({
    index: (document.querySelector('.lm-index')?.textContent || '').trim(),
    name: (document.querySelector('.lm-name')?.textContent || '').trim(),
    desc: (document.querySelector('.lm-desc')?.textContent || '').trim(),
  }));
}

function isLocalResourceUrl(rawUrl) {
  // Blob URLs are in-memory resources created by GLTFLoader for textures
  // embedded in the page's GLB; they trigger no network access.
  if (/^(data|blob):/i.test(rawUrl)) return true;
  try {
    const parsed = new URL(rawUrl);
    // Only local file paths count; protocol-relative URLs resolve to file://host
    // and are not local.
    return parsed.protocol === 'file:' && !parsed.hostname;
  } catch (err) {
    return false;
  }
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
  });
  page.on('websocket', (ws) => {
    if (!isLocalResourceUrl(ws.url())) bucket.external_requests.push(ws.url());
  });
  page.on('requestfailed', (request) => {
    const failure = request.failure();
    bucket.failed_requests.push(`${request.url()} :: ${failure ? failure.errorText : 'failed'}`);
  });
}

function makeBucket() {
  return { page_errors: [], console_errors: [], external_requests: [], failed_requests: [] };
}

async function waitForViewer(page) {
  let state = 'timeout';
  try {
    await page.waitForFunction(() => {
      const el = document.getElementById('loading');
      if (!el) return false;
      return el.classList.contains('done') || /失败|未载入|WebGL/.test(el.textContent || '');
    }, { timeout: 25000 });
    state = await page.evaluate(() => {
      const el = document.getElementById('loading');
      return el.classList.contains('done') ? 'ready' : 'error';
    });
  } catch (err) {
    state = 'timeout';
  }
  return state;
}

async function galleryState(page) {
  await page.locator('#gallery').scrollIntoViewIfNeeded().catch(() => {});
  await page.waitForFunction(() => {
    const images = [...document.querySelectorAll('.gallery-grid img')];
    return images.length > 0 && images.every((img) => img.complete);
  }, { timeout: 20000 }).catch(() => {});
  return page.evaluate(() => ({
    images: [...document.querySelectorAll('.gallery-grid img')].map((img) => ({
      width: img.naturalWidth,
      height: img.naturalHeight,
      complete: img.complete,
    })),
    shots: document.querySelectorAll('.gallery-grid .shot').length,
  }));
}

async function visibleTargets(page) {
  return page.evaluate(() => {
    const selectors = ['.hotspot', '.lm-btn', '.head-nav a', '#reset-view', '#toggle-hotspots', '.shot', 'details.rebuild summary'];
    const out = [];
    for (const selector of selectors) {
      for (const el of document.querySelectorAll(selector)) {
        const style = getComputedStyle(el);
        const rect = el.getBoundingClientRect();
        if (style.display === 'none' || style.visibility === 'hidden' || rect.width === 0 || rect.height === 0) continue;
        out.push({
          selector,
          text: (el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 24),
          width: Math.round(rect.width * 10) / 10,
          height: Math.round(rect.height * 10) / 10,
        });
      }
    }
    return out;
  });
}

async function saveScreenshot(page, filename, metrics) {
  fs.mkdirSync(shotDir, { recursive: true });
  const file = path.join(shotDir, filename);
  await page.evaluate(() => {
    document.querySelectorAll('#viewer3d canvas').forEach((canvas) => {
      canvas.style.visibility = 'hidden';
    });
    window.scrollTo(0, 0);
  });
  await page.waitForTimeout(350);
  let fullPage = true;
  try {
    await page.screenshot({ path: file, fullPage: true });
  } catch (err) {
    fullPage = false;
    await page.screenshot({ path: file, fullPage: false });
  }
  const bytes = fs.existsSync(file) ? fs.statSync(file).size : 0;
  metrics.screenshots.push({ file: path.relative(process.cwd(), file), bytes, fullPage });
  return bytes > 1000;
}

async function runDesktop(browser, metrics) {
  const bucket = makeBucket();
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  page.setDefaultNavigationTimeout(60000);
  attachDiagnostics(page, bucket);

  const pageUrl = pathToFileURL(pagePath).href;
  await page.goto(pageUrl, { waitUntil: 'load', timeout: 60000 });
  check('load', true, 'file:// page loaded');

  const viewerState = await waitForViewer(page);
  metrics.viewer_ready = viewerState;
  check('viewer-ready', viewerState === 'ready', viewerState);

  const backdrop = await page.evaluate(() => {
    const stage = document.getElementById('stage');
    if (!stage) return null;
    const style = getComputedStyle(stage);
    return { image: style.backgroundImage || '', color: style.backgroundColor || '' };
  });
  const backdropOk = !!backdrop
    && backdrop.image.includes('linear-gradient')
    && backdrop.image.includes('radial-gradient');
  check(
    'stage-backdrop',
    backdropOk,
    backdropOk
      ? 'horizon gradient + warm key glow on the stage'
      : `stage background=${backdrop ? backdrop.image : 'missing'}`,
  );

  await page.waitForTimeout(800);

  const hotspotCount = await page.locator('.hotspot').count();
  metrics.hotspots = hotspotCount;
  check('hotspots', hotspotCount === expectHotspots, `${hotspotCount} hotspot buttons`);

  // The viewer data has no test-only position marker. Prove the shipped bundle
  // renders the legend contract instead: same keys, labels and order, and the
  // buttons project inside the stage frame.
  const contract = await page.evaluate(() => {
    const box = (el) => {
      const rect = el.getBoundingClientRect();
      return {
        left: Math.round(rect.left * 10) / 10,
        top: Math.round(rect.top * 10) / 10,
        right: Math.round(rect.right * 10) / 10,
        bottom: Math.round(rect.bottom * 10) / 10,
      };
    };
    const stage = document.getElementById('stage');
    return {
      stage: stage ? box(stage) : null,
      hotspots: [...document.querySelectorAll('.hotspot')].map((b) => ({
        key: b.dataset.landmark || '',
        label: (b.getAttribute('aria-label') || '').trim(),
        number: (b.textContent || '').trim(),
        box: box(b),
      })),
      legend: [...document.querySelectorAll('.lm-btn')].map((b) => ({
        key: b.dataset.landmark || '',
        label: (b.textContent || '').replace(/^\s*\d+\s*/, '').trim(),
      })),
    };
  });
  const contractProblems = [];
  if (contract.hotspots.length !== expectHotspots) {
    contractProblems.push(`${contract.hotspots.length} hotspots`);
  }
  if (contract.legend.length !== expectHotspots) {
    contractProblems.push(`${contract.legend.length} legend buttons`);
  }
  const seenKeys = new Set();
  contract.hotspots.forEach((spot, index) => {
    const legend = contract.legend[index];
    if (!spot.key || seenKeys.has(spot.key)) contractProblems.push(`key ${spot.key || 'missing'} duplicate`);
    seenKeys.add(spot.key);
    if (spot.number !== String(index + 1)) contractProblems.push(`${spot.key} number ${spot.number}`);
    if (!legend || legend.key !== spot.key) {
      contractProblems.push(`${spot.key} legend key ${legend ? legend.key : 'missing'}`);
    } else if (legend.label !== spot.label) {
      contractProblems.push(`${spot.key} label "${spot.label}" != legend "${legend.label}"`);
    }
    const s = contract.stage;
    if (!s || spot.box.left < s.left || spot.box.right > s.right
      || spot.box.top < s.top || spot.box.bottom > s.bottom) {
      contractProblems.push(`${spot.key} outside stage ${JSON.stringify(spot.box)}`);
    }
  });
  metrics.hotspot_contract = contract;
  check(
    'hotspot-contract',
    contractProblems.length === 0,
    contractProblems.length === 0
      ? `${expectHotspots} rendered hotspots match legend keys/labels/order and sit inside the stage`
      : contractProblems.join('; '),
  );

  const initialVisible = await page.evaluate(() => (
    [...document.querySelectorAll('.hotspot')].filter((b) => getComputedStyle(b).display !== 'none').length
  ));
  metrics.initial_hotspots_visible = initialVisible;

  const gallery = await galleryState(page);
  metrics.images = gallery.images;
  const imagesOk = gallery.images.length === expectImages
    && gallery.shots === expectImages
    && gallery.images.every((img) => img.complete && img.width > 0 && img.height > 0);
  check(
    'gallery-images',
    imagesOk,
    gallery.images.map((img) => `${img.width}x${img.height}`).join(', ') || 'no gallery images',
  );

  const stats = await page.evaluate(() => {
    const values = [...document.querySelectorAll('.stats .stat b')].map((el) => el.textContent.trim());
    const glbBase64 = (document.getElementById('glb-base64')?.textContent || '').trim();
    const padding = glbBase64.endsWith('==') ? 2 : (glbBase64.endsWith('=') ? 1 : 0);
    return {
      values,
      glb_bytes: Math.floor((glbBase64.length * 3) / 4) - padding,
      about: (document.querySelector('.about-grid')?.innerText || '').replace(/\s+/g, ' '),
    };
  });
  const shownParts = parseInt(stats.values[0], 10);
  const shownInsts = parseInt(stats.values[1], 10);
  const shownGlbKb = parseInt(stats.values[4], 10);
  const embeddedKb = Math.round(stats.glb_bytes / 1024);
  const expectedKb = expectGlbKb > 0 ? expectGlbKb : embeddedKb;
  metrics.stats = { parts: shownParts, insts: shownInsts, glb_kb: shownGlbKb, embedded_kb: embeddedKb };
  check(
    'content-stats',
    shownParts === expectParts
      && shownInsts === expectInsts
      && shownGlbKb === expectedKb
      && embeddedKb === expectedKb
      && stats.about.includes(`${expectParts} 部件 · ${expectInsts} 实例`),
    `page ${shownParts}/${shownInsts}/${shownGlbKb} KB, embedded ${embeddedKb} KB, `
      + `expected ${expectParts}/${expectInsts}/${expectedKb} KB`,
  );

  const embedded = await page.evaluate(() => {
    // Minimal browser-side GLB reader. The canonical magic/chunk rules live in
    // scripts/glb_json.py; these constants repeat the glTF 2.0 values because
    // the page cannot import Python. Only the JSON chunk is needed here.
    const GLB_MAGIC = 0x46546c67; // "glTF"
    const GLB_JSON_CHUNK = 0x4e4f534a; // "JSON"
    const raw = (document.getElementById('glb-base64')?.textContent || '').trim();
    if (!raw) return { error: 'empty glb-base64 block' };
    const bin = atob(raw);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i += 1) bytes[i] = bin.charCodeAt(i);
    if (bytes.length < 20) return { error: `short GLB (${bytes.length} bytes)` };
    const view = new DataView(bytes.buffer);
    const magic = view.getUint32(0, true);
    const version = view.getUint32(4, true);
    const length = view.getUint32(8, true);
    const jsonLength = view.getUint32(12, true);
    const jsonType = view.getUint32(16, true);
    if (jsonType !== GLB_JSON_CHUNK || 20 + jsonLength > bytes.length) {
      return { error: `bad JSON chunk type=0x${jsonType.toString(16)} len=${jsonLength}` };
    }
    let doc;
    try {
      doc = JSON.parse(new TextDecoder().decode(bytes.subarray(20, 20 + jsonLength)));
    } catch (err) {
      return { error: `JSON chunk parse failed: ${err.message}` };
    }
    return {
      magic,
      version,
      length,
      size: bytes.length,
      used: doc.extensionsUsed || [],
      required: doc.extensionsRequired || [],
      generator: (doc.asset && doc.asset.generator) || '',
      nodes: (doc.nodes || []).length,
      meshes: (doc.meshes || []).length,
    };
  });
  const embeddedCompressed = embedded.magic === 0x46546c67
    && embedded.version === 2
    && embedded.length === embedded.size
    && (embedded.used || []).includes('EXT_meshopt_compression')
    && (embedded.used || []).includes('KHR_mesh_quantization')
    && (embedded.required || []).includes('EXT_meshopt_compression');
  check(
    'embedded-glb-compressed',
    embeddedCompressed,
    embedded.error
      || `${embedded.size} bytes, ${embedded.nodes} nodes, ${embedded.meshes} meshes, `
        + `extensions=${(embedded.used || []).join('+') || 'none'}, generator=${embedded.generator || 'n/a'}`,
  );

  const scriptText = await page.evaluate(() => (
    [...document.scripts].map((script) => script.textContent || '').join('\n')
  ));
  const decoderEmbedded = /MeshoptDecoder|meshopt_decodeVertexBuffer/i.test(scriptText)
    && scriptText.includes('b9H79Tebbbe');
  check(
    'viewer-meshopt-decoder',
    decoderEmbedded,
    decoderEmbedded
      ? 'meshopt decoder and inline wasm embedded in page scripts'
      : 'meshopt decoder or inline wasm missing from page scripts',
  );

  const captions = await page.evaluate(() => (
    [...document.querySelectorAll('.shot')].map((fig) => ({
      caption: (fig.dataset.caption || '').replace(/\s+/g, ' ').trim(),
      label: (fig.querySelector('figcaption')?.textContent || '').replace(/\s+/g, ' ').trim(),
    }))
  ));
  const captionsOk = captions.length === expectImages
    && captions.every((item) => item.caption.length > 0 && item.label.length > 0)
    && captions[0].caption.includes('总体')
    && captions[0].caption.includes('运动区')
    && captions[1].caption.includes('总平面')
    && captions[1].caption.includes('顶视')
    && captions[2].caption.includes('北门')
    && captions[2].caption.includes('钢架塔')
    && captions[2].caption.includes('月牙')
    && captions[2].caption.includes('展厅')
    && captions[3].caption.includes('图书馆')
    && captions[3].caption.includes('南北长向')
    && captions[3].caption.includes('学生活动中心')
    && captions[3].caption.includes('培训中心')
    && captions[4].caption.includes('教学')
    && captions[4].caption.includes('连廊')
    && captions[4].caption.includes('33°')
    && captions[4].caption.includes('三联图')
    && captions[4].caption.includes('示意');
  check(
    'content-captions',
    captionsOk,
    captions.map((item) => item.caption).join(' | ') || 'no captions',
  );

  // Every hotspot click -> its own landmark panel (SPOT index), with the
  // hotspot and legend both active. This proves key -> panel wiring, not just
  // one lucky button.
  await page.locator('#viewer').scrollIntoViewIfNeeded().catch(() => {});
  const clickProblems = [];
  const clickKeys = [];
  for (const [index, spot] of contract.hotspots.entries()) {
    const hotspot = page.locator(`.hotspot[data-landmark="${spot.key}"]`);
    if (await hotspot.count() !== 1) {
      clickProblems.push(`${spot.key} missing`);
      continue;
    }
    await hotspot.click();
    await page.waitForTimeout(80);
    const panel = await readPanel(page);
    const wanted = `SPOT ${String(index + 1).padStart(2, '0')} / ${String(expectHotspots).padStart(2, '0')}`;
    const activeHotspot = await page.locator(`.hotspot.active[data-landmark="${spot.key}"]`).count();
    const activeLegend = await page.locator(`.lm-btn.on[data-landmark="${spot.key}"]`).count();
    if (panel.index !== wanted) clickProblems.push(`${spot.key} panel ${panel.index} != ${wanted}`);
    if (!panel.name) clickProblems.push(`${spot.key} panel name empty`);
    if (activeHotspot !== 1) clickProblems.push(`${spot.key} hotspot not active`);
    if (activeLegend !== 1) clickProblems.push(`${spot.key} legend not active`);
    clickKeys.push(spot.key);
  }
  check(
    'hotspot-click',
    clickProblems.length === 0 && clickKeys.length === expectHotspots,
    clickProblems.length === 0
      ? `${clickKeys.length}/${expectHotspots} hotspots open their own SPOT panel and active states`
      : clickProblems.join('; '),
  );

  // Legend click -> landmark panel; the dorm panel must list all eight names.
  const beforeLegend = await readPanel(page);
  await page.locator('.lm-btn[data-landmark="dorms"]').click();
  await page.waitForTimeout(250);
  const afterLegend = await readPanel(page);
  const dormsActive = await page.locator('.hotspot.active[data-landmark="dorms"]').count();
  const dormsLegend = await page.locator('.lm-btn.on[data-landmark="dorms"]').count();
  check(
    'legend-click',
    afterLegend.index !== beforeLegend.index
      && afterLegend.name.includes('宿舍')
      && dormsActive === 1
      && dormsLegend === 1,
    `${beforeLegend.index} -> ${afterLegend.index} ${afterLegend.name}`,
  );
  const dormNames = '蕙园 1/2、芷园 3/4、兰园 5/6、馨园 7、睿园 8';
  check(
    'content-dorms',
    afterLegend.desc.includes(dormNames)
      && ['蕙园', '芷园', '兰园', '馨园', '睿园'].every((name) => afterLegend.desc.includes(name))
      && afterLegend.desc.includes('培训中心'),
    afterLegend.desc || 'dorm panel empty',
  );

  // The all-C page must describe every building at C detail (no A/C split), the
  // compressed GLB and the lighting rig; page size is shown and must match the
  // built file. These checks read the shipped copy, not private constants.
  const copy = await page.evaluate(() => ({
    title: document.title,
    meta: document.querySelector('meta[name="description"]')?.content || '',
    h1Sub: (document.querySelector('h1 span')?.textContent || '').replace(/\s+/g, ' ').trim(),
    lead: (document.querySelector('.lead')?.textContent || '').replace(/\s+/g, ' ').trim(),
    viewerAria: document.getElementById('viewer3d')?.getAttribute('aria-label') || '',
    footer: (document.querySelector('footer')?.innerText || '').replace(/\s+/g, ' ').trim(),
    modelPanel: (document.querySelectorAll('.about-grid .panel')[1]?.innerText || '')
      .replace(/\s+/g, ' ').trim(),
    galleryHead: (document.querySelector('#gallery .section-head p')?.textContent || '')
      .replace(/\s+/g, ' ').trim(),
    pageText: (document.body.innerText || '').replace(/\s+/g, ' '),
  }));
  const pageMb = (fs.statSync(pagePath).size / 1024 / 1024).toFixed(2);
  const zoneNames = ['图书馆', '宿舍', '食堂', '体育馆', '艺术', '实训', '活动中心', '校门'];
  const allCOk = copy.h1Sub.includes('全校 C')
    && copy.h1Sub.includes('光影')
    && !copy.h1Sub.includes('A 级')
    && copy.lead.includes('C 级')
    && zoneNames.every((name) => copy.lead.includes(name))
    && copy.viewerAria.includes('全校 C')
    && copy.modelPanel.includes('全校')
    && copy.modelPanel.includes('C 级')
    && copy.footer.includes('全校 C')
    && copy.footer.includes('光影');
  check(
    'content-all-c',
    allCOk,
    `H1="${copy.h1Sub}"; aria="${copy.viewerAria}"; `
      + `lead zones=${zoneNames.filter((name) => copy.lead.includes(name)).join('+')}; `
      + `footer="${copy.footer.slice(0, 80)}"`,
  );
  const layoutRequired = [
    '11 块球场', '8 栋宿舍', '东南角', 'U 连接体在西', '庭院朝东',
    '图书馆在展厅正南', '体育馆南北长向', '泳池在体育馆南', '医务室在泳池南',
    '学生活动中心（图书馆侧）', '培训中心（宿舍排西侧）', '约 33°', '非对称月牙',
    '学术报告厅在东南',
  ];
  const layoutStale = [
    '原培训中心占位', '学生活动中心（原培训中心', '教师公寓', '生活区在东侧',
    '馆西侧', '校园西南角',
    '行政楼保持在 P0 位置', '8 m + 41.6 m', '右侧为培训中心', '报告厅在东北',
  ];
  const layoutMissing = layoutRequired.filter((text) => !copy.pageText.includes(text));
  const layoutFound = layoutStale.filter((text) => copy.pageText.includes(text));
  check(
    'content-layout-required',
    layoutMissing.length === 0,
    layoutMissing.length === 0
      ? `visible body.innerText carries all ${layoutRequired.length} official-plan statements`
      : `missing from visible text: ${layoutMissing.join(' / ')}`,
  );
  check(
    'content-layout-stale',
    layoutFound.length === 0,
    layoutFound.length === 0
      ? `visible body.innerText has none of the ${layoutStale.length} stale statements`
      : `stale in visible text: ${layoutFound.join(' / ')}`,
  );
  check(
    'content-title',
    copy.title.includes('高模')
      && copy.title.includes('全校 C')
      && !copy.title.includes('A 级')
      && !copy.title.includes('低模示意沙盘'),
    copy.title,
  );
  check(
    'content-meta',
    copy.meta.includes('高模')
      && copy.meta.includes('全校 C')
      && copy.meta.includes('光影')
      && /压缩|Meshopt/i.test(copy.meta)
      && !copy.meta.includes('A 级')
      && !copy.meta.includes('低模示意'),
    copy.meta || 'meta description missing',
  );
  check(
    'content-glb-sizes',
    copy.modelPanel.includes(`${expectSourceKb} KB`)
      && copy.modelPanel.includes(`${expectGlbKb} KB`)
      && /Meshopt/i.test(copy.modelPanel)
      && copy.pageText.includes('源 GLB')
      && copy.pageText.includes('压缩 GLB'),
    `source ${expectSourceKb} KB / page ${expectGlbKb} KB; `
      + `meshopt=${/Meshopt/i.test(copy.modelPanel)}`,
  );
  const ratioPct = Number(meta.glb_ratio_pct).toFixed(1);
  const hallHeight = Number(meta.hall_height_m).toFixed(2);
  const sideGateWidth = Number(meta.side_gate_width_m).toFixed(1);
  const texturePhrase = `${meta.textures} 张/${meta.uv_primitives} 个带 UV primitive`;
  check(
    'content-meta-stats',
    copy.pageText.includes(texturePhrase)
      && copy.pageText.includes(`约 ${ratioPct}%`)
      && copy.pageText.includes(hallHeight)
      && copy.pageText.includes(`${sideGateWidth} m`),
    `textures="${texturePhrase}", ratio=${ratioPct}%, hall=${hallHeight}, side gate=${sideGateWidth}`,
  );
  check(
    'content-page-size',
    copy.pageText.includes(`${pageMb} MiB`),
    `built ${pageMb} MiB; shown=${copy.pageText.includes(`${pageMb} MiB`)}`,
  );
  check(
    'content-gallery-copy',
    copy.galleryHead.includes('C 级')
      && copy.galleryHead.includes('三联图')
      && copy.galleryHead.includes('暖调'),
    copy.galleryHead || 'gallery intro missing',
  );
  await page.locator('.lm-btn[data-landmark="teaching"]').click();
  await page.waitForTimeout(250);
  const teachingPanel = await readPanel(page);
  const teachingCopyOk = teachingPanel.desc.includes('檐口')
    && teachingPanel.desc.includes('楼梯')
    && teachingPanel.desc.includes('校训')
    && !teachingPanel.desc.includes('红横带');
  check('content-teaching-copy', teachingCopyOk, teachingPanel.desc || 'teaching panel empty');
  check(
    'content-footer',
    copy.footer.includes('高模校园沙盘')
      && copy.footer.includes('全校 C')
      && copy.footer.includes('光影')
      && !copy.footer.includes('A 级')
      && !copy.footer.includes('C 教学切片'),
    copy.footer || 'footer missing',
  );

  const bodyText = await page.locator('body').innerText();
  const noticeCount = (bodyText.match(/示意[^，。\n]{0,8}非测绘/g) || []).length;
  check(
    'content-caveats',
    noticeCount >= 3
      && bodyText.includes('宋庆龄')
      && bodyText.includes('未获一手确认')
      && bodyText.includes('吹笛')
      && bodyText.includes('水景')
      && bodyText.includes('人物与车辆')
      && !bodyText.includes('同一份 .sculta 脚本'),
    `${noticeCount} notices; bust/landscape caveat=${bodyText.includes('未获一手确认')}; `
      + `people/cars=${bodyText.includes('人物与车辆')}`,
  );

  // Lightbox open/close.
  await page.locator('#gallery').scrollIntoViewIfNeeded().catch(() => {});
  await page.locator('.shot').first().click();
  await page.waitForFunction(() => (
    document.getElementById('lightbox')?.classList.contains('open')
  ), { timeout: 3000 }).catch(() => {});
  const lightbox = await page.evaluate(() => {
    const box = document.getElementById('lightbox');
    const img = document.getElementById('lightbox-img');
    const cap = document.getElementById('lightbox-cap');
    return {
      open: !!box && box.classList.contains('open'),
      src: (img && img.getAttribute('src')) || '',
      caption: ((cap && cap.textContent) || '').trim(),
    };
  });
  check(
    'lightbox-open',
    lightbox.open && lightbox.src.startsWith('data:image/') && lightbox.caption.length > 0,
    lightbox.caption || 'lightbox did not open',
  );
  await page.locator('#lightbox-close').click();
  await page.waitForTimeout(250);
  const lightboxClosed = await page.evaluate(() => (
    !document.getElementById('lightbox')?.classList.contains('open')
  ));
  check('lightbox-close', lightboxClosed, lightboxClosed ? 'closed via close button' : 'still open');

  // Hotspot show/hide toggle.
  await page.locator('#viewer').scrollIntoViewIfNeeded().catch(() => {});
  const toggle = page.locator('#toggle-hotspots');
  const labelBefore = ((await toggle.textContent()) || '').trim();
  await toggle.click();
  await page.waitForTimeout(400);
  const labelHidden = ((await toggle.textContent()) || '').trim();
  const hiddenCount = await page.evaluate(() => (
    [...document.querySelectorAll('.hotspot')].filter((b) => getComputedStyle(b).display === 'none').length
  ));
  check(
    'hotspot-toggle-hide',
    labelBefore.includes('隐藏') && labelHidden.includes('显示') && hiddenCount === hotspotCount,
    `"${labelBefore}" -> "${labelHidden}", hidden ${hiddenCount}/${hotspotCount}`,
  );

  await toggle.click();
  await page.waitForTimeout(400);
  const labelShown = ((await toggle.textContent()) || '').trim();
  const visibleCount = await page.evaluate(() => (
    [...document.querySelectorAll('.hotspot')].filter((b) => getComputedStyle(b).display !== 'none').length
  ));
  check(
    'hotspot-toggle-show',
    labelShown.includes('隐藏') && visibleCount === initialVisible && visibleCount > 0,
    `"${labelHidden}" -> "${labelShown}", visible ${visibleCount}/${initialVisible}`,
  );

  // Reset returns the panel and selection to the north gate.
  await page.locator('.lm-btn[data-landmark="gym"]').click();
  await page.waitForTimeout(200);
  const gymPanel = await readPanel(page);
  await page.locator('#reset-view').click();
  await page.waitForTimeout(400);
  const resetPanel = await readPanel(page);
  const resetLegend = await page.locator('.lm-btn.on[data-landmark="gate"]').count();
  check(
    'reset-view',
    gymPanel.name.includes('体育馆')
      && resetPanel.index.includes('01')
      && resetPanel.name.includes('北门')
      && resetLegend === 1,
    `${gymPanel.index} -> ${resetPanel.index} ${resetPanel.name}`,
  );

  const desktopShot = await saveScreenshot(page, 'desktop-1440x900.png', metrics);

  // Network + page errors, collected across the whole run.
  await page.waitForTimeout(400);
  check(
    'no-external-requests',
    bucket.external_requests.length === 0,
    bucket.external_requests.length === 0
      ? 'only file:/data:/blob: requests'
      : bucket.external_requests.slice(0, 4).join(', '),
  );
  check(
    'page-errors',
    bucket.page_errors.length === 0,
    bucket.page_errors.length === 0
      ? '0 page errors'
      : bucket.page_errors.slice(0, 3).join(' | '),
  );
  check('screenshot-desktop', desktopShot, metrics.screenshots.at(-1)?.file || 'missing');

  await context.close();
  return { bucket, screenshot: desktopShot };
}

async function runMobile(browser, metrics) {
  const bucket = makeBucket();
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 1,
    isMobile: true,
    hasTouch: true,
  });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  page.setDefaultNavigationTimeout(60000);
  attachDiagnostics(page, bucket);

  await page.goto(pathToFileURL(pagePath).href, { waitUntil: 'load', timeout: 60000 });
  check('mobile-load', true, 'file:// page loaded at 390x844 (touch)');

  const viewerState = await waitForViewer(page);
  metrics.mobile = { viewer_ready: viewerState };
  check('mobile-viewer-ready', viewerState === 'ready', viewerState);
  await page.waitForTimeout(800);

  await page.locator('#viewer').scrollIntoViewIfNeeded().catch(() => {});
  await page.waitForTimeout(300);

  const hotspotCount = await page.locator('.hotspot').count();
  const hotspotFrame = await page.evaluate(() => {
    const stage = document.getElementById('stage')?.getBoundingClientRect();
    const spots = [...document.querySelectorAll('.hotspot')]
      .filter((b) => getComputedStyle(b).display !== 'none')
      .map((b) => {
        const rect = b.getBoundingClientRect();
        return {
          key: b.dataset.landmark,
          left: Math.round(rect.left),
          top: Math.round(rect.top),
          right: Math.round(rect.right),
          bottom: Math.round(rect.bottom),
        };
      });
    return {
      stage: stage ? {
        left: Math.round(stage.left),
        top: Math.round(stage.top),
        right: Math.round(stage.right),
        bottom: Math.round(stage.bottom),
        width: Math.round(stage.width),
        height: Math.round(stage.height),
      } : null,
      spots,
    };
  });
  const spotsInside = !!hotspotFrame.stage && hotspotFrame.spots.length === expectHotspots
    && hotspotFrame.spots.every((s) => (
      s.left >= hotspotFrame.stage.left
      && s.right <= hotspotFrame.stage.right
      && s.top >= hotspotFrame.stage.top
      && s.bottom <= hotspotFrame.stage.bottom
    ));
  metrics.mobile.hotspots = hotspotCount;
  metrics.mobile.hotspot_frame = hotspotFrame;
  check(
    'mobile-hotspot-frame',
    hotspotCount === expectHotspots && spotsInside,
    `${hotspotFrame.spots.length}/${expectHotspots} visible; stage ${hotspotFrame.stage?.width}x${hotspotFrame.stage?.height}; `
      + hotspotFrame.spots.map((s) => `${s.key}:${s.left}-${s.right}`).join(', '),
  );

  const scroll = await page.evaluate(() => ({
    inner_width: window.innerWidth,
    doc_scroll_width: document.documentElement.scrollWidth,
    body_scroll_width: document.body.scrollWidth,
    offenders: [...document.querySelectorAll('body *')]
      .filter((el) => {
        const rect = el.getBoundingClientRect();
        return rect.right > window.innerWidth + 1 && getComputedStyle(el).position !== 'fixed';
      })
      .slice(0, 6)
      .map((el) => `${el.tagName.toLowerCase()}.${String(el.className || '').split(' ')[0]}`),
  }));
  metrics.mobile.scroll = scroll;
  check(
    'mobile-no-hscroll',
    scroll.doc_scroll_width <= scroll.inner_width && scroll.body_scroll_width <= scroll.inner_width,
    `${scroll.doc_scroll_width}/${scroll.body_scroll_width} vs ${scroll.inner_width}`
      + (scroll.offenders.length ? `; wide: ${scroll.offenders.join(', ')}` : ''),
  );

  const layout = await page.evaluate(() => {
    const grid = (selector) => {
      const el = document.querySelector(selector);
      if (!el) return { selector, columns: 0, display: 'missing' };
      const style = getComputedStyle(el);
      return {
        selector,
        columns: style.gridTemplateColumns.split(' ').filter(Boolean).length,
        display: style.display,
      };
    };
    const nav = document.querySelector('.head-nav');
    return {
      grids: ['.intro-grid', '.gallery-grid', '.about-grid', '.landmark-bar', '.stats .wrap'].map(grid),
      nav_visible: !!nav && getComputedStyle(nav).display !== 'none',
      nav_links: document.querySelectorAll('.head-nav a').length,
      stage_width: Math.round(document.getElementById('stage')?.getBoundingClientRect().width || 0),
      stage_height: Math.round(document.getElementById('stage')?.getBoundingClientRect().height || 0),
    };
  });
  metrics.mobile.layout = layout;
  const singleColumn = ['.intro-grid', '.gallery-grid', '.about-grid', '.landmark-bar']
    .every((selector) => layout.grids.find((item) => item.selector === selector)?.columns === 1);
  check(
    'mobile-single-column',
    singleColumn && layout.nav_visible && layout.nav_links === 4,
    layout.grids.map((item) => `${item.selector}:${item.columns}`).join(', ')
      + `; nav=${layout.nav_visible ? layout.nav_links : 'hidden'}`,
  );

  const targets = await visibleTargets(page);
  const small = targets.filter((item) => item.width < 44 || item.height < 44);
  metrics.mobile.targets = targets;
  check(
    'mobile-touch-targets',
    targets.length >= 20 && small.length === 0,
    `${targets.length} visible controls; `
      + (small.length
        ? 'under 44px: ' + small.map((item) => `${item.selector}${item.text ? `(${item.text})` : ''} ${item.width}x${item.height}`).join(', ')
        : 'all >=44px'),
  );

  // Touch interactions: hotspot, legend, toggle, reset, lightbox.
  const libraryHotspot = page.locator('.hotspot[data-landmark="library"]');
  const beforeTap = await readPanel(page);
  await libraryHotspot.tap();
  await page.waitForTimeout(250);
  const afterTap = await readPanel(page);
  check(
    'mobile-hotspot-tap',
    afterTap.index !== beforeTap.index
      && afterTap.name.includes('图书馆')
      && await page.locator('.hotspot.active[data-landmark="library"]').count() === 1
      && await page.locator('.lm-btn.on[data-landmark="library"]').count() === 1,
    `${beforeTap.index} -> ${afterTap.index} ${afterTap.name}`,
  );

  await page.locator('.lm-btn[data-landmark="dorms"]').tap();
  await page.waitForTimeout(250);
  const dormTap = await readPanel(page);
  check(
    'mobile-legend-tap',
    dormTap.name.includes('宿舍')
      && dormTap.desc.includes('蕙园 1/2')
      && dormTap.desc.includes('睿园 8'),
    `${dormTap.index} ${dormTap.name}`,
  );

  const toggle = page.locator('#toggle-hotspots');
  const beforeToggle = ((await toggle.textContent()) || '').trim();
  await toggle.tap();
  await page.waitForTimeout(350);
  const hidden = await page.evaluate(() => (
    [...document.querySelectorAll('.hotspot')].filter((b) => getComputedStyle(b).display === 'none').length
  ));
  await toggle.tap();
  await page.waitForTimeout(350);
  const afterToggle = ((await toggle.textContent()) || '').trim();
  const shown = await page.evaluate(() => (
    [...document.querySelectorAll('.hotspot')].filter((b) => getComputedStyle(b).display !== 'none').length
  ));
  check(
    'mobile-toggle',
    beforeToggle.includes('隐藏') && afterToggle.includes('隐藏') && hidden === expectHotspots && shown === expectHotspots,
    `hidden ${hidden}/${expectHotspots}, shown ${shown}/${expectHotspots}`,
  );

  await page.locator('.lm-btn[data-landmark="gym"]').tap();
  await page.waitForTimeout(200);
  await page.locator('#reset-view').tap();
  await page.waitForTimeout(350);
  const resetTap = await readPanel(page);
  check(
    'mobile-reset',
    resetTap.index.includes('01') && resetTap.name.includes('北门'),
    `${resetTap.index} ${resetTap.name}`,
  );

  await page.locator('#gallery').scrollIntoViewIfNeeded().catch(() => {});
  await page.locator('.shot').first().tap();
  await page.waitForFunction(() => (
    document.getElementById('lightbox')?.classList.contains('open')
  ), { timeout: 3000 }).catch(() => {});
  const lightbox = await page.evaluate(() => {
    const box = document.getElementById('lightbox');
    const img = document.getElementById('lightbox-img');
    const close = document.getElementById('lightbox-close');
    const closeRect = close?.getBoundingClientRect();
    const imgRect = img?.getBoundingClientRect();
    return {
      open: !!box && box.classList.contains('open'),
      caption: (document.getElementById('lightbox-cap')?.textContent || '').trim(),
      close: closeRect ? { width: Math.round(closeRect.width), height: Math.round(closeRect.height) } : null,
      image: imgRect ? { width: Math.round(imgRect.width), height: Math.round(imgRect.height) } : null,
      inner_width: window.innerWidth,
      inner_height: window.innerHeight,
      doc_scroll_width: document.documentElement.scrollWidth,
    };
  });
  const closeBigEnough = !!lightbox.close && lightbox.close.width >= 44 && lightbox.close.height >= 44;
  const imageFits = !!lightbox.image
    && lightbox.image.width <= lightbox.inner_width
    && lightbox.image.height <= lightbox.inner_height;
  check(
    'mobile-lightbox',
    lightbox.open && lightbox.caption.length > 0 && closeBigEnough && imageFits
      && lightbox.doc_scroll_width <= lightbox.inner_width,
    `${lightbox.caption || 'not open'}; close ${lightbox.close?.width}x${lightbox.close?.height}; `
      + `image ${lightbox.image?.width}x${lightbox.image?.height}`,
  );
  await page.locator('#lightbox-close').tap();
  await page.waitForTimeout(250);

  const readable = await page.evaluate(() => {
    const shots = [...document.querySelectorAll('.gallery-grid .shot')];
    const panels = [...document.querySelectorAll('.about-grid .panel')];
    const panelP = document.querySelector('.about-grid .panel p');
    const sectionP = document.querySelector('.section-head p');
    const shotLabel = document.querySelector('.shot figcaption b');
    const font = (el) => (el ? parseFloat(getComputedStyle(el).fontSize) : 0);
    return {
      shot_widths: shots.map((el) => Math.round(el.getBoundingClientRect().width)),
      panel_widths: panels.map((el) => Math.round(el.getBoundingClientRect().width)),
      panel_overflow: panels.map((el) => el.scrollWidth - el.clientWidth),
      panel_font: font(panelP),
      section_font: font(sectionP),
      caption_font: font(shotLabel),
    };
  });
  metrics.mobile.readable = readable;
  check(
    'mobile-readable',
    readable.shot_widths.length === expectImages
      && readable.shot_widths.every((width) => width >= 300)
      && readable.panel_widths.length === 2
      && readable.panel_widths.every((width) => width >= 300)
      && readable.panel_overflow.every((delta) => delta <= 1)
      && readable.panel_font >= 13
      && readable.section_font >= 13
      && readable.caption_font >= 12.5,
    `shots ${readable.shot_widths.join('/')}; panels ${readable.panel_widths.join('/')}; `
      + `panel font ${readable.panel_font}px, section ${readable.section_font}px, caption ${readable.caption_font}px`,
  );

  const finalScroll = await page.evaluate(() => ({
    inner_width: window.innerWidth,
    doc_scroll_width: document.documentElement.scrollWidth,
    body_scroll_width: document.body.scrollWidth,
  }));
  check(
    'mobile-no-hscroll-after',
    finalScroll.doc_scroll_width <= finalScroll.inner_width
      && finalScroll.body_scroll_width <= finalScroll.inner_width,
    `${finalScroll.doc_scroll_width}/${finalScroll.body_scroll_width} vs ${finalScroll.inner_width}`,
  );

  const mobileShot = await saveScreenshot(page, 'mobile-390x844.png', metrics);

  check(
    'mobile-no-external-requests',
    bucket.external_requests.length === 0,
    bucket.external_requests.length === 0 ? 'only file:/data:/blob: requests' : bucket.external_requests.slice(0, 4).join(', '),
  );
  check(
    'mobile-page-errors',
    bucket.page_errors.length === 0,
    bucket.page_errors.length === 0 ? '0 page errors' : bucket.page_errors.slice(0, 3).join(' | '),
  );
  check('screenshot-mobile', mobileShot, metrics.screenshots.at(-1)?.file || 'missing');

  await context.close();
  return { bucket, screenshot: mobileShot };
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
  check('fallback-load', true, 'file:// page loaded with WebGL disabled');

  let message = '';
  let done = false;
  try {
    await page.waitForFunction(() => {
      const el = document.getElementById('loading');
      return !!el && /失败|未载入|WebGL/.test(el.textContent || '');
    }, { timeout: 15000 });
    message = await page.evaluate(() => (document.getElementById('loading')?.textContent || '').replace(/\s+/g, ' ').trim());
    done = await page.evaluate(() => !!document.getElementById('loading')?.classList.contains('done'));
  } catch (err) {
    message = await page.evaluate(() => (document.getElementById('loading')?.textContent || '').replace(/\s+/g, ' ').trim())
      .catch(() => '');
  }
  metrics.fallback = { message, done };
  check(
    'fallback-message',
    !done && /WebGL/i.test(message) && message.includes('图集'),
    message || 'no failure message',
  );

  const controls = await page.evaluate(() => ({
    reset_disabled: !!document.getElementById('reset-view')?.disabled,
    toggle_disabled: !!document.getElementById('toggle-hotspots')?.disabled,
    hint_visible: !!document.querySelector('.stage-hint')
      && getComputedStyle(document.querySelector('.stage-hint')).display !== 'none',
    canvas_count: document.querySelectorAll('#viewer3d canvas').length,
    hotspots: document.querySelectorAll('.hotspot').length,
  }));
  check(
    'fallback-controls',
    controls.reset_disabled && controls.toggle_disabled && !controls.hint_visible && controls.canvas_count === 0,
    `reset/toggle disabled=${controls.reset_disabled}/${controls.toggle_disabled}, `
      + `hint=${controls.hint_visible}, canvas=${controls.canvas_count}`,
  );

  const gallery = await galleryState(page);
  check(
    'fallback-gallery',
    gallery.images.length === expectImages
      && gallery.shots === expectImages
      && gallery.images.every((img) => img.complete && img.width > 0 && img.height > 0),
    gallery.images.map((img) => `${img.width}x${img.height}`).join(', ') || 'no gallery images',
  );

  await page.locator('.shot').first().click();
  await page.waitForFunction(() => (
    document.getElementById('lightbox')?.classList.contains('open')
  ), { timeout: 3000 }).catch(() => {});
  const lightboxOpen = await page.evaluate(() => (
    document.getElementById('lightbox')?.classList.contains('open')
    && (document.getElementById('lightbox-cap')?.textContent || '').trim().length > 0
  ));
  await page.locator('#lightbox-close').click();
  await page.waitForTimeout(200);
  const lightboxClosed = await page.evaluate(() => !document.getElementById('lightbox')?.classList.contains('open'));
  check('fallback-lightbox', lightboxOpen && lightboxClosed, `open=${lightboxOpen}, closed=${lightboxClosed}`);

  const fallbackShot = await saveScreenshot(page, 'fallback-no-webgl.png', metrics);

  check(
    'fallback-no-page-errors',
    bucket.page_errors.length === 0,
    bucket.page_errors.length === 0 ? '0 unhandled page errors' : bucket.page_errors.slice(0, 3).join(' | '),
  );
  check(
    'fallback-no-external-requests',
    bucket.external_requests.length === 0,
    bucket.external_requests.length === 0 ? 'only file:/data:/blob: requests' : bucket.external_requests.slice(0, 4).join(', '),
  );
  check('screenshot-fallback', fallbackShot, metrics.screenshots.at(-1)?.file || 'missing');

  await context.close();
  return { bucket, screenshot: fallbackShot };
}

async function main() {
  const metrics = {
    page_path: pagePath,
    page_bytes: fs.existsSync(pagePath) ? fs.statSync(pagePath).size : 0,
    screenshots: [],
    page_errors: [],
    console_errors: [],
    external_requests: [],
    failed_requests: [],
  };

  if (!fs.existsSync(pagePath)) {
    check('load', false, `page not found: ${pagePath}`);
    return metrics;
  }

  let browser;
  try {
    browser = await chromium.launch({
      headless: true,
      args: chromiumLaunchArgs(),
    });

    const desktop = await runDesktop(browser, metrics);
    const mobile = await runMobile(browser, metrics);
    const fallback = await runFallback(browser, metrics);

    metrics.desktop = {
      external_requests: desktop.bucket.external_requests,
      page_errors: desktop.bucket.page_errors,
    };
    metrics.mobile.external_requests = mobile.bucket.external_requests;
    metrics.mobile.page_errors = mobile.bucket.page_errors;
    metrics.fallback.external_requests = fallback.bucket.external_requests;
    metrics.fallback.page_errors = fallback.bucket.page_errors;

    // Keep the traditional top-level keys for the Python seam summary.
    metrics.page_errors = desktop.bucket.page_errors;
    metrics.console_errors = desktop.bucket.console_errors;
    metrics.external_requests = desktop.bucket.external_requests;

    const shots = metrics.screenshots;
    check(
      'screenshots',
      shots.length >= 3 && shots.every((shot) => shot.bytes > 1000),
      shots.map((shot) => `${shot.file}${shot.fullPage ? '' : ' (viewport)'} ${Math.round(shot.bytes / 1024)} KB`).join('; '),
    );
  } catch (err) {
    check('exception', false, String((err && err.stack) || err).slice(0, 1200));
  } finally {
    if (browser) await browser.close().catch(() => {});
  }

  return metrics;
}

main().then((metrics) => {
  const ok = checks.length > 0 && checks.every((item) => item.ok);
  console.log(JSON.stringify({ ok, checks, metrics }));
  process.exit(ok ? 0 : 1);
}).catch((err) => {
  console.log(JSON.stringify({
    ok: false,
    checks: [{ name: 'runner', ok: false, detail: String((err && err.stack) || err).slice(0, 1200) }],
    metrics: {},
  }));
  process.exit(1);
});
