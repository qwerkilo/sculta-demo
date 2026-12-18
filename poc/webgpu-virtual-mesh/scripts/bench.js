#!/usr/bin/env node
/**
 * Same-machine bench: delivered WebGL showcase vs the WebGPU virtual-mesh PoC.
 *
 * ADR 0010 asks one question at 1440x900 on the showcase's default orbit view:
 * does the PoC reach >= 2x the interactive frame rate and load in <= 5 s? This
 * script only measures; `scripts/bench_decision.py` owns the comparison, so the
 * verdict is a pure function with unit tests (tests/test_bench_decision.py).
 *
 * What it does, per side, `--runs` times in a fresh browser context:
 *
 *   1. load      - navigate and time until the page is interactive:
 *                  showcase: `#loading.done` (GLB parsed, first frame presented)
 *                  poc:      streaming converged, the same criterion ticket 05
 *                            recorded (resident pages + visible triangles)
 *   2. warm-up   - `--warmup-ms` of wall clock, then wait until no new frame is
 *                  rendered for two polls (damping/shadow work settled)
 *   3. interact  - hold a real left-button drag across the canvas, moving the
 *                  pointer every `--step-ms`, for `--interaction-ms`, and count
 *                  frames the page itself reports (`framesRendered` for the
 *                  three.js page, `frameIndex` for the PoC) plus rAF callbacks.
 *
 * The drag is a real CDP mouse drag (not a synthetic `PointerEvent`) because the
 * PoC calls `canvas.setPointerCapture()`, which throws for untrusted pointer ids
 * and would abort its orbit handler.
 *
 * Both pages are driven at a pointer rate above the display rate so the frame
 * count is bounded by what each renderer can present, not by the input rate.
 *
 *   PLAYWRIGHT_PATH=C:\...\pw\node_modules\playwright \
 *   PLAYWRIGHT_BROWSERS_PATH=C:\...\pw-browsers \
 *   node poc/webgpu-virtual-mesh/scripts/bench.js --runs=3
 *
 * Writes `evidence/bench-raw.json` and then runs the decision step into
 * `evidence/bench-report.json` (skip with `--no-decision`). A missed threshold
 * is a valid result: the JSON is still written and the exit status is 0.
 *
 * Requires a prepared vendor (`scripts/prepare-vendor.ps1`, `npm run
 * pack:static`). Point `--vendor` at another prepared checkout to reuse one.
 */
'use strict';

const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');
const { pathToFileURL } = require('url');

const POC = path.resolve(__dirname, '..');
const REPO = path.resolve(POC, '..', '..');
const EVIDENCE = path.join(POC, 'evidence');

const playwrightPath = process.env.PLAYWRIGHT_PATH
  || 'C:\\Users\\qwerkilo\\AppData\\Local\\Temp\\opencode\\pw\\node_modules\\playwright';

/**
 * Full Chromium, not the headless shell: the shell ships without `dxil.dll`, so
 * Dawn fails at `requestDevice` ("DynamicLib.Open: dxil.dll Windows Error: 87").
 * `channel: 'chromium'` ships `dxcompiler.dll` + `dxil.dll` and creates a device
 * headless. `--use-angle=d3d11` keeps WebGL on the same GPU backend as WebGPU.
 */
const GPU_ARGS = [
  '--headless=new',
  '--enable-unsafe-webgpu',
  '--use-angle=d3d11',
  '--ignore-gpu-blocklist',
  '--no-sandbox',
];
const IGNORE_DEFAULT_ARGS = ['--use-gl=angle', '--use-angle=swiftshader', '--disable-gpu'];
/** Opt-in headroom variant: removes the display-rate ceiling for both sides. */
const UNCAPPED_ARGS = ['--disable-gpu-vsync', '--disable-frame-rate-limit'];
/**
 * The delivered viewer's orbit camera is `PerspectiveCamera(35, ...)` in
 * `scripts/campus-viewer.js`; the PoC is set to the same eye/target/fov so both
 * sides look at the campus from the same place.
 */
const VIEWER_FOV_DEG = 35;

