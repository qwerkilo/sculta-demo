#!/usr/bin/env node
/**
 * Verify that the PoC actually renders the campus in a WebGPU browser.
 *
 * This is the PoC's acceptance seam: it starts the upstream static server over
 * `vendor/dist-static`, opens the demo at `?asset=campus`, waits for the
 * streaming manager to converge, and asserts four things:
 *
 *   1. the browser exposes a WebGPU adapter (and records vendor/architecture),
 *   2. the page requested the `.vgs` pages with HTTP `Range` (206 responses),
 *   3. telemetry reports resident pages and visible triangles,
 *   4. the presented canvas has real pixel variance (not a blank frame).
 *
 * It writes `evidence/render-report.json` plus `evidence/campus-render.png`.
 * Both are committed, so a reviewer can see what the run produced.
 *
 * Playwright is loaded from `PLAYWRIGHT_PATH` exactly like `scripts/verify-page.js`:
 *
 *   PLAYWRIGHT_PATH=C:\...\pw\node_modules\playwright \
 *   PLAYWRIGHT_BROWSERS_PATH=C:\...\pw-browsers \
 *   node poc/webgpu-virtual-mesh/scripts/verify-render.js
 *
 * Requires a prepared vendor (scripts/prepare-vendor.ps1) that has been packed
 * with `npm run pack:static`.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const { pathToFileURL } = require('url');

const POC = path.resolve(__dirname, '..');
const VENDOR = path.join(POC, 'vendor');
const STATIC_DIR = path.join(VENDOR, 'dist-static');
const EVIDENCE = path.join(POC, 'evidence');

const playwrightPath = process.env.PLAYWRIGHT_PATH || 'C:\\Users\\qwerkilo\\AppData\\Local\\Temp\\opencode\\pw\\node_modules\\playwright';

/**
 * Launch candidates tried in order, each with its own adapter probe.
 *
 * Two Windows-specific facts this encodes:
 *  - `navigator.gpu` only exists in a secure context, so the probe runs on a
 *    served page, never on about:blank.
 *  - Playwright's default headless build is `chromium_headless_shell`, which
 *    ships without `dxcompiler.dll`/`dxil.dll`; Dawn then fails at
 *    `requestDevice` with "DynamicLib.Open: dxil.dll". The full Chromium build
 *    (`channel: 'chromium'`) has them and creates a device headless.
 */
const LAUNCH_CANDIDATES = [
  {
    name: 'chromium-channel-headless-d3d11',
    launch: { channel: 'chromium', headless: true },
    args: ['--headless=new', '--enable-unsafe-webgpu', '--use-angle=d3d11', '--ignore-gpu-blocklist', '--no-sandbox'],
    ignoreDefaultArgs: ['--use-gl=angle', '--use-angle=swiftshader', '--disable-gpu'],
  },
  {
    name: 'chromium-channel-headless',
    launch: { channel: 'chromium', headless: true },
    args: ['--headless=new', '--enable-unsafe-webgpu', '--ignore-gpu-blocklist', '--no-sandbox'],
    ignoreDefaultArgs: ['--use-gl=angle', '--use-angle=swiftshader', '--disable-gpu'],
  },
  {
    name: 'headed-d3d11',
    launch: { headless: false },
    args: ['--enable-unsafe-webgpu', '--use-angle=d3d11', '--ignore-gpu-blocklist'],
    ignoreDefaultArgs: ['--use-gl=angle', '--use-angle=swiftshader', '--disable-gpu'],
  },
];

