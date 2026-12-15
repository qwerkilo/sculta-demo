#!/usr/bin/env node
/**
 * Build the repository-owned viewer bundle from scripts/campus-viewer.js.
 *
 * Usage:
 *   npm ci
 *   npm run build:viewer        # write assets/campus-viewer.bundle.js
 *   npm run check:viewer        # rebuild in a temp dir and compare bytes
 *
 * Dependencies are pinned in package.json / package-lock.json (three 0.185.0,
 * esbuild 0.25.10). node_modules/ is gitignored and never enters the delivered
 * single-file page.
 */
import { createHash } from 'node:crypto';
import { mkdir, mkdtemp, readFile, rm } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const ENTRY = path.join(ROOT, 'scripts', 'campus-viewer.js');
const OUTPUT = path.join(ROOT, 'assets', 'campus-viewer.bundle.js');

const args = process.argv.slice(2);
const unknown = args.filter((arg) => arg !== '--check');
if (unknown.length > 0) {
  console.error(`Usage: node scripts/build-viewer.mjs [--check]\nUnknown argument(s): ${unknown.join(' ')}`);
  process.exit(2);
}
const checkOnly = args.includes('--check');

let build;
try {
  ({ build } = await import('esbuild'));
} catch (error) {
  console.error('esbuild is not installed. Run "npm ci" from the repository root first.');
  process.exit(1);
}

const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex');

async function compile(outfile) {
  const result = await build({
    absWorkingDir: ROOT,
    entryPoints: ['scripts/campus-viewer.js'],
    outfile,
    bundle: true,
    minify: true,
    format: 'iife',
    globalName: 'CampusViewer',
    logLevel: 'warning',
  });
  if (result.errors.length > 0) {
    throw new Error(`esbuild reported ${result.errors.length} error(s)`);
  }
  return readFile(outfile);
}

if (!checkOnly) {
  await mkdir(path.dirname(OUTPUT), { recursive: true });
  const bytes = await compile(OUTPUT);
  console.log(`assets/campus-viewer.bundle.js: ${bytes.length} bytes sha256=${sha256(bytes)}`);
  process.exit(0);
}

const tempDir = await mkdtemp(path.join(os.tmpdir(), 'sculta-viewer-'));
try {
  const fresh = await compile(path.join(tempDir, 'campus-viewer.bundle.js'));
  const tracked = await readFile(OUTPUT);
  if (!fresh.equals(tracked)) {
    console.error(
      'viewer bundle DRIFT: rebuilt bytes differ from assets/campus-viewer.bundle.js\n' +
        `  rebuilt ${fresh.length} bytes sha256=${sha256(fresh)}\n` +
        `  tracked ${tracked.length} bytes sha256=${sha256(tracked)}\n` +
        'Run "npm run build:viewer" and commit the updated bundle if the change is intentional.',
    );
    process.exit(1);
  }
  console.log(
    `viewer bundle MATCH: ${fresh.length} bytes sha256=${sha256(fresh)}`,
  );
} finally {
  await rm(tempDir, { recursive: true, force: true });
}