function parseArgs(argv) {
  const options = {
    showcase: path.join(REPO, 'gzwpc-showcase.html'),
    vendor: process.env.VGM_VENDOR || path.join(POC, 'vendor'),
    viewport: [1440, 900],
    warmupMs: 2000,
    interactionMs: 6000,
    stepMs: 8,
    runs: 3,
    uncapped: false,
    matchCamera: true,
    decision: true,
    python: process.platform === 'win32' ? 'python' : 'python3',
    out: path.join(EVIDENCE, 'bench-raw.json'),
    report: path.join(EVIDENCE, 'bench-report.json'),
  };
  for (const arg of argv.slice(2)) {
    const hasValue = arg.includes('=');
    const flag = hasValue ? arg.slice(0, arg.indexOf('=')) : arg;
    const value = hasValue ? arg.slice(arg.indexOf('=') + 1) : null;
    if (flag === '--showcase' && value) options.showcase = path.resolve(value);
    else if (flag === '--vendor' && value) options.vendor = path.resolve(value);
    else if (flag === '--viewport' && value) options.viewport = value.split('x').map(Number);
    else if (flag === '--warmup-ms' && value) options.warmupMs = Number(value);
    else if (flag === '--interaction-ms' && value) options.interactionMs = Number(value);
    else if (flag === '--step-ms' && value) options.stepMs = Number(value);
    else if (flag === '--runs' && value) options.runs = Math.max(1, Number(value));
    else if (flag === '--out' && value) options.out = path.resolve(value);
    else if (flag === '--report' && value) options.report = path.resolve(value);
    else if (flag === '--python' && value) options.python = value;
    else if (flag === '--uncapped') options.uncapped = true;
    else if (flag === '--no-match-camera') options.matchCamera = false;
    else if (flag === '--no-decision') options.decision = false;
    else if (flag === '--help' || flag === '-h') {
      console.log('usage: node poc/webgpu-virtual-mesh/scripts/bench.js [--runs=3] [--vendor=DIR] [--uncapped] [--no-decision]');
      process.exit(0);
    } else {
      console.error(`unknown argument: ${arg}`);
      process.exit(2);
    }
  }
  return options;
}

/**
 * rAF probe installed before any page script: counts callbacks and keeps the
 * timestamps, which is how the bench reports the display rate and frame
 * interval percentiles without trusting the page's own FPS readout.
 */
function installRafProbe() {
  const state = { fired: 0, times: [] };
  const raf = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = (callback) => raf((timestamp) => {
    state.fired += 1;
    state.times.push(timestamp);
    if (state.times.length > 4096) state.times.shift();
    return callback(timestamp);
  });
  Object.defineProperty(window, '__benchRaf', { value: state, configurable: true });
}

function median(values) {
  const numbers = values.filter((value) => typeof value === 'number' && Number.isFinite(value));
  if (!numbers.length) return null;
  const sorted = [...numbers].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return Number((sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2).toFixed(2));
}

function percentile(values, fraction) {
  const numbers = values.filter((value) => typeof value === 'number' && Number.isFinite(value));
  if (!numbers.length) return null;
  const sorted = [...numbers].sort((a, b) => a - b);
  const index = Math.min(sorted.length - 1, Math.max(0, Math.round((sorted.length - 1) * fraction)));
  return Number(sorted[index].toFixed(2));
}

async function rafMark(page) {
  return page.evaluate(() => ({
    fired: window.__benchRaf ? window.__benchRaf.fired : 0,
    now: performance.now(),
  }));
}

/** rAF callbacks and interval statistics between two marks (same page clock). */
async function rafWindow(page, fromMark) {
  const end = await rafMark(page);
  const times = await page.evaluate(() => (window.__benchRaf ? window.__benchRaf.times.slice() : []));
  const gaps = [];
  for (let i = 1; i < times.length; i += 1) {
    if (times[i] > fromMark.now) gaps.push(times[i] - times[i - 1]);
  }
  const seconds = (end.now - fromMark.now) / 1000;
  return {
    callbacks: end.fired - fromMark.fired,
    hz: seconds > 0 ? Number(((end.fired - fromMark.fired) / seconds).toFixed(2)) : null,
    interval_ms_p50: percentile(gaps, 0.5),
    interval_ms_p95: percentile(gaps, 0.95),
    samples: gaps.length,
  };
}

