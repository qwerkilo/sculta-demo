import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

// Landmark hotspots: the single source for their keys, labels and anchors.
// verify.py checks each anchor lands on its GLB zone; verify-page.js checks the
// rendered keys/labels/order against the legend and clicks every hotspot.
const HOTSPOTS = [
  { key: 'gate', label: '北门', pos: [22, 3, -220] },
  { key: 'plaza', label: '扇形广场', pos: [48, 1.5, -190] },
  { key: 'library', label: '图书馆', pos: [102, 10, -114] },
  { key: 'teaching', label: '教学楼群', pos: [-3, 10, -78] },
  { key: 'dorms', label: '宿舍群', pos: [93, 12, 86] },
  { key: 'gym', label: '体育馆 / 泳池', pos: [21, 9, 106] },
  { key: 'track', label: '田径场', pos: [-69, 0.8, 130] }
];

// Adaptive quality: desktop keeps the 2048² PCFSoft shadow and DPR 2 cap;
// mobile/narrow/low-memory devices use a 1024² PCF shadow and DPR 1.5 cap.
// Review scripts may force a preset with window.CAMPUS_VIEWER_QUALITY or
// ?quality=low|high on the page URL.
const QUALITY_OVERRIDE_GLOBAL = 'CAMPUS_VIEWER_QUALITY';
const QUALITY_PRESETS = {
  high: {
    mode: 'high', maxPixelRatio: 2, shadowMapSize: 2048,
    shadowType: THREE.PCFSoftShadowMap, shadowTypeName: 'PCFSoft',
  },
  low: {
    mode: 'low', maxPixelRatio: 1.5, shadowMapSize: 1024,
    shadowType: THREE.PCFShadowMap, shadowTypeName: 'PCF',
  },
};
const REDUCED_MOTION_QUERY = '(prefers-reduced-motion: reduce)';

function normalizeQualityChoice(value) {
  const choice = String(value || '').trim().toLowerCase();
  return choice === 'high' || choice === 'low' ? choice : 'auto';
}

function readQualityOverride() {
  try {
    if (typeof window !== 'undefined') {
      const globalChoice = normalizeQualityChoice(window[QUALITY_OVERRIDE_GLOBAL]);
      if (globalChoice !== 'auto') return globalChoice;
      const queryChoice = normalizeQualityChoice(
        new URLSearchParams(window.location.search).get('quality'),
      );
      if (queryChoice !== 'auto') return queryChoice;
    }
  } catch (err) {
    // Ignore malformed overrides and fall back to automatic detection.
  }
  return 'auto';
}

function isConstrainedDevice() {
  try {
    const nav = typeof navigator !== 'undefined' ? navigator : {};
    const coarsePointer = typeof window.matchMedia === 'function'
      && window.matchMedia('(pointer: coarse)').matches;
    const narrow = typeof window.innerWidth === 'number' && window.innerWidth <= 768;
    const lowMemory = typeof nav.deviceMemory === 'number' && nav.deviceMemory <= 2;
    const lowCores = typeof nav.hardwareConcurrency === 'number'
      && nav.hardwareConcurrency > 0 && nav.hardwareConcurrency <= 2;
    const mobileUa = !!(nav.userAgentData && nav.userAgentData.mobile);
    return coarsePointer || narrow || lowMemory || lowCores || mobileUa;
  } catch (err) {
    return false;
  }
}

function resolveQuality() {
  const override = readQualityOverride();
  const useLow = override === 'low' || (override !== 'high' && isConstrainedDevice());
  return useLow ? QUALITY_PRESETS.low : QUALITY_PRESETS.high;
}

function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

