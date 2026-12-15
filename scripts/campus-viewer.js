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

function init({ container, glbBase64, onSelect, onReady, onError }) {
  const width = () => container.clientWidth || 1;
  const height = () => container.clientHeight || 1;

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(width(), height());
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.domElement.style.display = 'block';
  renderer.domElement.style.width = '100%';
  renderer.domElement.style.height = '100%';
  container.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = makeStageBackdrop();
  scene.fog = new THREE.Fog(0xf0e6d6, 800, 2800);
  const camera = new THREE.PerspectiveCamera(35, width() / height(), 1, 6000);

  const hemi = new THREE.HemisphereLight(0xe7eff7, 0x8a7458, 1.12);
  hemi.name = 'lighting-hemisphere';
  scene.add(hemi);

  const key = new THREE.DirectionalLight(0xfff1d6, 2.65);
  key.name = 'lighting-key';
  key.position.set(280, 520, -240);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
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

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.rotateSpeed = 0.55;
  controls.zoomSpeed = 0.8;
  controls.panSpeed = 0.6;
  controls.minDistance = 120;
  controls.maxDistance = 1800;
  controls.minPolarAngle = 0.12;
  controls.maxPolarAngle = Math.PI * 0.485;
  controls.screenSpacePanning = false;
  controls.addEventListener('start', () => { interacted = true; });

  const layer = document.createElement('div');
  layer.className = 'hotspot-layer';
  container.appendChild(layer);

  const buttons = HOTSPOTS.map((h) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'hotspot';
    b.dataset.landmark = h.key;
    b.dataset.name = h.label;
    b.setAttribute('aria-label', h.label);
    b.textContent = String(HOTSPOTS.indexOf(h) + 1);
    b.addEventListener('click', (e) => {
      e.stopPropagation();
      if (onSelect) onSelect(h.key);
    });
    layer.appendChild(b);
    return { h, b, v: new THREE.Vector3(...h.pos) };
  });

  let homePos = null;
  let homeTarget = null;
  let ready = false;
  let hotspotsVisible = true;
  let interacted = false;
  let modelBox = null;
  const HOME_ELEVATION = THREE.MathUtils.degToRad(38);
  const HOME_MARGIN = 1.10;

  const loader = new GLTFLoader();
  // The page embeds a Meshopt-compressed GLB; the decoder (with its wasm
  // inlined) ships in this bundle, so file:// works without CDN fetches.
  loader.setMeshoptDecoder(MeshoptDecoder);
  const bin = atob(glbBase64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i += 1) bytes[i] = bin.charCodeAt(i);

  loader.parse(bytes.buffer, '', (gltf) => {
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
    applyHome();

    ready = true;
    if (onReady) onReady();
  }, (err) => {
    if (onError) onError(err);
  });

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

  let raf = 0;
  function tick() {
    raf = requestAnimationFrame(tick);
    controls.update();
    renderer.render(scene, camera);
    project();
  }
  tick();

  const ro = new ResizeObserver(() => {
    const w = width();
    const h = height();
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
    if (ready && !interacted) applyHome();
  });
  ro.observe(container);

  function resetView() {
    if (!ready) return;
    interacted = false;
    applyHome();
  }

  function setHotspotsVisible(v) {
    hotspotsVisible = !!v;
    if (!hotspotsVisible) buttons.forEach(({ b }) => { b.style.display = 'none'; });
  }

  return { resetView, setHotspotsVisible, dispose() { cancelAnimationFrame(raf); ro.disconnect(); renderer.dispose(); } };
}

export { init };