/** A canvas point that really hits the canvas, so the drag is not eaten by an overlay. */
async function findCanvasPoint(page, selector) {
  return page.evaluate((selector) => {
    const element = (selector && document.querySelector(selector)) || document.querySelector('canvas');
    if (!element) return null;
    const rect = element.getBoundingClientRect();
    const fractions = [[0.5, 0.5], [0.35, 0.5], [0.5, 0.35], [0.65, 0.6], [0.25, 0.35], [0.6, 0.25]];
    for (const [fx, fy] of fractions) {
      const x = rect.left + rect.width * fx;
      const y = rect.top + rect.height * fy;
      const hit = document.elementFromPoint(x, y);
      if (hit && hit.tagName === 'CANVAS') return { x: Math.round(x), y: Math.round(y) };
    }
    return null;
  }, selector || null);
}

/**
 * Hold a real drag for `durationMs`. Each step is one CDP mouse move, which is a
 * trusted event: the page sees a genuine pointer drag, exactly like a user.
 */
async function sustainedDrag(page, point, { durationMs, stepMs }) {
  await page.mouse.move(point.x, point.y);
  await page.mouse.down({ button: 'left' });
  const startedAt = Date.now();
  let steps = 0;
  try {
    while (Date.now() - startedAt < durationMs) {
      const t = (Date.now() - startedAt) / 1000;
      await page.mouse.move(
        point.x + Math.round(26 * Math.sin(t * 2.1)),
        point.y + Math.round(12 * Math.cos(t * 1.7)),
      );
      steps += 1;
      if (stepMs > 0) await page.waitForTimeout(stepMs);
    }
  } finally {
    await page.mouse.up({ button: 'left' });
  }
  const elapsedMs = Math.max(1, Date.now() - startedAt);
  return { elapsedMs, steps, eventsPerSecond: Number((steps / (elapsedMs / 1000)).toFixed(1)) };
}

/** Wait until the page stops scheduling frames, or `timeoutMs` passes. */
async function settle(page, timeoutMs = 10000) {
  const deadline = Date.now() + timeoutMs;
  let last = null;
  let quiet = 0;
  while (Date.now() < deadline) {
    const now = await rafMark(page);
    if (now.fired === last) quiet += 1;
    else quiet = 0;
    last = now.fired;
    if (quiet >= 2) return { settled: true, fired: now.fired };
    await page.waitForTimeout(250);
  }
  return { settled: false, fired: last };
}

function launchArgs(extra) {
  return { channel: 'chromium', headless: true, args: [...GPU_ARGS, ...extra], ignoreDefaultArgs: IGNORE_DEFAULT_ARGS };
}

async function newBenchPage(browser, options) {
  const context = await browser.newContext({
    viewport: { width: options.viewport[0], height: options.viewport[1] },
    deviceScaleFactor: 1,
    reducedMotion: 'no-preference',
  });
  const page = await context.newPage();
  page.setDefaultTimeout(120000);
  page.setDefaultNavigationTimeout(120000);
  await page.addInitScript(installRafProbe);
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text());
  });
  return { context, page, errors };
}

/* ------------------------------------------------------------------ showcase */

