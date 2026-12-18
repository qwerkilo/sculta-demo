/**
 * PoC scene definition: the whole gzwpc campus as ONE virtualized mesh asset.
 *
 * This file is copied into the vendored `ericflo/webgpu-virtual-mesh` checkout
 * at `src/world/campus-scene.ts` by `scripts/prepare-vendor.ps1`, and registered
 * with the demo by the same script. It is the only world in the PoC's static
 * pack, so the upstream demo UI lists exactly one entry: "campus".
 *
 * Deliberate PoC simplifications (see ../../../README.md):
 *  - one asset, one instance: `campus.vgm` already contains every glTF instance
 *    baked into world space by `scripts/glb-to-obj.py`.
 *  - `hasUvs: false`: the OBJ conversion drops UVs, so the engine's triplanar
 *    path shades with the three flat PBR maps from `scripts/make-textures.py`.
 *  - no `shaderHooks`: the engine's built-in neutral PBR + Rayleigh sky is used,
 *    which keeps the comparison honest against the delivered three.js page.
 *  - no transparency, no skinning: upstream supports neither (NORTH_STAR.md).
 */
import type {
  SceneCameraBookmark,
  SceneTourKeyframe,
  Vec3,
  VirtualMeshAssetSpec,
  VirtualMeshInstanceSpec,
  VirtualMeshSceneDefinition,
} from '../engine/index.ts';

/** Afternoon sun from the south-west: an *approximate* match to the showcase
 *  page's default light side, not a parity claim (AGENTS.md forbids asserting
 *  light-position parity between the two renderers). The bench's PoC canvas is
 *  1.87x the showcase stage's pixels; that asymmetry is recorded in the
 *  evidence JSON rather than normalised away. */
export const CAMPUS_SUN_DIR: Vec3 = (() => {
  const x = 0.42;
  const y = 0.78;
  const z = -0.46;
  const l = Math.hypot(x, y, z);
  return [x / l, y / l, z / l] as Vec3;
})();

const CAMPUS_TOUR_KEYFRAMES: SceneTourKeyframe[] = [
  { t: 0.0, eye: [190.0, 165.0, 300.0], target: [0.0, 4.0, -10.0], fov: 42 },
  { t: 8.0, eye: [40.0, 60.0, 250.0], target: [10.0, 4.0, 40.0], fov: 46 },
  { t: 16.0, eye: [-30.0, 24.0, 120.0], target: [-60.0, 4.0, 20.0], fov: 48 },
  { t: 24.0, eye: [190.0, 165.0, 300.0], target: [0.0, 4.0, -10.0], fov: 42 },
];

export function buildCampusScene(): VirtualMeshSceneDefinition {
  const assets: VirtualMeshAssetSpec[] = [
    {
      id: 'campus',
      diffUrl: '/assets/campus_diff.jpg',
      norUrl: '/assets/campus_nor.jpg',
      armUrl: '/assets/campus_arm.jpg',
      hasUvs: false,
      // 643,550 source triangles: 64 MB comfortably holds the DAG at 1440x900.
      poolBudgetMB: 64,
      albedoTint: [0.86, 0.86, 0.88],
      roughnessScale: 1.0,
      triScale: 1.0,
      materialClass: 0,
    },
  ];

  const instances: VirtualMeshInstanceSpec[] = [
    { assetId: 'campus', pos: [0, 0, 0], rot: [0, 0, 0], scale: [1, 1, 1] },
  ];

  const bookmarks: SceneCameraBookmark[] = [
    {
      id: 'campus_aerial',
      label: '1 · Campus aerial',
      eye: [190.0, 165.0, 300.0],
      target: [0.0, 4.0, -10.0],
      fovYDeg: 42,
    },
    {
      id: 'campus_gate',
      label: '2 · North gate approach',
      eye: [0.0, 6.0, 250.0],
      target: [0.0, 6.0, 180.0],
      fovYDeg: 50,
    },
    {
      id: 'campus_quad',
      label: '3 · Plaza & teaching bars',
      eye: [0.0, 40.0, 120.0],
      target: [-40.0, 2.0, 20.0],
      fovYDeg: 46,
    },
  ];

  return {
    id: 'campus',
    title: 'gzwpc campus — WebGPU virtual mesh PoC',
    badgeTitle: 'GZWPC CAMPUS PoC',
    vis0Label: '1 · Campus',
    subtitle:
      'Whole gzwpc campus (643,550 tris, 2,309 named glTF nodes) converted to one .vgm and streamed over HTTP Range · independent PoC, not the delivered page',
    floorY: -4.05,
    floorDiffUrl: '/assets/campus_diff.jpg',
    floorNorUrl: '/assets/campus_nor.jpg',
    sunDir: CAMPUS_SUN_DIR,
    volumetric: {
      beamColor: [0.92, 0.96, 1.02],
      strength: 0.0,
      maxRayDist: 120.0,
    },
    computeShadowBounds: (eye, target) => ({
      // The campus is 300 x 480 m, so the shadow box has to be much larger than
      // the upstream worlds' default camera-centred box.
      halfExtent: 190.0,
      depthRange: 900.0,
      focus: [target[0] * 0.5 + eye[0] * 0.5, 4.0, target[2] * 0.5 + eye[2] * 0.5],
    }),
    assets,
    instances,
    bookmarks,
    tourKeyframes: CAMPUS_TOUR_KEYFRAMES,
  };
}
