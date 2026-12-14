import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

const HOTSPOTS = [
  { key: 'gate', label: '北门', pos: [-20, 2.5, -140] },
  { key: 'plaza', label: '扇形广场', pos: [0, 0.8, -116] },
  { key: 'library', label: '图书馆', pos: [82, 10, -86] },
  { key: 'teaching', label: '教学楼群', pos: [-42, 10, -8] },
  { key: 'dorms', label: '宿舍群', pos: [155, 12, -30] },
  { key: 'gym', label: '体育馆 / 泳池', pos: [25, 9, 95] },
  { key: 'track', label: '操场', pos: [-125, 0.6, 95] }
];

function init({ container, glbBase64, onSelect, onReady, onError }) {
  const width = () => container.clientWidth || 1;
  const height = () => container.clientHeight || 1;

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(width(), height());
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.domElement.style.display = 'block';
  renderer.domElement.style.width = '100%';
  renderer.domElement.style.height = '100%';
  container.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(35, width() / height(), 1, 6000);

  const hemi = new THREE.HemisphereLight(0xfff6e6, 0x7d6a54, 1.35);
  scene.add(hemi);

  const key = new THREE.DirectionalLight(0xfff0d2, 2.5);
  key.position.set(260, 420, -180);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.camera.left = -320;
  key.shadow.camera.right = 320;
  key.shadow.camera.top = 320;
  key.shadow.camera.bottom = -320;
  key.shadow.camera.near = 1;
  key.shadow.camera.far = 1200;
  key.shadow.bias = -0.0004;
  key.shadow.normalBias = 0.03;
  scene.add(key);

  const fill = new THREE.DirectionalLight(0xdfe8ee, 0.55);
  fill.position.set(-300, 220, 260);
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
    const maxDim = Math.max(size.x, size.z, size.y * 2.4);
    const vFov = (camera.fov * Math.PI) / 180;
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * Math.max(camera.aspect, 0.01));
    // Fit both axes: a narrow phone stage crops a distance chosen only from
    // vertical FOV, so widen the default view until the campus width fits.
    const fitHeight = maxDim / (2 * Math.tan(vFov / 2)) * 1.12;
    const fitWidth = Math.max(size.x, size.z) / (2 * Math.tan(hFov / 2)) * 1.16;
    const dist = Math.max(fitHeight, fitWidth);

    homeTarget = new THREE.Vector3(center.x, center.y * 0.45, center.z);
    homePos = new THREE.Vector3(center.x, center.y + dist * 0.42, center.z - dist * 0.9);
    camera.position.copy(homePos);
    controls.target.copy(homeTarget);
    controls.update();

    ready = true;
    if (onReady) onReady();
  }, (err) => {
    if (onError) onError(err);
  });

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
  });
  ro.observe(container);

  function resetView() {
    if (!ready) return;
    camera.position.copy(homePos);
    controls.target.copy(homeTarget);
    controls.update();
  }

  function setHotspotsVisible(v) {
    hotspotsVisible = !!v;
    if (!hotspotsVisible) buttons.forEach(({ b }) => { b.style.display = 'none'; });
  }

  return { resetView, setHotspotsVisible, dispose() { cancelAnimationFrame(raf); ro.disconnect(); renderer.dispose(); } };
}

export { init };
