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

// First-person walk (walkthrough page, ticket 02): a capsule of radius 0.35 m
// and height 1.8 m resolved against the build-time AABB manifest, so the walk
// reads a committed list instead of scanning the GLB's meshes.
const WALK = {
  speed: 3.0,
  runSpeed: 6.0,
  sprintRamp: 0.3,
  sprintEngage: 0.85,
  sprintRelease: 0.7,
  sprintDwell: 0.35,
  mouseLook: 0.0024,
  touchLook: 0.0042,
  pitchLimit: 1.15,
  capsule: { radius: 0.35, height: 1.8 },
  joystickRadius: 52,
  joystickMargin: 92,
};
const WALK_KEYS = {
  KeyW: [0, 1], ArrowUp: [0, 1],
  KeyS: [0, -1], ArrowDown: [0, -1],
  KeyA: [-1, 0], ArrowLeft: [-1, 0],
  KeyD: [1, 0], ArrowRight: [1, 0],
};

// Three lighting presets for the walkthrough page (ticket 03). The orbit
// showcase never calls them, so its lighting stays the current "day" values and
// the showcase page is byte-for-byte unchanged. Cycling a preset only changes
// light colours, intensities, exposure, the sky gradient and a night window
// glow: the GLB is never reloaded.
const LIGHTING_ORDER = ['day', 'dusk', 'night'];
const LIGHT_PRESETS = {
  day: {
    label: '白天',
    hemi: { sky: 0xe7eff7, ground: 0x8a7458, intensity: 1.12 },
    key: { color: 0xfff1d6, intensity: 2.65, position: [280, 520, -240] },
    fill: { color: 0xd9e6f2, intensity: 0.72, position: [-300, 210, 300] },
    exposure: 1.0,
    fog: { color: 0xf0e6d6, near: 800, far: 2800 },
    sky: { top: '#fcf9f2', mid: '#f4ecdf', low: '#ecdfca', bottom: '#e2d4bd', glow: 'rgba(255,251,239,0.62)' },
    glow: 0,
  },
  dusk: {
    label: '黄昏',
    hemi: { sky: 0xf6c79a, ground: 0x4a3a2e, intensity: 0.86 },
    key: { color: 0xff9d5c, intensity: 2.1, position: [-260, 160, 320] },
    fill: { color: 0x6a7fb0, intensity: 0.5, position: [280, 140, -260] },
    exposure: 1.08,
    fog: { color: 0xd8a074, near: 520, far: 2400 },
    sky: { top: '#6b5a72', mid: '#c98a6a', low: '#e9b27f', bottom: '#f0c99a', glow: 'rgba(255,196,120,0.55)' },
    glow: 0.3,
  },
  night: {
    label: '夜晚',
    hemi: { sky: 0x2a3a5c, ground: 0x14100e, intensity: 0.5 },
    key: { color: 0xa9c2ff, intensity: 0.95, position: [-200, 320, -180] },
    fill: { color: 0x334a7a, intensity: 0.35, position: [260, 120, 260] },
    exposure: 1.18,
    fog: { color: 0x121722, near: 320, far: 1900 },
    sky: { top: '#0a0e18', mid: '#141c2c', low: '#1e2740', bottom: '#28324a', glow: 'rgba(180,200,255,0.18)' },
    glow: 1,
  },
};

function boxBlocksCapsule(box, x, z, radius, feet, head) {
  if (box.max[1] <= feet + 0.05 || box.min[1] >= head) return false;
  const dx = Math.max(box.min[0] - x, 0, x - box.max[0]);
  const dz = Math.max(box.min[2] - z, 0, z - box.max[2]);
  return dx * dx + dz * dz < radius * radius;
}

function firstBlocker(boxes, x, z, radius, feet, head) {
  for (let i = 0; i < boxes.length; i += 1) {
    if (boxBlocksCapsule(boxes[i], x, z, radius, feet, head)) return boxes[i].name;
  }
  return '';
}

function boxContains(box, x, z, feet, head) {
  return box.min[0] < x && x < box.max[0]
    && box.min[2] < z && z < box.max[2]
    && box.max[1] > feet && box.min[1] < head;
}

