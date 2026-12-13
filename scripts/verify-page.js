#!/usr/bin/env node
/**
 * Headless page-seam smoke test for the built campus showcase page.
 *
 * Usage: node scripts/verify-page.js /absolute/path/to/page.html
 *
 * Emits one JSON object on stdout (checks + metrics) and exits 1 if any
 * check fails. Uses the ?noshadow viewer query only to keep SwiftShader from
 * losing the WebGL context; no 3D pixel output is asserted.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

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

const pageArg = process.argv[2] || path.join(__dirname, '..', '.verify', 'gzwpc-showcase.html');
const pagePath = path.resolve(pageArg);

const checks = [];
function check(name, ok, detail) {
  checks.push({ name, ok: !!ok, detail: String(detail == null ? '' : detail) });
}

async function readPanel(page) {
  return page.evaluate(() => ({
    index: (document.querySelector('.lm-index')?.textContent || '').trim(),
    name: (document.querySelector('.lm-name')?.textContent || '').trim(),
  }));
}

async function main() {
  const metrics = {
    page_path: pagePath,
    page_bytes: fs.existsSync(pagePath) ? fs.statSync(pagePath).size : 0,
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
      args: ['--no-sandbox', '--disable-dev-shm-usage', '--enable-unsafe-swiftshader'],
    });
    const context = await browser.newContext({
      viewport: { width: 1280, height: 900 },
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    page.setDefaultNavigationTimeout(60000);

    page.on('pageerror', (err) => {
      metrics.page_errors.push(String((err && err.message) || err));
    });
    page.on('console', (msg) => {
      if (msg.type() === 'error') metrics.console_errors.push(msg.text());
    });
    page.on('request', (request) => {
      const url = request.url();
      if (!/^(file|data):/.test(url)) metrics.external_requests.push(url);
    });
    page.on('requestfailed', (request) => {
      const failure = request.failure();
      metrics.failed_requests.push(`${request.url()} :: ${failure ? failure.errorText : 'failed'}`);
    });

    const pageUrl = pathToFileURL(pagePath).href + '?noshadow';
    await page.goto(pageUrl, { waitUntil: 'load', timeout: 60000 });
    check('load', true, 'file:// page loaded');

    // The loading layer only clears after the embedded GLB has parsed.
    let viewerState = 'timeout';
    try {
      await page.waitForFunction(() => {
        const el = document.getElementById('loading');
        if (!el) return false;
        return el.classList.contains('done') || /失败|未载入/.test(el.textContent || '');
      }, { timeout: 20000 });
      viewerState = await page.evaluate(() => {
        const el = document.getElementById('loading');
        return el.classList.contains('done') ? 'ready' : 'error';
      });
    } catch (err) {
      viewerState = 'timeout';
    }
    metrics.viewer_ready = viewerState;
    check('viewer-ready', viewerState === 'ready', viewerState);

    await page.waitForTimeout(800);

    // Hotspots are HTML buttons, not canvas content.
    const hotspotCount = await page.locator('.hotspot').count();
    metrics.hotspots = hotspotCount;
    check('hotspots', hotspotCount === 7, `${hotspotCount} hotspot buttons`);

    const initialVisible = await page.evaluate(() => (
      [...document.querySelectorAll('.hotspot')].filter((b) => getComputedStyle(b).display !== 'none').length
    ));
    metrics.initial_hotspots_visible = initialVisible;

    // Gallery (scroll it into view so lazy images actually load).
    await page.locator('#gallery').scrollIntoViewIfNeeded().catch(() => {});
    await page.waitForFunction(() => {
      const images = [...document.querySelectorAll('.gallery-grid img')];
      return images.length > 0 && images.every((img) => img.complete);
    }, { timeout: 15000 }).catch(() => {});
    const images = await page.evaluate(() => (
      [...document.querySelectorAll('.gallery-grid img')].map((img) => ({
        width: img.naturalWidth,
        height: img.naturalHeight,
        complete: img.complete,
      }))
    ));
    const shotCount = await page.locator('.gallery-grid .shot').count();
    metrics.images = images;
    const imagesOk = images.length === 4
      && shotCount === 4
      && images.every((img) => img.complete && img.width > 0 && img.height > 0);
    check(
      'gallery-images',
      imagesOk,
      images.map((img) => `${img.width}x${img.height}`).join(', ') || 'no gallery images',
    );

    // Hotspot click -> landmark panel + active states.
    await page.locator('#viewer').scrollIntoViewIfNeeded().catch(() => {});
    const libraryHotspot = page.locator('.hotspot[data-landmark="library"]');
    let hotspotOk = false;
    let hotspotDetail = 'library hotspot missing';
    if (await libraryHotspot.count() === 1) {
      const before = await readPanel(page);
      await libraryHotspot.click();
      await page.waitForTimeout(250);
      const after = await readPanel(page);
      const activeHotspot = await page.locator('.hotspot.active[data-landmark="library"]').count();
      const activeLegend = await page.locator('.lm-btn.on[data-landmark="library"]').count();
      hotspotOk = after.index !== before.index
        && after.name.includes('图书馆')
        && activeHotspot === 1
        && activeLegend === 1;
      hotspotDetail = `${before.index} -> ${after.index} ${after.name}`;
    }
    check('hotspot-click', hotspotOk, hotspotDetail);

    // Legend click -> landmark panel.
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

    // Network + page errors, collected across the whole run.
    await page.waitForTimeout(600);
    check(
      'no-external-requests',
      metrics.external_requests.length === 0,
      metrics.external_requests.length === 0
        ? 'only file:/data: requests'
        : metrics.external_requests.slice(0, 4).join(', '),
    );
    check(
      'page-errors',
      metrics.page_errors.length === 0,
      metrics.page_errors.length === 0
        ? '0 page errors'
        : metrics.page_errors.slice(0, 3).join(' | '),
    );
  } catch (err) {
    check('exception', false, String((err && err.stack) || err).slice(0, 800));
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
    checks: [{ name: 'runner', ok: false, detail: String((err && err.stack) || err).slice(0, 800) }],
    metrics: {},
  }));
  process.exit(1);
});