const checks = [];
function record(name, ok, detail) {
  checks.push({ name, ok: Boolean(ok), detail });
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${detail ? ` - ${detail}` : ''}`);
}

/**
 * Minimal 8-bit RGB/RGBA PNG reader, used to prove the captured frame is not blank.
 * Chromium screenshots are plain 8-bit PNGs; this walks the chunk table, inflates
 * the IDAT stream and undoes the five per-scanline filters.
 */
function measurePngLuma(buffer) {
  const signature = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  if (buffer.length < 8 || !buffer.subarray(0, 8).equals(signature)) return { ok: false, reason: 'not a PNG' };
  let offset = 8;
  let width = 0;
  let height = 0;
  let bitDepth = 0;
  let colorType = 0;
  const idat = [];
  while (offset + 8 <= buffer.length) {
    const length = buffer.readUInt32BE(offset);
    const type = buffer.toString('ascii', offset + 4, offset + 8);
    const data = buffer.subarray(offset + 8, offset + 8 + length);
    if (type === 'IHDR') {
      width = data.readUInt32BE(0);
      height = data.readUInt32BE(4);
      bitDepth = data[8];
      colorType = data[9];
    } else if (type === 'IDAT') {
      idat.push(data);
    } else if (type === 'IEND') {
      break;
    }
    offset += 12 + length;
  }
  if (bitDepth !== 8 || (colorType !== 2 && colorType !== 6)) {
    return { ok: false, reason: `unsupported PNG (depth ${bitDepth}, colour type ${colorType})` };
  }
  const channels = colorType === 6 ? 4 : 3;
  const raw = zlib.inflateSync(Buffer.concat(idat));
  const stride = width * channels;
  const pixels = Buffer.alloc(stride * height);
  let cursor = 0;
  for (let y = 0; y < height; y += 1) {
    const filter = raw[cursor];
    cursor += 1;
    const line = raw.subarray(cursor, cursor + stride);
    cursor += stride;
    const out = pixels.subarray(y * stride, (y + 1) * stride);
    const prev = y > 0 ? pixels.subarray((y - 1) * stride, y * stride) : null;
    for (let x = 0; x < stride; x += 1) {
      const left = x >= channels ? out[x - channels] : 0;
      const up = prev ? prev[x] : 0;
      const upLeft = prev && x >= channels ? prev[x - channels] : 0;
      let value = line[x];
      if (filter === 1) {
        value += left;
      } else if (filter === 2) {
        value += up;
      } else if (filter === 3) {
        value += (left + up) >> 1;
      } else if (filter === 4) {
        const estimate = left + up - upLeft;
        const distLeft = Math.abs(estimate - left);
        const distUp = Math.abs(estimate - up);
        const distUpLeft = Math.abs(estimate - upLeft);
        value += distLeft <= distUp && distLeft <= distUpLeft ? left : distUp <= distUpLeft ? up : upLeft;
      } else if (filter !== 0) {
        return { ok: false, reason: `unknown PNG filter ${filter}` };
      }
      out[x] = value & 0xff;
    }
  }
  let sum = 0;
  let sumSq = 0;
  const count = width * height;
  for (let i = 0; i < pixels.length; i += channels) {
    const luma = 0.2126 * pixels[i] + 0.7152 * pixels[i + 1] + 0.0722 * pixels[i + 2];
    sum += luma;
    sumSq += luma * luma;
  }
  const mean = sum / count;
  return { ok: true, mean, variance: sumSq / count - mean * mean, width, height, samples: count };
}

function parseArgs(argv) {
  const options = { viewport: [1440, 900], timeoutMs: 120000, keepOpen: false };
  for (const arg of argv.slice(2)) {
    if (arg.startsWith('--viewport=')) {
      const [w, h] = arg.slice('--viewport='.length).split('x').map(Number);
      options.viewport = [w, h];
    } else if (arg.startsWith('--timeout=')) {
      options.timeoutMs = Number(arg.slice('--timeout='.length));
    } else if (arg === '--keep-open') {
      options.keepOpen = true;
    }
  }
  return options;
}

async function main() {
  const options = parseArgs(process.argv);

  if (!fs.existsSync(path.join(STATIC_DIR, 'static-assets', 'vgs', 'campus.vgs'))) {
    console.error(`Missing ${STATIC_DIR}/static-assets/vgs/campus.vgs - run scripts/prepare-vendor.ps1 and npm run pack:static first`);
    return 1;
  }

  let chromium;
  try {
    ({ chromium } = require(playwrightPath));
  } catch (error) {
    console.error(`Cannot load Playwright from ${playwrightPath}: ${error.message}`);
    return 1;
  }

  const { createStaticServer } = await import(pathToFileURL(path.join(VENDOR, 'tools', 'static-server.mjs')).href);
  const server = createStaticServer(STATIC_DIR);
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const baseUrl = `http://127.0.0.1:${server.address().port}`;
  console.log(`static server: ${baseUrl}`);

  let browser;
  let chosen = null;
  try {
    for (const candidate of LAUNCH_CANDIDATES) {
      let instance = null;
      try {
        instance = await chromium.launch({
          ...candidate.launch,
          args: candidate.args,
          ignoreDefaultArgs: candidate.ignoreDefaultArgs,
        });
        const probe = await instance.newPage();
        // navigator.gpu only exists in a secure context, so load a served URL first.
        await probe.goto(`${baseUrl}/static-assets/catalog.json`, { waitUntil: 'domcontentloaded' });
        const adapter = await probe.evaluate(async () => {
          if (!navigator.gpu) return null;
          const found = await navigator.gpu.requestAdapter();
          if (!found) return null;
          const info = {
            vendor: found.info?.vendor ?? 'unknown',
            architecture: found.info?.architecture ?? 'unknown',
            device: found.info?.device ?? 'unknown',
            description: found.info?.description ?? '',
          };
          try {
            await found.requestDevice();
          } catch (error) {
            return { ...info, deviceError: String(error).slice(0, 240) };
          }
          return info;
        });
        await probe.close();
        if (adapter && !adapter.deviceError) {
          browser = instance;
          chosen = { flags: candidate, adapter };
          break;
        }
        if (adapter && adapter.deviceError) {
          record(`webgpu-device-${candidate.name}`, false, adapter.deviceError);
        }
      } catch (error) {
        record(`launch-${candidate.name}`, false, error.message.split('\n')[0]);
      }
      if (instance) await instance.close().catch(() => {});
    }

    if (!browser) {
      record('webgpu-adapter', false, `no usable WebGPU device from any of: ${LAUNCH_CANDIDATES.map((c) => c.name).join(', ')}`);
      return 1;
    }
    record(
      'webgpu-adapter',
      true,
      `${chosen.flags.name} - ${chosen.adapter.vendor} / ${chosen.adapter.architecture} / ${chosen.adapter.device}`,
    );

    const context = await browser.newContext({ viewport: { width: options.viewport[0], height: options.viewport[1] } });
    const page = await context.newPage();
    const pageErrors = [];
    const rangeRequests = [];
    page.on('pageerror', (error) => pageErrors.push(error.message));
    page.on('console', (message) => {
      if (message.type() === 'error') pageErrors.push(message.text());
    });
    page.on('response', (response) => {
      const url = response.url();
      // Range requests carry a `?r=<start>-<end>` query, so match on the path, not on the suffix.
      const pathOnly = url.split('?')[0];
      if (pathOnly.endsWith('.vgs') || pathOnly.includes('.wtex') || pathOnly.includes('.wmeta')) {
        rangeRequests.push({
          url: pathOnly.replace(baseUrl, ''),
          status: response.status(),
          contentRange: response.headers()['content-range'] || null,
        });
      }
    });

    const started = Date.now();
    await page.goto(`${baseUrl}/?asset=campus`, { waitUntil: 'domcontentloaded' });

    await page.waitForFunction(() => Boolean(window.__vgmBench && window.__vgmBench.getTelemetry), null, { timeout: 60000 });
    record('bench-hook', true, 'window.__vgmBench.getTelemetry available');

    // Readiness: streaming reports `isConverged` even before it starts, so wait for
    // real residency plus visible triangles instead of trusting that flag alone.
    const converged = await page.evaluate(async (timeout) => {
      const deadline = performance.now() + timeout;
      let last = null;
      while (performance.now() < deadline) {
        last = window.__vgmBench.getTelemetry();
        const resident = last?.pool?.residentPages ?? 0;
        const visible = last?.gpuStats?.visibleTriangles ?? 0;
        const streamed = last?.streaming?.pagesStreamed ?? 0;
        if (resident > 50 && visible > 0 && streamed > 0) {
          return { ok: true, telemetry: last };
        }
        await new Promise((resolve) => setTimeout(resolve, 250));
      }
      return { ok: false, telemetry: last };
    }, Math.min(options.timeoutMs, 90000));
    const loadMs = Date.now() - started;

    const telemetry = converged.telemetry || {};
    const residentPages = telemetry.pool ? telemetry.pool.residentPages : 0;
    const visibleTriangles = telemetry.gpuStats ? telemetry.gpuStats.visibleTriangles : 0;
    const sourceTriangles = telemetry.sourceTriangles || 0;
    const pagesStreamed = telemetry.streaming ? telemetry.streaming.pagesStreamed : 0;
    record('streaming-converged', converged.ok, `residentPages=${residentPages}, pagesStreamed=${pagesStreamed}, loadMs=${loadMs}`);
    record('visible-triangles', visibleTriangles > 0, `visible=${visibleTriangles} of source=${sourceTriangles}`);

    // Let the scene camera bookmark and a few presented frames settle before sampling pixels.
    await page.waitForTimeout(1500);

    const ranged = rangeRequests.filter((entry) => entry.status === 206);
    record(
      'http-range-206',
      ranged.length > 0,
      `${ranged.length} ranged response(s) of ${rangeRequests.length} asset request(s)` +
        (ranged[0] ? `, first Content-Range: ${ranged[0].contentRange}` : ''),
    );

    // Real pixels: the engine's `captureFrame` hook only serves the studio path
    // ("No asset loaded" in scene mode), and copying a presented WebGPU canvas
    // into a 2D canvas reads an empty buffer. So screenshot the canvas element
    // and decode the PNG here - that is the composited frame the user sees.
    const canvasBox = await page.locator('canvas').first().boundingBox();
    const canvasPng = await page.screenshot({ clip: canvasBox });
    const pixels = measurePngLuma(canvasPng);
    record(
      'canvas-pixels',
      pixels.ok && pixels.variance > 25,
      pixels.ok ? `mean=${pixels.mean.toFixed(1)} variance=${pixels.variance.toFixed(1)} (${pixels.width}x${pixels.height})` : pixels.reason,
    );

    record('page-errors', pageErrors.length === 0, pageErrors.slice(0, 3).join(' | ') || 'none');

    fs.mkdirSync(EVIDENCE, { recursive: true });
    const screenshot = path.join(EVIDENCE, 'campus-render.png');
    await page.screenshot({ path: screenshot });
    record('screenshot', fs.existsSync(screenshot), `${path.relative(POC, screenshot)} (${fs.statSync(screenshot).size} bytes)`);

    // Second view: the ground-level bookmark, to show the DAG refining to a
    // closer LOD rather than only ever drawing the coarse aerial cut.
    const closer = await page.evaluate(async () => {
      const bench = window.__vgmBench;
      if (!bench.setCanyonBookmark) return null;
      bench.setCanyonBookmark('campus_gate');
      await new Promise((resolve) => setTimeout(resolve, 4000));
      const telemetryNow = bench.getTelemetry();
      return {
        visibleTriangles: telemetryNow?.gpuStats?.visibleTriangles ?? 0,
        residentPages: telemetryNow?.pool?.residentPages ?? 0,
        frameIndex: telemetryNow?.frameIndex ?? 0,
      };
    });
    const closerShot = path.join(EVIDENCE, 'campus-render-gate.png');
    await page.screenshot({ path: closerShot });
    record(
      'closer-view-lod',
      Boolean(closer) && closer.visibleTriangles > 0,
      closer ? `campus_gate bookmark: visible=${closer.visibleTriangles}, residentPages=${closer.residentPages}` : 'bookmark hook missing',
    );

    const report = {
      generatedAt: new Date().toISOString(),
      baseUrl: 'ephemeral 127.0.0.1',
      asset: 'campus',
      viewport: options.viewport,
      browser: { engine: 'chromium', version: browser.version(), flags: chosen.flags.args },
      adapter: chosen.adapter,
      loadMs,
      telemetry: {
        residentPages,
        pagesStreamed,
        visibleTriangles,
        sourceTriangles,
        frameIndex: telemetry.frameIndex ?? null,
        streaming: telemetry.streaming ?? null,
      },
      requests: {
        total: rangeRequests.length,
        ranged: ranged.length,
        sample: ranged.slice(0, 6),
      },
      pixels,
      screenshot: path.relative(POC, screenshot).replace(/\\/g, '/'),
      closerView: closer,
      closerScreenshot: path.relative(POC, closerShot).replace(/\\/g, '/'),
      checks,
      ok: checks.every((check) => check.ok),
    };
    const reportPath = path.join(EVIDENCE, 'render-report.json');
    fs.writeFileSync(reportPath, `${JSON.stringify(report, null, 2)}\n`, 'utf8');
    console.log(`\nreport: ${path.relative(POC, reportPath)}`);

    if (options.keepOpen) {
      console.log('--keep-open: leaving the browser up; press Ctrl+C to stop');
      await new Promise(() => {});
    }
    return report.ok ? 0 : 1;
  } finally {
    if (browser) await browser.close().catch(() => {});
    await new Promise((resolve) => server.close(resolve));
  }
}

main()
  .then((code) => process.exit(code))
  .catch((error) => {
    console.error(error);
    process.exit(1);
  });