async function measureShowcase(browser, { showcasePath, options, run }) {
  const { context, page, errors } = await newBenchPage(browser, options);
  try {
    const startedAt = Date.now();
    await page.goto(pathToFileURL(showcasePath).href, { waitUntil: 'load' });
    await page.waitForFunction(() => {
      const element = document.getElementById('loading');
      return !!element && element.classList.contains('done');
    });
    const loadMs = Date.now() - startedAt;
    const navigation = await page.evaluate(() => {
      const nav = performance.getEntriesByType('navigation')[0] || null;
      const paints = performance.getEntriesByType('paint') || [];
      const paint = (name) => {
        const entry = paints.find((item) => item.name === name);
        return entry ? Math.round(entry.startTime) : null;
      };
      return {
        dom_content_loaded_ms: nav ? Math.round(nav.domContentLoadedEventEnd) : null,
        load_event_ms: nav ? Math.round(nav.loadEventEnd) : null,
        first_contentful_paint_ms: paint('first-contentful-paint'),
      };
    });

    await page.waitForTimeout(options.warmupMs);
    const settled = await settle(page);

    // The viewer sits in a section below the hero: bring the stage into view so the
    // drag lands on visible pixels, exactly like a reader who scrolled to it.
    await page.locator('#stage').scrollIntoViewIfNeeded();
    await page.waitForTimeout(300);
    const point = await findCanvasPoint(page, '#viewer3d canvas');
    if (!point) throw new Error('no canvas point accepted the drag (overlay covering the stage?)');
    const canvasBox = await page.evaluate(() => {
      const canvas = document.querySelector('#viewer3d canvas');
      if (!canvas) return null;
      const rect = canvas.getBoundingClientRect();
      return { css_width: Math.round(rect.width), css_height: Math.round(rect.height), width: canvas.width, height: canvas.height };
    });

    const before = await page.evaluate(() => {
      const stats = window.viewerApi && typeof window.viewerApi.getRuntimeStats === 'function'
        ? window.viewerApi.getRuntimeStats()
        : null;
      return { frames: stats ? stats.framesRendered : null, stats };
    });
    const mark = await rafMark(page);
    const drag = await sustainedDrag(page, point, { durationMs: options.interactionMs, stepMs: options.stepMs });
    const after = await page.evaluate(() => {
      const stats = window.viewerApi && typeof window.viewerApi.getRuntimeStats === 'function'
        ? window.viewerApi.getRuntimeStats()
        : null;
      return { frames: stats ? stats.framesRendered : null, stats };
    });
    const raf = await rafWindow(page, mark);
    if (before.frames == null || after.frames == null) throw new Error('viewerApi.getRuntimeStats() missing framesRendered');

    const frames = after.frames - before.frames;
    return {
      run,
      page: 'gzwpc-showcase.html',
      url: 'file:// gzwpc-showcase.html',
      load_ms: loadMs,
      navigation,
      warmup: { wall_ms: options.warmupMs, settled },
      interaction_fps: Number((frames / (drag.elapsedMs / 1000)).toFixed(2)),
      frames_rendered: frames,
      drag,
      raf,
      canvas: canvasBox,
      camera: before.stats ? before.stats.camera : null,
      camera_after: after.stats ? after.stats.camera : null,
      quality: before.stats ? before.stats.quality : null,
      pixel_ratio: before.stats ? before.stats.pixelRatio : null,
      page_errors: errors.slice(0, 5),
    };
  } finally {
    await context.close().catch(() => {});
  }
}

/* ----------------------------------------------------------------------- poc */

