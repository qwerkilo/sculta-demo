#!/usr/bin/env node
/**
 * Loader for the shared showcase acceptance contract.
 *
 * `scripts/showcase-contract.json` is the single source for which checks the
 * showcase browser review must emit, the recorded performance thresholds and
 * the committed screenshot set.  `scripts/browser-review-showcase.js` and
 * `scripts/browser-review.js` load it through this module; `verify.py` has an
 * equivalent Python loader.  Validation fails fast so a malformed contract can
 * never silently weaken a runner or the committed evidence.
 *
 * `checks[].groups` marks the subsets `verify.py` re-checks one seam at a time
 * (`runtime`, `reduced-motion`, `a11y-semantics`, `lightbox-focus`, `metrics`,
 * `a11y-coverage`); a check may belong to more than one group.
 *
 * Usage:
 *   const { loadShowcaseContract, contractGroup } = require('./showcase-contract.js');
 *   const contract = loadShowcaseContract();
 *   const runtimeChecks = contractGroup(contract, 'runtime');
 */
'use strict';

const fs = require('fs');
const path = require('path');

const CONTRACT_PATH = path.join(__dirname, 'showcase-contract.json');
const GROUPS = ['runtime', 'reduced-motion', 'a11y-semantics', 'lightbox-focus', 'metrics', 'a11y-coverage'];
const COMPARATORS = ['max', 'min'];
const THRESHOLD_KEYS = ['load_ms', 'viewer_ready_ms', 'idle_fps_max', 'interaction_fps_min'];

function fail(message) {
  throw new Error(`showcase contract: ${message}`);
}

function isPlainObject(value) {
  return !!value && typeof value === 'object' && !Array.isArray(value);
}

function validateShowcaseContract(contract) {
  if (!isPlainObject(contract)) fail('top level must be an object');
  if (contract.version !== 1) fail('version must be 1');
  if (!Array.isArray(contract.checks) || contract.checks.length === 0) {
    fail('checks must be a non-empty array');
  }
  const names = new Set();
  contract.checks.forEach((item, index) => {
    if (!isPlainObject(item)) fail(`checks[${index}] must be an object`);
    if (typeof item.name !== 'string' || !item.name.trim()) {
      fail(`checks[${index}].name must be a non-empty string`);
    }
    if (names.has(item.name)) fail(`duplicate check name ${item.name}`);
    names.add(item.name);
    if (!Array.isArray(item.groups)) fail(`check ${item.name}: groups must be an array`);
    for (const group of item.groups) {
      if (!GROUPS.includes(group)) fail(`check ${item.name}: unknown group ${JSON.stringify(group)}`);
    }
  });
  if (!isPlainObject(contract.thresholds) || Object.keys(contract.thresholds).length === 0) {
    fail('thresholds must be a non-empty object');
  }
  for (const [key, threshold] of Object.entries(contract.thresholds)) {
    if (!isPlainObject(threshold)) fail(`threshold ${key} must be an object`);
    if (typeof threshold.value !== 'number' || !Number.isFinite(threshold.value)) {
      fail(`threshold ${key}: value must be a finite number`);
    }
    if (!COMPARATORS.includes(threshold.comparator)) {
      fail(`threshold ${key}: comparator must be max or min (got ${JSON.stringify(threshold.comparator)})`);
    }
    if (threshold.advisory !== undefined && typeof threshold.advisory !== 'boolean') {
      fail(`threshold ${key}: advisory must be a boolean`);
    }
  }
  for (const key of THRESHOLD_KEYS) {
    if (!Object.prototype.hasOwnProperty.call(contract.thresholds, key)) {
      fail(`thresholds must record ${key}`);
    }
  }
  if (!Array.isArray(contract.screenshots) || contract.screenshots.length === 0) {
    fail('screenshots must be a non-empty array');
  }
  const shots = new Set();
  for (const shot of contract.screenshots) {
    if (typeof shot !== 'string' || !shot.trim()) fail('screenshots must be non-empty strings');
    if (shots.has(shot)) fail(`duplicate screenshot ${shot}`);
    shots.add(shot);
  }
  return contract;
}

function loadShowcaseContract(source) {
  let contract = source;
  if (contract === undefined) {
    contract = JSON.parse(fs.readFileSync(CONTRACT_PATH, 'utf8'));
  } else if (typeof contract === 'string') {
    contract = JSON.parse(fs.readFileSync(contract, 'utf8'));
  }
  return validateShowcaseContract(contract);
}

function contractGroup(contract, group) {
  if (!GROUPS.includes(group)) fail(`unknown group ${JSON.stringify(group)}`);
  return contract.checks
    .filter((item) => item.groups.includes(group))
    .map((item) => item.name);
}

function contractScreenshots(contract) {
  return contract.screenshots.slice();
}

function contractThresholds(contract) {
  const values = {};
  for (const [key, threshold] of Object.entries(contract.thresholds)) {
    values[key] = threshold.value;
  }
  return values;
}

function advisoryThresholds(contract) {
  return Object.entries(contract.thresholds)
    .filter(([, threshold]) => threshold.advisory === true)
    .map(([key]) => key);
}

function missingRequiredChecks(contract, emittedNames) {
  const emitted = new Set(emittedNames);
  return contract.checks.map((item) => item.name).filter((name) => !emitted.has(name));
}

module.exports = {
  SHOWCASE_GROUPS: GROUPS,
  loadShowcaseContract,
  validateShowcaseContract,
  contractGroup,
  contractScreenshots,
  contractThresholds,
  advisoryThresholds,
  missingRequiredChecks,
};
