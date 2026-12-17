#!/usr/bin/env node
/**
 * Real-browser WebGL evidence pass for the showcase and walkthrough pages.
 *
 * This file is the CLI: it parses arguments, launches Chromium, dispatches to
 * the scenario modules, writes report.json / walkthrough-report.json, prints
 * the stdout JSON payload and decides the exit code.
 *
 * - `scripts/browser-review-showcase.js` runs the showcase checks.
 * - `scripts/browser-review-walkthrough.js` runs the walkthrough checks.
 * - `scripts/browser-review-harness.js` owns the shared browser/probe layer.
 *
 * Usage:
 *   PLAYWRIGHT_PATH=... node scripts/browser-review.js \
 *     [gzwpc-showcase.html] [--shots=DIR] [--meta=scripts/showcase-meta.json] \
 *     [--max-load-ms=N] [--enforce-thresholds=1]
 *   PLAYWRIGHT_PATH=... node scripts/browser-review.js --walkthrough[=walkthrough.html] [--shots=DIR]
 *   PLAYWRIGHT_PATH=... node scripts/browser-review.js --both [--shots=DIR]
 *
 * Showcase thresholds default to `scripts/showcase-contract.json` and still
 * accept CLI/env overrides; the showcase runner self-checks the contract before
 * this CLI writes report.json (missing checks → stderr + exit 1, no report).
 *
 * `--walkthrough` (bare or `--walkthrough=<path>`) reviews the walkthrough page
 * instead of the showcase: the same real-browser harness (D3D11/ANGLE on
 * Windows, file://, screenshots + report) drives the first-person page's
 * desktop keyboard, mobile joystick and look, the three lighting presets, AABB
 * collision, north-gate reset, the back link, HUD/ARIA, reduced motion, the
 * no-WebGL fallback, file:// load time and interaction frame rate.  It writes
 * `walkthrough-report.json` beside the showcase `report.json`, so the committed
 * 48-check showcase evidence stays untouched.  `--both` runs the showcase pass
 * first, then the walkthrough pass.  The walkthrough is a second file:// entry
 * that reads its sibling GLB with XHR, so the harness adds
 * --allow-file-access-from-files (the page itself stays offline and says so
 * when the browser blocks local reads).
 *
 * Playwright path defaults to /root/pw/node_modules/playwright; override with
 * PLAYWRIGHT_PATH.  On Windows the shared launcher uses D3D11/ANGLE by default
 * (disable with SHOWCASE_DISABLE_D3D11=1 or extend with SHOWCASE_CHROMIUM_GPU_ARGS).
 */
'use strict';

const fs = require('fs');
const path = require('path');
const { chromiumLaunchArgs } = require('./chromium-launch.js');
const { loadWalkContract, missingRequiredChecks } = require('./walkthrough-contract.js');
const { loadShowcaseContract, missingRequiredChecks: missingShowcaseChecks } = require('./showcase-contract.js');
const { ROOT, loadChromium } = require('./browser-review-harness.js');
const { runShowcase } = require('./browser-review-showcase.js');
const { runWalkthrough } = require('./browser-review-walkthrough.js');

function parseArgs(rawArgs, env = process.env) {
  const option = (name, fallback) => {
    const hit = rawArgs.find((arg) => arg.startsWith(`--${name}=`));
    return hit ? hit.slice(name.length + 3) : fallback;
  };
  const numericOption = (name, envName, fallback) => {
    const envValue = env[envName];
    const fromArg = option(name, envValue !== undefined ? envValue : '');
    const parsed = Number(fromArg);
    return fromArg !== '' && Number.isFinite(parsed) ? parsed : fallback;
  };
  // Both `--walkthrough` and `--walkthrough=<path>` select walk mode; a bare
  // positional page argument always stays the showcase page.
  const walkthroughArg = rawArgs.find(
    (arg) => arg === '--walkthrough' || arg.startsWith('--walkthrough='),
  );
  const walkValue = walkthroughArg && walkthroughArg.startsWith('--walkthrough=')
    ? walkthroughArg.slice('--walkthrough='.length)
    : '';
  const pagePath = path.resolve(
    rawArgs.find((arg) => !arg.startsWith('--')) || path.join(ROOT, 'gzwpc-showcase.html'),
  );
  const outDir = path.resolve(option('shots', path.join(ROOT, '.verify', 'browser')));
  const metaPath = path.resolve(option('meta', path.join(__dirname, 'showcase-meta.json')));
  // Threshold defaults come from the shared showcase contract; CLI/env still
  // override them.  They are advisory because headless GPU timings vary; pass
  // --enforce-thresholds=1 (or SHOWCASE_REVIEW_ENFORCE_THRESHOLDS=1) to fail.
  const showcaseContract = loadShowcaseContract();
  const contractThreshold = (key) => showcaseContract.thresholds[key].value;
  return {
    pagePath,
    outDir,
    metaPath,
    walkMode: !!walkthroughArg,
    bothMode: rawArgs.includes('--both'),
    walkthroughPath: path.resolve(
      walkValue || option('walkthrough', path.join(ROOT, 'walkthrough.html')),
    ),
    playwrightPath: env.PLAYWRIGHT_PATH || '/root/pw/node_modules/playwright',
    // Thresholds are recorded in report.json and configurable via CLI/env.
    // The contract supplies the defaults; enforcement stays opt-in.
    thresholds: {
      load_ms: numericOption('max-load-ms', 'SHOWCASE_REVIEW_MAX_LOAD_MS', contractThreshold('load_ms')),
      viewer_ready_ms: numericOption('max-viewer-ready-ms', 'SHOWCASE_REVIEW_MAX_READY_MS', contractThreshold('viewer_ready_ms')),
      idle_fps_max: numericOption('max-idle-fps', 'SHOWCASE_REVIEW_MAX_IDLE_FPS', contractThreshold('idle_fps_max')),
      interaction_fps_min: numericOption('min-interaction-fps', 'SHOWCASE_REVIEW_MIN_INTERACTION_FPS', contractThreshold('interaction_fps_min')),
      enforce: option('enforce-thresholds', env.SHOWCASE_REVIEW_ENFORCE_THRESHOLDS || '0') === '1',
    },
    walkEnforce: option('enforce-thresholds', env.WALK_REVIEW_ENFORCE_THRESHOLDS || '0') === '1',
  };
}