async function measurePoc(browser, { baseUrl, options, run, matchCamera }) {
  const { context, page, errors } = await newBenchPage(browser, options);
  const ranged = [];
  page.on('response', (response) => {
    const pathOnly = response.url().split('?')[0];
    if (pathOnly.endsWith('.vgs') || pathOnly.includes('.wtex') || pathOnly.includes('.wmeta')) {
      ranged.push({ url: pathOnly.replace(baseUrl, ''), status: response.status() });
    }
  });
  try {
    const startedAt = Date.now();
    await page.goto(`${baseUrl}/?asset=campus`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => Boolean(window.__vgmBench && window.__vgmBench.getTelemetry));
    const load = await page.evaluate(async (timeoutMs) => {
      const deadline = performance.now() + timeoutMs;
      let firstFrameMs = null;
      let last = null;
      while (performance.now() < deadline) {
        const telemetry = window.__vgmBench.getTelemetry();
        if (telemetry) {
          last = telemetry;
          if (firstFrameMs === null && (telemetry.gpuStats?.visibleTriangles ?? 0) > 0) {
            firstFrameMs = performance.now();
          }
          const resident = telemetry.pool?.residentPages ?? 0;
          const visible = telemetry.gpuStats?.visibleTriangles ?? 0;
          const streamed = telemetry.streaming?.pagesStreamed ?? 0;
          if (resident > 50 && visible > 0 && streamed > 0) {
            return { converged: true, firstFrameMs, convergedAtMs: performance.now() };
          }
        }
        await new Promise((resolve) => setTimeout(resolve, 250));
      }
      return { converged: false, firstFrameMs, convergedAtMs: null, last };
    }, 90000);
    const loadMs = load.converged ? Date.now() - startedAt : null;

    // Same viewpoint as the delivered page's default orbit view: the PoC's own
    // aerial bookmark frames the campus differently (eye 190,165,300 at 42 deg),
    // so apply the showcase's measured eye/target and its 35 deg vertical fov.
    let cameraMatch = null;
    if (matchCamera && matchCamera.eye && matchCamera.target) {
      await page.evaluate((pose) => {
        window.__vgmBench.setSceneLookAt(pose.eye, pose.target, pose.fov);
      }, matchCamera);
      await page.waitForTimeout(400);
      cameraMatch = {
        requested: matchCamera,
        applied: await page.evaluate(() => (window.__vgmBench.renderer?.camera?.getPose ? window.__vgmBench.renderer.camera.getPose() : null)),
      };
    }

    await page.evaluate(() => {
      if (window.__vgmBench.streamUntilConverged) return window.__vgmBench.streamUntilConverged(260, 15000);
      return null;
    });
    await page.waitForTimeout(options.warmupMs);
    const settled = await settle(page);

    const point = await findCanvasPoint(page, 'canvas');
    if (!point) throw new Error('no canvas point accepted the drag (overlay covering the canvas?)');
    const canvasBox = await page.evaluate(() => {
      const canvas = document.querySelector('canvas');
      if (!canvas) return null;
      const rect = canvas.getBoundingClientRect();
      return { css_width: Math.round(rect.width), css_height: Math.round(rect.height), width: canvas.width, height: canvas.height };
    });

    const before = await page.evaluate(() => window.__vgmBench.getTelemetry());
    const poseBefore = await page.evaluate(() => (window.__vgmBench.renderer?.camera?.getPose ? window.__vgmBench.renderer.camera.getPose() : null));
    const mark = await rafMark(page);
    const drag = await sustainedDrag(page, point, { durationMs: options.interactionMs, stepMs: options.stepMs });
    const after = await page.evaluate(() => ({
      telemetry: window.__vgmBench.getTelemetry(),
      pose: window.__vgmBench.renderer?.camera?.getPose ? window.__vgmBench.renderer.camera.getPose() : null,
    }));
    const raf = await rafWindow(page, mark);

    const beforeFrame = before?.frameIndex ?? null;
    const afterFrame = after.telemetry?.frameIndex ?? null;
    if (beforeFrame == null || afterFrame == null) throw new Error('telemetry.frameIndex missing');
    const frames = afterFrame - beforeFrame;
    return {
      run,
      page: 'poc/webgpu-virtual-mesh (vendor dist-static)',
      url: 'http://127.0.0.1 ephemeral, ?asset=campus',
      load_ms: loadMs,
      first_frame_ms: load.firstFrameMs == null ? null : Math.round(load.firstFrameMs),
      converged: load.converged,
      warmup: { wall_ms: options.warmupMs, settled },
      interaction_fps: Number((frames / (drag.elapsedMs / 1000)).toFixed(2)),
      frames_rendered: frames,
      drag,
      raf,
      canvas: canvasBox,
      camera: poseBefore,
      camera_after: after.pose,
      camera_match: cameraMatch,
      telemetry: after.telemetry
        ? {
          visible_triangles: after.telemetry.gpuStats?.visibleTriangles ?? null,
          source_triangles: after.telemetry.sourceTriangles ?? null,
          resident_pages: after.telemetry.pool?.residentPages ?? null,
          pages_streamed: after.telemetry.streaming?.pagesStreamed ?? null,
          frame_time_ms: after.telemetry.frameTimeMs ?? null,
        }
        : null,
      requests: { total: ranged.length, ranged: ranged.filter((item) => item.status === 206).length },
      page_errors: errors.slice(0, 5),
    };
  } finally {
    await context.close().catch(() => {});
  }
}

/* -------------------------------------------------------------- environment */