// A soft drop shadow under the plinth grounds the model against the paper
// stage. It is a single 256px canvas texture on one plane -- no SSAO, no
// postprocessing, no extra draw calls per frame beyond the plane itself.
function makeContactShadow() {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, size, size);
  for (let i = 0; i < 48; i += 1) {
    const t = i / 47;
    const inset = 8 + t * 44;
    const alpha = 0.016 * (1 - t) ** 1.4;
    ctx.fillStyle = `rgba(54, 41, 27, ${alpha})`;
    roundRect(ctx, inset, inset, size - inset * 2, size - inset * 2, 26 + t * 22);
    ctx.fill();
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

// Vertical paper-to-horizon gradient with a warm glow where the key light
// sits. Matching the CSS stage keeps the canvas and no-WebGL fallback in one
// visual family.
function makeStageBackdrop() {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');
  const grad = ctx.createLinearGradient(0, 0, 0, 256);
  grad.addColorStop(0, '#fcf9f2');
  grad.addColorStop(0.48, '#f4ecdf');
  grad.addColorStop(0.72, '#ecdfca');
  grad.addColorStop(1, '#e2d4bd');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 256, 256);
  const glow = ctx.createRadialGradient(190, 26, 0, 190, 26, 190);
  glow.addColorStop(0, 'rgba(255, 251, 239, 0.62)');
  glow.addColorStop(1, 'rgba(255, 251, 239, 0)');
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, 256, 256);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.name = 'stage-backdrop';
  return texture;
}

