#!/usr/bin/env node
/**
 * CI helper: read the stdout/stderr logs of scripts/browser-review.js and emit
 * a compact GitHub Actions ::error annotation listing every failed check, or
 * the log tails when the script crashed before printing its JSON report.
 *
 * Usage: node scripts/annotate-browser-review.mjs <stdout.log> <stderr.log>
 */
import fs from 'node:fs';

function read(path) {
  try {
    return fs.readFileSync(path, 'utf8');
  } catch {
    return '';
  }
}

function parseReport(text) {
  // The script prints its JSON report as the last pretty-printed value; skip
  // any warning lines before it by trying every "\n{" from the end.
  for (let i = text.lastIndexOf('\n{'); i >= 0; i = text.lastIndexOf('\n{', i - 1)) {
    try {
      const value = JSON.parse(text.slice(i + 1));
      if (value && Array.isArray(value.checks)) return value;
    } catch {
      // keep searching for an earlier JSON object
    }
  }
  try {
    const value = JSON.parse(text.trim());
    if (value && Array.isArray(value.checks)) return value;
  } catch {
    // no report
  }
  return null;
}

const escape = (value) => String(value)
  .replace(/%/g, '%25')
  .replace(/\r/g, '%0D')
  .replace(/\n/g, '%0A');

const out = read(process.argv[2] || '');
const err = read(process.argv[3] || '');
const report = parseReport(out);
const failed = report ? report.checks.filter((item) => !item.ok) : [];
let parts;
if (report) {
  parts = failed.map((item) => `${item.name}: ${item.detail || ''}`);
  if (parts.length === 0) parts = [`report.ok=${report.ok} but no failed check was parsed`];
} else {
  const tail = (text) => text.trim().split(/\r?\n/).slice(-12).join(' | ') || '(empty)';
  parts = [
    'no JSON report parsed',
    `stdout tail: ${tail(out)}`,
    `stderr tail: ${tail(err)}`,
  ];
}
const message = parts.join(' | ').slice(0, 2400);
console.log(`::error title=browser review failed::${escape(message)}`);