async function probeEnvironment(browser, baseUrl, options) {
  const context = await browser.newContext({ viewport: { width: 320, height: 200 } });
  const page = await context.newPage();
  try {
    // navigator.gpu needs a secure context: probe on the served origin, not about:blank.
    await page.goto(`${baseUrl}/static-assets/catalog.json`, { waitUntil: 'domcontentloaded' });
    const gpu = await page.evaluate(async () => {
      let adapter = null;
      try {
        adapter = navigator.gpu ? await navigator.gpu.requestAdapter() : null;
      } catch (error) {
        adapter = null;
      }
      const canvas = document.createElement('canvas');
      const gl = canvas.getContext('webgl2');
      let webglRenderer = null;
      if (gl) {
        const info = gl.getExtension('WEBGL_debug_renderer_info');
        webglRenderer = info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
      }
      return {
        webgpu: adapter
          ? {
            vendor: adapter.info?.vendor ?? 'unknown',
            architecture: adapter.info?.architecture ?? 'unknown',
            device: adapter.info?.device ?? 'unknown',
            description: adapter.info?.description ?? '',
          }
          : null,
        webglRenderer,
      };
    });
    return {
      machine: {
        platform: os.platform(),
        release: os.release(),
        cpu: os.cpus()[0]?.model ?? null,
        memory_gib: Math.round(os.totalmem() / 2 ** 30),
      },
      browser: { engine: 'chromium', version: browser.version(), channel: 'chromium', headless: true, flags: GPU_ARGS },
      viewport: { width: options.viewport[0], height: options.viewport[1], device_scale_factor: 1 },
      gpu: { ...gpu, backend: 'ANGLE / D3D11' },
    };
  } finally {
    await context.close().catch(() => {});
  }
}

function summarise(runs, side) {
  const ok = runs.filter((run) => !run.error);
  return {
    side,
    interaction_fps: median(ok.map((run) => run.interaction_fps)),
    load_ms: median(ok.map((run) => run.load_ms)),
    runs,
    failed_runs: runs.length - ok.length,
  };
}

async function measurePair(chromium, { options, showcasePath, baseUrl, extraArgs, runs }) {
  const browser = await chromium.launch(launchArgs(extraArgs));
  try {
    const showcaseRuns = [];
    const pocRuns = [];
    for (let run = 1; run <= runs; run += 1) {
      try {
        showcaseRuns.push(await measureShowcase(browser, { showcasePath, options, run }));
      } catch (error) {
        showcaseRuns.push({ run, error: error.message.split('\n')[0] });
        console.error(`showcase run ${run} failed: ${error.message.split('\n')[0]}`);
      }
    }
    const first = showcaseRuns.find((run) => run.camera && run.camera.position && run.camera.target);
    const matchCamera = options.matchCamera && first
      ? { eye: first.camera.position, target: first.camera.target, fov: VIEWER_FOV_DEG }
      : null;
    for (let run = 1; run <= runs; run += 1) {
      try {
        pocRuns.push(await measurePoc(browser, { baseUrl, options, run, matchCamera }));
      } catch (error) {
        pocRuns.push({ run, error: error.message.split('\n')[0] });
        console.error(`poc run ${run} failed: ${error.message.split('\n')[0]}`);
      }
    }
    return { showcase: summarise(showcaseRuns, 'showcase'), poc: summarise(pocRuns, 'poc') };
  } finally {
    await browser.close().catch(() => {});
  }
}

