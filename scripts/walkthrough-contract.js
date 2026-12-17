#!/usr/bin/env node
/**
 * Loader for the shared walkthrough acceptance contract.
 *
 * `scripts/walkthrough-contract.json` is the single source for which checks each
 * runner must emit, the recorded performance thresholds and the committed
 * screenshot set.  Both JavaScript runners (`verify-walkthrough.js`,
 * `browser-review.js`) load it through this module; `verify.py` has an
 * equivalent Python loader.  Validation fails fast so a malformed contract can
 * never silently weaken a runner.
 *
 * Usage:
 *   const { loadWalkContract, contractRequiredChecks } = require('./walkthrough-contract.js');
 *   const contract = loadWalkContract();
 */
'use strict';

const fs = require('fs');
const path = require('path');

const CONTRACT_PATH = path.join(__dirname, 'walkthrough-contract.json');
const RUNNERS = ['smoke', 'review'];
const COMPARATORS = ['max', 'min'];

function fail(message) {
  throw new Error(`walkthrough contract: ${message}`);
}

function isPlainObject(value) {
  return !!value && typeof value === 'object' && !Array.isArray(value);
}

function validateWalkContract(contract) {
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
    if (!Array.isArray(item.runners) || item.runners.length === 0) {
      fail(`check ${item.name}: runners must be a non-empty array`);
    }
    for (const runner of item.runners) {
      if (!RUNNERS.includes(runner)) fail(`check ${item.name}: unknown runner ${JSON.stringify(runner)}`);
    }
    if (!Array.isArray(item.required)) fail(`check ${item.name}: required must be an array`);
    for (const runner of item.required) {
      if (!RUNNERS.includes(runner)) fail(`check ${item.name}: unknown required runner ${JSON.stringify(runner)}`);
      if (!item.runners.includes(runner)) {
        fail(`check ${item.name}: required runner ${runner} is not listed in runners`);
      }
    }
    if (item.advisory !== undefined && typeof item.advisory !== 'boolean') {
      fail(`check ${item.name}: advisory must be a boolean`);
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
  if (!Array.isArray(contract.screenshots) || contract.screenshots.length === 0) {
    fail('screenshots must be a non-empty array');
  }
  for (const shot of contract.screenshots) {
    if (typeof shot !== 'string' || !shot.trim()) fail('screenshots must be non-empty strings');
  }
  return contract;
}

function loadWalkContract(source) {
  let contract = source;
  if (contract === undefined) {
    contract = JSON.parse(fs.readFileSync(CONTRACT_PATH, 'utf8'));
  } else if (typeof contract === 'string') {
    contract = JSON.parse(fs.readFileSync(contract, 'utf8'));
  }
  return validateWalkContract(contract);
}

function contractCheck(contract, name) {
  const hit = contract.checks.find((item) => item.name === name);
  if (!hit) fail(`unknown check ${name}`);
  return hit;
}

function contractRequiredChecks(contract, runner) {
  return contract.checks
    .filter((item) => item.required.includes(runner))
    .map((item) => item.name);
}

function advisoryChecks(contract) {
  return contract.checks.filter((item) => item.advisory).map((item) => item.name);
}

function missingRequiredChecks(contract, runner, emittedNames) {
  const emitted = new Set(emittedNames);
  return contractRequiredChecks(contract, runner).filter((name) => !emitted.has(name));
}

module.exports = {
  loadWalkContract,
  contractRequiredChecks,
  advisoryChecks,
  missingRequiredChecks,
};
