'use strict';
/**
 * Shared Chromium launch arguments for the page smoke test and real-browser
 * review.  D3D11/ANGLE flags are Windows-only harness behaviour; other
 * platforms keep the generic software-GL flags.  Set SHOWCASE_DISABLE_D3D11=1
 * to opt out on Windows, or SHOWCASE_CHROMIUM_GPU_ARGS to add/override extra
 * flags explicitly on any platform.
 */
function chromiumLaunchArgs(extra = []) {
  const args = ['--no-sandbox', '--disable-dev-shm-usage', '--enable-unsafe-swiftshader'];
  if (process.platform === 'win32' && process.env.SHOWCASE_DISABLE_D3D11 !== '1') {
    args.push('--use-angle=d3d11', '--ignore-gpu-blocklist');
  }
  if (process.env.SHOWCASE_CHROMIUM_GPU_ARGS) {
    args.push(...process.env.SHOWCASE_CHROMIUM_GPU_ARGS.split(/\s+/).filter(Boolean));
  }
  if (extra.length) args.push(...extra);
  return args;
}

module.exports = { chromiumLaunchArgs };