function printJson(payload) {
  console.log(JSON.stringify(payload, null, 2));
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const { pagePath, outDir, metaPath, walkthroughPath } = opts;
  const walkMode = opts.walkMode || opts.bothMode;
  const walkOnly = opts.walkMode && !opts.bothMode;

  fs.mkdirSync(outDir, { recursive: true });
  if (!walkOnly && !fs.existsSync(pagePath)) {
    printJson({ ok: false, checks: [{ name: 'page', ok: false, detail: `not found: ${pagePath}` }] });
    process.exit(1);
  }
  if (walkMode && !fs.existsSync(walkthroughPath)) {
    printJson({
      ok: false,
      checks: [{ name: 'walkthrough-page', ok: false, detail: `not found: ${walkthroughPath}` }],
    });
    process.exit(1);
  }
  // Fail fast on a malformed contract before any browser work.
  const walkContract = walkMode ? loadWalkContract() : null;

  let chromium;
  try {
    chromium = loadChromium(opts.playwrightPath);
  } catch (err) {
    printJson({
      ok: false,
      checks: [{
        name: 'runner',
        ok: false,
        detail: `cannot load Playwright from ${opts.playwrightPath}: ${err.message}`,
      }],
    });
    process.exit(1);
  }

  const browser = await chromium.launch({
    headless: true,
    // The walkthrough reads its sibling baked GLB with XHR over file://; the
    // page itself stays offline and states the limitation when blocked.
    args: chromiumLaunchArgs(walkMode ? ['--allow-file-access-from-files'] : []),
  });
  let ok = true;
  try {
    if (!walkOnly) {
      try {
        const meta = JSON.parse(fs.readFileSync(metaPath, 'utf8'));
        const showcase = await runShowcase(browser, {
          pagePath,
          outDir,
          meta,
          thresholds: opts.thresholds,
        });
        if (showcase.contractMissing.length) {
          fs.rmSync(path.join(outDir, 'report.json'), { force: true });
          process.stderr.write(
            `showcase review missing required contract checks: ${showcase.contractMissing.join(', ')}\n`,
          );
          ok = false;
        } else {
          fs.writeFileSync(path.join(outDir, 'report.json'), JSON.stringify(showcase.report, null, 2));
          printJson(showcase.stdout);
          ok = ok && showcase.report.ok;
        }
      } catch (err) {
        fs.rmSync(path.join(outDir, 'report.json'), { force: true });
        process.stderr.write(
          `showcase review failed: ${String((err && err.stack) || err).slice(0, 800)}\n`,
        );
        ok = false;
      }
    }
    if (walkMode) {
      const walkthrough = await runWalkthrough(browser, {
        walkthroughPath,
        outDir,
        enforce: opts.walkEnforce,
      });
      const missing = missingRequiredChecks(
        walkContract, 'review', walkthrough.checks.map((item) => item.name),
      );
      if (missing.length) {
        fs.rmSync(path.join(outDir, 'walkthrough-report.json'), { force: true });
        process.stderr.write(
          `walkthrough review missing required contract checks: ${missing.join(', ')}\n`,
        );
        ok = false;
      } else {
        fs.writeFileSync(
          path.join(outDir, 'walkthrough-report.json'),
          JSON.stringify(walkthrough.report, null, 2),
        );
        printJson(walkthrough.stdout);
        ok = ok && walkthrough.report.ok;
      }
    }
  } finally {
    await browser.close().catch(() => {});
  }
  process.exit(ok ? 0 : 1);
}

if (require.main === module) {
  main().catch((err) => {
    printJson({
      ok: false,
      checks: [{ name: 'runner', ok: false, detail: String((err && err.stack) || err) }],
    });
    process.exit(1);
  });
}

module.exports = { parseArgs };