function init({ container, glbBase64, glbUrl, onSelect, onReady, onError, mode = 'orbit', walk = null }) {
  // Orbit mode is the showcase page. Walk mode is the separate first-person
  // page: a fixed 1.6 m eye-height start on the ground plane, no orbit
  // controls, no hotspot layer (the walkthrough HUD owns those later).
  const walkMode = mode === 'walk';
  const walkStart = walkMode && walk ? {
    eyeHeight: Number(walk.eyeHeight) || 1.6,
    groundY: Number(walk.groundY) || 0,
    spawn: Array.isArray(walk.spawn) ? [Number(walk.spawn[0]), Number(walk.spawn[1])] : [0, 0],
    yawDeg: Number(walk.yawDeg) || 0,
  } : null;
  const width = () => container.clientWidth || 1;
  const height = () => container.clientHeight || 1;
  const quality = resolveQuality();
  const targetPixelRatio = () => Math.min(window.devicePixelRatio || 1, quality.maxPixelRatio);
  const motionQuery = typeof window.matchMedia === 'function'
    ? window.matchMedia(REDUCED_MOTION_QUERY)
    : null;
  let reducedMotion = !!(motionQuery && motionQuery.matches);

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(targetPixelRatio());
  renderer.setSize(width(), height());
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = quality.shadowType;
  renderer.shadowMap.autoUpdate = false;
  renderer.domElement.style.display = 'block';
  renderer.domElement.style.width = '100%';
  renderer.domElement.style.height = '100%';
  renderer.domElement.setAttribute('role', 'img');
  renderer.domElement.setAttribute('aria-label', walkMode
    ? '第一人称漫游渲染画布（北门内侧，眼高 1.6 米）'
    : '3D 校园沙盘渲染画布（拖动旋转，滚轮或双指缩放）');
  container.appendChild(renderer.domElement);
  container.dataset.viewerMode = walkMode ? 'walk' : 'orbit';
  container.dataset.viewerQuality = quality.mode;
  container.dataset.viewerDprCap = String(quality.maxPixelRatio);
  container.dataset.viewerShadowSize = String(quality.shadowMapSize);
  container.dataset.viewerDpr = String(renderer.getPixelRatio());
  container.dataset.contextState = 'active';
  container.dataset.reducedMotion = String(reducedMotion);

  const scene = new THREE.Scene();
  scene.background = makeStageBackdrop();
  scene.fog = new THREE.Fog(0xf0e6d6, 800, 2800);
  const camera = new THREE.PerspectiveCamera(
    walkMode ? 65 : 35, width() / height(), walkMode ? 0.1 : 1, 6000,
  );

  const hemi = new THREE.HemisphereLight(0xe7eff7, 0x8a7458, 1.12);
  hemi.name = 'lighting-hemisphere';
  scene.add(hemi);

  const key = new THREE.DirectionalLight(0xfff1d6, 2.65);
  key.name = 'lighting-key';
  key.position.set(280, 520, -240);
  key.castShadow = true;
  key.shadow.mapSize.set(quality.shadowMapSize, quality.shadowMapSize);
  key.shadow.camera.left = -360;
  key.shadow.camera.right = 360;
  key.shadow.camera.top = 360;
  key.shadow.camera.bottom = -360;
  key.shadow.camera.near = 1;
  key.shadow.camera.far = 1500;
  key.shadow.bias = -0.0005;
  key.shadow.normalBias = 0.05;
  scene.add(key);

  const fill = new THREE.DirectionalLight(0xd9e6f2, 0.72);
  fill.name = 'lighting-fill';
  fill.position.set(-300, 210, 300);
  scene.add(fill);

  const controls = walkMode ? null : new OrbitControls(camera, renderer.domElement);
  if (controls) {
    controls.enableDamping = !reducedMotion;
    controls.dampingFactor = 0.08;
    controls.rotateSpeed = 0.55;
    controls.zoomSpeed = 0.8;
    controls.panSpeed = 0.6;
    controls.minDistance = 120;
    controls.maxDistance = 1800;
    controls.minPolarAngle = 0.12;
    controls.maxPolarAngle = Math.PI * 0.485;
    controls.screenSpacePanning = false;
    controls.addEventListener('start', () => { interacted = true; requestRender(); });
    controls.addEventListener('change', () => requestRender());
    controls.addEventListener('end', () => requestRender());
  }

  const notice = document.createElement('div');
  notice.className = 'viewer-notice';
  notice.hidden = true;
  notice.setAttribute('role', 'alert');
  notice.setAttribute('aria-live', 'assertive');
  const noticeText = document.createElement('p');
  const reloadButton = document.createElement('button');
  reloadButton.type = 'button';
  reloadButton.className = 'v-btn primary';
  reloadButton.textContent = '重新载入页面';
  reloadButton.addEventListener('click', () => { window.location.reload(); });
  notice.appendChild(noticeText);
  notice.appendChild(reloadButton);
  container.appendChild(notice);

  const buttons = [];
  if (!walkMode) {
    const layer = document.createElement('div');
    layer.className = 'hotspot-layer';
    layer.setAttribute('role', 'group');
    layer.setAttribute('aria-label', '校园地标热点');
    container.appendChild(layer);

    HOTSPOTS.forEach((h) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'hotspot';
      b.dataset.landmark = h.key;
      b.dataset.name = h.label;
      b.setAttribute('aria-label', h.label);
      b.setAttribute('aria-pressed', 'false');
      b.textContent = String(HOTSPOTS.indexOf(h) + 1);
      b.addEventListener('click', (e) => {
        e.stopPropagation();
        if (onSelect) onSelect(h.key);
      });
      layer.appendChild(b);
      buttons.push({ h, b, v: new THREE.Vector3(...h.pos) });
    });
  }

  let homePos = null;
  let homeTarget = null;
  let ready = false;
  let hotspotsVisible = true;
  let interacted = false;
  let modelBox = null;
  let disposed = false;
  let contextLost = false;
  let restoreTimer = 0;
  let raf = 0;
  let needsRender = false;
  let framesRendered = 0;
  let shadowInvalidations = 0;
  let contextRestores = 0;
  const HOME_ELEVATION = THREE.MathUtils.degToRad(38);
  const HOME_MARGIN = 1.10;

  const loader = new GLTFLoader();
  // The showcase page embeds a Meshopt-compressed GLB; the decoder (with its
  // wasm inlined) ships in this bundle, so file:// works without CDN fetches.
  // The walkthrough page passes glbUrl instead and loads the same compressed
  // GLB from its own directory (no copy, no inline blob).
  loader.setMeshoptDecoder(MeshoptDecoder);

  function applyModel(gltf) {
    const model = gltf.scene;
    model.traverse((o) => {
      if (o.isMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
        if (o.material) o.material.envMapIntensity = 0.7;
      }
    });
    scene.add(model);

    const box = new THREE.Box3().setFromObject(model);
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());

    const contact = new THREE.Mesh(
      new THREE.PlaneGeometry(size.x * 1.24, size.z * 1.24),
      new THREE.MeshBasicMaterial({
        map: makeContactShadow(),
        transparent: true,
        opacity: 0.62,
        depthWrite: false,
        toneMapped: false,
      }),
    );
    contact.name = 'contact-shadow';
    contact.rotation.x = -Math.PI / 2;
    contact.position.set(center.x, box.min.y - 0.12, center.z);
    contact.renderOrder = -1;
    scene.add(contact);

    modelBox = box;
    if (walkMode) applyWalkStart();
    else applyHome();

    ready = true;
    markShadowsDirty();
    requestRender();
    if (onReady) onReady();
  }

  function loadFailed(err) {
    if (onError) onError(err);
  }

  // The walkthrough page reads the shared compressed GLB from its own
  // directory. fetch() refuses file:// URLs outright, so read the bytes with
  // XHR (which a browser may allow for local files) and parse them with the
  // same Meshopt decoder path the embedded showcase page uses.
  function loadGlbFromUrl(url, onLoad) {
    const xhr = new XMLHttpRequest();
    xhr.open('GET', url, true);
    xhr.responseType = 'arraybuffer';
    xhr.onload = () => {
      if (!xhr.response) {
        loadFailed(new Error(`empty response for ${url} (status ${xhr.status})`));
        return;
      }
      loader.parse(xhr.response, '', onLoad, loadFailed);
    };
    xhr.onerror = () => {
      loadFailed(new Error(`cannot read ${url}; a file:// page needs a browser that allows local file access`));
    };
    xhr.send();
  }

  if (glbUrl) {
    loadGlbFromUrl(glbUrl, applyModel);
  } else {
    const bin = atob(glbBase64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i += 1) bytes[i] = bin.charCodeAt(i);
    loader.parse(bytes.buffer, '', applyModel, loadFailed);
  }

  // Fit the 8 bounding-box corners of the 300 x 480 m portrait campus against
  // the live camera frustum at a 38 degree north-side elevation. The old fit
  // used the 480 m long axis on both screen axes and ignored foreshortening,
  // which left the model tiny in wide stages and clipped on tall phones.
  function computeHome() {
    const center = modelBox.getCenter(new THREE.Vector3());
    const dir = new THREE.Vector3(0, Math.sin(HOME_ELEVATION), -Math.cos(HOME_ELEVATION));
    const forward = dir.clone().negate();
    const right = new THREE.Vector3().crossVectors(forward, new THREE.Vector3(0, 1, 0)).normalize();
    const up = new THREE.Vector3().crossVectors(right, forward).normalize();
    const tanV = Math.tan((camera.fov * Math.PI) / 360);
    const tanH = tanV * Math.max(camera.aspect, 0.01);
    const corner = new THREE.Vector3();
    let dist = 0;
    for (let ix = 0; ix < 2; ix += 1) {
      for (let iy = 0; iy < 2; iy += 1) {
        for (let iz = 0; iz < 2; iz += 1) {
          corner.set(
            ix ? modelBox.max.x : modelBox.min.x,
            iy ? modelBox.max.y : modelBox.min.y,
            iz ? modelBox.max.z : modelBox.min.z,
          ).sub(center);
          const along = corner.dot(dir);
          dist = Math.max(
            dist,
            along + Math.abs(corner.dot(right)) / tanH,
            along + Math.abs(corner.dot(up)) / tanV,
          );
        }
      }
    }
    dist = THREE.MathUtils.clamp(dist * HOME_MARGIN, controls.minDistance, controls.maxDistance);
    return { target: center, pos: center.clone().addScaledVector(dir, dist) };
  }

  function applyHome() {
    if (!modelBox) return;
    const home = computeHome();
    homePos = home.pos;
    homeTarget = home.target;
    camera.position.copy(homePos);
    controls.target.copy(homeTarget);
    controls.update();
    requestRender();
  }

  // First-person start: eye height above the ground plane, facing the campus
  // axis. Ticket 02 adds walking and collision on top of this camera.
  function applyWalkStart() {
    if (!walkStart) return;
    const [x, z] = walkStart.spawn;
    camera.position.set(x, walkStart.groundY + walkStart.eyeHeight, z);
    const yaw = THREE.MathUtils.degToRad(walkStart.yawDeg);
    const forward = new THREE.Vector3(Math.sin(yaw), 0, -Math.cos(yaw));
    camera.lookAt(camera.position.clone().add(forward));
    camera.updateProjectionMatrix();
    requestRender();
  }

  function project() {
    if (!ready) return;
    const w = width();
    const h = height();
    for (const item of buttons) {
      const p = item.v.clone().project(camera);
      const inFront = p.z < 1;
      item.b.style.display = inFront && hotspotsVisible ? '' : 'none';
      if (!inFront) continue;
      item.b.style.left = `${(p.x * 0.5 + 0.5) * w}px`;
      item.b.style.top = `${(-p.y * 0.5 + 0.5) * h}px`;
    }
  }

  function markShadowsDirty() {
    renderer.shadowMap.needsUpdate = true;
    shadowInvalidations += 1;
  }

  function scheduleFrame() {
    if (raf || disposed || contextLost || document.hidden) return;
    raf = requestAnimationFrame(frame);
  }

  function requestRender() {
    needsRender = true;
    scheduleFrame();
  }

  function frame() {
    raf = 0;
    if (disposed || contextLost) return;
    const hadPendingRender = needsRender;
    needsRender = false;
    if (controls) controls.update();
    if (!ready || (!hadPendingRender && !needsRender)) return;
    renderer.render(scene, camera);
    project();
    framesRendered += 1;
    needsRender = false;
  }

  function updateRendererSize() {
    const w = width();
    const h = height();
    const ratio = targetPixelRatio();
    if (renderer.getPixelRatio() !== ratio) renderer.setPixelRatio(ratio);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
    container.dataset.viewerDpr = String(renderer.getPixelRatio());
    if (ready && !interacted) {
      if (walkMode) applyWalkStart();
      else applyHome();
    }
    requestRender();
  }

  function onVisibilityChange() {
    if (document.hidden) {
      if (raf) {
        cancelAnimationFrame(raf);
        raf = 0;
      }
    } else {
      requestRender();
    }
  }

  function onPageShow() {
    requestRender();
  }

  function onMotionPreferenceChange(event) {
    reducedMotion = !!(event && event.matches);
    container.dataset.reducedMotion = String(reducedMotion);
    if (controls) {
      controls.enableDamping = !reducedMotion;
      controls.update();
    }
    requestRender();
  }

  function onContextLost(event) {
    event.preventDefault();
    contextLost = true;
    needsRender = false;
    if (raf) {
      cancelAnimationFrame(raf);
      raf = 0;
    }
    clearTimeout(restoreTimer);
    container.dataset.contextState = 'lost';
    noticeText.textContent = walkMode
      ? '3D 漫游上下文已丢失，正在尝试自动恢复。'
      : '3D 查看器上下文已丢失，正在尝试自动恢复。下方图集仍可查看。';
    notice.hidden = false;
    restoreTimer = window.setTimeout(() => {
      if (!contextLost || disposed) return;
      noticeText.textContent = walkMode
        ? '3D 漫游暂时无法自动恢复，请点击下方按钮重新载入页面。'
        : '3D 查看器暂时无法自动恢复，请点击下方按钮重新载入页面；图集仍可查看。';
    }, 6000);
  }

  function onContextRestored() {
    contextLost = false;
    contextRestores += 1;
    clearTimeout(restoreTimer);
    restoreTimer = 0;
    notice.hidden = true;
    container.dataset.contextState = 'active';
    renderer.setPixelRatio(targetPixelRatio());
    renderer.setSize(width(), height());
    container.dataset.viewerDpr = String(renderer.getPixelRatio());
    markShadowsDirty();
    requestRender();
  }

  renderer.domElement.addEventListener('webglcontextlost', onContextLost, false);
  renderer.domElement.addEventListener('webglcontextrestored', onContextRestored, false);
  document.addEventListener('visibilitychange', onVisibilityChange);
  window.addEventListener('pageshow', onPageShow);
  if (motionQuery) {
    if (typeof motionQuery.addEventListener === 'function') {
      motionQuery.addEventListener('change', onMotionPreferenceChange);
    } else if (typeof motionQuery.addListener === 'function') {
      motionQuery.addListener(onMotionPreferenceChange);
    }
  }

  const ro = new ResizeObserver(() => updateRendererSize());
  ro.observe(container);
  window.addEventListener('resize', updateRendererSize);

  function resetView() {
    if (!ready) return;
    interacted = false;
    if (walkMode) applyWalkStart();
    else applyHome();
    requestRender();
  }

  function setHotspotsVisible(v) {
    hotspotsVisible = !!v;
    if (!hotspotsVisible) buttons.forEach(({ b }) => { b.style.display = 'none'; });
    project();
    requestRender();
  }

  function refreshShadows() {
    if (disposed || contextLost) return;
    markShadowsDirty();
    requestRender();
  }

  function getRuntimeStats() {
    return {
      mode: walkMode ? 'walk' : 'orbit',
      walk: walkStart ? {
        eyeHeight: walkStart.eyeHeight,
        groundY: walkStart.groundY,
        spawn: walkStart.spawn.slice(),
        yawDeg: walkStart.yawDeg,
      } : null,
      quality: {
        mode: quality.mode,
        maxPixelRatio: quality.maxPixelRatio,
        shadowMapSize: quality.shadowMapSize,
        shadowType: quality.shadowTypeName,
      },
      pixelRatio: renderer.getPixelRatio(),
      shadowAutoUpdate: renderer.shadowMap.autoUpdate,
      contextLost,
      contextRestores,
      framesRendered,
      shadowInvalidations,
      reducedMotion: reducedMotion,
      damping: controls ? controls.enableDamping : false,
      camera: {
        position: camera.position.toArray().map((n) => Number(n.toFixed(3))),
        direction: camera.getWorldDirection(new THREE.Vector3())
          .toArray().map((n) => Number(n.toFixed(4))),
        target: controls
          ? controls.target.toArray().map((n) => Number(n.toFixed(3)))
          : null,
      },
    };
  }

  return {
    resetView,
    setHotspotsVisible,
    refreshShadows,
    getRuntimeStats,
    dispose() {
      disposed = true;
      if (raf) cancelAnimationFrame(raf);
      clearTimeout(restoreTimer);
      ro.disconnect();
      document.removeEventListener('visibilitychange', onVisibilityChange);
      window.removeEventListener('pageshow', onPageShow);
      window.removeEventListener('resize', updateRendererSize);
      if (motionQuery) {
        if (typeof motionQuery.removeEventListener === 'function') {
          motionQuery.removeEventListener('change', onMotionPreferenceChange);
        } else if (typeof motionQuery.removeListener === 'function') {
          motionQuery.removeListener(onMotionPreferenceChange);
        }
      }
      renderer.domElement.removeEventListener('webglcontextlost', onContextLost, false);
      renderer.domElement.removeEventListener('webglcontextrestored', onContextRestored, false);
      if (controls) controls.dispose();
      notice.remove();
      renderer.dispose();
    },
  };
}

export { init };