async function main() {
  const options = parseArgs(process.argv);
  if (!fs.existsSync(options.showcase)) {
    console.error(`missing showcase page: ${options.showcase}`);
    return 1;
  }
  const staticDir = path.join(options.vendor, 'dist-static');
  const vgsPath = path.join(staticDir, 'static-assets', 'vgs', 'campus.vgs');
  if (!fs.existsSync(vgsPath)) {
    console.error(`missing ${vgsPath}`);
    console.error('Prepare the vendor (scripts/prepare-vendor.ps1, npm run pack:static) or pass --vendor=<prepared checkout>/poc/webgpu-virtual-mesh/vendor');
    return 1;
  }

  let chromium;
  try {
    ({ chromium } = require(playwrightPath));
  } catch (error) {
    console.error(`Cannot load Playwright from ${playwrightPath}: ${error.message}`);
    return 1;
  }

  const { createStaticServer } = await import(pathToFileURL(path.join(options.vendor, 'tools', 'static-server.mjs')).href);
  const server = createStaticServer(staticDir);
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const baseUrl = `http://127.0.0.1:${server.address().port}`;
  console.log(`static server (Range): ${baseUrl}`);

  let environment = null;
  let headroom = null;
  let measured;
  try {
    const probeBrowser = await chromium.launch(launchArgs([]));
    try {
      environment = await probeEnvironment(probeBrowser, baseUrl, options);
    } finally {
      await probeBrowser.close().catch(() => {});
    }
    console.log(`environment: ${environment.browser.version} / ${environment.gpu.webglRenderer || 'no webgl'} / webgpu ${environment.gpu.webgpu ? 'yes' : 'no'}`);
    measured = await measurePair(chromium, { options, showcasePath: options.showcase, baseUrl, extraArgs: [], runs: options.runs });
    if (options.uncapped) {
      console.log('headroom pass: --disable-gpu-vsync --disable-frame-rate-limit, pointer moves at maximum rate');
      headroom = await measurePair(chromium, {
        options: { ...options, stepMs: 0 },
        showcasePath: options.showcase,
        baseUrl,
        extraArgs: UNCAPPED_ARGS,
        runs: 1,
      });
      headroom.flags = UNCAPPED_ARGS;
    }
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }

  const raw = {
    generatedAt: new Date().toISOString(),
    bench: 'poc/webgpu-virtual-mesh/scripts/bench.js',
    invocation: {
      argv: process.argv.slice(2).map((arg) => (
        arg.startsWith('--vendor=')
          ? `--vendor=${path.relative(REPO, options.vendor).startsWith('..') ? '<external prepared vendor checkout>' : path.relative(REPO, options.vendor)}`
          : arg
      )),
      vendor: path.relative(REPO, options.vendor).startsWith('..') ? '<external prepared vendor checkout>' : path.relative(REPO, options.vendor),
      env: {
        PLAYWRIGHT_PATH: process.env.PLAYWRIGHT_PATH ? '<set>' : '<default>',
        PLAYWRIGHT_BROWSERS_PATH: process.env.PLAYWRIGHT_BROWSERS_PATH ? '<set>' : '<default>',
      },
    },
    environment,
    protocol: {
      baseline: 'delivered showcase orbit default view, gzwpc-showcase.html over file://',
      poc: 'whole-campus WebGPU virtual mesh, served over HTTP Range, camera set to the showcase default eye/target at 35 deg vertical fov',
      camera_match: options.matchCamera
        ? 'the PoC camera is set to the measured showcase default eye/target and fov before warm-up'
        : 'disabled: the PoC keeps its own campus_aerial bookmark',
      viewport: `${options.viewport[0]}x${options.viewport[1]} at device scale 1`,
      load: {
        showcase: 'navigation start -> #loading.done (GLB parsed, first frame presented)',
        poc: 'navigation start -> streaming converged (resident pages + visible triangles, ticket 05 criterion)',
      },
      warmup: `after ready: ${options.warmupMs} ms wall clock, then wait for two consecutive 250 ms polls with no new frame`,
      interaction: `real left-button drag across the canvas for ${options.interactionMs} ms, one pointer move every ${options.stepMs} ms; frames counted from the page's own counter`,
      pixel_area: 'the delivered page draws into its own stage canvas inside the 1440x900 window (size recorded per run); the PoC draws into the full 1440x900 canvas',
      runs: options.runs,
      headroom: options.uncapped
        ? 'supplementary pass with --disable-gpu-vsync --disable-frame-rate-limit and pointer moves at the maximum the CDP loop can deliver: it removes the display-rate ceiling so each renderer shows its own frame cost. Not the decision, and its load_ms is inflated by the flag (the uncapped demo keeps spinning frames while the asset streams)'
        : null,
    },
    showcase: measured.showcase,
    poc: measured.poc,
    headroom,
  };
  fs.mkdirSync(path.dirname(options.out), { recursive: true });
  fs.writeFileSync(options.out, `${JSON.stringify(raw, null, 2)}\n`, 'utf8');
  console.log(`\nraw: ${path.relative(REPO, options.out)}`);
  console.log(`showcase: fps=${measured.showcase.interaction_fps} load=${measured.showcase.load_ms} ms`);
  console.log(`poc:      fps=${measured.poc.interaction_fps} load=${measured.poc.load_ms} ms`);

  if (!options.decision) return 0;
  const result = spawnSync(
    options.python,
    [path.join(__dirname, 'bench_decision.py'), '--raw', options.out, '--out', options.report],
    { stdio: 'inherit' },
  );
  if (result.error || result.status !== 0) {
    console.error(`decision step failed (${options.python}): ${result.error ? result.error.message : `exit ${result.status}`}`);
    return 1;
  }
  return 0;
}

main()
  .then((code) => process.exit(code))
  .catch((error) => {
    console.error(error);
    process.exit(1);
  });