// Move one axis at a time so a blocked axis still slides along the other one.
function resolveWalkMove(state, boxes, dx, dz, radius, feet, head) {
  let blocked = 0;
  let hit = '';
  if (dx) {
    const name = firstBlocker(boxes, state.x + dx, state.z, radius, feet, head);
    if (name) { blocked += 1; hit = name; } else state.x += dx;
  }
  if (dz) {
    const name = firstBlocker(boxes, state.x, state.z + dz, radius, feet, head);
    if (name) { blocked += 1; hit = name; } else state.z += dz;
  }
  return { blocked, hit };
}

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

// Dusk/night sky gradient for the walkthrough presets. The day preset keeps the
// original makeStageBackdrop() texture so the orbit showcase never changes.
function makePresetBackdrop(sky) {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');
  const grad = ctx.createLinearGradient(0, 0, 0, 256);
  grad.addColorStop(0, sky.top);
  grad.addColorStop(0.48, sky.mid);
  grad.addColorStop(0.72, sky.low);
  grad.addColorStop(1, sky.bottom);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 256, 256);
  const glow = ctx.createRadialGradient(190, 26, 0, 190, 26, 190);
  glow.addColorStop(0, sky.glow);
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
  const walkCollision = {
    url: '',
    radius: WALK.capsule.radius,
    height: WALK.capsule.height,
    available: false,
    source: '',
    boxes: [],
    blocked: 0,
    hit: '',
  };
  if (walkMode && walk && walk.collision && typeof walk.collision === 'object') {
    if (typeof walk.collision.url === 'string') walkCollision.url = walk.collision.url;
    if (Number(walk.collision.radius) > 0) walkCollision.radius = Number(walk.collision.radius);
    if (Number(walk.collision.height) > 0) walkCollision.height = Number(walk.collision.height);
  }
  const walkStart = walkMode && walk ? {
    eyeHeight: Number(walk.eyeHeight) || 1.6,
    groundY: Number(walk.groundY) || 0,
    spawn: Array.isArray(walk.spawn) ? [Number(walk.spawn[0]), Number(walk.spawn[1])] : [0, 0],
    home: Array.isArray(walk.home)
      ? [Number(walk.home[0]), Number(walk.home[1])]
      : (Array.isArray(walk.spawn) ? [Number(walk.spawn[0]), Number(walk.spawn[1])] : [0, 0]),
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

  // Lighting presets (ticket 03). Day reuses the exact original light values and
  // backdrop, so the orbit showcase is untouched; dusk/night are walk-only.
  const dayBackdrop = scene.background;
  let lightingPreset = 'day';
  const presetBackdrops = {};
  let model = null;
  const glowMaterials = [];
  const glowBase = new Map();

  function presetBackdrop(name) {
    if (!presetBackdrops[name]) {
      presetBackdrops[name] = makePresetBackdrop(LIGHT_PRESETS[name].sky);
    }
    return presetBackdrops[name];
  }

  // Cache every glass/lamp/window material once so night can add a warm window
  // glow without re-traversing the 644-part model on every preset switch.
  function collectGlowMaterials(root) {
    root.traverse((o) => {
      if (!o.isMesh || !o.material) return;
      const list = Array.isArray(o.material) ? o.material : [o.material];
      for (const mat of list) {
        if (!mat || !mat.emissive || glowMaterials.includes(mat)) continue;
        const name = String(mat.name || '').toLowerCase();
        if (!(name.includes('glass') || name.includes('window') || name.includes('lamp'))) continue;
        glowBase.set(mat, {
          emissive: mat.emissive.clone(),
          intensity: typeof mat.emissiveIntensity === 'number' ? mat.emissiveIntensity : 1,
        });
        glowMaterials.push(mat);
      }
    });
  }

  function applyNightGlow(amount) {
    for (const mat of glowMaterials) {
      const base = glowBase.get(mat);
      if (!mat.emissive || !base) continue;
      if (amount > 0) {
        mat.emissive.setRGB(1.0 * amount, 0.86 * amount, 0.6 * amount);
        mat.emissiveIntensity = base.intensity + amount * 1.6;
      } else {
        mat.emissive.copy(base.emissive);
        mat.emissiveIntensity = base.intensity;
      }
      mat.needsUpdate = true;
    }
  }

  function applyLighting(name) {
    const preset = LIGHT_PRESETS[name] ? name : 'day';
    const cfg = LIGHT_PRESETS[preset];
    lightingPreset = preset;
    hemi.color.setHex(cfg.hemi.sky);
    hemi.groundColor.setHex(cfg.hemi.ground);
    hemi.intensity = cfg.hemi.intensity;
    key.color.setHex(cfg.key.color);
    key.intensity = cfg.key.intensity;
    key.position.set(cfg.key.position[0], cfg.key.position[1], cfg.key.position[2]);
    fill.color.setHex(cfg.fill.color);
    fill.intensity = cfg.fill.intensity;
    fill.position.set(cfg.fill.position[0], cfg.fill.position[1], cfg.fill.position[2]);
    renderer.toneMappingExposure = cfg.exposure;
    scene.fog.color.setHex(cfg.fog.color);
    scene.fog.near = cfg.fog.near;
    scene.fog.far = cfg.fog.far;
    scene.background = preset === 'day' ? dayBackdrop : presetBackdrop(preset);
    applyNightGlow(cfg.glow);
    container.dataset.lightingPreset = preset;
    markShadowsDirty();
    requestRender();
    return preset;
  }

  function cycleLighting() {
    const index = LIGHTING_ORDER.indexOf(lightingPreset);
    return applyLighting(LIGHTING_ORDER[(index + 1) % LIGHTING_ORDER.length]);
  }

  function getLighting() {
    return {
      preset: lightingPreset,
      order: LIGHTING_ORDER.slice(),
      exposure: renderer.toneMappingExposure,
      glowMaterials: glowMaterials.length,
      presets: Object.fromEntries(LIGHTING_ORDER.map((key) => [key, {
        label: LIGHT_PRESETS[key].label,
        keyIntensity: LIGHT_PRESETS[key].key.intensity,
        hemiIntensity: LIGHT_PRESETS[key].hemi.intensity,
        exposure: LIGHT_PRESETS[key].exposure,
      }])),
    };
  }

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

  // --------------------------------------------------------------- walk mode
  // First-person walking, mouse/touch looking and capsule collision. Only the
  // walkthrough page takes this path; the showcase page keeps OrbitControls.
  const player = walkMode && walkStart ? {
    x: walkStart.spawn[0],
    z: walkStart.spawn[1],
    yaw: THREE.MathUtils.degToRad(walkStart.yawDeg),
    pitch: 0,
  } : null;
  const walkKeys = new Set();
  const walkSprintKeys = new Set();
  // Sprint (ticket 07): Shift on desktop, the joystick edge on touch. The
  // speed ramps over WALK.sprintRamp in both directions and never changes the
  // capsule or the per-axis collision resolution.
  const sprint = { dwell: 0, active: false, speed: WALK.speed };
  let walkSpeedNow = 0;
  const joystick = { active: false, pointerId: -1, x: 0, y: 0, originX: 0, originY: 0 };
  const look = { dragging: false, pointerId: -1, lastX: 0, lastY: 0, moved: false };
  const walkForward = new THREE.Vector3();
  const walkListeners = [];
  let pointerLocked = false;
  let lastFrameTime = 0;
  let walkSource = 'none';
  let walkInside = 0;
  let joystickBase = null;
  let joystickKnob = null;

  function onWalk(target, type, handler, options) {
    target.addEventListener(type, handler, options);
    walkListeners.push([target, type, handler, options]);
  }

  function applyWalkCamera() {
    if (!player) return;
    const feet = walkStart.groundY;
    camera.position.set(player.x, feet + walkStart.eyeHeight, player.z);
    const cosPitch = Math.cos(player.pitch);
    walkForward.set(
      Math.sin(player.yaw) * cosPitch,
      Math.sin(player.pitch),
      -Math.cos(player.yaw) * cosPitch,
    );
    camera.lookAt(
      camera.position.x + walkForward.x,
      camera.position.y + walkForward.y,
      camera.position.z + walkForward.z,
    );
  }

  function applyLook(dx, dy, sensitivity) {
    if (!player || (!dx && !dy)) return;
    player.yaw += dx * sensitivity;
    player.pitch = THREE.MathUtils.clamp(
      player.pitch - dy * sensitivity, -WALK.pitchLimit, WALK.pitchLimit,
    );
    if (player.yaw > Math.PI) player.yaw -= Math.PI * 2;
    if (player.yaw < -Math.PI) player.yaw += Math.PI * 2;
    applyWalkCamera();
    requestRender();
  }

  function updateJoystickKnob() {
    if (!joystickKnob) return;
    joystickKnob.style.transform = `translate(${(joystick.x * WALK.joystickRadius).toFixed(1)}px, ${(-joystick.y * WALK.joystickRadius).toFixed(1)}px)`;
  }

  function makeJoystick() {
    if (!player) return;
    joystickBase = document.createElement('div');
    joystickBase.className = 'walk-joystick';
    joystickBase.setAttribute('aria-hidden', 'true');
    joystickKnob = document.createElement('div');
    joystickKnob.className = 'walk-joystick-knob';
    joystickBase.appendChild(joystickKnob);
    container.appendChild(joystickBase);
  }

  function walkPoint(event) {
    const rect = container.getBoundingClientRect();
    return {
      x: event.clientX - rect.left,
      y: event.clientY - rect.top,
      width: rect.width,
      height: rect.height,
    };
  }

  function startJoystick(event, point) {
    joystick.active = true;
    joystick.pointerId = event.pointerId;
    joystick.x = 0;
    joystick.y = 0;
    joystick.originX = WALK.joystickMargin + WALK.joystickRadius;
    joystick.originY = point.height - WALK.joystickMargin - WALK.joystickRadius;
    if (joystickBase) joystickBase.classList.add('on');
    updateJoystickKnob();
    try { renderer.domElement.setPointerCapture(event.pointerId); } catch (err) { /* synthetic pointer */ }
    walkSource = 'joystick';
    event.preventDefault();
    requestRender();
  }

  function moveJoystick(event) {
    const point = walkPoint(event);
    const dx = point.x - joystick.originX;
    const dy = point.y - joystick.originY;
    const length = Math.hypot(dx, dy);
    if (!length) {
      joystick.x = 0;
      joystick.y = 0;
    } else {
      const clamped = Math.min(length, WALK.joystickRadius) / WALK.joystickRadius;
      joystick.x = (dx / length) * clamped;
      joystick.y = (-dy / length) * clamped;
    }
    updateJoystickKnob();
  }

  function endJoystick(event) {
    if (event) {
      try { renderer.domElement.releasePointerCapture(event.pointerId); } catch (err) { /* synthetic pointer */ }
    }
    joystick.active = false;
    joystick.pointerId = -1;
    joystick.x = 0;
    joystick.y = 0;
    if (joystickBase) joystickBase.classList.remove('on');
    updateJoystickKnob();
    requestRender();
  }

  function startLook(event) {
    look.dragging = true;
    look.pointerId = event.pointerId;
    look.lastX = event.clientX;
    look.lastY = event.clientY;
    look.moved = false;
    try { renderer.domElement.setPointerCapture(event.pointerId); } catch (err) { /* synthetic pointer */ }
    walkSource = event.pointerType === 'mouse' ? 'mouse-drag' : 'touch-drag';
  }

  function onWalkPointerDown(event) {
    if (!player) return;
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    const point = walkPoint(event);
    const touchLike = event.pointerType === 'touch' || event.pointerType === 'pen';
    const inJoystickZone = point.x < point.width * 0.5 && point.y > point.height * 0.35;
    if (touchLike && inJoystickZone) {
      startJoystick(event, point);
      return;
    }
    if (pointerLocked) return;
    startLook(event);
  }

  function onWalkPointerMove(event) {
    if (!player) return;
    if (pointerLocked && event.pointerType === 'mouse') {
      if (event.movementX || event.movementY) {
        walkSource = 'pointer-lock';
        applyLook(event.movementX, event.movementY, WALK.mouseLook);
      }
      return;
    }
    if (joystick.active && event.pointerId === joystick.pointerId) {
      moveJoystick(event);
      requestRender();
      return;
    }
    if (look.dragging && event.pointerId === look.pointerId) {
      const dx = event.clientX - look.lastX;
      const dy = event.clientY - look.lastY;
      look.lastX = event.clientX;
      look.lastY = event.clientY;
      if (dx || dy) look.moved = true;
      applyLook(dx, dy, event.pointerType === 'mouse' ? WALK.mouseLook : WALK.touchLook);
    }
  }

  function onWalkPointerUp(event) {
    if (joystick.active && event.pointerId === joystick.pointerId) endJoystick(event);
    if (look.dragging && event.pointerId === look.pointerId) {
      look.dragging = false;
      look.pointerId = -1;
      try { renderer.domElement.releasePointerCapture(event.pointerId); } catch (err) { /* synthetic pointer */ }
      requestRender();
    }
  }

  function onWalkClick() {
    if (!player || pointerLocked || look.moved) return;
    if (typeof renderer.domElement.requestPointerLock !== 'function') return;
    try {
      const result = renderer.domElement.requestPointerLock();
      if (result && typeof result.catch === 'function') result.catch(() => {});
    } catch (err) {
      // Pointer lock is optional: dragging still turns the view.
    }
  }

  function onPointerLockChange() {
    pointerLocked = document.pointerLockElement === renderer.domElement;
    container.dataset.walkPointerLock = pointerLocked ? 'locked' : 'free';
  }

  function onWalkKeyDown(event) {
    if (!player) return;
    const tag = event.target && event.target.tagName ? String(event.target.tagName).toLowerCase() : '';
    if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
    if (event.code === 'KeyR' && !event.ctrlKey && !event.metaKey) {
      event.preventDefault();
      resetWalk();
      return;
    }
    if (event.code === 'ShiftLeft' || event.code === 'ShiftRight') {
      walkSprintKeys.add(event.code);
      requestRender();
      return;
    }
    if (!WALK_KEYS[event.code]) return;
    event.preventDefault();
    if (walkKeys.has(event.code)) return;
    walkKeys.add(event.code);
    walkSource = 'keyboard';
    requestRender();
  }

  function onWalkKeyUp(event) {
    if (walkSprintKeys.delete(event.code)) requestRender();
    if (walkKeys.delete(event.code)) requestRender();
  }

  function clearWalkInput() {
    const hadInput = walkKeys.size > 0 || walkSprintKeys.size > 0
      || joystick.active || look.dragging;
    walkKeys.clear();
    walkSprintKeys.clear();
    sprint.dwell = 0;
    sprint.active = false;
    sprint.speed = WALK.speed;
    if (joystick.active) endJoystick(null);
    look.dragging = false;
    if (hadInput) requestRender();
  }

  function updateWalk(now) {
    if (!player) return;
    const dt = lastFrameTime ? Math.min(Math.max((now - lastFrameTime) / 1000, 0), 0.05) : 0;
    lastFrameTime = now;
    let forward = 0;
    let strafe = 0;
    walkKeys.forEach((code) => {
      const axis = WALK_KEYS[code];
      if (!axis) return;
      strafe += axis[0];
      forward += axis[1];
    });
    if (joystick.active) {
      strafe += joystick.x;
      forward += joystick.y;
    }
    const magnitude = Math.hypot(strafe, forward);
    if (magnitude > 1) {
      strafe /= magnitude;
      forward /= magnitude;
    }
    // Sprint state (ticket 07): Shift on desktop, the joystick edge on touch.
    // Standing still clears it, so a sprint never survives a release.
    const joystickMagnitude = joystick.active ? Math.hypot(joystick.x, joystick.y) : 0;
    const moving = magnitude > 0.001;
    if (!moving) {
      sprint.dwell = 0;
      sprint.active = false;
    } else if (walkSprintKeys.size > 0) {
      sprint.dwell = 0;
      sprint.active = true;
    } else if (joystick.active && joystickMagnitude >= WALK.sprintEngage) {
      sprint.dwell += dt;
      if (sprint.dwell >= WALK.sprintDwell) sprint.active = true;
    } else {
      sprint.dwell = 0;
      if (!joystick.active || joystickMagnitude < WALK.sprintRelease) sprint.active = false;
    }
    const targetSpeed = sprint.active ? WALK.runSpeed : WALK.speed;
    const maxRampStep = ((WALK.runSpeed - WALK.speed) / WALK.sprintRamp) * dt;
    sprint.speed += THREE.MathUtils.clamp(targetSpeed - sprint.speed, -maxRampStep, maxRampStep);
    walkSpeedNow = moving ? sprint.speed : 0;
    if (dt > 0 && moving) {
      const sin = Math.sin(player.yaw);
      const cos = Math.cos(player.yaw);
      const step = sprint.speed * dt;
      const feet = walkStart.groundY;
      const head = feet + walkCollision.height;
      const result = resolveWalkMove(
        player,
        walkCollision.boxes,
        (sin * forward + cos * strafe) * step,
        (-cos * forward + sin * strafe) * step,
        walkCollision.radius,
        feet,
        head,
      );
      if (result.blocked) {
        walkCollision.blocked += result.blocked;
        walkCollision.hit = result.hit;
      }
    }
    applyWalkCamera();
    let inside = 0;
    for (let i = 0; i < walkCollision.boxes.length; i += 1) {
      if (boxContains(
        walkCollision.boxes[i], player.x, player.z,
        walkStart.groundY, walkStart.groundY + walkCollision.height,
      )) inside += 1;
    }
    walkInside = inside;
    if (magnitude > 0.001 || look.dragging) requestRender();
  }

  function applyCollision(doc) {
    const list = doc && Array.isArray(doc.boxes) ? doc.boxes : [];
    const boxes = [];
    for (const item of list) {
      if (!item || !Array.isArray(item.min) || !Array.isArray(item.max)) continue;
      if (item.min.length !== 3 || item.max.length !== 3) continue;
      const min = item.min.map(Number);
      const max = item.max.map(Number);
      if (!min.concat(max).every((value) => Number.isFinite(value))) continue;
      boxes.push({ name: String(item.name || ''), min, max });
    }
    walkCollision.boxes = boxes;
    walkCollision.available = boxes.length > 0;
    walkCollision.source = doc && typeof doc.source === 'string' ? doc.source : '';
    if (doc && doc.capsule) {
      if (Number(doc.capsule.radius) > 0) walkCollision.radius = Number(doc.capsule.radius);
      if (Number(doc.capsule.height) > 0) walkCollision.height = Number(doc.capsule.height);
    }
    container.dataset.walkCollision = String(boxes.length);
    requestRender();
  }

  // Shared XHR reader for the walkthrough page's local siblings. file:// pages
  // cannot use fetch(), so the collision manifest (text) and the compressed GLB
  // (bytes) are both read with XHR, which a browser may allow for local files.
  function readLocal(url, { responseType, onLoad, onEmpty, onError }) {
    if (!url) return;
    const xhr = new XMLHttpRequest();
    xhr.open('GET', url, true);
    xhr.responseType = responseType;
    xhr.onload = () => {
      if (!xhr.response) {
        if (onEmpty) onEmpty(xhr.status);
        return;
      }
      onLoad(xhr.response);
    };
    xhr.onerror = () => {
      if (onError) onError(xhr.status);
    };
    xhr.send();
  }

  function loadCollision(url) {
    readLocal(url, {
      responseType: 'text',
      onLoad: (text) => {
        try {
          applyCollision(JSON.parse(text));
        } catch (err) {
          if (window.console) console.warn(err);
        }
      },
      onEmpty: () => {
        if (window.console) console.warn(`collision manifest ${url} is empty`);
      },
      onError: () => {
        if (window.console) console.warn(`cannot read ${url}`);
      },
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
    model = gltf.scene;
    model.traverse((o) => {
      if (o.isMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
        if (o.material) o.material.envMapIntensity = 0.7;
      }
    });
    scene.add(model);
    collectGlowMaterials(model);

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
    if (walkMode) applyLighting('day');
    markShadowsDirty();
    requestRender();
    if (onReady) onReady();
  }

  // GLB parse/read failures must never be silent. Walk mode surfaces the error
  // (console warning + load-error state + the same .viewer-notice the
  // context-loss path uses); orbit mode keeps its exact previous behaviour
  // (only the onError callback), so the showcase is unchanged.
  function loadFailed(err) {
    if (walkMode) {
      const message = String((err && err.message) || err || 'unknown error');
      if (window.console) console.warn(`GLB load failed: ${message}`);
      container.dataset.loadError = 'true';
      container.dataset.loadErrorMessage = message;
      noticeText.textContent = `3D 模型载入失败：${message}`;
      notice.hidden = false;
    }
    if (onError) onError(err);
  }

  // The walkthrough page reads the shared compressed GLB from its own
  // directory. fetch() refuses file:// URLs outright, so read the bytes with
  // XHR (which a browser may allow for local files) and parse them with the
  // same Meshopt decoder path the embedded showcase page uses.
  function loadGlbFromUrl(url, onLoad) {
    readLocal(url, {
      responseType: 'arraybuffer',
      onLoad: (bytes) => {
        loader.parse(bytes, '', onLoad, loadFailed);
      },
      onEmpty: (status) => {
        loadFailed(new Error(`empty response for ${url} (status ${status})`));
      },
      onError: () => {
        loadFailed(new Error(`cannot read ${url}; a file:// page needs a browser that allows local file access`));
      },
    });
  }

  if (glbUrl) {
    loadGlbFromUrl(glbUrl, applyModel);
  } else {
    const bin = atob(glbBase64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i += 1) bytes[i] = bin.charCodeAt(i);
    loader.parse(bytes.buffer, '', applyModel, loadFailed);
  }

  if (walkMode) {
    loadCollision(walkCollision.url);
    makeJoystick();
    renderer.domElement.style.touchAction = 'none';
    onWalk(renderer.domElement, 'pointerdown', onWalkPointerDown);
    onWalk(renderer.domElement, 'click', onWalkClick);
    onWalk(window, 'pointermove', onWalkPointerMove);
    onWalk(window, 'pointerup', onWalkPointerUp);
    onWalk(window, 'pointercancel', onWalkPointerUp);
    onWalk(window, 'keydown', onWalkKeyDown);
    onWalk(window, 'keyup', onWalkKeyUp);
    onWalk(window, 'blur', clearWalkInput);
    onWalk(document, 'pointerlockchange', onPointerLockChange);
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
  // axis. Walking, looking and collision live in the walk block above.
  function applyWalkStart() {
    if (!walkStart || !player) return;
    player.x = walkStart.spawn[0];
    player.z = walkStart.spawn[1];
    player.yaw = THREE.MathUtils.degToRad(walkStart.yawDeg);
    player.pitch = 0;
    lastFrameTime = 0;
    applyWalkCamera();
    requestRender();
  }

  function resetWalk() {
    if (!walkStart || !player) return;
    player.x = walkStart.home[0];
    player.z = walkStart.home[1];
    player.yaw = THREE.MathUtils.degToRad(walkStart.yawDeg);
    player.pitch = 0;
    walkKeys.clear();
    walkSprintKeys.clear();
    sprint.dwell = 0;
    sprint.active = false;
    sprint.speed = WALK.speed;
    walkSpeedNow = 0;
    walkCollision.blocked = 0;
    walkCollision.hit = '';
    lastFrameTime = 0;
    applyWalkCamera();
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

  function frame(now) {
    raf = 0;
    if (disposed || contextLost) return;
    const hadPendingRender = needsRender;
    needsRender = false;
    if (controls) controls.update();
    if (walkMode) updateWalk(now);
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
      if (walkMode) applyWalkCamera();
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
    if (walkMode) resetWalk();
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
        home: walkStart.home.slice(),
        yawDeg: walkStart.yawDeg,
        headingDeg: player ? Number(THREE.MathUtils.radToDeg(player.yaw).toFixed(2)) : 0,
        pitchDeg: player ? Number(THREE.MathUtils.radToDeg(player.pitch).toFixed(2)) : 0,
        position: player
          ? [Number(player.x.toFixed(3)), Number(player.z.toFixed(3))]
          : null,
        speed: WALK.speed,
        runSpeed: WALK.runSpeed,
        currentSpeed: Number(walkSpeedNow.toFixed(2)),
        sprinting: sprint.active,
        collision: {
          available: walkCollision.available,
          source: walkCollision.source,
          url: walkCollision.url,
          boxes: walkCollision.boxes.length,
          radius: walkCollision.radius,
          height: walkCollision.height,
          blocked: walkCollision.blocked,
          hit: walkCollision.hit,
          inside: walkInside,
        },
        input: {
          keys: Array.from(walkKeys),
          joystick: {
            active: joystick.active,
            x: Number(joystick.x.toFixed(3)),
            y: Number(joystick.y.toFixed(3)),
          },
          pointerLocked,
          dragging: look.dragging,
          source: walkSource,
        },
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
      lighting: getLighting(),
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
    resetWalk,
    setHotspotsVisible,
    refreshShadows,
    setLightingPreset: applyLighting,
    cycleLighting,
    getLighting,
    getRuntimeStats,
    dispose() {
      disposed = true;
      if (raf) cancelAnimationFrame(raf);
      clearTimeout(restoreTimer);
      ro.disconnect();
      for (const [target, type, handler, options] of walkListeners) {
        target.removeEventListener(type, handler, options);
      }
      walkListeners.length = 0;
      if (joystickBase) {
        joystickBase.remove();
        joystickBase = null;
        joystickKnob = null;
      }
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
