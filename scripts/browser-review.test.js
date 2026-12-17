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

const ROOT = path.join(__dirname, '..');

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
