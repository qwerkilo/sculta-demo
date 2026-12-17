'use strict';
/**
 * Unit guard for the browser-review CLI argument parsing. The full review needs
 * a real browser, so this covers only the flag semantics that select the
 * walkthrough page: a regression fails fast without launching Chromium.
 */
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { parseArgs } = require('./browser-review.js');
const {
  loadShowcaseContract,
  validateShowcaseContract,
  contractGroup,
  contractScreenshots,
  contractThresholds,
  advisoryThresholds,
  missingRequiredChecks,
} = require('./showcase-contract.js');

const ROOT = path.join(__dirname, '..');

const RUNTIME_CHECKS = [
  'desktop-on-demand-idle',
  'desktop-interaction-renders',
  'desktop-interaction-settles-idle',
  'desktop-static-shadows',
  'desktop-static-shadows-settled',
  'desktop-shadow-refresh',
  'desktop-visibility-resume',
  'desktop-resize-renders',
  'desktop-adaptive-quality',
  'mobile-on-demand-idle',
  'mobile-adaptive-quality',
  'mobile-dpr-cap',
  'quality-override-low',
  'context-loss-notice',
  'context-loss-pauses-frames',
  'context-loss-restores',
  'quality-override-no-page-errors',
  'context-loss-no-page-errors',
  'mobile-dpr-no-page-errors',
];

const CONTRACT_SCREENSHOTS = [
  'desktop-stage-default.png',
  'desktop-1440x900-full.png',
  'desktop-stage-orbit.png',
  'mobile-stage-default.png',
  'mobile-stage-touch-pinch.png',
  'desktop-quality-override-low.png',
  'desktop-context-lost.png',
  'desktop-context-restored.png',
  'desktop-lightbox-open.png',
  'desktop-reduced-motion.png',
];

test('bare --walkthrough selects walk mode on the default page', () => {
  const opts = parseArgs(['--walkthrough']);
  assert.equal(opts.walkMode, true);
  assert.equal(opts.bothMode, false);
  assert.equal(opts.walkthroughPath, path.join(ROOT, 'walkthrough.html'));
  assert.equal(opts.pagePath, path.join(ROOT, 'gzwpc-showcase.html'));
});

test('--walkthrough=<path> selects walk mode and that page', () => {
  const opts = parseArgs(['--walkthrough=walkthrough.html', '--shots=.verify/x']);
  assert.equal(opts.walkMode, true);
  assert.equal(opts.bothMode, false);
  assert.equal(opts.walkthroughPath, path.resolve('walkthrough.html'));
  assert.equal(opts.outDir, path.resolve('.verify/x'));
});

test('--both runs the showcase pass and then the walkthrough pass', () => {
  const opts = parseArgs(['--both']);
  assert.equal(opts.bothMode, true);
  assert.equal(opts.walkMode, false);
});

test('a positional page argument stays the showcase page', () => {
  const opts = parseArgs(['build/page.html', '--shots=out']);
  assert.equal(opts.walkMode, false);
  assert.equal(opts.bothMode, false);
  assert.equal(opts.pagePath, path.resolve('build/page.html'));
});

test('threshold options fall back to env and defaults', () => {
  const env = { SHOWCASE_REVIEW_MAX_LOAD_MS: '1234' };
  assert.equal(parseArgs([], env).thresholds.load_ms, 1234);
  assert.equal(parseArgs(['--max-load-ms=7'], env).thresholds.load_ms, 7);
  assert.equal(parseArgs([], {}).thresholds.load_ms, 5000);
  assert.equal(parseArgs([], {}).thresholds.enforce, false);
  assert.equal(parseArgs(['--enforce-thresholds=1'], {}).thresholds.enforce, true);
});

test('walk enforcement is separate from showcase enforcement', () => {
  const env = { WALK_REVIEW_ENFORCE_THRESHOLDS: '1' };
  assert.equal(parseArgs([], env).walkEnforce, true);
  assert.equal(parseArgs([], env).thresholds.enforce, false);
});

test('the committed showcase contract lists the 48 required checks', () => {
  const contract = loadShowcaseContract();
  assert.equal(contract.version, 1);
  assert.equal(contract.checks.length, 48);
  const names = contract.checks.map((item) => item.name);
  assert.equal(new Set(names).size, 48);
  assert.ok(names.includes('desktop-reduced-motion'));
  assert.ok(names.includes('review-context-diagnostics'));
});

test('contract groups resolve to the six verify.py seams', () => {
  const contract = loadShowcaseContract();
  assert.deepEqual(contractGroup(contract, 'runtime'), RUNTIME_CHECKS);
  assert.deepEqual(contractGroup(contract, 'reduced-motion'), ['desktop-reduced-motion']);
  assert.deepEqual(contractGroup(contract, 'a11y-semantics'), ['desktop-a11y-semantics']);
  assert.deepEqual(contractGroup(contract, 'lightbox-focus'), ['desktop-lightbox-focus']);
  assert.deepEqual(
    contractGroup(contract, 'metrics'),
    ['desktop-performance-metrics', 'mobile-touch-drag', 'mobile-touch-pinch'],
  );
  assert.deepEqual(contractGroup(contract, 'a11y-coverage'), [
    'desktop-a11y-semantics', 'desktop-keyboard-hotspots',
    'desktop-lightbox-focus', 'desktop-reduced-motion',
  ]);
});

test('contract screenshots and advisory thresholds are the committed ones', () => {
  const contract = loadShowcaseContract();
  assert.deepEqual(contractScreenshots(contract), CONTRACT_SCREENSHOTS);
  assert.deepEqual(contractThresholds(contract), {
    load_ms: 5000,
    viewer_ready_ms: 10000,
    idle_fps_max: 0.5,
    interaction_fps_min: 30,
  });
  assert.deepEqual(
    [...advisoryThresholds(contract)].sort(),
    ['idle_fps_max', 'interaction_fps_min', 'load_ms', 'viewer_ready_ms'],
  );
});

test('the loader fails fast on schema errors', () => {
  assert.throws(() => validateShowcaseContract({}), /version must be 1/);
  const contract = loadShowcaseContract();
  const clone = () => JSON.parse(JSON.stringify(contract));
  const duplicate = clone();
  duplicate.checks.push({ name: duplicate.checks[0].name, groups: [] });
  assert.throws(() => validateShowcaseContract(duplicate), /duplicate check name/);
  const unknownGroup = clone();
  unknownGroup.checks[0].groups = ['no-such-group'];
  assert.throws(() => validateShowcaseContract(unknownGroup), /unknown group/);
  const badThreshold = clone();
  badThreshold.thresholds.load_ms.comparator = 'equal';
  assert.throws(() => validateShowcaseContract(badThreshold), /comparator must be max or min/);
  const noShots = clone();
  noShots.screenshots = [];
  assert.throws(() => validateShowcaseContract(noShots), /screenshots must be a non-empty array/);
});

test('missingRequiredChecks names every absent contract check', () => {
  const contract = loadShowcaseContract();
  assert.equal(missingRequiredChecks(contract, []).length, 48);
  const emitted = contract.checks
    .map((item) => item.name)
    .filter((name) => name !== 'desktop-reduced-motion');
  assert.deepEqual(missingRequiredChecks(contract, emitted), ['desktop-reduced-motion']);
});

test('showcase threshold defaults come from the contract, overrides still win', () => {
  assert.equal(parseArgs([], {}).thresholds.load_ms, 5000);
  assert.equal(parseArgs([], {}).thresholds.viewer_ready_ms, 10000);
  assert.equal(parseArgs([], {}).thresholds.idle_fps_max, 0.5);
  assert.equal(parseArgs([], {}).thresholds.interaction_fps_min, 30);
  assert.equal(parseArgs(['--max-load-ms=7'], {}).thresholds.load_ms, 7);
  assert.equal(parseArgs([], { SHOWCASE_REVIEW_MAX_READY_MS: '9000' }).thresholds.viewer_ready_ms, 9000);
  assert.equal(parseArgs([], {}).thresholds.enforce, false);
});
