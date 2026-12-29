#!/usr/bin/env python3
"""One-command acceptance verification for the campus showcase.

Runs two independent seams:

  model  sculta lint + strict scene evaluation (Rust/WASM engine via the
         official CLI or MCP), GLB export and parsing, landmark named-part
         contract, layout/orientation/gate guards, bounding box, top/iso
         renders and gate/library close-up renders.
  page   rebuild the single-file page from current sources, then drive it
         through headless Chromium over file:// (Playwright): page errors,
         hotspot/gallery counts, interactions, external requests, size.

All generated files go to .verify/ (gitignored); tracked artifacts are never
written. Exit code is non-zero if any check fails.

Usage:
  python3 scripts/verify.py                 # full model + page verification
  python3 scripts/verify.py --skip-model    # page seam only
  python3 scripts/verify.py --page FILE     # page seam against an existing page
"""
from __future__ import annotations

import argparse
import ast
import base64
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from glb_json import GlbFormatError, read_glb, read_glb_json
from engine_pin import SCULTA, SCULTA_VERSION
from plan_readings import (COURTS_PX, FRAME_PX, PLAN_NORTH_UP, TRACK_PX,
                           TRACK_TO_WALL_PX, WALLS, plan_compare_out_size)
from acceptance_contracts import (
    SHOWCASE_CONTRACT,
    WALK_CONTRACT,
    ShowcaseContractError,
    WalkContractError,
    absolute_path_problems,
    contract_checks,
    contract_group,
    contract_required_checks,
    contract_screenshots,
    contract_thresholds,
    duplicate_check_problems,
    is_number,
    load_showcase_contract,
    load_walk_contract,
    report_check_problems,
    required_meta_int,
    showcase_contract_for_seams,
    zero_times,
)

ROOT = Path(__file__).resolve().parent.parent
VERIFY = ROOT / ".verify"
LOGS = VERIFY / "logs"
BUILD_SCRIPT = ROOT / "scripts" / "build-showcase.py"
PAGE_SCRIPT = ROOT / "scripts" / "verify-page.js"
META = ROOT / "scripts" / "showcase-meta.json"
COMPRESSED_GLB = ROOT / "gzwpc.compressed.glb"
WALK_GLB = ROOT / "gzwpc-walk.compressed.glb"
BAKE_DIR = ROOT / "assets" / "bake"
BAKE_MANIFEST = BAKE_DIR / "bake-manifest.json"
PLAN_COMPARE_OUT = ROOT / "docs" / "plan-batch1-compare.jpg"
VIEWER_SOURCE = ROOT / "scripts" / "campus-viewer.js"
VIEWER_BUNDLE = ROOT / "assets" / "campus-viewer.bundle.js"
PREPARE_IMAGES = ROOT / "scripts" / "prepare-images.py"
TEMPLATE_SOURCE = ROOT / "scripts" / "showcase-template.html"
WALKTHROUGH = ROOT / "walkthrough.html"
WALKTHROUGH_TEMPLATE = ROOT / "scripts" / "walkthrough-template.html"
WALKTHROUGH_BUILD = ROOT / "scripts" / "build-walkthrough.py"
WALKTHROUGH_SMOKE = ROOT / "scripts" / "verify-walkthrough.js"
WALKTHROUGH_COLLISION = ROOT / "walkthrough-collision.json"
COLLISION_BUILD = ROOT / "scripts" / "build-collision-manifest.py"
WALKTHROUGH_ENTRY = "进入第一人称漫游"
WALKTHROUGH_RETURN = "返回展示页"
# Ticket 02 collision contract: a build-time AABB manifest derived from named
# GLB volumes only. The capsule the walkthrough page uses to resolve it is
# carried by the manifest itself (single source, written by
# scripts/build-collision-manifest.py); verify.py reads it from there rather
# than duplicating the metres as a literal.
COLLISION_KINDS = ("building", "wall", "canopy")
COLLISION_MIN_BOXES = {"building": 20, "wall": 8, "canopy": 190}
COLLISION_BOX_TOLERANCE = 0.0011
COLLISION_DETAIL_NAMES = re.compile(
    r"^(road_|plaza_|parking|park_|court\d|pool_|track|car|person_|bench|"
    r"road_lamp|plaza_bollard|land_)"
)
BROWSER_EVIDENCE = ROOT / "docs" / "browser-evidence"
BROWSER_REPORT = BROWSER_EVIDENCE / "report.json"
WALK_BROWSER_REPORT = BROWSER_EVIDENCE / "walkthrough-report.json"
# The walkthrough/showcase contracts and the portable-report predicates live in
# scripts/acceptance_contracts.py (unit-tested by test_acceptance_contracts.py).
# Both JS runners and verify.py load the same JSON contracts; never duplicate
# those lists here.
GALLERY_DIR = ROOT / "assets" / "gallery"
GALLERY_STEMS = ("overview", "top", "gate", "library", "teach")
GALLERY_PAPER = (250, 249, 246)
GALLERY_PAPER_TOLERANCE = 10
PINNED_FONT = ROOT / "scripts" / "fonts" / "DroidSansFallbackFull-subset.ttf"
PINNED_FONT_SHA256 = "96e8f5d185ea6815181781473ea01164fcba48a367b7fc6673f74419d86956d2"
# Official sculta entry point (scripts/engine_pin.py is the single source): the
# Node CLI is only the launcher for the pinned sculta-3d engine, and the
# `sculta` MCP in opencode.json is NOT equivalent to it.  This harness never
# reimplements or parses the DSL.
MAX_PAGE_BYTES = 10 * 1024 * 1024
# Meshopt wasm is embedded as a base64 string inside the viewer bundle; the
# prefix is stable across meshoptimizer builds and proves the decoder shipped.
MESHOPT_WASM_MARKER = "b9H79Tebbbe"
REQUIRED_COMPRESSION = {"EXT_meshopt_compression", "KHR_mesh_quantization"}

# Texture seam contracts: counts come from the final canonical GLBs and are
# asserted against freshly textured staged exports in verify_model/check_closeup.
SIGN_MATERIAL_NAMES = (
    "sign_gate_cn", "sign_gym_cn", "sign_library_vertical",
    "sign_zong_left_cn", "sign_zong_right_cn", "sign_innov_cn",
    # Real-photo ticket 03 (photo 06): the east wing's slogan sign.
    "sign_zong_slogan_cn",
)
SIGN_ASSETS_DIR = ROOT / "assets" / "signs"
MAIN_TEXTURE_CONTRACT = {
    "textures": 15,
    "tile_textures": 8,
    "sign_textures": 7,
    "uv_primitives": 334,
}
CLOSEUP_TEXTURE_CONTRACT = {
    "gate": {"textures": 10, "sign_textures": 3, "uv_primitives": 52},
    "library": {"textures": 7, "sign_textures": 1, "uv_primitives": 41},
    "teach-closeup": {"textures": 6, "sign_textures": 0, "uv_primitives": 45},
}

# Ticket 04 page contract: each hotspot anchor in the viewer's three.js frame
# (x east, y up, z = -north) must land on its zone, named here by the GLB part
# that defines it.  The coordinates themselves live only in the viewer source;
# the page harness separately proves the shipped bundle renders the same seven
# keys/labels in legend order.
HOTSPOT_ZONES = {
    "gate": ("gate_wall",),
    "plaza": ("plaza_fan",),
    "library": ("library",),
    "teaching": ("teach_2",),
    "dorms": tuple(f"dorm_body_{i}" for i in range(8)),
    "gym": ("gym",),
    "track": ("track",),
}

# Canonical artifacts: verification must leave every one of these untouched.
CANONICAL_FILES = [
    "gzwpc.sculta",
    "gzwpc.glb",
    "gzwpc.compressed.glb",
    "gzwpc-iso.png",
    "gzwpc-top.png",
    "gzwpc-quad.png",
    "gzwpc.svg",
    "gzwpc-showcase.html",
    "index.html",
    ".nojekyll",
    "assets/campus-viewer.bundle.js",
    "assets/gallery/overview.webp",
    "assets/gallery/top.webp",
    "assets/gallery/gate.webp",
    "assets/gallery/library.webp",
    "assets/gallery/teach.webp",
    "gate.sculta",
    "gate.glb",
    "gate.png",
    "library.sculta",
    "library.glb",
    "library.png",
    "teach-closeup.sculta",
    "teach-closeup.glb",
    "teach-closeup.png",
    "teach-closeup-top.png",
    "scripts/showcase-meta.json",
]

# Named parts that the main campus scene must keep exposing. These are the
# landmark/content contract from the spec, not internal construction details.
MAIN_REQUIRED_PARTS = [
    # north gate ensemble
    "gate_wall", "gate_wall_cap", "gate_wall_seam", "gate_zh", "gate_en",
    "gatehouse_l", "gatehouse_r", "tower_base", "tower_cap",
    "tower_bar_1", "tower_bar_2", "tower_bar_3", "tower_bar_4",
    "gate_hedge", "gate_flower",
    # ticket 01 re-layout: north-east side gate + boundary walls
    "side_gate_pier_w", "side_gate_pier_e", "side_gate_beam", "side_gate_cap",
    "north_wall_w", "north_wall_e", "south_wall",
    # fan plaza + curved comprehensive building / round hall
    "plaza_fan", "plaza_ring", "hall_body", "hall_glass", "hall_roof", "hall_door",
    "zong_glass", "zong_badge", "zong_lobby", "zong_band_0", "zong_fin_0",
    # real-photo ticket 03: entrance complex east wing + slogan overhang
    "zong_east_wing", "zong_east_wing_overhang", "zong_slogan_banner",
    # library
    "library", "library_spandrel", "library_glass",
    "library_mullion", "library_orange", "library_roof", "library_sign",
    "library_sign_wall", "library_door", "library_canopy", "library_planter",
    "library_trellis_post", "library_trellis_beam", "library_trellis_beam2",
    "library_trellis_cross", "library_roof_tower", "library_roof_tower_beam",
    "library_roof_tower_cap",
    # library A-detail kit (ticket 01)
    "library_canopy_glass", "library_steps", "library_pergola_cap",
    "library_pergola_brace", "library_pergola_slat", "library_roof_railing",
    "library_roof_ac", "library_slot_transom",
    # round hall A-detail kit (ticket 01)
    "hall_upper", "hall_colonnade", "hall_belt_maroon", "hall_belt_blue",
    "hall_ribbon", "hall_cornice", "hall_dome", "hall_dome_ribs", "hall_finial",
    "hall_canopy", "hall_canopy_glass", "hall_steps",
    # teaching cluster
    "teach_1", "teach_2", "teach_3",
    # teaching/report-hall west zone (ticket 03)
    "teach_1_pergola", "teach_2_pergola",
    "teach_1_stair", "teach_2_stair", "teach_3_stair",
    "hall_report", "hall_report_band", "hall_report_roof",
    "hall_report_glass", "step_1", "step_2", "step_3",
    "step_1_roof", "step_2_roof", "step_3_roof",
    # art + shixun west zone (ticket 03)
    "art_windows", "art_windows_s", "art_end_white",
    "shixun_end_w", "shixun_end_e", "shixun_court_louvers",
    "shixun_court_lawn", "shixun_bridge", "shixun_bridge_col",
    "shixun_louver_back", "shixun_court_louver_back",
    "shixun_court_louver_mullion", "shixun_brick_corner",
    # west gate + parking (ticket 03)
    "west_wall_n", "west_wall_s", "west_drive", "parking", "park_lines",
    "park_hedge",
    # eight dorm bodies and roofs
    *[f"dorm_body_{i}" for i in range(8)],
    *[f"dorm_roof_{i}" for i in range(8)],
    # dorm roof equipment + courtyards (ticket 04)
    "dorm_ac_0", "dorm_ac_15",
    "tank_0", "tank_7",
    "dorm_arch_0", "dorm_arch_11",
    "bar_arch_0", "bar_arch_1", "bar_arch_2",
    "dorm_court_tree_0", "dorm_court_tree_8",
    "dorm_court_hedge_0", "dorm_court_hedge_2",
    # canteens (ticket 04): entrance + roof kit
    "canteen_canopy", "canteen_canopy_post", "canteen_door",
    "canteen_roof_ac",
    # east gate + walls + drive (ticket 04)
    "east_drive", "east_wall_n", "east_wall_s",
    # sports (ticket 05): gym vault roof, eave truss, glass curtain walls,
    # red NW corner volume, pool lanes, six track lanes + goals + stand canopy,
    # third court + lines + fitness equipment, and the long low clinic.
    "gym", "gym_base", "gym_roof", "gym_glass", "gym_ribs",
    "gym_glass_w", "gym_ribs_w",
    "gym_fascia_n", "gym_fascia_s", "gym_eave_truss", "gym_truss_top",
    "gym_truss_top_east",
    "gym_red_volume", "gym_red_win", "gym_red_louver",
    "gym_steps", "gym_door",
    "pool_deck", "pool_water", "pool_lanes", "pool_start_block", "pool_end_strip",
    "pool_c_gutter", "pool_c_touch_pad", "pool_c_start_rail", "pool_c_ladder",
    "pool_c_lane_tile",
    "track", "field",
    *[f"track_lane_{i}" for i in range(1, 7)],
    "goal_n", "goal_s", "stand_canopy", "stand_canopy_fascia",
    "track_c_start_line", "track_c_start_mark", "track_c_curb",
    "track_c_goal_net_n", "track_c_goal_net_s",
    "track_c_stand_seat", "track_c_stand_rail", "track_c_stand_stair",
    "track_c_corner_flag",
    *[f"court{i}" for i in range(1, 12)],
    *[f"court{i}_line" for i in range(1, 12)],
    "court1_key", "court9_border", "court10_border", "court11_border",
    "fitness", "fitness_equipment",
    "clinic", "clinic_band", "clinic_roof", "clinic_canopy",
    # P1/P2 landmarks from the research-driven detail pass
    "art", "shixun", "canteen",
    # landscape + sculptures + props (ticket 06): white bust (identity
    # unverified), flute statue, pond + black portal frames, green layers.
    "bust_base", "bust_plinth", "bust_shoulders", "bust_head",
    "bust_hedge", "bust_flower",
    "flute_base", "flute_seat", "flute_body", "flute_legs",
    "flute_head", "flute_arms", "flute_tube",
    "water_feature", "water_edge", "paifang_1", "paifang_2", "paifang_3",
    "water_lily",
    "entry_hedge_e", "south_hedge",
    # title plate + compass stay legible on the base
    "title_plaque", "title_text",
    "compass_ring", "compass_face", "compass_arrow", "compass_n",
    # A-rest roof/facade kit (ticket 02): dorm arrays/tanks/pergolas/machines,
    # canteen inferred facade/roof kit, gym eave/glass/roof detail, art/shixun
    # detail, east/west gate caps/seams and landscape furniture.
    "dorm_solar_0", "dorm_solar_15", "dorm_pergola_0", "dorm_pergola_5",
    "dorm_machine_0", "dorm_machine_2",
    "dorm_parapet_0", "dorm_parapet_7", "dorm_conn_parapet_0", "dorm_conn_parapet_2",
    "dorm_win_frame_0_0", "dorm_win_frame_7_5",
    "canteen_canopy_glass", "canteen_steps", "canteen_parapet",
    "canteen_wing_parapet", "canteen_roof_hood",
    "canteen_wing_roof_ac",
    "gym_mullion_diag_l", "gym_mullion_diag_r", "gym_transom",
    "gym_eave_frame_n", "gym_eave_frame_s", "gym_roof_ribs",
    "gym_corner_glass", "gym_corner_band",
    # ticket 07: brick-red end-wall panel + white horizontal facade bands
    "gym_end_panel_s",
    "gym_white_band_low", "gym_white_band_high", "gym_sign",
    "art_glass_strip_e", "art_glass_strip_s", "art_slot_window",
    "art_parapet", "art_coping", "art_roof_ac", "art_tower_glass", "art_tower_band",
    # ticket 05: projecting white circulation tower + deeper orange facade ribs
    "art_tower_core", "art_tower_cap", "art_tower_band_side", "art_tower_side_glass",
    "art_c_panel_rib_s", "art_c_panel_rib_e", "art_c_orange_seam_e",
    "shixun_louver_slats", "shixun_louver_mullion",
    "shixun_brick_band_w", "shixun_brick_band_e", "shixun_cornice",
    "shixun_roof_pergola", "shixun_roof_ac",
    "east_pier_cap_1", "east_pier_cap_2", "east_beam_cap",
    "east_wall_cap_n", "east_wall_cap_s", "east_wall_seam_n", "east_wall_seam_s",
    "west_pier_cap_1", "west_pier_cap_2", "west_beam_cap",
    "west_wall_cap_n", "west_wall_cap_s", "west_wall_seam_n", "west_wall_seam_s",
    "plaza_lamp_0", "plaza_lamp_7", "road_lamp_0", "road_lamp_18",
    "plaza_bollard_0", "plaza_bollard_10",
]

GATE_REQUIRED_PARTS = [
    "gate_wall", "gate_wall_cap", "gate_wall_seam", "gate_zh", "gate_en",
    "gatehouse_l", "gatehouse_r", "tower_base", "tower_cap",
    "tower_bar_1", "tower_bar_2", "tower_bar_3", "tower_bar_4",
    "gate_hedge", "gate_flower", "plaza_fan", "plaza_ring", "hall_body",
    "hall_glass", "hall_upper", "hall_colonnade", "hall_belt_maroon",
    "hall_belt_blue", "hall_ribbon", "hall_cornice", "hall_dome", "hall_dome_ribs",
    "hall_finial", "hall_canopy", "hall_canopy_glass", "hall_steps",
    "hall_door", "zong_glass", "zong_badge", "zong_lobby",
    "zong_band_0", "zong_fin_0", "zong_roof_0",
    # all-C close-up detail (ticket 01): gate wall joints/plinth, gatehouse
    # doors/windows, tower seams/caps and the hall C kit.
    "gate_wall_plinth", "gate_wall_vertical_seam", "gate_wall_pilaster",
    "gate_house_window_l", "gate_house_window_r",
    "gate_house_door_l", "gate_house_door_r",
    "tower_base_seam", "tower_col_cap", "plaza_center_ring",
    "hall_c_col_base", "hall_c_col_cap", "hall_c_glass_mullion",
    "hall_c_glass_transom", "hall_c_belt_seam", "hall_c_door_frame",
    "hall_c_canopy_brace", "hall_c_step_rail", "hall_c_lamp",
    "hall_c_downpipe", "hall_c_parapet_coping",
]

LIBRARY_REQUIRED_PARTS = [
    "library", "library_spandrel", "library_door",
    "library_glass", "library_mullion", "library_orange", "library_roof",
    "library_sign", "library_sign_wall", "library_trellis_post", "library_trellis_beam",
    "library_trellis_beam2", "library_trellis_cross", "library_roof_tower",
    "library_roof_tower_beam", "library_roof_tower_cap",
    "library_canopy", "library_planter", "library_canopy_glass",
    "library_steps", "library_slot_transom", "library_pergola_cap", "library_pergola_brace",
    "library_pergola_slat", "library_roof_railing", "library_roof_ac",
    # all-C close-up detail (ticket 01): window sub-division, wall joints,
    # entrance frames/handles, roof plant.
    "library_c_window_mullion", "library_c_window_transom",
    "library_c_wall_seam", "library_c_orange_seam",
    "library_c_corner_pilaster", "library_c_canopy_brace",
    "library_c_door_frame", "library_c_door_handle",
    "library_c_roof_tower_louver", "library_c_roof_vent",
    "library_c_downpipe", "library_c_wall_lamp",
    "library_c_sign_frame", "library_c_planter_kerb",
]

# Ticket 04: the dedicated C teaching-cluster close-up. It must show the three
# bars with the corrected red cornice/stair-end/motto facade and the lecture
# hall/tiered classrooms; all corridor segments were removed on 2026-12-16.
TEACH_REQUIRED_PARTS = [
    "teach_1", "teach_2", "teach_3",
    "teach_1_cornice", "teach_2_cornice", "teach_3_cornice",
    "teach_1_stair_red", "teach_2_stair_red", "teach_3_stair_red",
    "teach_1_motto_0", "teach_2_motto_0", "teach_3_motto_0",
    "teach_1_stair_win_frame_0", "teach_2_stair_win_frame_0", "teach_3_stair_win_frame_0",
    "teach_1_portal_canopy", "teach_2_portal_canopy", "teach_3_portal_canopy",
    "teach_1_portal_step", "teach_2_portal_step", "teach_3_portal_step",
    "teach_1_parapet", "teach_2_parapet", "teach_3_parapet",
    "teach_1_pergola_slat", "teach_2_pergola_slat", "teach_3_pergola_slat",
    "teach_1_roof_circle_0", "teach_2_roof_circle_0", "teach_3_roof_circle_0",
    "teach_1_roof_ac_0", "teach_2_roof_ac_0", "teach_3_roof_ac_0",
    "hall_report", "hall_report_cornice", "hall_report_canopy",
    "hall_report_roof_2", "hall_report_roof_3", "hall_report_roof_4",
    "hall_report_louver", "hall_report_louver_n", "hall_report_louver_mid",
    "hall_report_win_frame_n1_0", "step_1_glass", "step_first",
    "step_1_roof", "step_2_roof", "step_3_roof", "step_4_roof",
]

# Ticket 03: the C close-up slice (teaching bars + lecture hall/tiered
# classrooms). Named parts are the contract; corridors are guarded absent.
C_SLICE_REQUIRED_PARTS = [
    # teaching bars: corrected facade + C kit
    "teach_1_cornice", "teach_2_cornice", "teach_3_cornice",
    "teach_1_stair_red", "teach_2_stair_red", "teach_3_stair_red",
    "teach_1_stair_win_frame_0", "teach_2_stair_win_frame_0", "teach_3_stair_win_frame_0",
    "teach_1_stair_win_glass_0", "teach_2_stair_win_glass_0", "teach_3_stair_win_glass_0",
    "teach_1_motto_0", "teach_2_motto_0", "teach_3_motto_0",
    "teach_1_portal_canopy", "teach_2_portal_canopy", "teach_3_portal_canopy",
    "teach_1_portal_door", "teach_2_portal_door", "teach_3_portal_door",
    "teach_1_portal_step", "teach_2_portal_step", "teach_3_portal_step",
    "teach_1_parapet", "teach_2_parapet", "teach_3_parapet",
    "teach_1_pergola_slat", "teach_2_pergola_slat", "teach_3_pergola_slat",
    "teach_1_pergola_cap", "teach_2_pergola_cap", "teach_3_pergola_cap",
    "teach_1_roof_circle_0", "teach_2_roof_circle_0", "teach_3_roof_circle_0",
    "teach_1_roof_ac_0", "teach_2_roof_ac_0", "teach_3_roof_ac_0",
    "teach_1_downpipe_0", "teach_2_downpipe_0", "teach_3_downpipe_0",
    # lecture hall + stepped classrooms
    "hall_report_cornice", "hall_report_canopy", "hall_report_canopy_glass",
    "hall_report_step", "hall_report_door", "hall_report_louver",
    "hall_report_louver_n", "hall_report_louver_mid",
    "hall_report_roof_2", "hall_report_roof_3", "hall_report_roof_4",
    "hall_report_win_frame_n1_0", "hall_report_win_glass_n1_0",
    "hall_report_mullion",
    "step_1_roof", "step_2_roof", "step_3_roof", "step_4_roof",
    "step_1_glass", "step_2_glass", "step_3_glass",
    "step_1_louver", "step_2_louver", "step_3_louver",
    "step_1_mullion", "step_2_mullion", "step_3_mullion",
    "step_first", "step_first_roof", "step_first_roof_2",
    "step_first_glass", "step_first_glass_frame", "step_first_louver",
    "step_first_canopy", "step_first_step",
]

# Ticket 01 (all-C): every remaining A-level building/close-up must expose the
# same C vocabulary as the teaching cluster.  Each zone lists the named parts
# that prove form (window sub-division, reveals, railings, columns, canopies,
# steps, roof plant, downpipes, lamps) rather than just an extra blanket box.
C_DORM_PARTS = [
    f"dorm_c_{key}_{i}"
    for i in range(8)
    for key in (
        "stair_tower", "stair_win", "corridor_rail", "corridor_shadow",
        "corridor_coping", "band_seam", "wall_seam", "ac", "downpipe",
        "entry_canopy", "entry_step", "parapet_coping",
    )
]

C_CANTEEN_PARTS = [
    "canteen_c_window_mullion_s", "canteen_c_window_mullion_e",
    "canteen_c_window_mullion_wing",
    "canteen_c_window_transom_s", "canteen_c_window_transom_e",
    "canteen_c_window_transom_wing",
    "canteen_c_window_sill_s", "canteen_c_window_sill_e",
    "canteen_c_window_sill_wing",
    "canteen_c_wall_seam",
    "canteen_c_downpipe", "canteen_c_entry_portal",
    "canteen_c_entry_canopy", "canteen_c_step_rail",
    "canteen_c_roof_vent",
]

C_GYM_PARTS = [
    "gym_c_window_mullion", "gym_c_window_transom", "gym_c_window_sill",
    "gym_c_door_frame", "gym_c_door_handle", "gym_c_entry_canopy",
    "gym_c_step_rail", "gym_c_wall_seam", "gym_c_downpipe",
    "gym_c_wall_lamp", "gym_c_roof_vent",
]

# Review fixes: the pool and track are still P0-massings, but they now carry
# C-level vocabulary (gutter/touch pad/backstroke rail/ladder; start line/lane
# ticks/kerb/goal nets/seat rows/rail/aisle stairs/corner flags) inside the
# unchanged P0 footprints.
C_SPORTS_PARTS = [
    "pool_c_gutter", "pool_c_touch_pad", "pool_c_start_rail",
    "pool_c_ladder", "pool_c_lane_tile",
    "track_c_start_line", "track_c_start_mark", "track_c_curb",
    "track_c_goal_net_n", "track_c_goal_net_s",
    "track_c_stand_seat", "track_c_stand_rail", "track_c_stand_stair",
    "track_c_corner_flag",
]

SHIXUN_COURTYARD_PARTS = [
    "shixun_bridge", "shixun_bridge_col",
    "shixun_c_bridge_deck", "shixun_c_bridge_rail",
    "shixun_c_bridge_col_cap",
    "shixun_louver_back", "shixun_court_louver_back",
    "shixun_court_louver_mullion", "shixun_brick_corner",
]

C_WEST_PARTS = [
    "art_c_strip_mullion_e", "art_c_strip_mullion_s",
    "art_c_strip_transom_e", "art_c_strip_transom_s",
    "art_c_strip_sill_e", "art_c_strip_sill_s",
    "art_c_orange_seam", "art_c_corner_pilaster",
    "art_c_entry_canopy", "art_c_entry_step", "art_c_downpipe",
    "art_c_wall_lamp",
    "shixun_c_bridge_rail", "shixun_c_bridge_deck",
    "shixun_c_bridge_col_cap", "shixun_c_louver_transom",
    "shixun_c_brick_slot_frame_w", "shixun_c_brick_slot_frame_e",
    "shixun_c_entry_canopy", "shixun_c_entry_step",
    "shixun_c_court_planter", "shixun_c_roof_rail",
    "shixun_c_downpipe", "shixun_c_wall_lamp",
]

C_GATE_PARTS = [
    "gate_wall_plinth", "gate_wall_vertical_seam", "gate_wall_pilaster",
    "gate_house_window_l", "gate_house_window_r",
    "gate_house_door_l", "gate_house_door_r",
    "tower_base_seam", "tower_col_cap",
    "east_pier_plinth_1", "east_pier_plinth_2", "east_beam_soffit",
    "east_wall_plinth_n", "east_wall_plinth_s", "east_wall_pilaster",
    "east_pier_panel_1", "east_pier_panel_2", "east_gate_lamp",
    "west_pier_plinth_1", "west_pier_plinth_2", "west_beam_soffit",
    "west_wall_plinth_n", "west_wall_plinth_s", "west_wall_pilaster",
    "west_pier_panel_1", "west_pier_panel_2", "west_gate_lamp",
]

C_LANDSCAPE_PARTS = [
    "plaza_center_ring", "land_tree_grate", "land_bench_0", "land_bench_1",
    "land_bench_2", "land_bin_0", "land_bin_1", "land_bin_2", "land_bin_3",
    "land_bollard_collar", "land_water_coping", "land_bust_cornice",
    "land_flute_cornice", "land_planter_kerb", "land_drain_grate",
]

C_LIBRARY_PARTS = [
    "library_c_window_mullion", "library_c_window_transom",
    "library_c_wall_seam", "library_c_orange_seam",
    "library_c_corner_pilaster", "library_c_canopy_brace",
    "library_c_door_frame", "library_c_door_handle",
    "library_c_roof_tower_louver", "library_c_roof_vent",
    "library_c_downpipe", "library_c_wall_lamp",
    "library_c_sign_frame", "library_c_planter_kerb",
]

C_HALL_PARTS = [
    "hall_c_col_base", "hall_c_col_cap", "hall_c_glass_mullion",
    "hall_c_glass_transom", "hall_c_belt_seam", "hall_c_door_frame",
    "hall_c_door_handle", "hall_c_canopy_brace", "hall_c_step_rail",
    "hall_c_lamp", "hall_c_downpipe", "hall_c_parapet_coping",
]

# Corridor centreline endpoints in model (x, y) metres.  The floors are built
# from local x=0..length; the angle is the local +x heading.  Each end names
# the building part it must land on (within ENDPOINT_GAP).
#
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


# --------------------------------------------------------------------------
# reporting
# --------------------------------------------------------------------------

class Report:
    def __init__(self) -> None:
        self.checks: list[tuple[str, bool, str]] = []

    def add(self, name: str, ok: bool, detail: str = "") -> bool:
        detail = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", str(detail))
        detail = " | ".join(row.strip() for row in detail.splitlines() if row.strip())
        if len(detail) > 500:
            detail = detail[:497] + "..."
        self.checks.append((name, bool(ok), detail))
        mark = "PASS" if ok else "FAIL"
        print(f"  {mark}  {name:<30} {detail}", flush=True)

    @property
    def failed(self) -> list[tuple[str, bool, str]]:
        return [item for item in self.checks if not item[1]]


# --------------------------------------------------------------------------
# subprocess helper
# --------------------------------------------------------------------------

def run(
    cmd: list[str],
    label: str,
    timeout: int = 600,
    env: dict[str, str] | None = None,
) -> SimpleNamespace:
    LOGS.mkdir(parents=True, exist_ok=True)
    log_path = LOGS / f"{label}.log"
    child_env = dict(os.environ if env is None else env)
    # Children may emit UTF-8 (sculta, Node, Python under another locale).
    # Decode bytes explicitly instead of relying on Windows' GBK default.
    child_env["PYTHONIOENCODING"] = "utf-8"
    try:
        proc = subprocess.run(
            [str(part) for part in cmd],
            cwd=ROOT,
            capture_output=True,
            timeout=timeout,
            env=child_env,
        )
        stdout, stderr, code = (
            _as_text(proc.stdout),
            _as_text(proc.stderr),
            proc.returncode,
        )
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        stdout = _as_text(exc.stdout)
        stderr = _as_text(exc.stderr)
        code = -9
        timed_out = True
    except OSError as exc:
        stdout = ""
        stderr = f"{type(exc).__name__}: {exc}"
        code = -1
        timed_out = False

    log_path.write_text(
        f"$ {shlex.join(str(part) for part in cmd)}\n\n"
        f"EXIT: {code}{' (timeout)' if timed_out else ''}\n\n"
        f"--- STDOUT ---\n{stdout}\n\n--- STDERR ---\n{stderr}\n",
        encoding="utf-8",
    )
    return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)


def _as_text(value: object) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value or ""


def tail(text: str, lines: int = 6) -> str:
    rows = [row for row in text.splitlines() if row.strip()]
    return " | ".join(rows[-lines:]) if rows else ""


def error_lines(text: str) -> list[str]:
    found = []
    for line in text.splitlines():
        if re.search(r"\[ERROR", line) or re.match(r"\s*ERR(?:OR)?\b", line, re.I):
            found.append(line.strip())
    return found


# --------------------------------------------------------------------------
# GLB parsing / geometry sanity
# --------------------------------------------------------------------------

class GlbError(Exception):
    pass


def mat_mul(a: list[float], b: list[float]) -> list[float]:
    """Multiply two column-major 4x4 matrices (a * b)."""
    out = [0.0] * 16
    for col in range(4):
        for row in range(4):
            out[col * 4 + row] = sum(a[k * 4 + row] * b[col * 4 + k] for k in range(4))
    return out


def node_matrix(node: dict) -> list[float]:
    if "matrix" in node:
        matrix = [float(v) for v in node["matrix"]]
        if len(matrix) != 16:
            raise GlbError("node matrix is not 4x4")
        return matrix

    tx, ty, tz = (float(v) for v in node.get("translation", (0.0, 0.0, 0.0)))
    sx, sy, sz = (float(v) for v in node.get("scale", (1.0, 1.0, 1.0)))
    qx, qy, qz, qw = (float(v) for v in node.get("rotation", (0.0, 0.0, 0.0, 1.0)))

    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz

    rotation = [
        1 - 2 * (yy + zz), 2 * (xy + wz), 2 * (xz - wy), 0.0,
        2 * (xy - wz), 1 - 2 * (xx + zz), 2 * (yz + wx), 0.0,
        2 * (xz + wy), 2 * (yz - wx), 1 - 2 * (xx + yy), 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]
    scale = [
        sx, 0.0, 0.0, 0.0,
        0.0, sy, 0.0, 0.0,
        0.0, 0.0, sz, 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]
    translate = [
        1.0, 0.0, 0.0, 0.0,
        0.0, 1.0, 0.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
        tx, ty, tz, 1.0,
    ]
    return mat_mul(translate, mat_mul(rotation, scale))


def transform_aabb(matrix: list[float], low: list[float], high: list[float]):
    points = []
    for x in (low[0], high[0]):
        for y in (low[1], high[1]):
            for z in (low[2], high[2]):
                points.append((
                    matrix[0] * x + matrix[4] * y + matrix[8] * z + matrix[12],
                    matrix[1] * x + matrix[5] * y + matrix[9] * z + matrix[13],
                    matrix[2] * x + matrix[6] * y + matrix[10] * z + matrix[14],
                ))
    return (
        [min(point[i] for point in points) for i in range(3)],
        [max(point[i] for point in points) for i in range(3)],
    )


def inspect_glb(path: Path) -> dict:
    """Walk the scene graph; the GLB container itself is read by glb_json."""
    doc = read_glb_document(path)

    if doc.get("asset", {}).get("version") != "2.0":
        raise GlbError(f"{path.name}: asset.version is not 2.0")
    nodes = doc.get("nodes") or []
    meshes = doc.get("meshes") or []
    accessors = doc.get("accessors") or []
    scenes = doc.get("scenes") or []
    if not nodes or not meshes or not scenes or not accessors:
        raise GlbError(f"{path.name}: missing scenes/nodes/meshes/accessors")

    scene_index = doc.get("scene", 0)
    if scene_index >= len(scenes):
        raise GlbError(f"{path.name}: default scene index out of range")
    roots = scenes[scene_index].get("nodes") or []
    if not roots:
        raise GlbError(f"{path.name}: default scene has no root nodes")

    names: list[str] = []
    node_bounds: dict[str, tuple[list[float], list[float]]] = {}
    node_vertices: dict[str, int] = {}
    node_materials: dict[str, set[str]] = {}
    node_colour_factors: dict[str, list[list[float]]] = {}
    materials = doc.get("materials") or []
    material_names = [str(mat.get("name") or "") for mat in materials]
    global_low = [math.inf, math.inf, math.inf]
    global_high = [-math.inf, -math.inf, -math.inf]
    visited: set[int] = set()

    def visit(index: int, parent: list[float]) -> None:
        nonlocal global_low, global_high
        if index in visited:
            raise GlbError(f"{path.name}: node cycle at index {index}")
        if index < 0 or index >= len(nodes):
            raise GlbError(f"{path.name}: node index {index} out of range")
        visited.add(index)
        node = nodes[index]
        world = mat_mul(parent, node_matrix(node))
        if not all(math.isfinite(v) for v in world):
            raise GlbError(f"{path.name}: non-finite node transform")

        name = str(node.get("name") or f"node_{index}")
        names.append(name)
        low = [math.inf, math.inf, math.inf]
        high = [-math.inf, -math.inf, -math.inf]
        node_mats: set[str] = set()
        node_colours: list[list[float]] = []

        if "mesh" in node:
            mesh_index = node["mesh"]
            if mesh_index < 0 or mesh_index >= len(meshes):
                raise GlbError(f"{path.name}: mesh index {mesh_index} out of range")
            vertex_total = 0
            for primitive in meshes[mesh_index].get("primitives", []):
                material_index = primitive.get("material")
                if isinstance(material_index, int) and 0 <= material_index < len(material_names):
                    node_mats.add(material_names[material_index])
                    factor = (materials[material_index].get("pbrMetallicRoughness") or {}).get(
                        "baseColorFactor"
                    )
                    if factor is not None and len(factor) >= 3:
                        node_colours.append([float(v) for v in factor[:3]])
                position_index = (primitive.get("attributes") or {}).get("POSITION")
                if position_index is None or position_index >= len(accessors):
                    raise GlbError(f"{path.name}: mesh without a valid POSITION accessor")
                accessor = accessors[position_index]
                if "min" not in accessor or "max" not in accessor:
                    raise GlbError(f"{path.name}: POSITION accessor lacks min/max")
                amin = [float(v) for v in accessor["min"]]
                amax = [float(v) for v in accessor["max"]]
                if not all(math.isfinite(v) for v in amin + amax):
                    raise GlbError(f"{path.name}: non-finite accessor bounds")
                part_low, part_high = transform_aabb(world, amin, amax)
                low = [min(low[i], part_low[i]) for i in range(3)]
                high = [max(high[i], part_high[i]) for i in range(3)]
                vertex_total += int(accessor.get("count", 0))

        if low[0] != math.inf:
            node_bounds[name] = (low, high)
            node_vertices[name] = vertex_total
            node_materials[name] = node_mats
            node_colour_factors[name] = node_colours
            global_low = [min(global_low[i], low[i]) for i in range(3)]
            global_high = [max(global_high[i], high[i]) for i in range(3)]

        for child in node.get("children", []):
            visit(child, world)

    identity = [
        1.0, 0.0, 0.0, 0.0,
        0.0, 1.0, 0.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]
    for root in roots:
        visit(root, identity)

    if global_low[0] == math.inf:
        raise GlbError(f"{path.name}: no mesh geometry in the default scene")

    return {
        "file_size": path.stat().st_size,
        "nodes": len(nodes),
        "mesh_nodes": len(node_bounds),
        "meshes": len(meshes),
        "names": set(names),
        "bbox": (global_low, global_high),
        "node_bounds": node_bounds,
        "node_vertices": node_vertices,
        "node_materials": node_materials,
        "node_colour_factors": node_colour_factors,
    }


def read_glb_document(path: Path) -> dict:
    """Parse the JSON chunk of a GLB without walking its scene graph."""
    try:
        return read_glb_json(path)
    except GlbFormatError as exc:
        raise GlbError(str(exc)) from exc


def rects_overlap(a, b) -> bool:
    """Strict 2D footprint overlap for (x0, x1, y0, y1) model rectangles."""
    return a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]


def rect_gap(a, b) -> float:
    dx = max(0.0, a[0] - b[1], b[0] - a[1])
    dy = max(0.0, a[2] - b[3], b[2] - a[3])
    return math.hypot(dx, dy)


def volumes_overlap(glb: dict, a: str, b: str) -> bool:
    """Strict 3D AABB overlap between two node bounds in the exported GLB."""
    low_a, high_a = glb["node_bounds"][a]
    low_b, high_b = glb["node_bounds"][b]
    return all(
        low_a[i] < high_b[i] and low_b[i] < high_a[i] for i in range(3)
    )


def read_float_accessor(js: dict, blob: bytes, idx: int, width: int):
    """Read a FLOAT VEC2/VEC3 accessor as a list of float tuples."""
    acc = js["accessors"][idx]
    expected_type = "VEC2" if width == 2 else "VEC3"
    if acc.get("componentType") != 5126 or acc.get("type") != expected_type:
        raise GlbError(
            f"accessor {idx}: expected FLOAT {expected_type}, got "
            f"{acc.get('componentType')} {acc.get('type')}"
        )
    bv = js["bufferViews"][acc["bufferView"]]
    start = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    stride = int(bv.get("byteStride", width * 4))
    fmt = "<" + "f" * width
    return [struct.unpack_from(fmt, blob, start + i * stride) for i in range(acc["count"])]


def material_texture_uv(doc: dict, material_name: str, node_name: str | None = None) -> dict:
    """Single sign-material -> texture -> UV lookup shared by sign checks."""
    mats = doc.get("materials") or []
    mat_idx = next(
        (i for i, material in enumerate(mats) if material.get("name") == material_name),
        None,
    )
    info = {
        "material": material_name,
        "mat_idx": mat_idx,
        "texture": None,
        "factor": None,
        "metallic": None,
        "roughness": None,
        "alpha_blend": False,
        "double_sided": False,
        "uv_ok": False,
    }
    if mat_idx is None:
        return info
    material = mats[mat_idx]
    pbr = material.get("pbrMetallicRoughness") or {}
    info["factor"] = pbr.get("baseColorFactor")
    info["metallic"] = pbr.get("metallicFactor")
    info["roughness"] = pbr.get("roughnessFactor")
    info["alpha_blend"] = material.get("alphaMode") == "BLEND"
    info["double_sided"] = bool(material.get("doubleSided"))
    texs = doc.get("textures") or []
    imgs = doc.get("images") or []
    ti = (pbr.get("baseColorTexture") or {}).get("index")
    if isinstance(ti, int) and 0 <= ti < len(texs):
        src = texs[ti].get("source")
        if isinstance(src, int) and 0 <= src < len(imgs):
            info["texture"] = imgs[src].get("name")
    meshes = doc.get("meshes") or []
    for node in doc.get("nodes") or []:
        if "mesh" not in node:
            continue
        if node_name is not None and node.get("name") != node_name:
            continue
        mi = node["mesh"]
        mesh = meshes[mi] if isinstance(mi, int) and 0 <= mi < len(meshes) else {}
        for prim in mesh.get("primitives", []):
            if (
                prim.get("material") == mat_idx
                and "TEXCOORD_0" in (prim.get("attributes") or {})
            ):
                info["uv_ok"] = True
    return info


def texture_document_stats(doc: dict) -> dict:
    mats = doc.get("materials") or []
    mat_names = [str(mat.get("name") or "") for mat in mats]
    sign_set = set(SIGN_MATERIAL_NAMES)
    image_names = [str(image.get("name") or "") for image in (doc.get("images") or [])]
    sign_textures = sum(1 for name in image_names if name.startswith("tex_sign_"))
    uv_primitives = 0
    sign_uv_primitives = 0
    sign_materials_used = set()
    for mesh in doc.get("meshes") or []:
        for prim in mesh.get("primitives") or []:
            attrs = prim.get("attributes") or {}
            if "TEXCOORD_0" not in attrs:
                continue
            uv_primitives += 1
            mi = prim.get("material")
            if isinstance(mi, int) and 0 <= mi < len(mat_names) and mat_names[mi] in sign_set:
                sign_uv_primitives += 1
                sign_materials_used.add(mat_names[mi])
    return {
        "textures": len(doc.get("textures") or []),
        "images": len(doc.get("images") or []),
        "tile_textures": len(image_names) - sign_textures,
        "sign_textures": sign_textures,
        "uv_primitives": uv_primitives,
        "sign_uv_primitives": sign_uv_primitives,
        "image_names": image_names,
        "sign_materials_used": sorted(sign_materials_used),
    }


def sign_uv_orientation(doc: dict, blob: bytes) -> tuple[bool, int, list[str]]:
    """Check every vertical sign face maps +u to viewer-right and v to downward.

    For a face with outward normal n=(nx,ny,nz), a viewer looking at the face
    has right vector r=(nz,0,-nx)/|(nx,nz)|.  Readable CJK text requires u to
    increase along r and v (top=0) to decrease as world y increases.
    """
    mats = doc.get("materials") or []
    mat_names = [str(mat.get("name") or "") for mat in mats]
    sign_set = set(SIGN_MATERIAL_NAMES)
    problems: list[str] = []
    faces_checked = 0
    for node in doc.get("nodes") or []:
        if "mesh" not in node:
            continue
        node_name = str(node.get("name") or "?")
        meshes = doc.get("meshes") or []
        mi = node["mesh"]
        mesh = meshes[mi] if isinstance(mi, int) and 0 <= mi < len(meshes) else {}
        for prim in mesh.get("primitives") or []:
            mat_idx = prim.get("material")
            if not (isinstance(mat_idx, int) and 0 <= mat_idx < len(mat_names)):
                continue
            if mat_names[mat_idx] not in sign_set:
                continue
            attrs = prim.get("attributes") or {}
            if not all(key in attrs for key in ("POSITION", "NORMAL", "TEXCOORD_0")):
                problems.append(f"{node_name}: missing POSITION/NORMAL/TEXCOORD_0")
                continue
            try:
                positions = read_float_accessor(doc, blob, attrs["POSITION"], 3)
                normals = read_float_accessor(doc, blob, attrs["NORMAL"], 3)
                uvs = read_float_accessor(doc, blob, attrs["TEXCOORD_0"], 2)
            except (GlbError, KeyError, struct.error) as exc:
                problems.append(f"{node_name}: {exc}")
                continue
            if not (len(positions) == len(normals) == len(uvs)):
                problems.append(f"{node_name}: vertex/normal/uv count mismatch")
                continue
            groups: dict[tuple[float, float, float], list[int]] = {}
            for i, normal in enumerate(normals):
                key = tuple(round(v, 2) for v in normal)
                groups.setdefault(key, []).append(i)
            node_faces = 0
            for n, indices in groups.items():
                nx, ny, nz = n
                horizontal = math.hypot(nx, nz)
                if abs(ny) > 0.9 or horizontal < 0.15 or len(indices) < 3:
                    continue
                rx, rz = nz / horizontal, -nx / horizontal
                data = []
                for i in indices:
                    x, y, z = positions[i]
                    u, v = uvs[i]
                    data.append((u, v, x * rx + z * rz, y))
                count = len(data)
                mean_u = sum(d[0] for d in data) / count
                mean_v = sum(d[1] for d in data) / count
                mean_s = sum(d[2] for d in data) / count
                mean_y = sum(d[3] for d in data) / count
                cov_us = sum((d[0] - mean_u) * (d[2] - mean_s) for d in data)
                cov_vt = sum((d[1] - mean_v) * (d[3] - mean_y) for d in data)
                var_u = sum((d[0] - mean_u) ** 2 for d in data)
                var_v = sum((d[1] - mean_v) ** 2 for d in data)
                var_s = sum((d[2] - mean_s) ** 2 for d in data)
                var_y = sum((d[3] - mean_y) ** 2 for d in data)
                if var_s < 1e-9 or var_y < 1e-9 or var_u < 1e-12 or var_v < 1e-12:
                    continue
                corr_u = cov_us / math.sqrt(var_u * var_s)
                corr_v = cov_vt / math.sqrt(var_v * var_y)
                faces_checked += 1
                node_faces += 1
                if corr_u <= 0.5 or corr_v >= -0.5:
                    problems.append(
                        f"{node_name}/{mat_names[mat_idx]} n=({nx:.2f},{ny:.2f},{nz:.2f}): "
                        f"corr_u={corr_u:.2f} corr_v={corr_v:.2f}"
                    )
            if node_faces == 0:
                problems.append(f"{node_name}: no vertical sign faces found")
    return not problems, faces_checked, problems


def bbox_size(bbox) -> tuple[float, float, float]:
    low, high = bbox
    return (high[0] - low[0], high[1] - low[1], high[2] - low[2])


def bbox_text(bbox) -> str:
    width, height, depth = bbox_size(bbox)
    return f"{width:.1f} x {height:.1f} x {depth:.1f}"


def bbox_is_sane(bbox, minimum: float, maximum: float, min_height: float, max_height: float) -> bool:
    width, height, depth = bbox_size(bbox)
    if not all(math.isfinite(v) for v in (width, height, depth)):
        return False
    if not (minimum <= width <= maximum and minimum <= depth <= maximum):
        return False
    if not (min_height <= height <= max_height):
        return False
    return 0.25 <= width / depth <= 4.0


def node_bounds_are_sane(glb: dict) -> bool:
    """No runaway part: every node bbox stays inside a generous campus envelope."""
    for low, high in glb["node_bounds"].values():
        values = low + high
        if not all(math.isfinite(v) for v in values):
            return False
        if abs(low[0]) > 2000 or abs(high[0]) > 2000:
            return False
        if abs(low[2]) > 2000 or abs(high[2]) > 2000:
            return False
        if low[1] < -200 or high[1] > 500:
            return False
    return True


def png_dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if len(data) < 24 or data[:8] != PNG_SIGNATURE:
        raise ValueError(f"{path.name}: not a PNG")
    width, height = struct.unpack(">II", data[16:24])
    if width <= 0 or height <= 0:
        raise ValueError(f"{path.name}: zero image dimensions")
    return width, height


def png_text(path: Path) -> str:
    width, height = png_dimensions(path)
    return f"{width}x{height}, {path.stat().st_size / 1024:.0f} KB"


# --------------------------------------------------------------------------
# model seam
# --------------------------------------------------------------------------

def parse_eval_json(stdout: str) -> dict | None:
    start = stdout.find("{")
    if start < 0:
        return None
    try:
        return json.loads(stdout[start:])
    except json.JSONDecodeError:
        return None


def parse_counts(observation: dict | None) -> tuple[int, int] | None:
    text = (observation or {}).get("text", "")
    match = re.search(r"parts=(\d+)\s+insts=(\d+)", text)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def verify_west_axis(report: Report, glb: dict) -> None:
    """The west gate opens onto the clear drive south of the art building."""
    names = ("west_beam", "west_pier_1", "west_pier_2", "west_drive", "art")
    bounds = glb["node_bounds"]
    missing = [name for name in names if name not in bounds]
    if missing:
        report.add("model.west_axis", False, "missing: " + ", ".join(missing))
        return
    beam_low, beam_high = bounds["west_beam"]
    art_high = bounds["art"][1]
    drive_low, drive_high = bounds["west_drive"]
    # GLB is Y-up: model y (north) is -z in the exported node bounds.
    beam_y_low, beam_y_high = -beam_high[2], -beam_low[2]
    art_y_low = -art_high[2]
    drive_y_low, drive_y_high = -drive_high[2], -drive_low[2]
    beam_mid_y = (beam_y_low + beam_y_high) / 2
    pier_x = [bounds[name][0][0] for name in ("west_pier_1", "west_pier_2")]
    axis_ok = (
        -25.0 <= beam_mid_y <= -5.0
        and beam_y_high <= art_y_low - 5.0
        and drive_y_low >= beam_y_low
        and drive_y_high <= beam_y_high
        and all(-124.0 <= x <= -120.0 for x in pier_x)
    )
    report.add(
        "model.west_axis",
        axis_ok,
        f"beam y {beam_y_low:.1f}..{beam_y_high:.1f} (mid {beam_mid_y:.1f}), "
        f"art starts y {art_y_low:.1f}, drive y {drive_y_low:.1f}..{drive_y_high:.1f}",
    )


def verify_east_axis(report: Report, glb: dict) -> None:
    """The east gate opens through the east boundary to a clear drive.

    Ticket 01 moved the gate to the official plan's east-boundary position
    (y ~= -62) and ticket 03 locked the dorm row to the southeast.  This guard
    pins the gate, opening, boundary walls and drive, and restores the
    dorm-pair/east-gate gap: the drive must pass between U(3,4) and U(5,6),
    never through a dorm footprint.
    """
    names = (
        "east_beam", "east_pier_1", "east_pier_2", "east_drive",
        "east_wall_n", "east_wall_s", "road_e",
        *[f"dorm_body_{i}" for i in range(8)],
    )
    bounds = glb["node_bounds"]
    missing = [name for name in names if name not in bounds]
    if missing:
        report.add("model.east_axis", False, "missing: " + ", ".join(missing))
        return

    # GLB is Y-up: model y (north) is -z in the exported node bounds.
    def y_range(name: str) -> tuple[float, float]:
        low, high = bounds[name]
        return -high[2], -low[2]

    beam_lo, beam_hi = y_range("east_beam")
    p1_lo, p1_hi = y_range("east_pier_1")
    p2_lo, p2_hi = y_range("east_pier_2")
    drive_lo, drive_hi = y_range("east_drive")
    wall_n_lo = y_range("east_wall_n")[0]
    wall_s_hi = y_range("east_wall_s")[1]

    # Order the piers south -> north and take the clear opening between them.
    south, north = sorted(
        ((p1_lo, p1_hi), (p2_lo, p2_hi)), key=lambda pair: (pair[0] + pair[1]) / 2
    )
    opening_lo, opening_hi = south[1], north[0]
    opening_width = opening_hi - opening_lo
    beam_mid = (beam_lo + beam_hi) / 2
    pier_x = [bounds[name][0][0] for name in ("east_pier_1", "east_pier_2")]
    drive_x = (bounds["east_drive"][0][0], bounds["east_drive"][1][0])
    road_e_hi = bounds["road_e"][1][0]

    # Dorm-pair/east-gate gap: the drive must slip between U(3,4) and U(5,6),
    # with every dorm footprint west of road_e and clear of the drive lane.
    dorm_rects = [model_xy_range(glb, f"dorm_body_{i}") for i in range(8)]
    south_bodies = [rect for rect in dorm_rects if rect[3] <= drive_lo]
    north_bodies = [rect for rect in dorm_rects if rect[2] >= drive_hi]
    gap_south = max((rect[3] for rect in south_bodies), default=math.inf)
    gap_north = min((rect[2] for rect in north_bodies), default=-math.inf)
    dorm_gap_ok = (
        len(south_bodies) + len(north_bodies) == len(dorm_rects)
        and drive_lo - gap_south >= 5.0
        and gap_north - drive_hi >= 5.0
        and all(rect[1] <= road_e_hi for rect in dorm_rects)
    )

    axis_ok = (
        # east gate at the official plan's east-boundary position (~y -62)
        -70.0 <= beam_mid <= -52.0
        and all(132.5 <= x <= 135.5 for x in pier_x)
        # beam spans the full clear opening; opening is wide enough for a drive
        and beam_lo <= opening_lo + 0.1
        and beam_hi >= opening_hi - 0.1
        and opening_width >= 5.0
        # driveway runs through the opening and joins road_e to the gate
        and opening_lo - 0.1 <= drive_lo
        and drive_hi <= opening_hi + 0.1
        and drive_x[0] <= road_e_hi + 0.5
        and drive_x[1] >= 133.0
        # boundary walls flank the opening, not the drive
        and wall_n_lo >= opening_hi - 0.5
        and wall_s_hi <= opening_lo + 0.5
        # drive passes the dorm pair gap, not a dorm footprint
        and dorm_gap_ok
    )
    report.add(
        "model.east_axis",
        axis_ok,
        f"beam y {beam_lo:.1f}..{beam_hi:.1f} (mid {beam_mid:.1f}), "
        f"opening y {opening_lo:.1f}..{opening_hi:.1f} ({opening_width:.1f} m), "
        f"drive y {drive_lo:.1f}..{drive_hi:.1f} x {drive_x[0]:.1f}..{drive_x[1]:.1f}; "
        f"dorm gap y {gap_south:.1f}..{gap_north:.1f} clear={dorm_gap_ok}",
    )


TREE_TEMPLATES = ("tree_round", "tree_pine", "dorm_court_tree", "palm")

# Radar/flat-areas that landscape instance centres must stay off. Coordinates
# are model metres (GLB z is -y); the fan plaza is approximated by its widest
# extent south of the gate line.
NO_TREE_RECTS = [
    # Ticket 01 north-up portrait re-layout.  Only paving/roads/sports flats:
    # dorm courtyards keep their trees, so the dorm envelope is not listed.
    ("fan plaza", 3.0, 93.0, 165.0, 215.0),
    ("road_drive", 18.0, 26.0, 210.0, 230.0),
    ("road_ew", -124.0, 44.0, -16.0, -8.0),
    ("road_w", -123.0, -113.0, -216.0, 220.0),
    ("road_e", 119.0, 129.0, -220.0, 220.0),
    ("road_ns", -56.0, -48.0, -14.0, 214.0),
    ("road_s", -124.0, 136.0, -219.0, -209.0),
    ("road_dorm", 36.0, 44.0, -72.0, 24.0),
    ("road_west", -115.0, -107.0, -19.0, -11.0),
    ("road_north", -124.0, 136.0, 209.0, 219.0),
    ("road_side", 105.0, 115.0, 212.0, 230.0),
    ("west_drive", -124.0, -99.0, -20.0, -10.0),
    ("east_drive", 117.0, 136.0, -67.0, -57.0),
    ("courts", -110.0, -34.0, -66.0, -12.0),
    ("fitness", -12.0, 2.0, -57.0, -43.0),
    ("track", -97.0, -41.0, -207.0, -63.0),
    ("pool", -5.0, 47.0, -174.0, -142.0),
    ("gym", -12.0, 54.0, -148.0, -64.0),
    ("parking", -102.0, -42.0, 126.0, 155.0),
    ("pond", 44.0, 66.0, 88.0, 112.0),
]


def instance_names(glb: dict, templates) -> list[str]:
    """Instance nodes are exported as ``<template>_<n>`` (templates drop the _)."""
    pattern = re.compile(r"^(?:" + "|".join(re.escape(t) for t in templates) + r")_\d+$")
    return sorted(name for name in glb["names"] if pattern.match(name))


def instance_count(glb: dict, prefix: str) -> int:
    return sum(1 for name in glb["names"] if name.startswith(prefix + "_"))


def count_names(glb: dict, pattern: str) -> int:
    """Count GLB node names matching an anchored regex (rhythm/instance counts)."""
    rx = re.compile(pattern)
    return sum(1 for name in glb["names"] if rx.match(name))


def part_size(bounds, name: str) -> tuple[float, float, float]:
    low, high = bounds[name]
    return (high[0] - low[0], high[1] - low[1], high[2] - low[2])


def part_top(bounds, name: str) -> float:
    return bounds[name][1][1]


def part_bottom(bounds, name: str) -> float:
    return bounds[name][0][1]


def missing_parts(bounds, required) -> list[str]:
    return [name for name in required if name not in bounds]


def model_xy_range(glb: dict, name: str) -> tuple[float, float, float, float]:
    """Axis-aligned footprint of a node in model coordinates (x, y)."""
    low, high = glb["node_bounds"][name]
    return (low[0], high[0], -high[2], -low[2])


def inner_centre(rect: tuple[float, float, float, float]) -> tuple[float, float]:
    x0, x1, y0, y1 = rect
    return ((x0 + x1) / 2, (y0 + y1) / 2)


def _rect_centre(glb: dict, name: str) -> tuple[float, float]:
    return inner_centre(model_xy_range(glb, name))


def _union_rect(glb: dict, names) -> tuple[float, float, float, float] | None:
    """Union of the present node footprints, or None when none exists.

    A missing part must fail the owning check; it must not abort the whole
    verification run through min()/max() on an empty sequence.
    """
    rects = [model_xy_range(glb, name) for name in names if name in glb["node_bounds"]]
    if not rects:
        return None
    return (
        min(rect[0] for rect in rects),
        max(rect[1] for rect in rects),
        min(rect[2] for rect in rects),
        max(rect[3] for rect in rects),
    )


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def teaching_cluster_layout(glb: dict) -> tuple[bool, dict]:
    """Frame-independent arrangement of the ~33 deg teaching cluster.

    ``gzwpc.sculta`` and ``teach-closeup.sculta`` copy the same cluster in
    different world frames (sculta has no include), so both scenes assert this
    one set of relative facts: bar aspect ~33 deg, south-west -> north-east bar
    order, the plan's ~34 m adjacent centre step (P1-C recheck: the plan's
    green-lawn separation is ~8 m clear, so the bars stand ~34 m centre to
    centre rather than the old 24 m that left them ~0.5 m apart), report hall
    south-east, first tiered classroom north-east of teach_1.  The admin
    building (P0-10) was removed 2026-12-16 and re-added south/south-west of
    teach_3 on 2026-12-28; it is a main-scene-only guard
    (``model.admin_building``), not asserted here.
    """
    rects = {bar: model_xy_range(glb, f"teach_{bar}") for bar in (1, 2, 3)}
    bars = {bar: inner_centre(rects[bar]) for bar in (1, 2, 3)}
    aspects = {
        bar: (rects[bar][3] - rects[bar][2]) / max(rects[bar][1] - rects[bar][0], 0.1)
        for bar in (1, 2, 3)
    }
    t1, t2, t3 = bars[1], bars[2], bars[3]
    report = _rect_centre(glb, "hall_report")
    step = _rect_centre(glb, "step_first")
    angle_ok = all(0.66 <= aspects[bar] <= 0.84 for bar in (1, 2, 3))
    order_ok = (
        t1[0] > t2[0] + 5.0 and t1[1] > t2[1] + 15.0
        and t2[0] > t3[0] + 5.0 and t2[1] > t3[1] + 15.0
    )
    # P1-C (2026-12-28): the 24 m step left the bars ~0.5 m apart; the plan's
    # green-lawn separation is ~8 m clear, so the bars now stand ~34 m centre
    # to centre (clear gap ~7 m).
    steps = (_distance(t1, t2), _distance(t2, t3))
    step_ok = all(32.0 <= value <= 36.0 for value in steps)
    report_se = report[0] > t3[0] + 45.0 and report[1] < t3[1] - 5.0
    step_ne = step[0] > t1[0] + 30.0 and step[1] > t1[1] + 5.0
    return (
        angle_ok and order_ok and step_ok and report_se and step_ne,
        {
            "bars": bars,
            "aspects": aspects,
            "report": report,
            "step": step,
            "angle_ok": angle_ok,
            "order_ok": order_ok,
            "steps": steps,
            "step_ok": step_ok,
            "report_se": report_se,
            "step_ne": step_ne,
        },
    )


def admin_building_signature(glb: dict) -> tuple[bool, str]:
    """P0-10: the admin office block south/south-west of teach_3.

    The 2026-12-16 cleanup removed the admin building (ADR 0007); the plan
    correction P0-10 places it south/south-west of teach_3 with a ~80x20 m
    long axis E-W.  The 2026-12-28 photo revision (行政楼正面) raised the
    block from 3.5 to ~5 storeys (body ~18 m) and added the central white
    horizontal louver grille on the north face plus the south glass entrance,
    canopy and broad stone steps.  Main scene only -- the teaching close-up
    copies the cluster but not this block, so it is deliberately not part of
    ``teaching_cluster_layout``.
    """
    bounds = glb["node_bounds"]
    missing = missing_parts(bounds, (
        "admin_body", "admin_cornice", "admin_roof",
        "admin_louver", "admin_canopy", "admin_steps",
    ))
    if missing:
        return False, "missing: " + ", ".join(missing)
    rect = model_xy_range(glb, "admin_body")
    mid = _rect_centre(glb, "admin_body")
    t3 = _rect_centre(glb, "teach_3")
    lw = rect[1] - rect[0]
    nd = rect[3] - rect[2]
    ok = (
        74.0 <= lw <= 80.0
        and 14.0 <= nd <= 18.0
        and mid[1] < t3[1] - 20.0
        and mid[0] < t3[0] + 10.0
        and 17.0 <= part_top(bounds, "admin_body") <= 18.5
        and 17.8 <= part_top(bounds, "admin_roof") <= 19.4
        and 11.6 <= part_bottom(bounds, "admin_louver") <= 12.1
        and 13.1 <= part_top(bounds, "admin_louver") <= 13.8
        and 0.1 <= part_bottom(bounds, "admin_steps") <= 0.5
        and 5.5 <= part_top(bounds, "admin_canopy") <= 6.3
    )
    return ok, (
        f"admin ({mid[0]:.1f},{mid[1]:.1f}) {lw:.0f}x{nd:.0f} m E-W, "
        f"~5 storeys (top {part_top(bounds, 'admin_body'):.1f} m), louver grille "
        f"z {part_bottom(bounds, 'admin_louver'):.1f}-"
        f"{part_top(bounds, 'admin_louver'):.1f}, "
        f"{t3[1] - mid[1]:.1f} m south of teach_3"
    )


def verify_plan_overlay(report: Report, glb: dict) -> None:
    """Ticket 02 (batch 1): project the corrected masses onto the plan frame.

    Reads the built GLB, maps the model wall rectangle onto the official plan's
    site frame and compares the *dimensionless* occupancy of the three batch-1
    masses with the plan's own same-frame readings.  No absolute metres are
    compared: the plan is a schematic JPG, so only ratios inside one raster
    survive (inventory 1.1, ADR 0005).
    """
    missing = missing_parts(glb["node_bounds"], (*WALLS, "track", "court1"))
    if missing:
        report.add("model.plan_overlay", False, "missing: " + ", ".join(missing))
        return

    frame = _union_rect(glb, WALLS)
    frame_w = frame[1] - frame[0]
    frame_h = frame[3] - frame[2]
    track = model_xy_range(glb, "track")
    courts = _union_rect(glb, [f"court{i}" for i in range(1, 12)])
    plan_w, plan_h = FRAME_PX

    def ratio(model_value: float, frame_value: float, plan_px: float, plan_frame: float) -> float:
        return (model_value / frame_value) / (plan_px / plan_frame)

    track_h = ratio(track[3] - track[2], frame_h, TRACK_PX[1], plan_h)
    court_w = ratio(courts[1] - courts[0], frame_w, COURTS_PX[0], plan_w)
    court_h = ratio(courts[3] - courts[2], frame_h, COURTS_PX[1], plan_h)
    # The oval's south edge has to sit in the boundary strip the plan leaves it.
    # The plan reads 56 px (6.6 m); the model keeps ~14 m because the south ring
    # road, which is not a batch-1 target, already occupies that strip.
    south_wall = model_xy_range(glb, "south_wall")
    gap = track[2] - south_wall[3]
    plan_gap = TRACK_TO_WALL_PX / plan_h * frame_h
    wall_ok = 0.0 <= gap <= 4.5 * plan_gap
    gap_ratio = gap / plan_gap if plan_gap else 0.0

    tol = PLAN_OVERLAY_TOLERANCE
    track_ok = abs(track_h - 1.0) <= tol
    court_w_ok = abs(court_w - 1.0) <= tol
    court_h_ok = abs(court_h - 1.0) <= tol
    adjacent = courts[2] >= track[3] - 1.0
    report.add(
        "model.plan_overlay",
        track_ok and court_w_ok and court_h_ok and wall_ok and adjacent,
        f"frame {frame_w:.0f} x {frame_h:.0f} m vs plan {plan_w:.0f} x {plan_h:.0f} px; "
        f"track N-S {track_h:.2f} of plan, court block E-W {court_w:.2f} / N-S "
        f"{court_h:.2f} of plan, track-to-wall gap {gap:.1f} m ({gap_ratio:.1f}x plan), "
        f"courts north of the oval={adjacent}",
    )



# --- batch-1 overlay threshold -----------------------------------------------
# The readings themselves (FRAME_PX, TRACK_PX, COURTS_PX, TRACK_TO_WALL_PX,
# WALLS) live in scripts/plan_readings.py, which verify.py, measure-plan.py and
# plan-compare.py share: one copy instead of three hand-synced ones, and no
# absolute metres are asserted (see that module's docstring and docs/
# plan-batch1-readings.md for the runs that produced the readings).
PLAN_OVERLAY_TOLERANCE = 0.15


def verify_layout(report: Report, glb: dict) -> None:
    """Ticket 01 (plan correction): portrait north-up base, zoning and gates.

    The official plan is the layout source.  The old model was a 420x320
    landscape base with the long axis swapped, so these guards pin the
    re-based 300x480 portrait frame, the four gates, the entry/vs/sports
    zoning, and the specific old wrong positions that must not return.
    Coordinates below are model metres (x east, y north); tolerances are
    coarse on purpose because tickets 02/03 refine each zone.
    """
    bounds = glb["node_bounds"]
    required = (
        "base", "ground", "plaza_fan", "gate_wall", "hall_body", "zong_lobby",
        "library", "east_beam", "west_beam", "side_gate_beam",
        "track", "gym", "pool_deck", "clinic",
        "teach_1", "teach_2", "teach_3", "hall_report",
        "art", "shixun", "parking", "canteen",
        *[f"dorm_body_{i}" for i in range(8)],
    )
    missing = missing_parts(bounds, required)
    if missing:
        report.add("model.layout", False, "missing: " + ", ".join(missing))
        return

    # --- portrait north-up base -----------------------------------------
    bx0, bx1, by0, by1 = model_xy_range(glb, "base")
    base_w, base_d = bx1 - bx0, by1 - by0
    base_ok = (
        295.0 <= base_w <= 305.0
        and 475.0 <= base_d <= 485.0
        and base_d >= 1.45 * base_w
    )
    report.add(
        "model.layout_base",
        base_ok,
        f"base {base_w:.1f} x {base_d:.1f} m (E-W x N-S), portrait ratio "
        f"{base_d / base_w:.2f}",
    )

    # --- north gate at the fan's NW corner ------------------------------
    gate_mid = _rect_centre(glb, "gate_wall")
    fan_rect = model_xy_range(glb, "plaza_fan")
    fan_mid = inner_centre(fan_rect)
    north_gate_ok = (
        gate_mid[0] < fan_mid[0] - 8.0
        and gate_mid[1] > fan_rect[3] + 3.0
    )
    report.add(
        "model.gate_north",
        north_gate_ok,
        f"gate wall centre ({gate_mid[0]:.1f},{gate_mid[1]:.1f}), fan centre "
        f"({fan_mid[0]:.1f},{fan_mid[1]:.1f}), fan north edge {fan_rect[3]:.1f}",
    )

    # --- crescent wraps east/south (asymmetric, not a south arc) --------
    zong_segs = instance_names(glb, ("zong_seg",))
    zong_rect = _union_rect(glb, zong_segs) or (0.0, 0.0, 0.0, 0.0)
    zong_mid = inner_centre(zong_rect)
    zong_centres = [_rect_centre(glb, name) for name in zong_segs]
    west_end = min(zong_centres, key=lambda point: point[0]) if zong_centres else (0.0, 0.0)
    east_end = max(zong_centres, key=lambda point: point[0]) if zong_centres else (0.0, 0.0)
    crescent_ok = (
        bool(zong_centres)
        and zong_rect[1] > fan_rect[1] + 5.0       # east of the fan
        and zong_rect[2] < fan_rect[2] - 3.0       # south of the fan
        and zong_rect[3] > fan_rect[3] - 5.0       # east tip reaches the fan top
        and east_end[1] > west_end[1] + 8.0        # tilted NE, not symmetric south
    )
    report.add(
        "model.crescent",
        crescent_ok,
        f"crescent x {zong_rect[0]:.1f}..{zong_rect[1]:.1f}, y "
        f"{zong_rect[2]:.1f}..{zong_rect[3]:.1f}; west end y "
        f"{west_end[1]:.1f} -> east end y {east_end[1]:.1f}, fan "
        f"x {fan_rect[0]:.1f}..{fan_rect[1]:.1f}, y {fan_rect[2]:.1f}..{fan_rect[3]:.1f}",
    )

    # --- rounded hall at the crescent NE end; library due south ---------
    hall_mid = _rect_centre(glb, "hall_body")
    hall_ne = hall_mid[0] > zong_mid[0] + 20.0 and hall_mid[1] > zong_mid[1] + 5.0
    hall_at_end = (
        _distance(hall_mid, east_end) <= 25.0
        and hall_mid[1] >= east_end[1] - 8.0
    )
    lib_rect = model_xy_range(glb, "library")
    lib_mid = inner_centre(lib_rect)
    library_south = (
        abs(lib_mid[0] - hall_mid[0]) <= 20.0
        and lib_mid[1] < hall_mid[1] - 60.0
    )
    library_ns = (
        (lib_rect[1] - lib_rect[0]) <= 0.85 * (lib_rect[3] - lib_rect[2])
    )
    axis_clear = abs(hall_mid[0] - gate_mid[0]) > 30.0
    report.add(
        "model.entry_group",
        hall_ne and hall_at_end and library_south and library_ns and axis_clear,
        f"zong ({zong_mid[0]:.1f},{zong_mid[1]:.1f}) -> hall "
        f"({hall_mid[0]:.1f},{hall_mid[1]:.1f}) -> library "
        f"({lib_mid[0]:.1f},{lib_mid[1]:.1f}); hall NE={hall_ne}, at crescent "
        f"end={hall_at_end}, library south={library_south}, long N-S="
        f"{library_ns}, off gate axis={axis_clear}",
    )

    # --- east / west / side gates ---------------------------------------
    east_mid = _rect_centre(glb, "east_beam")
    west_mid = _rect_centre(glb, "west_beam")
    side_mid = _rect_centre(glb, "side_gate_beam")
    gates_ok = (
        130.0 <= east_mid[0] <= 138.0 and -70.0 <= east_mid[1] <= -52.0
        and -126.0 <= west_mid[0] <= -118.0 and -25.0 <= west_mid[1] <= -5.0
        and side_mid[0] >= 95.0 and side_mid[1] >= 220.0
    )
    report.add(
        "model.gates_ew_side",
        gates_ok,
        f"east ({east_mid[0]:.1f},{east_mid[1]:.1f}), west "
        f"({west_mid[0]:.1f},{west_mid[1]:.1f}), side "
        f"({side_mid[0]:.1f},{side_mid[1]:.1f})",
    )

    # --- zone centres ----------------------------------------------------
    dorm_rect = _union_rect(glb, [f"dorm_body_{i}" for i in range(8)]) or (0.0, 0.0, 0.0, 0.0)
    dorm_mid = inner_centre(dorm_rect)
    dorm_ok = (
        58.0 < dorm_rect[0] < 80.0 and 105.0 < dorm_rect[1] < 125.0
        and -230.0 < dorm_rect[2] < -200.0 and 0.0 < dorm_rect[3] < 25.0
        and dorm_mid[1] < -70.0
    )
    report.add(
        "model.zone_dorms",
        dorm_ok,
        f"8-body envelope ({dorm_rect[0]:.1f}..{dorm_rect[1]:.1f}, "
        f"{dorm_rect[2]:.1f}..{dorm_rect[3]:.1f}) centre "
        f"({dorm_mid[0]:.1f},{dorm_mid[1]:.1f}) - southeast, not the east edge",
    )

    # --- dorm plan: 3 U pairs + 2 bars, connector west, courtyard east ----
    conn_names = ("conn_1", "conn_2", "conn_3")
    conn_mids = [_rect_centre(glb, name) for name in conn_names]
    conn_ys = [p[1] for p in conn_mids]
    body_rects = [model_xy_range(glb, f"dorm_body_{i}") for i in range(8)]
    body_mids = [inner_centre(rect) for rect in body_rects]
    body_x0 = min(rect[0] for rect in body_rects)
    body_x1 = max(rect[1] for rect in body_rects)
    conn_west = all(mid[0] < body_x0 + 3.0 for mid in conn_mids)
    bars = [mid for mid in body_mids if all(abs(mid[1] - cy) > 26.0 for cy in conn_ys)]
    order_y = sorted(mid[1] for mid in body_mids)
    bars_ends = (
        len(bars) == 2
        and abs(min(mid[1] for mid in bars) - order_y[0]) < 1.0
        and abs(max(mid[1] for mid in bars) - order_y[-1]) < 1.0
    )
    canteen_rect = model_xy_range(glb, "canteen")
    canteen_mid = inner_centre(canteen_rect)
    conn_y_sorted = sorted(conn_ys)
    canteen_between = (
        conn_y_sorted[1] < canteen_mid[1] < conn_y_sorted[2]
        and body_x0 - 2.0 <= canteen_rect[0] <= body_x1
        and canteen_rect[1] <= body_x1 + 2.0
    )
    court_trees = instance_names(glb, ("dorm_court_tree",))
    court_tree_mids = [inner_centre(model_xy_range(glb, name)) for name in court_trees]
    courtyard_east = (
        len(court_tree_mids) >= 9
        and all(mid[0] > conn_mids[0][0] + 6.0 for mid in court_tree_mids)
    )
    dorm_plan_ok = conn_west and bars_ends and canteen_between and courtyard_east
    report.add(
        "model.dorm_plan",
        dorm_plan_ok,
        f"connectors ({conn_mids[0][0]:.1f},{conn_mids[0][1]:.1f})/"
        f"({conn_mids[1][0]:.1f},{conn_mids[1][1]:.1f})/"
        f"({conn_mids[2][0]:.1f},{conn_mids[2][1]:.1f}) west of body x0 "
        f"{body_x0:.1f}={conn_west}; 2 free bars at the row ends={bars_ends} "
        f"(y {order_y[0]:.0f}/{order_y[-1]:.0f}); main canteen "
        f"({canteen_mid[0]:.1f},{canteen_mid[1]:.1f}) between U2/U5 "
        f"connectors y {conn_y_sorted[1]:.0f}/{conn_y_sorted[2]:.0f}="
        f"{canteen_between}; courtyard trees east={courtyard_east}",
    )

    # --- 11 courts north of the track ------------------------------------
    court_names = [f"court{i}" for i in range(1, 12)]
    court_present = [name for name in court_names if name in bounds]
    court_rect = _union_rect(glb, court_present) or (0.0, 0.0, 0.0, 0.0)
    court_mid = inner_centre(court_rect)
    track_rect = model_xy_range(glb, "track")
    track_mid = inner_centre(track_rect)
    gym_rect = model_xy_range(glb, "gym")
    gym_mid = inner_centre(gym_rect)
    court_lines = all(f"court{i}_line" in bounds for i in range(1, 12))
    hoop_n = instance_count(glb, "court_hoop")
    west_large = _rect_centre(glb, "court11")[0] < -85.0
    east_block = all(_rect_centre(glb, f"court{i}")[0] > -83.0 for i in range(1, 9))
    court_w = court_rect[1] - court_rect[0]
    court_d = court_rect[3] - court_rect[2]
    # Ticket 02 (batch 1, official plan): the block moved 21 m north and narrowed
    # from 93.5 to ~70 m; its south edge now clears the stretched track.  The
    # plan-side occupancy of the same block is asserted by model.plan_overlay.
    courts_ok = (
        len(court_present) == 11
        and -110.0 < court_rect[0] < -102.0
        and -40.0 < court_rect[1] < -34.0
        and -66.0 < court_rect[2] < -58.0
        and -20.0 < court_rect[3] < -10.0
        and 66.0 <= court_w <= 74.0
        and court_rect[2] >= track_rect[3]
        and court_mid[1] > track_mid[1] + 20.0
        and court_mid[0] < min(model_xy_range(glb, f"teach_{i}")[0] for i in (1, 2, 3)) - 10.0
        and west_large and east_block
    )
    report.add(
        "model.zone_courts",
        courts_ok,
        f"{len(court_present)} courts x {court_rect[0]:.1f}..{court_rect[1]:.1f}, "
        f"y {court_rect[2]:.1f}..{court_rect[3]:.1f} "
        f"({court_w:.1f} x {court_d:.1f} m); track top "
        f"{track_rect[3]:.1f} - courts directly north, west of teaching",
    )
    report.add(
        "model.court_kit",
        court_lines and hoop_n == 8,
        f"{sum(1 for i in range(1, 12) if f'court{i}_line' in bounds)}/11 court "
        f"line kits; {hoop_n} basketball hoops (4 courts x 2 ends); "
        f"west large + smalls={west_large}, east 4+4 block={east_block}",
    )

    # --- sports: N-S track/gym, pool south of gym, clinic south of pool --
    pool_rect = model_xy_range(glb, "pool_deck")
    pool_mid = inner_centre(pool_rect)
    clinic_rect = model_xy_range(glb, "clinic")
    clinic_mid = inner_centre(clinic_rect)
    track_ns = (track_rect[3] - track_rect[2]) > 1.4 * (track_rect[1] - track_rect[0])
    gym_ns = (gym_rect[3] - gym_rect[2]) > 1.15 * (gym_rect[1] - gym_rect[0])
    clinic_ew = (clinic_rect[1] - clinic_rect[0]) > 2.0 * (clinic_rect[3] - clinic_rect[2])
    sports_ok = (
        pool_mid[1] < gym_mid[1] - 20.0
        and abs(pool_mid[0] - gym_mid[0]) < 25.0
        and clinic_mid[1] < pool_mid[1] - 8.0
        and track_ns and gym_ns and clinic_ew
    )
    report.add(
        "model.zone_sports",
        sports_ok,
        f"track {track_rect[1] - track_rect[0]:.0f}x"
        f"{track_rect[3] - track_rect[2]:.0f} m N-S={track_ns}; gym "
        f"{gym_rect[1] - gym_rect[0]:.0f}x{gym_rect[3] - gym_rect[2]:.0f} m "
        f"N-S={gym_ns}; gym ({gym_mid[0]:.1f},{gym_mid[1]:.1f}) -> pool "
        f"({pool_mid[0]:.1f},{pool_mid[1]:.1f}) -> clinic "
        f"({clinic_mid[0]:.1f},{clinic_mid[1]:.1f}) E-W={clinic_ew}",
    )

    cluster_ok, cluster = teaching_cluster_layout(glb)
    bars = cluster["bars"]
    aspects = cluster["aspects"]
    t1, t2, t3 = bars[1], bars[2], bars[3]
    report_mid = cluster["report"]
    step_mid = cluster["step"]
    bars_angle_ok = cluster["angle_ok"]
    report_se = cluster["report_se"]
    step_ne = cluster["step_ne"]
    teach_steps = cluster["steps"]
    teach_step_ok = cluster["step_ok"]
    report.add(
        "model.zone_teaching",
        cluster_ok,
        f"teach_3 ({t3[0]:.1f},{t3[1]:.1f}), teach_2 ({t2[0]:.1f},{t2[1]:.1f}), "
        f"teach_1 ({t1[0]:.1f},{t1[1]:.1f}); bar AABB aspects "
        f"{aspects[1]:.2f}/{aspects[2]:.2f}/{aspects[3]:.2f} (~33 deg), "
        f"step {teach_steps[0]:.1f}/{teach_steps[1]:.1f} m (~34)={teach_step_ok}, "
        f"report ({report_mid[0]:.1f},{report_mid[1]:.1f}) SE={report_se}, "
        f"first classroom ({step_mid[0]:.1f},{step_mid[1]:.1f}) NE={step_ne}",
    )

    # --- admin office block (P0-10, re-added 2026-12-28) -----------------
    admin_ok, admin_detail = admin_building_signature(glb)
    report.add("model.admin_building", admin_ok, admin_detail)

    art_mid = _rect_centre(glb, "art")
    shixun_mid = _rect_centre(glb, "shixun")
    park_mid = _rect_centre(glb, "parking")
    west_ok = (
        art_mid[1] > shixun_mid[1] + 30.0
        and park_mid[0] < 0.0 and park_mid[1] > art_mid[1] + 50.0
    )
    report.add(
        "model.zone_west",
        west_ok,
        f"art y {art_mid[1]:.1f} north of shixun y {shixun_mid[1]:.1f}; "
        f"parking ({park_mid[0]:.1f},{park_mid[1]:.1f}) NW, "
        f"{park_mid[1] - art_mid[1]:.1f} m north of art",
    )


    # --- main canteen in the dorm row ------------------------------------
    service_ok = canteen_mid[0] > 60.0 and -90.0 < canteen_mid[1] < -40.0
    report.add(
        "model.zone_service",
        service_ok,
        f"main canteen ({canteen_mid[0]:.1f},{canteen_mid[1]:.1f}) in the dorm row",
    )

    # --- roads and boundary ---------------------------------------------
    road_required = (
        "road_drive", "road_ew", "road_w", "road_e", "road_ns", "road_s",
        "road_dorm", "road_west", "west_drive", "east_drive", "road_north",
        "road_side",
    )
    road_missing = missing_parts(bounds, road_required)
    if road_missing:
        report.add("model.roads", False, "missing: " + ", ".join(road_missing))
    else:
        drive_mid = _rect_centre(glb, "road_drive")
        east_drive_mid = _rect_centre(glb, "east_drive")
        west_drive_mid = _rect_centre(glb, "west_drive")
        ring_w = model_xy_range(glb, "road_w")
        ring_e = model_xy_range(glb, "road_e")
        roads_ok = (
            18.0 <= drive_mid[0] <= 26.0
            and -66.0 <= east_drive_mid[1] <= -58.0
            and -19.0 <= west_drive_mid[1] <= -11.0
            and ring_w[3] - ring_w[2] >= 400.0
            and ring_e[3] - ring_e[2] >= 400.0
        )
        report.add(
            "model.roads",
            roads_ok,
            f"north drive x {drive_mid[0]:.1f}, east drive y {east_drive_mid[1]:.1f}, "
            f"west drive y {west_drive_mid[1]:.1f}, ring E/W span "
            f"{ring_e[3] - ring_e[2]:.0f}/{ring_w[3] - ring_w[2]:.0f} m",
        )

    wall_required = ("north_wall_w", "north_wall_e", "south_wall",
                     "east_wall_n", "east_wall_s", "west_wall_n", "west_wall_s")
    wall_missing = missing_parts(bounds, wall_required)
    if wall_missing:
        report.add("model.boundary", False, "missing: " + ", ".join(wall_missing))
    else:
        north = _union_rect(glb, ["north_wall_w", "north_wall_e"]) or (0.0, 0.0, 0.0, 0.0)
        south = model_xy_range(glb, "south_wall")
        east = _union_rect(glb, ["east_wall_n", "east_wall_s"]) or (0.0, 0.0, 0.0, 0.0)
        west = _union_rect(glb, ["west_wall_n", "west_wall_s"]) or (0.0, 0.0, 0.0, 0.0)
        boundary_ok = (
            north[2] >= 220.0 and south[3] <= -215.0
            and east[0] >= 130.0 and west[1] <= -118.0
        )
        report.add(
            "model.boundary",
            boundary_ok,
            f"north y {north[2]:.0f}, south y {south[3]:.0f}, east x "
            f"{east[0]:.0f}, west x {west[1]:.0f}",
        )

    # --- explicit old-wrong-position regression -------------------------
    old_ok = (
        dorm_rect[1] < 125.0                       # was 137..202 on the east edge
        and conn_west                              # connectors were on the east
        and canteen_mid[1] > -90.0                 # main canteen was at y -195
        and len(court_present) == 11               # only 3 courts used to exist
        and (court_rect[3] - court_rect[2]) > 40.0  # old 3 courts: 27 m row
        and track_ns and gym_ns                    # both used to be E-W
        and court_mid[0] < min(t1[0], t2[0], t3[0]) - 20.0  # was east of teaching
        and pool_mid[0] > gym_mid[0] - 20.0        # was west of the gym
        and abs(hall_mid[0] - gate_mid[0]) > 30.0  # was on the north-gate axis
        and abs(lib_mid[0] - hall_mid[0]) <= 20.0  # was east/north of the hall
        and lib_mid[1] < hall_mid[1] - 60.0
        and library_ns                            # was a 55x36 E-W slab
        and report_mid[1] < t3[1] - 5.0          # was north-east of teach_3
        and bars_angle_ok                         # was 15 deg, not ~33
        and east_end[1] > west_end[1] + 8.0       # crescent was symmetric south
    )
    report.add(
        "model.old_positions",
        old_ok,
        "dorm row off the east edge; courts west of teaching; pool south "
        "(not west) of gym; hall/library off the north-gate axis; report hall "
        "south-east; bars ~33 deg; asymmetric crescent"
        if old_ok else
        f"dorm x1 {dorm_rect[1]:.0f}, court x {court_mid[0]:.0f}, "
        f"pool x {pool_mid[0]:.0f} vs gym {gym_mid[0]:.0f}, "
        f"hall-gate dx {abs(hall_mid[0] - gate_mid[0]):.0f}, "
        f"library dx/dy {lib_mid[0] - hall_mid[0]:.0f}/{lib_mid[1] - hall_mid[1]:.0f}, "
        f"report dy {report_mid[1] - t3[1]:.0f}, "
        f"bar aspects {aspects[1]:.2f}/{aspects[2]:.2f}/{aspects[3]:.2f}, "
        f"crescent end dy {east_end[1] - west_end[1]:.0f}; conn west={conn_west}, "
        f"canteen y {canteen_mid[1]:.0f}, courts {len(court_present)} "
        f"depth {court_rect[3] - court_rect[2]:.0f}, track N-S={track_ns}, "
        f"gym N-S={gym_ns}",
    )

    verify_plan_overlay(report, glb)


def verify_greenery(report: Report, glb: dict) -> None:
    """Ticket 06: tree/palm density reads 'more trees than buildings'."""
    bounds = glb["node_bounds"]
    trees = instance_names(glb, ("tree_round", "tree_pine", "dorm_court_tree"))
    palms = instance_names(glb, ("palm",))
    trees = [name for name in trees if name in bounds]
    palms = [name for name in palms if name in bounds]
    loose = [
        name for name in trees + palms
        if not 0.35 <= bounds[name][0][1] <= 0.75
    ]
    on_flat = []
    for name in trees + palms:
        cx, cy = inner_centre(model_xy_range(glb, name))
        for label, x0, x1, y0, y1 in NO_TREE_RECTS:
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                on_flat.append(f"{name}@{label}")
                break
    density_ok = len(trees) >= 90 and len(palms) >= 15
    report.add(
        "model.greenery",
        density_ok and not loose and not on_flat,
        f"{len(trees)} trees (round/pine/courtyard) + {len(palms)} palms; "
        f"grounded={len(trees) + len(palms) - len(loose)}/{len(trees) + len(palms)}; "
        + (f"on paving/roads: {', '.join(on_flat[:4])}" if on_flat else "clear of roads/plaza/sports flats"),
    )


def verify_props(report: Report, glb: dict) -> None:
    """Ticket 06: a moderate, grounded crowd of people and cars."""
    bounds = glb["node_bounds"]
    people = [name for name in instance_names(glb, ("person_a", "person_b")) if name in bounds]
    cars = [name for name in instance_names(glb, ("car",)) if name in bounds]
    loose = [
        name for name in people + cars
        if not 0.4 <= bounds[name][0][1] <= 0.75
    ]
    count_ok = 18 <= len(people) <= 40 and 8 <= len(cars) <= 18
    report.add(
        "model.props",
        count_ok and not loose,
        f"people={len(people)} cars={len(cars)}; "
        + (f"not grounded: {', '.join(loose[:4])}" if loose else "all grounded"),
    )


def verify_landscape(report: Report, glb: dict) -> None:
    """Ticket 06: sculptures/water are present, grounded, schematic and placed."""
    bounds = glb["node_bounds"]
    required = (
        "bust_base", "bust_plinth", "bust_shoulders", "bust_head",
        "flute_base", "flute_body", "flute_head", "flute_tube",
        "water_feature", "paifang_1", "paifang_2", "paifang_3",
    )
    missing = missing_parts(bounds, required)
    if missing:
        report.add("model.landscape", False, "missing: " + ", ".join(missing))
        return

    bust_bottom = part_bottom(bounds, "bust_base")
    bust_top = part_top(bounds, "bust_head")
    flute_bottom = part_bottom(bounds, "flute_base")
    flute_top = max(part_top(bounds, "flute_head"), part_top(bounds, "flute_tube"))
    paifang_top = max(part_top(bounds, name) for name in ("paifang_1", "paifang_2", "paifang_3"))
    water_top = part_top(bounds, "water_feature")

    bust_x, bust_y = inner_centre(model_xy_range(glb, "bust_base"))
    flute_x, flute_y = inner_centre(model_xy_range(glb, "flute_base"))
    water_rect = model_xy_range(glb, "water_feature")
    water_x, water_y = inner_centre(water_rect)
    px0, px1, py0, py1 = water_rect
    portals_in_water = all(
        px0 - 0.5 <= inner_centre(model_xy_range(glb, name))[0] <= px1 + 0.5
        and py0 - 0.5 <= inner_centre(model_xy_range(glb, name))[1] <= py1 + 0.5
        for name in ("paifang_1", "paifang_2", "paifang_3")
    )

    geometry_ok = (
        0.4 <= bust_bottom <= 0.75
        and 2.0 <= bust_top <= 3.6
        and 0.4 <= flute_bottom <= 0.75
        and 2.0 <= flute_top <= 3.2
        and 3.0 <= paifang_top <= 5.0
        and water_top <= 1.2
    )
    # north-up re-layout: bust in the library forecourt, pond west of the
    # library (not the old north-gate axis), flute on the west sports lawn.
    placement_ok = (
        70.0 <= bust_x <= 80.0 and 120.0 <= bust_y <= 135.0
        and 45.0 <= water_x <= 65.0 and 90.0 <= water_y <= 110.0
        and -30.0 <= flute_x <= -10.0 and -105.0 <= flute_y <= -85.0
        and portals_in_water
    )
    report.add(
        "model.landscape",
        geometry_ok and placement_ok,
        f"bust {bust_bottom:.1f}-{bust_top:.1f} m at ({bust_x:.1f},{bust_y:.1f}); "
        f"flute {flute_bottom:.1f}-{flute_top:.1f} m at ({flute_x:.1f},{flute_y:.1f}); "
        f"pond top {water_top:.1f} m at ({water_x:.1f},{water_y:.1f}); "
        f"paifang top {paifang_top:.1f} m, in-pond={portals_in_water}",
    )


def verify_sign_geometry(report: Report, glb: dict) -> None:
    """Ticket 04 (batch 3): signage nodes exist, sized, mounted and oriented.

    Covers the [V] sign set from the plan/3D map: north-gate name wall (gate_zh
    + gate_en), the roof name pair on the crescent (zong_sign_l/r), the library
    vertical name column + backing wall, the gym sign and the 3x8 teaching
    motto blocks. The bitmap wiring of the sign materials is asserted separately
    by model.sign_wiring / sign_uv_orientation.
    """
    bounds = glb["node_bounds"]
    required = (
        "gate_zh", "gate_en", "zong_sign_l", "zong_sign_r",
        "library_sign", "library_sign_wall", "gym_sign",
    )
    missing = missing_parts(bounds, required)
    if missing:
        report.add("model.sign_geometry", False, "missing: " + ", ".join(missing))
        return

    # part_size -> (x, y-up, z-deep); index [1] is the vertical dimension.
    gate_zh_h = part_size(bounds, "gate_zh")[1]
    gate_en_h = part_size(bounds, "gate_en")[1]
    zong_h = part_size(bounds, "zong_sign_l")[1]
    gym_h = part_size(bounds, "gym_sign")[1]
    lib = part_size(bounds, "library_sign")
    gate_zh_bottom = part_bottom(bounds, "gate_zh")
    lib_bottom = part_bottom(bounds, "library_sign")

    # library_sign is the vertical name column: tall (up) >> its footprint.
    lib_vertical = lib[1] > 6.0 and lib[1] > lib[0] * 4.0
    # backing wall spans the sign vertically.
    lib_wall_ok = (
        part_bottom(bounds, "library_sign_wall") <= lib_bottom + 0.3
        and part_top(bounds, "library_sign_wall")
        >= part_top(bounds, "library_sign") - 0.3
    )
    motto = instance_names(glb, ("teach_1_motto", "teach_2_motto", "teach_3_motto"))
    geometry_ok = (
        1.5 <= gate_zh_h <= 2.2
        and 0.4 <= gate_en_h <= 0.8
        and 2.0 <= zong_h <= 2.8
        and 1.6 <= gym_h <= 2.2
        and 2.4 <= gate_zh_bottom <= 3.2
        and lib_vertical and lib_wall_ok
        and len(motto) == 24
    )
    report.add(
        "model.sign_geometry",
        geometry_ok,
        f"gate_zh {gate_zh_h:.2f} m @z{gate_zh_bottom:.2f}, gate_en {gate_en_h:.2f} m, "
        f"zong {zong_h:.2f} m, gym {gym_h:.2f} m, library vertical={lib_vertical} "
        f"wall={lib_wall_ok}, motto={len(motto)}",
    )


def verify_landscape_detail(report: Report, glb: dict) -> None:
    """Ticket 04 (batch 3): street furniture present, grounded, sized and placed.

    model.landscape already asserts the bust/flute/water/paifang set; this guard
    covers the surrounding furniture and green edges: benches, bins, gate
    bollards, plaza/road lamps, the ground-surface accessories and the hedge
    runs. Counts and z-ranges are read from the GLB node bounds, not source.
    """
    bounds = glb["node_bounds"]
    counts = {
        "bench": len([n for n in bounds if n.startswith("land_bench_")]),
        "bin": len([n for n in bounds if n.startswith("land_bin_")]),
        "bollard": len([n for n in bounds if n.startswith("plaza_bollard_")]),
        "plaza_lamp": len([n for n in bounds if n.startswith("plaza_lamp_")]),
        "road_lamp": len([n for n in bounds if n.startswith("road_lamp_")]),
    }
    expected = {"bench": 3, "bin": 4, "bollard": 11, "plaza_lamp": 8, "road_lamp": 31}
    count_ok = all(counts[k] == expected[k] for k in expected)

    furniture = (
        [n for n in bounds if n.startswith("land_bench_")]
        + [n for n in bounds if n.startswith("land_bin_")]
        + [n for n in bounds if n.startswith("plaza_bollard_")]
        + [n for n in bounds if n.startswith("plaza_lamp_")]
        + [n for n in bounds if n.startswith("road_lamp_")]
    )
    grounded = [n for n in furniture if not 0.40 <= part_bottom(bounds, n) <= 0.75]

    surface = ("land_tree_grate", "land_water_coping", "land_drain_grate",
               "land_planter_kerb", "land_bollard_collar")
    surface_missing = missing_parts(bounds, surface)

    hedges = ("entry_hedge_e", "south_hedge", "gate_hedge", "park_hedge",
              "dorm_court_hedge_0", "dorm_court_hedge_1", "dorm_court_hedge_2")
    hedge_missing = missing_parts(bounds, hedges)
    hedge_ok = (
        not hedge_missing
        and all(
            0.0 <= part_bottom(bounds, n) <= 0.60
            and 0.85 <= part_top(bounds, n) <= 1.50
            for n in hedges if n in bounds
        )
    )

    ok = count_ok and not grounded and not surface_missing and hedge_ok
    report.add(
        "model.landscape_detail",
        ok,
        f"bench={counts['bench']} bin={counts['bin']} bollard={counts['bollard']} "
        f"plaza_lamp={counts['plaza_lamp']} road_lamp={counts['road_lamp']}"
        + (f"; not grounded: {', '.join(grounded[:4])}" if grounded else "; all grounded")
        + ("" if not surface_missing else "; missing surface: " + ", ".join(surface_missing[:3]))
        + ("" if hedge_ok else "; hedges: " + ", ".join(hedge_missing[:3])),
    )


# The violin statue ships as a separate named component so it can be counted and
# guard-tested independently of the seated flute player (flute_*).
VIOLIN_STATUE_NODES = (
    "violin_statue_base", "violin_statue_dress", "violin_statue_waist",
    "violin_statue_shoulders", "violin_statue_head", "violin_statue_arm_l",
    "violin_statue_violin", "violin_statue_arm_r", "violin_statue_bow",
)


def musician_statue_signature(glb: dict) -> tuple[bool, str]:
    """Ticket real-photo-05: both musician statues are present and grounded.

    The 2026 official photo 11 settles a standing female violinist (full-length
    dress, violin at the cheek, bow in the right hand) as a second musician
    statue on the entrance-plaza lawn.  The seated flute player (flute_*) already
    exists; this guard asserts BOTH named figure families exist (musician statue
    count == 2), that the violin figure's named parts are all present, that it is
    grounded on its base, sized like the flute figure and placed on the front
    lawn south-west of the entrance amphitheater (position approximate, design
    section 02).
    """
    bounds = glb["node_bounds"]
    missing = missing_parts(bounds, VIOLIN_STATUE_NODES)
    if missing:
        return False, "violin statue missing: " + ", ".join(missing)

    flute_present = any(n.startswith("flute_") for n in bounds)
    violin_present = any(n.startswith("violin_statue_") for n in bounds)
    musicians = int(flute_present) + int(violin_present)
    if musicians != 2:
        return False, (
            f"musician statue count={musicians} (flute={flute_present}, "
            f"violin={violin_present}); expected 2"
        )

    base_bottom = part_bottom(bounds, "violin_statue_base")
    figure_top = max(
        part_top(bounds, "violin_statue_head"),
        part_top(bounds, "violin_statue_violin"),
    )
    if not (0.40 <= base_bottom <= 0.75):
        return False, f"violin base bottom {base_bottom:.2f} not grounded (0.40-0.75)"
    if not (2.0 <= figure_top <= 3.2):
        return False, f"violin figure top {figure_top:.2f} m outside 2.0-3.2"

    vx, vy = inner_centre(model_xy_range(glb, "violin_statue_base"))
    if not (0.0 <= vx <= 40.0 and 140.0 <= vy <= 172.0):
        return False, f"violin statue at ({vx:.1f},{vy:.1f}) off the plaza lawn"

    # The two statues must be distinct figures, not collocated.
    fx, fy = inner_centre(model_xy_range(glb, "flute_base"))
    if abs(vx - fx) < 2.0 and abs(vy - fy) < 2.0:
        return False, f"violin statue at ({vx:.1f},{vy:.1f}) collocated with flute"

    return True, (
        f"musician statues=2 (flute + violin); violin at ({vx:.1f},{vy:.1f}), "
        f"base {base_bottom:.2f}-{figure_top:.2f} m"
    )


def verify_musician_statue_count(report: Report, glb: dict) -> None:
    """Ticket real-photo-05: model carries both musician statues (count == 2)."""
    ok, detail = musician_statue_signature(glb)
    report.add("model.musician_statue_count", ok, detail)


# Ticket real-photo-04: the minimal 创新创业 glass building near the entrance.
# Decorative-approximate (no plan basis, only photo 11's background glimpse), so
# it is deliberately NOT a collision volume and its position is marked [?].
GLASS_INNOV_NODES = (
    "glass_innov_base", "glass_innov_body", "glass_innov_cornice",
    "glass_innov_mullion", "glass_innov_transom", "glass_innov_banner",
)


def glass_innovation_signature(glb: dict) -> tuple[bool, str]:
    """Ticket real-photo-04: the glass innovation building is present on the
    front lawn east of the violin statue, with the 大众创业 万众创新 banner.

    The building reuses the shared "glass" curtain-wall material, carries a
    wired sign material on the banner, sits in the documented approximate slot
    (clear of the zong crescent, step_first, the statue and the tree belt) and
    is excluded from the walkthrough collision manifest (checked separately by
    the manifest contract; this guard only proves the model geometry).
    """
    bounds = glb["node_bounds"]
    missing = missing_parts(bounds, GLASS_INNOV_NODES)
    if missing:
        return False, "glass innovation building missing: " + ", ".join(missing)

    mats = glb.get("node_materials", {})
    if "glass" not in mats.get("glass_innov_body", set()):
        return False, "glass innovation body lacks the glass curtain-wall material"
    if "sign_innov_cn" not in mats.get("glass_innov_banner", set()):
        return False, "glass innovation banner lacks the sign_innov_cn material"

    bx0, bx1, by0, by1 = model_xy_range(glb, "glass_innov_base")
    width = bx1 - bx0
    depth = by1 - by0
    if not (16.0 <= width <= 24.0 and 10.0 <= depth <= 18.0):
        return False, f"glass innovation footprint {width:.1f}x{depth:.1f} m off the massing"

    cx, cy = inner_centre((bx0, bx1, by0, by1))
    if not (25.0 <= cx <= 52.0 and 132.0 <= cy <= 152.0):
        return False, f"glass innovation at ({cx:.1f},{cy:.1f}) off the front-lawn slot"

    banner_bottom = part_bottom(bounds, "glass_innov_banner")
    body_top = part_top(bounds, "glass_innov_body")
    if not (1.5 <= banner_bottom <= 12.0):
        return False, f"banner bottom {banner_bottom:.2f} m not on the facade"

    return True, (
        f"glass innovation building {width:.1f}x{depth:.1f} m at ({cx:.1f},{cy:.1f}); "
        f"banner {banner_bottom:.2f}-{part_top(bounds, 'glass_innov_banner'):.2f} m; "
        f"body {body_top:.1f} m"
    )


def verify_glass_innovation_building(report: Report, glb: dict) -> None:
    """Ticket real-photo-04: model carries the glass innovation building + banner."""
    ok, detail = glass_innovation_signature(glb)
    report.add("model.glass-innovation-building", ok, detail)


def verify_plaza_radial(report: Report, glb: dict) -> None:
    """Ticket 04 (batch 3): [V] radial bands on the fan plaza (0.3 m, 6 deg).

    The fan apex is derived from the plaza_fan footprint (south straight-edge
    midpoint), so no absolute coordinate window is hard-coded; the guard checks
    the 16-band count, the 6-degree radial spacing and that every band sits on
    the fan surface and inside its footprint.
    """
    bounds = glb["node_bounds"]
    if "plaza_fan" not in bounds:
        report.add("model.plaza_radial", False, "missing plaza_fan")
        return
    stripes = sorted(
        (n for n in bounds if n.startswith("stripe_")),
        key=lambda n: int(n.split("_")[1]),
    )
    fan = model_xy_range(glb, "plaza_fan")
    fx0, fx1, fy0, fy1 = fan
    pivot = ((fx0 + fx1) / 2, fy0)
    angles = []
    bad_z = []
    outside = []
    for n in stripes:
        low, high = bounds[n]
        cx = (low[0] + high[0]) / 2
        cy = -(low[2] + high[2]) / 2
        angles.append(math.degrees(math.atan2(cx - pivot[0], cy - pivot[1])))
        if not (0.70 <= low[1] <= 0.80 and 0.70 <= high[1] <= 0.80):
            bad_z.append(n)
        if not (fx0 - 1.0 <= cx <= fx1 + 1.0 and fy0 - 1.0 <= cy <= fy1 + 1.0):
            outside.append(n)
    angles.sort()
    gaps = [angles[i + 1] - angles[i] for i in range(len(angles) - 1)]
    count_ok = len(stripes) == 16
    spacing_ok = (
        len(angles) == 16
        and -46.0 <= angles[0] <= -44.0
        and 44.0 <= angles[-1] <= 46.0
        and all(5.0 <= g <= 7.0 for g in gaps)
    )
    ok = count_ok and spacing_ok and not bad_z and not outside
    span = f"{angles[0]:.1f}..{angles[-1]:.1f} deg" if angles else "none"
    report.add(
        "model.plaza_radial",
        ok,
        f"{len(stripes)} radial bands @6deg from ({pivot[0]:.0f},{pivot[1]:.0f}); "
        f"span {span}"
        + ("" if not bad_z else "; z off-fan: " + ", ".join(bad_z[:3]))
        + ("" if not outside else "; outside fan: " + ", ".join(outside[:3])),
    )


def verify_title_compass(report: Report, glb: dict) -> None:
    """Ticket 06: the base title plate and compass stay present and legible."""
    bounds = glb["node_bounds"]
    names = ("title_plaque", "title_text", "compass_ring", "compass_face",
             "compass_arrow", "compass_n")
    missing = [name for name in names if name not in bounds]
    if missing:
        report.add("model.title_compass", False, "missing: " + ", ".join(missing))
        return
    title_low, title_high = bounds["title_text"]
    compass_low, compass_high = bounds["compass_ring"]
    title_width = title_high[0] - title_low[0]
    n_width = bounds["compass_n"][1][0] - bounds["compass_n"][0][0]
    compass_width = compass_high[0] - compass_low[0]
    on_base = all(
        bounds[name][0][1] <= 0.6 for name in ("title_text", "compass_face", "compass_n")
    )
    report.add(
        "model.title_compass",
        title_width >= 20.0 and compass_width >= 10.0 and n_width >= 2.4 and on_base,
        f"title text {title_width:.1f} m wide; compass {compass_width:.1f} m "
        f"(N glyph {n_width:.1f} m); on base={on_base}",
    )


def verify_a_detail(report: Report, glb: dict) -> None:
    """Ticket 01: reusable A-level facade detail is present and correctly scaled."""
    bounds = glb["node_bounds"]

    counts = {
        "library windows": instance_count(glb, "library_win_frame"),
        "library panes": instance_count(glb, "library_win_glass"),
        "top small windows": instance_count(glb, "library_top_window"),
        "top small panes": instance_count(glb, "library_top_glass"),
    }
    count_ok = (
        counts["library windows"] >= 60
        and counts["library panes"] >= 60
        and counts["top small windows"] >= 10
        and counts["top small panes"] >= 10
    )

    exact = (
        "library_spandrel", "library_canopy_glass", "library_steps",
        "library_pergola_cap", "library_pergola_brace", "library_pergola_slat",
        "library_roof_railing", "library_roof_ac",
        "hall_body", "hall_colonnade", "hall_belt_maroon", "hall_belt_blue",
        "hall_cornice", "hall_roof", "hall_dome", "hall_dome_ribs",
        "hall_finial", "hall_canopy", "hall_steps",
    )
    missing = missing_parts(bounds, exact)
    if missing:
        report.add("model.a_detail", False, "missing: " + ", ".join(missing))
        return

    def width(name: str) -> float:
        low, high = bounds[name]
        return max(high[0] - low[0], high[2] - low[2])

    hall_diameter = width("hall_cornice")
    hall_height = part_top(bounds, "hall_dome") - part_bottom(bounds, "hall_body")
    dome_width = width("hall_dome")
    dome_rise = part_top(bounds, "hall_dome") - part_bottom(bounds, "hall_dome")
    spandrel_top = part_top(bounds, "library_spandrel")
    spandrel_bottom = part_bottom(bounds, "library_spandrel")
    top_bound_names = [
        name for name in glb["names"]
        if name.startswith("library_top_window_") and name in bounds
    ]
    top_window_bottom = min((bounds[name][0][1] for name in top_bound_names), default=-1.0)
    geometry_ok = (
        15.0 <= hall_diameter <= 20.0
        and 10.0 <= hall_height <= 15.0
        and 8.0 <= dome_width <= 12.0
        and 2.0 <= dome_rise <= 3.8
        and spandrel_bottom <= 1.0
        and spandrel_top >= 12.5
        and top_window_bottom >= 16.0
    )
    report.add(
        "model.a_detail",
        count_ok and geometry_ok,
        f"{counts['library windows']} window frames + {counts['library panes']} panes, "
        f"{counts['top small windows']} top-window groups; "
        f"library spandrel z {spandrel_bottom:.2f}..{spandrel_top:.2f}, "
        f"top windows from z {top_window_bottom:.2f}; "
        f"hall dia {hall_diameter:.1f} m, height {hall_height:.1f} m, "
        f"dome {dome_width:.1f} m / rise {dome_rise:.1f} m",
    )


def hall_entry_signature(
    glb: dict, center: tuple[float, float] | None = None
) -> tuple[bool, str]:
    """Ticket 08: round exhibition hall at 10-12 m with a ribbon ring.

    Shared by the main-scene guard and the north-gate close-up layout check so
    the two copies cannot drift.  The centre stays fixed, the white cornice,
    maroon/blue belts, colonnade and green ribbed dome stay in order, and a
    dark glass ribbon ring sits directly below the cornice.
    """
    bounds = glb["node_bounds"]
    mats = glb.get("node_materials", {})
    parts = (
        "hall_body", "hall_glass", "hall_upper", "hall_belt_maroon",
        "hall_belt_blue", "hall_ribbon", "hall_cornice", "hall_roof",
        "hall_dome", "hall_dome_ribs", "hall_finial", "hall_colonnade",
    )
    missing = missing_parts(bounds, parts)
    if missing:
        return False, "missing: " + ", ".join(missing)

    def width(name: str) -> float:
        low, high = bounds[name]
        return max(high[0] - low[0], high[2] - low[2])

    hall_diameter = width("hall_cornice")
    hall_height = part_top(bounds, "hall_finial") - part_bottom(bounds, "hall_body")
    dome_height = part_top(bounds, "hall_dome") - part_bottom(bounds, "hall_body")
    dome_width = width("hall_dome")
    dome_rise = part_top(bounds, "hall_dome") - part_bottom(bounds, "hall_dome")
    ribbon_width = width("hall_ribbon")
    ribbon_bottom = part_bottom(bounds, "hall_ribbon")
    ribbon_top = part_top(bounds, "hall_ribbon")
    arm_bottom = part_bottom(bounds, "hall_cornice")
    arm_top = part_top(bounds, "hall_cornice")

    center_ok = True
    hall_mid = _rect_centre(glb, "hall_body")
    if center is not None:
        center_ok = (
            abs(hall_mid[0] - center[0]) <= 0.25
            and abs(hall_mid[1] - center[1]) <= 0.25
        )

    height_ok = (
        10.0 <= hall_height <= 12.0
        and 10.0 <= dome_height <= 12.0
        and 15.0 <= hall_diameter <= 20.0
        and 8.0 <= dome_width <= 12.0
        and 2.0 <= dome_rise <= 3.8
    )
    ring_ok = (
        "ribbon_glass" in mats.get("hall_ribbon", set())
        and width("hall_upper") + 0.10 <= ribbon_width <= hall_diameter - 0.30
        and 0.5 <= ribbon_top - ribbon_bottom <= 1.1
        and abs(ribbon_bottom - part_top(bounds, "hall_upper")) <= 0.06
        and abs(arm_bottom - ribbon_top) <= 0.06
        and abs(part_bottom(bounds, "hall_dome") - part_top(bounds, "hall_roof")) <= 0.08
        and part_bottom(bounds, "hall_belt_maroon") <= part_bottom(bounds, "hall_belt_blue") + 0.05
        and part_bottom(bounds, "hall_belt_blue") <= part_bottom(bounds, "hall_upper") + 0.05
        and part_bottom(bounds, "hall_upper") <= part_top(bounds, "hall_belt_blue") + 0.05
        and abs(part_bottom(bounds, "hall_belt_maroon") - part_top(bounds, "hall_glass")) <= 0.10
    )
    order_ok = (
        "hall_white" in mats.get("hall_cornice", set())
        and "hall_white" in mats.get("hall_colonnade", set())
        and "maroon" in mats.get("hall_belt_maroon", set())
        and "hall_blue" in mats.get("hall_belt_blue", set())
        and "dome_green" in mats.get("hall_dome", set())
        and part_top(bounds, "hall_colonnade") <= part_bottom(bounds, "hall_belt_maroon") + 0.15
        and 4.2 <= part_top(bounds, "hall_colonnade") <= 5.1
        and part_bottom(bounds, "hall_colonnade") <= 0.7
        and ribbon_bottom >= part_top(bounds, "hall_belt_blue") - 0.05
        and arm_top <= part_bottom(bounds, "hall_dome") + 0.10
        and part_bottom(bounds, "hall_roof") <= arm_top + 0.08
        and abs(part_top(bounds, "hall_finial") - part_top(bounds, "hall_dome")) <= 0.5
    )

    ok = center_ok and height_ok and ring_ok and order_ok
    detail = (
        f"centre ({hall_mid[0]:.1f},{hall_mid[1]:.1f})"
        + (f" expected ({center[0]:.1f},{center[1]:.1f})" if center is not None else "")
        + f"; height {hall_height:.2f} m (dome {dome_height:.2f} m), dia "
        f"{hall_diameter:.1f} m; ribbon {ribbon_width:.1f} m z "
        f"{ribbon_bottom:.2f}..{ribbon_top:.2f} under white cornice z "
        f"{arm_bottom:.2f}..{arm_top:.2f}; dome {dome_width:.1f} m / rise "
        f"{dome_rise:.2f} m; centre_ok={center_ok} height_ok={height_ok} "
        f"ring_ok={ring_ok} order_ok={order_ok}"
    )
    return ok, detail


def library_tower_signature(glb: dict) -> tuple[bool, str]:
    """Ticket 08: library rooftop stair tower is an open four-post white frame.

    Shared by the main-scene guard and the library close-up layout check.
    The frame occupies the old 5x5x4.2 m envelope, exposes four posts plus
    top perimeter beams (>=8 box members, not a solid block), carries a
    separate white cap, keeps the compact rear louver, and preserves the
    pergola, terracotta end wall, bronze vertical sign, glass slot and entry.
    """
    bounds = glb["node_bounds"]
    verts = glb.get("node_vertices", {})
    mats = glb.get("node_materials", {})
    parts = (
        "library_roof_tower", "library_roof_tower_beam", "library_roof_tower_cap",
        "library_c_roof_tower_louver",
        "library_steps", "library_canopy", "library_canopy_glass",
        "library_door", "library_glass", "library_sign", "library_orange",
        "library_trellis_post", "library_trellis_beam", "library_trellis_beam2",
        "library_pergola_cap", "library_pergola_slat",
    )
    missing = missing_parts(bounds, parts)
    if missing:
        return False, "missing: " + ", ".join(missing)

    frame = part_size(bounds, "library_roof_tower")
    beam = part_size(bounds, "library_roof_tower_beam")
    cap = part_size(bounds, "library_roof_tower_cap")
    frame_boxes = round(verts.get("library_roof_tower", 0) / 24.0)
    frame_rect = model_xy_range(glb, "library_roof_tower")
    louver_rect = model_xy_range(glb, "library_c_roof_tower_louver")
    louver_size = part_size(bounds, "library_c_roof_tower_louver")
    louver_boxes = round(verts.get("library_c_roof_tower_louver", 0) / 24.0)
    tower_mid = inner_centre(frame_rect)
    louver_mid = inner_centre(louver_rect)

    frame_ok = (
        frame_boxes >= 4
        and 4.8 <= frame[0] <= 5.2 and 4.8 <= frame[2] <= 5.2
        and 4.0 <= frame[1] <= 4.4
        and 20.6 <= part_bottom(bounds, "library_roof_tower") <= 20.9
        and 24.85 <= part_top(bounds, "library_roof_tower") <= 25.1
        and "white" in mats.get("library_roof_tower", set())
        and 4.8 <= beam[0] <= 5.2 and 4.8 <= beam[2] <= 5.2
        and 0.35 <= beam[1] <= 0.55
        and 24.45 <= part_bottom(bounds, "library_roof_tower_beam") <= 24.65
        and abs(part_top(bounds, "library_roof_tower_beam")
                - part_top(bounds, "library_roof_tower")) <= 0.06
        and "white" in mats.get("library_roof_tower_beam", set())
    )
    cap_ok = (
        5.5 <= cap[0] <= 6.1 and 5.5 <= cap[2] <= 6.1
        and 0.30 <= cap[1] <= 0.50
        and abs(part_bottom(bounds, "library_roof_tower_cap")
                - part_top(bounds, "library_roof_tower")) <= 0.06
        and 25.2 <= part_top(bounds, "library_roof_tower_cap") <= 25.55
        and "white" in mats.get("library_roof_tower_cap", set())
    )
    horizontal = (louver_size[0], louver_size[2])
    louver_ok = (
        louver_boxes >= 7
        and min(horizontal) <= 0.35 and max(horizontal) <= 2.4
        and louver_rect[0] >= frame_rect[0] - 0.2
        and louver_rect[1] <= frame_rect[1] + 0.2
        and louver_rect[2] >= frame_rect[2] - 0.2
        and louver_rect[3] <= frame_rect[3] + 0.2
        and louver_mid[0] < tower_mid[0] - 1.0
        and "white" in mats.get("library_c_roof_tower_louver", set())
    )
    entry_ok = (
        max(part_size(bounds, "library_steps")[0],
            part_size(bounds, "library_steps")[2]) >= 6.0
        and part_top(bounds, "library_canopy") >= 4.5
        and part_top(bounds, "library_sign") >= 17.0
        and part_top(bounds, "library_glass") >= 19.0
        and "orange" in mats.get("library_orange", set())
        and "white" in mats.get("library_trellis_post", set())
        and "white" in mats.get("library_pergola_slat", set())
    )
    ok = frame_ok and cap_ok and louver_ok and entry_ok
    detail = (
        f"tower {frame[0]:.1f}x{frame[2]:.1f} m z "
        f"{part_bottom(bounds, 'library_roof_tower'):.1f}.."
        f"{part_top(bounds, 'library_roof_tower'):.1f}, {frame_boxes} posts + "
        f"top beams z {part_bottom(bounds, 'library_roof_tower_beam'):.2f}.."
        f"{part_top(bounds, 'library_roof_tower_beam'):.2f}; "
        f"cap {cap[0]:.1f}x{cap[2]:.1f} top "
        f"{part_top(bounds, 'library_roof_tower_cap'):.1f}; louver "
        f"{max(horizontal):.1f}x{min(horizontal):.2f} m x {louver_boxes} slats at "
        f"({louver_mid[0]:.1f},{louver_mid[1]:.1f}); frame_ok={frame_ok} "
        f"cap_ok={cap_ok} louver_ok={louver_ok} entry_ok={entry_ok}"
    )
    return ok, detail


# Entry colour tower (ticket 02 / real-photo revision delta 4): the four
# crossbars read blue/yellow/red/green bottom -> top.  The official 2026 photo 03
# close-up is the authority; the photo 06 panoramic read low-res the other way
# round and the close-up wins.  The kit is mirrored in gate.sculta.
TOWER_BAR_NODES = ("tower_bar_1", "tower_bar_2", "tower_bar_3", "tower_bar_4")
TOWER_BAR_ORDER = ("blue", "yellow", "red", "green")
TOWER_BAR_COLOURS: dict[str, tuple[float, float, float]] = {
    "blue": (0.29, 0.50, 0.65),
    "yellow": (0.91, 0.70, 0.23),
    "red": (0.72, 0.18, 0.14),
    "green": (0.37, 0.62, 0.42),
}
# Half the closest pairwise distance in the kit (blue/green, 0.27), so a factor
# further away from every reference is not a crossbar colour at all.
TOWER_BAR_TOLERANCE = 0.12


def _srgb_to_linear(value: float) -> float:
    """sRGB channel -> linear, the space glTF stores baseColorFactor in.

    sculta writes the scene's sRGB colours as linear factors, so a guard that
    compared the raw GLB factors against the sRGB scene values would misread
    every colour.
    """
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


_TOWER_BAR_COLOUR_LINEAR: dict[str, tuple[float, float, float]] = {
    name: tuple(_srgb_to_linear(v) for v in rgb)
    for name, rgb in TOWER_BAR_COLOURS.items()
}


def nearest_tower_bar_colour(factor: list[float]) -> tuple[str, float]:
    """Closest crossbar-kit colour (linear space) and its Euclidean distance."""
    best_name, best_dist = "", math.inf
    for name, reference in _TOWER_BAR_COLOUR_LINEAR.items():
        dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(factor, reference)))
        if dist < best_dist:
            best_name, best_dist = name, dist
    return best_name, best_dist


def tower_bar_colour_signature(glb: dict) -> tuple[bool, str]:
    """Ticket 02: entry tower crossbars are blue/yellow/red/green bottom -> top.

    Asserts the material colour of each named crossbar node ordered by height, so
    a reorder of the shared crossbar kit reddens here.  Colours are read per node
    rather than by material name because sculta reuses names: ``tower_red`` also
    colours the tower base with a brighter factor.
    """
    bounds = glb["node_bounds"]
    colour_factors = glb.get("node_colour_factors", {})
    missing = missing_parts(bounds, TOWER_BAR_NODES)
    if missing:
        return False, "missing: " + ", ".join(missing)

    ordered = sorted(TOWER_BAR_NODES, key=lambda node: part_bottom(bounds, node))
    heights = [part_bottom(bounds, node) for node in ordered]
    if any(below >= above for below, above in zip(heights, heights[1:])):
        return False, "crossbars not at distinct heights: " + ", ".join(
            f"{h:.2f}" for h in heights
        )

    problems: list[str] = []
    seen: list[str] = []
    for node, expected in zip(ordered, TOWER_BAR_ORDER):
        factors = colour_factors.get(node) or []
        if not factors:
            problems.append(f"{node}: no material colour")
            continue
        name, dist = nearest_tower_bar_colour(factors[0])
        seen.append(f"{node}={name}")
        if dist > TOWER_BAR_TOLERANCE:
            problems.append(f"{node}: colour {factors[0]} is not a crossbar colour")
        if name != expected:
            problems.append(f"{node}: {name} where {expected} is expected")
    if problems:
        return False, "; ".join(problems)
    return True, (
        f"bottom->top {seen}; expected " + "/".join(TOWER_BAR_ORDER)
    )


def verify_entry_landmarks(report: Report, glb: dict) -> None:
    """Ticket 08: round-hall height/ribbon ring and library open roof tower."""
    hall_ok, hall_detail = hall_entry_signature(glb, center=(104.0, 204.0))
    tower_ok, tower_detail = library_tower_signature(glb)
    report.add(
        "model.entry_landmarks",
        hall_ok and tower_ok,
        f"round hall: {hall_detail}; library tower: {tower_detail}",
    )


def verify_tower_bar_colour_order(report: Report, glb: dict) -> None:
    """Ticket 02: entry tower crossbars read blue/yellow/red/green bottom -> top."""
    ok, detail = tower_bar_colour_signature(glb)
    report.add("model.tower_bar_colour_order", ok, detail)


def slogan_east_wing_signature(glb: dict) -> tuple[bool, str]:
    """Real-photo ticket 03: entrance complex east wing + orange slogan.

    Photo 06 settles the slogan as the entrance complex's east wing rather than a
    standalone block, so the wing must be joined to the crescent's east arm
    (overlapping ``zong_seg_9`` by a metre or more) and sit south of the central
    glass lobby / round hall so it reads as ONE continuous complex.  A roof
    overhang projects from the wing's south roof edge and carries the
    「教育要面向现代化 面向世界 面向未来」 sign, readable from the south.

    Shared by the main-scene guard and ``test_verify_guards.py`` so the
    red/green transition stays provable from an in-memory GLB.
    """
    bounds = glb["node_bounds"]
    required = ("zong_east_wing", "zong_east_wing_overhang", "zong_slogan_banner")
    missing = missing_parts(bounds, required)
    if missing:
        return False, "missing: " + ", ".join(missing)

    wing = model_xy_range(glb, "zong_east_wing")
    wing_h = part_top(bounds, "zong_east_wing") - part_bottom(bounds, "zong_east_wing")
    wing_w = wing[1] - wing[0]
    wing_d = wing[3] - wing[2]

    seg9 = model_xy_range(glb, "zong_seg_9") if "zong_seg_9" in bounds else None
    glass = model_xy_range(glb, "zong_glass") if "zong_glass" in bounds else None

    problems: list[str] = []
    # Mass/height: ~24.5 m block at the crescent's height (0.5..25.3).
    if not 21.0 <= wing_h <= 27.0:
        problems.append(f"wing height {wing_h:.1f} m not ~24.5")
    if not 21.0 <= wing_w <= 28.0:
        problems.append(f"wing width {wing_w:.1f} m not ~24.5")
    if not 26.0 <= wing_d <= 34.0:
        problems.append(f"wing depth {wing_d:.1f} m not ~30")

    # Joined to the crescent east arm -> one continuous complex.
    if seg9 is not None:
        overlap = seg9[1] - wing[0]          # seg9.x1 - wing.x0
        if overlap < 1.0:
            problems.append(f"wing not joined to crescent (overlap {overlap:.2f} m)")
    else:
        problems.append("zong_seg_9 missing")

    # South of the central glass lobby so the hall/lobby stay clear behind it.
    if glass is not None:
        if wing[3] > glass[2] + 0.5:
            problems.append(f"wing north edge {wing[3]:.1f} passes the glass lobby")
    else:
        problems.append("zong_glass missing")

    # The overhang sits on the wing's south roof edge and carries the banner.
    overhang = model_xy_range(glb, "zong_east_wing_overhang")
    if not (overhang[2] < wing[2] - 1.0):
        problems.append("overhang does not project south of the wing")
    if not (part_bottom(bounds, "zong_east_wing_overhang") >= wing_h + part_bottom(bounds, "zong_east_wing") - 0.6):
        problems.append("overhang not at the wing roof")

    banner = model_xy_range(glb, "zong_slogan_banner")
    banner_bottom = part_bottom(bounds, "zong_slogan_banner")
    banner_h = part_top(bounds, "zong_slogan_banner") - banner_bottom
    if not (banner[3] <= wing[2] + 0.3):
        problems.append("slogan banner not south of the wing")
    if not (banner[2] < wing[2]):
        problems.append("slogan banner not in front of the wing")
    if not (1.0 <= banner_h <= 2.4):
        problems.append(f"slogan banner height {banner_h:.2f} m not ~1.6")
    banner_ok = False
    banner_bottom_ok = False
    if "zong_slogan_banner" in glb.get("node_materials", {}):
        banner_ok = "sign_zong_slogan_cn" in glb["node_materials"]["zong_slogan_banner"]
        banner_bottom_ok = abs(banner_bottom - (part_bottom(bounds, "zong_east_wing") + wing_h)) <= 0.4
    if not banner_ok:
        problems.append("slogan banner does not carry the sign_zong_slogan_cn material")
    if not banner_bottom_ok:
        problems.append("slogan banner not seated on the roof")

    if problems:
        return False, "; ".join(problems)
    return True, (
        f"wing {wing_w:.1f}x{wing_d:.1f} m h={wing_h:.1f} m; "
        f"joined to crescent (overlap {seg9[1] - wing[0]:.2f} m); "
        f"overhang at z={part_bottom(bounds, 'zong_east_wing_overhang'):.1f}; "
        f"slogan banner {banner[1] - banner[0]:.1f} m wide h={banner_h:.2f} m"
    )


def verify_slogan_east_wing(report: Report, glb: dict) -> None:
    """Real-photo ticket 03: east wing + orange slogan sign geometry."""
    ok, detail = slogan_east_wing_signature(glb)
    report.add("model.slogan_east_wing", ok, detail)


def verify_a_dorm(report: Report, glb: dict) -> None:
    """Ticket 02: dorm roofs and windows (solar, tanks, pergolas, machine rooms)."""
    bounds = glb["node_bounds"]

    # --- dormitories ------------------------------------------------------
    dorm_required = (
        "dorm_solar_0", "dorm_solar_15", "tank_0", "tank_7",
        "dorm_pergola_0", "dorm_pergola_5", "dorm_machine_0", "dorm_machine_2",
        "dorm_parapet_0", "dorm_parapet_7",
        "dorm_conn_parapet_0", "dorm_conn_parapet_2",
    )
    missing = missing_parts(bounds, dorm_required)
    solar_n = instance_count(glb, "dorm_solar")
    pergola_n = instance_count(glb, "dorm_pergola")
    machine_n = instance_count(glb, "dorm_machine")
    win_n = instance_count(glb, "dorm_win_frame")
    pane_n = instance_count(glb, "dorm_win_glass")
    if missing:
        report.add("model.a_dorm", False, "missing: " + ", ".join(missing))
    else:
        solar_w, _, solar_d = part_size(bounds, "dorm_solar_0")
        tank_w, tank_h, _ = part_size(bounds, "tank_0")
        tank_top = part_top(bounds, "tank_0")
        pergola_top = part_top(bounds, "dorm_pergola_0")
        machine_top = part_top(bounds, "dorm_machine_0")
        parapet_top = part_top(bounds, "dorm_parapet_0")
        geom_ok = (
            solar_n == 16 and pergola_n >= 6 and machine_n >= 3
            and win_n >= 48 and pane_n >= 48
            and 36.5 <= part_size(bounds, "dorm_win_frame_0_0")[0] <= 38.5
            and 14.0 <= solar_w <= 17.0 and 5.5 <= solar_d <= 8.5
            and 24.0 <= part_bottom(bounds, "dorm_solar_0") <= 24.3
            and 24.3 <= part_top(bounds, "dorm_solar_0") <= 26.0
            and 1.8 <= tank_w <= 2.2 and 1.8 <= tank_h <= 2.4
            and 25.9 <= tank_top <= 26.6
            and 26.6 <= pergola_top <= 27.4
            and 26.5 <= machine_top <= 27.4
            and 24.4 <= parapet_top <= 24.8
            and 1.0 <= part_bottom(bounds, "dorm_win_frame_0_0") <= 1.8
            and part_top(bounds, "dorm_win_frame_7_5") <= 21.5
        )
        report.add(
            "model.a_dorm",
            geom_ok,
            f"{solar_n} solar arrays ({solar_w:.1f}x{solar_d:.1f} m, top {part_top(bounds, 'dorm_solar_0'):.1f}), "
            f"{pergola_n} rectangular pergolas (top {pergola_top:.1f}), "
            f"{machine_n} machine rooms, {tank_w:.1f} m blue tanks top {tank_top:.1f}; "
            f"{win_n} window frames + {pane_n} panes; parapet top {parapet_top:.1f}",
        )


def verify_dorm_facade(report: Report, glb: dict) -> None:
    """Ticket 03: external-corridor shadow/parapet lines + denser window bays.

    Each of the 8 bodies keeps its plan slot and red-band projection, gains a
    white external-corridor parapet with a deep dark shadow gap below it and a
    dark handrail cap, and carries 11 window bays per floor and long face at
    the 3.6 m floor rhythm.  Raised window sills clear the parapet + cap on
    every floor, so no window passes through a corridor parapet.  The new
    corridor parts stay inside the existing red-band projection, so they add
    no collision with courtyard trees, roads, cars, lamps or neighbouring
    blocks.
    """
    bounds = glb["node_bounds"]
    vertex_counts = glb.get("node_vertices") or {}
    required = [
        f"dorm_c_corridor_{key}_{i}"
        for i in range(8)
        for key in ("rail", "shadow", "coping")
    ]
    missing = missing_parts(bounds, required)
    if missing:
        report.add("model.dorm_corridor", False, "missing: " + ", ".join(missing[:10]))
        return

    problems: list[str] = []
    for i in range(8):
        bx0, bx1, by0, by1 = model_xy_range(glb, f"dorm_body_{i}")
        rail = bounds[f"dorm_c_corridor_rail_{i}"]
        shadow = bounds[f"dorm_c_corridor_shadow_{i}"]
        coping = bounds[f"dorm_c_corridor_coping_{i}"]
        # White parapet: ground plinth + six 0.90 m panels (old bounds guard kept).
        rail_bottom = part_bottom(bounds, f"dorm_c_corridor_rail_{i}")
        rail_top = part_top(bounds, f"dorm_c_corridor_rail_{i}")
        if not (0.44 <= rail_bottom <= 0.6 and rail_top >= 19.4):
            problems.append(f"body{i} rail z {rail_bottom:.2f}..{rail_top:.2f}")
        # Deep dark shadow gap under each white panel, dark cap/handrail above.
        shadow_bottom = part_bottom(bounds, f"dorm_c_corridor_shadow_{i}")
        shadow_top = part_top(bounds, f"dorm_c_corridor_shadow_{i}")
        coping_bottom = part_bottom(bounds, f"dorm_c_corridor_coping_{i}")
        coping_top = part_top(bounds, f"dorm_c_corridor_coping_{i}")
        if not (0.55 <= shadow_bottom <= 0.7 and 18.5 <= shadow_top <= 19.0):
            problems.append(f"body{i} shadow z {shadow_bottom:.2f}..{shadow_top:.2f}")
        if not (1.6 <= coping_bottom <= 1.72 and 19.55 <= coping_top <= 19.9):
            problems.append(f"body{i} coping z {coping_bottom:.2f}..{coping_top:.2f}")
        if not (1.0 <= coping_bottom - shadow_bottom <= 1.1):
            problems.append(f"body{i} parapet module {coping_bottom - shadow_bottom:.2f}")
        # Corridor parts sit on the long facade, inside the red-band projection
        # (body face +/-0.25 m), clear of courtyard trees/roads/neighbours.
        for label, bounds_pair in (("rail", rail), ("shadow", shadow), ("coping", coping)):
            low, high = bounds_pair
            if not (
                bx0 - 0.25 <= low[0] and high[0] <= bx1 + 0.25
                and by0 - 0.25 <= -high[2] and -low[2] <= by1 + 0.25
            ):
                problems.append(f"body{i} {label} outside facade envelope")
        rail_y = inner_centre(model_xy_range(glb, f"dorm_c_corridor_rail_{i}"))[1]
        shadow_y = inner_centre(model_xy_range(glb, f"dorm_c_corridor_shadow_{i}"))[1]
        coping_y = inner_centre(model_xy_range(glb, f"dorm_c_corridor_coping_{i}"))[1]
        if abs(rail_y - shadow_y) > 0.1 or abs(rail_y - coping_y) > 0.1:
            problems.append(f"body{i} corridor kit misaligned with rail")
        if not (
            part_size(bounds, f"dorm_c_corridor_rail_{i}")[0] >= 44.5
            and part_size(bounds, f"dorm_c_corridor_shadow_{i}")[0] >= 44.5
            and part_size(bounds, f"dorm_c_corridor_coping_{i}")[0] >= 44.5
            and part_size(bounds, f"dorm_c_corridor_shadow_{i}")[2] <= 0.2
            and part_size(bounds, f"dorm_c_corridor_coping_{i}")[2] <= 0.2
        ):
            problems.append(f"body{i} corridor kit span/depth")

    bay_nodes = 0
    for i in range(8):
        for f in range(6):
            frame = f"dorm_win_frame_{i}_{f}"
            glass = f"dorm_win_glass_{i}_{f}"
            if frame not in bounds or glass not in bounds:
                problems.append(f"missing {frame}/{glass}")
                continue
            bay_nodes += 1
            floor = 3.6 * f
            # Sill/frame clears the 1.12 m corridor parapet + cap on floor f.
            if part_bottom(bounds, frame) < 1.74 + floor + 0.02:
                problems.append(f"{frame} cuts parapet")
            # Frame top stays below the next 0.62 m red band (z=3.6+floor).
            if part_top(bounds, frame) > 3.58 + floor:
                problems.append(f"{frame} overruns band")
            # 11 bays x 2 faces = 22 frame/glass instances per floor node
            # (old 7-bay template had 14).  Vertices prove the extra bays;
            # the node span guard alone cannot tell 7 wide bays from 11 dense ones.
            if vertex_counts.get(frame, 0) < 22 * 160:
                problems.append(f"{frame} vertices {vertex_counts.get(frame, 0)}")
            if vertex_counts.get(glass, 0) < 22 * 20:
                problems.append(f"{glass} vertices {vertex_counts.get(glass, 0)}")

    width = part_size(bounds, "dorm_win_frame_0_0")[0]
    if not (36.5 <= width <= 38.5):
        problems.append(f"bay span {width:.1f} m")
    ok = bay_nodes == 48 and not problems
    report.add(
        "model.dorm_corridor",
        ok,
        "8 bodies: white parapet + deep dark shadow gap + dark coping on long facade; "
        f"11 bays/face/floor (3.6 m pitch) clear parapets; {bay_nodes}/48 floor nodes"
        + ("; " + "; ".join(problems[:4]) if problems else ""),
    )


def dorm_band_signature(glb: dict) -> tuple[bool, str]:
    """Ticket real-photo-06: two red-orange bands per floor on each dorm body.

    The 2026 official photo 01 shows the dorm facade carrying a paired red-orange
    stripe on every floor.  Each body exports two named band families
    (``dorm_bands_*`` on the floor line and ``dorm_bands_b_*`` 0.18 m above it),
    each a 6-slab array at the 3.6 m pitch.  The guard asserts the per-building
    band count (2 bands x 6 floors = 12 slabs via the box vertex ratio), the
    pair offset and that both families stay inside the ``dorm_body_*`` z-range,
    so the dorm bbox and the ``dorm_body_*`` collision box never change.
    """
    bounds = glb["node_bounds"]
    verts = glb.get("node_vertices") or {}
    pitch = 3.6
    band_h = 0.62
    required = [f"{fam}_{i}" for i in range(8) for fam in ("dorm_bands", "dorm_bands_b")]
    missing = missing_parts(bounds, required)
    if missing:
        return False, "missing: " + ", ".join(missing[:10])

    problems: list[str] = []
    box_verts = verts.get("dorm_body_0", 0)  # one sculta box = 24 vertices
    for i in range(8):
        a_low, a_high = bounds[f"dorm_bands_{i}"]
        b_low, b_high = bounds[f"dorm_bands_b_{i}"]
        # Each family node unions the 6 slabs of one building at the 3.6 m
        # pitch; the slab count is the node vertex count / one-box vertices.
        for node, lo, hi in (
            (f"dorm_bands_{i}", a_low, a_high),
            (f"dorm_bands_b_{i}", b_low, b_high),
        ):
            slabs = verts.get(node, 0) // max(box_verts, 1)
            if slabs != 6:
                problems.append(f"body{i} {node} slabs={slabs}")
            # z span = 5*pitch + band_h; derive the band height from it.
            height = (hi[1] - lo[1]) - 5 * pitch
            if abs(height - band_h) > 0.02:
                problems.append(f"body{i} {node} height {height:.2f}")
        # Floor-line offset between the two families (both 0.62 m tall) gives
        # the clear gap between the lower band's top and the upper band.
        offset = b_low[1] - a_low[1]
        gap = offset - band_h
        if not (0.1 <= gap <= 0.3):
            problems.append(f"body{i} pair gap {gap:.2f}")
        body_low, body_high = bounds[f"dorm_body_{i}"]
        if not (body_low[1] <= a_low[1] and b_high[1] <= body_high[1]):
            problems.append(f"body{i} bands outside body z-range")
    detail = (
        "8 bodies x 2 red-orange bands x 6 floors "
        f"(upper band +0.18 m, both inside body z-range)"
        + ("; " + "; ".join(problems[:4]) if problems else "")
    )
    return not problems, detail


def verify_dorm_bands(report: Report, glb: dict) -> None:
    """Real-photo ticket 06: two red-orange bands per floor on each dorm body."""
    ok, detail = dorm_band_signature(glb)
    report.add("model.dorm_band_count", ok, detail)


def verify_a_canteen(report: Report, glb: dict) -> None:
    """Ticket 02: canteen facade/roof kit (exterior inferred)."""
    bounds = glb["node_bounds"]

    # --- canteens (exterior is inferred: no exterior close-up photo) --------
    canteen_required = (
        "canteen_canopy_glass", "canteen_steps", "canteen_parapet",
        "canteen_wing_parapet", "canteen_roof_hood",
        "canteen_wing_roof_ac",
    )
    missing = missing_parts(bounds, canteen_required)
    canteen_win_n = instance_count(glb, "canteen_win_frame")
    canteen_pane_n = instance_count(glb, "canteen_win_glass")
    if missing:
        report.add("model.a_canteen", False, "missing: " + ", ".join(missing))
    else:
        mass_w, _, mass_d = part_size(bounds, "canteen")
        geom_ok = (
            23.8 <= mass_w <= 24.2 and 27.8 <= mass_d <= 28.2
            and canteen_win_n >= 30 and canteen_pane_n >= 30
            and 3.8 <= part_bottom(bounds, "canteen_canopy_glass") <= 4.1
            and 10.4 <= part_top(bounds, "canteen_parapet") <= 10.8
            and 11.5 <= part_top(bounds, "canteen_roof_hood") <= 13.3
            and part_bottom(bounds, "canteen_steps") <= 0.7
        )
        report.add(
            "model.a_canteen",
            geom_ok,
            f"{canteen_win_n} inferred window frames + {canteen_pane_n} panes; "
            f"massing {mass_w:.1f}x{mass_d:.1f} m (unchanged); canopy glass z "
            f"{part_bottom(bounds, 'canteen_canopy_glass'):.1f}; parapet top {part_top(bounds, 'canteen_parapet'):.1f}; "
            f"exhaust top {part_top(bounds, 'canteen_roof_hood'):.1f}",
        )


def verify_a_gym(report: Report, glb: dict) -> None:
    """Ticket 02: gym truss, glass, red corner volume and eave detail."""
    bounds = glb["node_bounds"]

    # --- gymnasium ---------------------------------------------------------
    gym_required = (
        "gym_mullion_diag_l", "gym_mullion_diag_r", "gym_transom",
        "gym_red_volume", "gym_red_louver", "gym_eave_frame_n",
        "gym_eave_frame_s", "gym_roof_ribs", "gym_corner_glass", "gym_corner_band",
    )
    missing = missing_parts(bounds, gym_required)
    if missing:
        report.add("model.a_gym", False, "missing: " + ", ".join(missing))
    else:
        mass_w, _, mass_d = part_size(bounds, "gym")
        mass_h = part_size(bounds, "gym")[1]
        geom_ok = (
            54.8 <= mass_w <= 55.2 and 69.8 <= mass_d <= 70.2 and 15.8 <= mass_h <= 16.2
            and 1.8 <= part_bottom(bounds, "gym_mullion_diag_l") <= 2.2
            and part_top(bounds, "gym_mullion_diag_l") <= 14.3
            and 17.2 <= part_bottom(bounds, "gym_red_louver") <= 17.6
            and 18.6 <= part_top(bounds, "gym_red_louver") <= 19.0
            and 0.6 <= part_bottom(bounds, "gym_red_volume") <= 1.0
            and 18.2 <= part_top(bounds, "gym_red_volume") <= 19.0
            and 20.0 <= part_top(bounds, "gym_roof_ribs") <= 20.9
            and 1.8 <= part_bottom(bounds, "gym_corner_glass") <= 2.2
            and 13.8 <= part_top(bounds, "gym_corner_glass") <= 14.3
            and 20.2 <= part_top(bounds, "gym_eave_frame_n") <= 21.0
        )
        report.add(
            "model.a_gym",
            geom_ok,
            f"massing {mass_w:.0f}x{mass_d:.0f}x{mass_h:.0f} m (unchanged); "
            f"diag mullions + {part_size(bounds, 'gym_transom')[0]:.0f} m transoms; "
            f"red volume z {part_bottom(bounds, 'gym_red_volume'):.1f}-"
            f"{part_top(bounds, 'gym_red_volume'):.1f}, top louver "
            f"z {part_bottom(bounds, 'gym_red_louver'):.1f}-"
            f"{part_top(bounds, 'gym_red_louver'):.1f}; "
            f"outriggers to {part_top(bounds, 'gym_eave_frame_n'):.1f}; "
            f"roof ribs top {part_top(bounds, 'gym_roof_ribs'):.1f}",
        )


def verify_gym_refinement(report: Report, glb: dict) -> None:
    """Ticket 07 + photo revision: vault roof, dense trusses, red NW volume.

    Git history (b7df37f^) proves the original gym body was 55 E-W x 70 N-S m.
    The 2026-12-28 photo revision (three 体育馆 reference photos) replaced the
    flat wave roof with a single-curvature N-S asymmetric vault sheet 66 E-W x
    80 N-S m (south low ~14 m, north high ~20.5 m, ~6.7 m rise), added the red
    terracotta corner volume at the NW corner with a top horizontal louver
    band, added the west glass curtain wall + white ribs (the west facade had
    no wall above its 1.4 m red base), and removed the fabricated green/louver
    facade stripes.  Refined parts are checked against obstacles by 3D node
    volume so the pool-deck overhang is not misreported as a solid overlap.
    """
    bounds = glb["node_bounds"]
    verts = glb.get("node_vertices", {})
    mats = glb.get("node_materials", {})
    parts = (
        "gym", "gym_sign", "gym_roof",
        "gym_fascia_n", "gym_fascia_s",
        "gym_truss_top", "gym_truss_top_east", "gym_truss", "gym_eave_truss",
        "gym_eave_frame_n", "gym_eave_frame_s", "gym_roof_ribs",
        "gym_mullion_diag_l", "gym_mullion_diag_r",
        "gym_red_volume", "gym_red_louver",
        "gym_white_band_low", "gym_white_band_high",
        "gym_glass_w", "gym_ribs_w",
        "gym_corner_glass", "gym_corner_band",
        "gym_end_panel_s",
    )
    missing = missing_parts(bounds, parts)
    if missing:
        report.add("model.gym_refinement", False, "missing: " + ", ".join(missing))
        return

    gym_rect = model_xy_range(glb, "gym")
    gym_cx, gym_cy = inner_centre(gym_rect)
    gym_w = gym_rect[1] - gym_rect[0]
    gym_d = gym_rect[3] - gym_rect[2]
    body_ok = (
        abs(gym_w - 55.0) <= 0.1 and abs(gym_d - 70.0) <= 0.1
        and abs(gym_cx - 21.0) <= 0.15 and abs(gym_cy + 106.0) <= 0.15
        and 15.8 <= part_size(bounds, "gym")[1] <= 16.2
    )

    # Single vault sheet 66 E-W x 80 N-S m (z extent is the ~6.7 m arch rise,
    # not a slab thickness).  The fascia follows the vault as a 6.6 m tall band
    # on the east/west edges; the old split east strip is gone.
    roof_size = part_size(bounds, "gym_roof")
    roof_rect = model_xy_range(glb, "gym_roof")
    roof_span_ew = roof_rect[1] - roof_rect[0]
    roof_span_ns = roof_rect[3] - roof_rect[2]
    fascia_n = part_size(bounds, "gym_fascia_n")
    fascia_s = part_size(bounds, "gym_fascia_s")
    roof_ok = (
        abs(roof_size[0] - 66.0) <= 0.1
        and abs(roof_size[2] - 80.0) <= 0.1
        and 6.0 <= roof_size[1] <= 7.2
        and 19.9 <= part_top(bounds, "gym_roof") <= 21.1
        and abs(roof_span_ew - 66.0) <= 0.1
        and abs(roof_span_ns - 80.0) <= 0.1
        and "roof" in mats.get("gym_roof", set())
        and fascia_n[0] <= 0.60 and fascia_s[0] <= 0.60
        and 5.8 <= fascia_n[1] <= 7.2 and 5.8 <= fascia_s[1] <= 7.2
        and 77.9 <= fascia_n[2] <= 80.1 and 77.9 <= fascia_s[2] <= 80.1
        and verts.get("gym_fascia_n", 0) >= 5 * 24
        and verts.get("gym_fascia_s", 0) >= 5 * 24
        and "white" in mats.get("gym_fascia_n", set())
        and "white" in mats.get("gym_fascia_s", set())
    )

    truss_n = round(verts.get("gym_truss", 0) / 24.0)
    truss_rect = model_xy_range(glb, "gym_truss")
    truss_pitch = (truss_rect[3] - truss_rect[2]) / max(truss_n - 1, 1)
    frame_n_count = round(verts.get("gym_eave_frame_n", 0) / 72.0)
    frame_s_count = round(verts.get("gym_eave_frame_s", 0) / 72.0)
    frame_n_rect = model_xy_range(glb, "gym_eave_frame_n")
    frame_s_rect = model_xy_range(glb, "gym_eave_frame_s")
    frame_n_pitch = (frame_n_rect[3] - frame_n_rect[2]) / max(frame_n_count - 1, 1)
    frame_s_pitch = (frame_s_rect[3] - frame_s_rect[2]) / max(frame_s_count - 1, 1)
    eave_diag_count = round(verts.get("gym_eave_truss", 0) / 24.0)
    truss_ok = (
        12 <= truss_n <= 14 and 4.0 <= truss_pitch <= 6.0
        and 5.4 <= part_size(bounds, "gym_truss")[1] <= 6.8
        and "white" in mats.get("gym_truss", set())
        and 12 <= frame_n_count <= 14 and 12 <= frame_s_count <= 14
        and 4.0 <= frame_n_pitch <= 6.0 and 4.0 <= frame_s_pitch <= 6.0
        and 20.2 <= part_top(bounds, "gym_eave_frame_n") <= 21.0
        and 20.2 <= part_top(bounds, "gym_eave_frame_s") <= 21.0
        and eave_diag_count >= 30
        and "white" in mats.get("gym_eave_truss", set())
        and 5.8 <= part_size(bounds, "gym_truss_top")[1] <= 7.2
        and 5.8 <= part_size(bounds, "gym_truss_top_east")[1] <= 7.2
        and abs(part_size(bounds, "gym_truss_top")[2] - 80.0) <= 0.1
        and abs(part_size(bounds, "gym_truss_top_east")[2] - 80.0) <= 0.1
        and 20.3 <= part_top(bounds, "gym_truss_top") <= 21.1
        and 20.3 <= part_top(bounds, "gym_truss_top_east") <= 21.1
        and "white" in mats.get("gym_truss_top", set())
        and "white" in mats.get("gym_truss_top_east", set())
    )

    diag_l_count = round(verts.get("gym_mullion_diag_l", 0) / 24.0)
    diag_r_count = round(verts.get("gym_mullion_diag_r", 0) / 24.0)
    louver_ok = (
        diag_l_count >= 9 and diag_r_count >= 9
        and "white" in mats.get("gym_mullion_diag_l", set())
        and "white" in mats.get("gym_mullion_diag_r", set())
        and "louver" in mats.get("gym_red_louver", set())
        and part_size(bounds, "gym_red_louver")[0] >= 24.0
        and "gym_glass" in mats.get("gym_glass_w", set())
        and part_size(bounds, "gym_glass_w")[2] >= 58.0
        and part_size(bounds, "gym_white_band_low")[2] >= 58.0
        and part_size(bounds, "gym_white_band_high")[2] >= 58.0
        and "white" in mats.get("gym_white_band_low", set())
        and "white" in mats.get("gym_white_band_high", set())
        and 13.4 <= part_bottom(bounds, "gym_white_band_low") <= 13.9
        and part_top(bounds, "gym_white_band_low") <= 14.0
        and 16.3 <= part_bottom(bounds, "gym_white_band_high") <= 16.7
        and part_top(bounds, "gym_white_band_high") <= 17.0
    )

    n_rect = model_xy_range(glb, "gym_red_volume")
    s_rect = model_xy_range(glb, "gym_end_panel_s")
    end_ok = (
        "brick_red" in mats.get("gym_red_volume", set())
        and "brick_red" in mats.get("gym_end_panel_s", set())
        and part_size(bounds, "gym_red_volume")[1] >= 16.0
        and part_size(bounds, "gym_end_panel_s")[1] >= 4.0
        and (n_rect[1] - n_rect[0]) >= 24.0
        and (s_rect[1] - s_rect[0]) >= 20.0
        and (n_rect[3] - n_rect[2]) <= 3.0
        and (s_rect[3] - s_rect[2]) <= 0.60
        and n_rect[3] > gym_rect[3] and s_rect[2] < gym_rect[2]
        # The NW corner volume stands slightly proud of the west facade
        # (~0.5 m), so the west inset allows 1 m rather than a flush face.
        and n_rect[0] >= gym_rect[0] - 1.0 and n_rect[1] <= gym_rect[1] + 0.2
        and s_rect[0] >= gym_rect[0] - 0.2 and s_rect[1] <= gym_rect[1] + 0.2
    )

    corner_rect = model_xy_range(glb, "gym_corner_glass")
    band_rect = model_xy_range(glb, "gym_corner_band")
    corner_ok = (
        "green_glass" in mats.get("gym_corner_glass", set())
        and "white" in mats.get("gym_corner_band", set())
        and corner_rect[1] >= gym_rect[1] + 0.8
        and corner_rect[2] <= gym_rect[2] - 0.8
        and corner_rect[1] <= gym_rect[1] + 2.2
        and corner_rect[0] >= gym_rect[0]
        and band_rect[1] > corner_rect[1] and band_rect[2] < corner_rect[2]
        and band_rect[0] < corner_rect[0]
        and verts.get("gym_corner_band", 0) >= 4 * 24
    )

    sign_ok = (
        "sign_gym_cn" in mats.get("gym_sign", set())
        and abs(part_bottom(bounds, "gym_sign") - 11.45) <= 0.15
        and abs(part_top(bounds, "gym_sign") - 13.35) <= 0.15
    )

    obstacles = {}
    for name in ("pool_deck", "pool_water",
                 "road_ew", "road_e", "road_ns", "road_w", "road_s"):
        if name in bounds:
            obstacles[name] = model_xy_range(glb, name)
    refined = (
        "gym_roof", "gym_fascia_n", "gym_fascia_s",
        "gym_truss_top", "gym_truss_top_east", "gym_truss", "gym_eave_truss",
        "gym_eave_frame_n", "gym_eave_frame_s", "gym_roof_ribs",
        "gym_mullion_diag_l", "gym_mullion_diag_r",
        "gym_red_volume", "gym_red_louver",
        "gym_white_band_low", "gym_white_band_high",
        "gym_glass_w", "gym_ribs_w",
        "gym_corner_glass", "gym_corner_band",
        "gym_end_panel_s",
    )
    hits = []
    for part in refined:
        if part not in bounds:
            hits.append(f"{part}xmissing")
            continue
        for obs_name in obstacles:
            if volumes_overlap(glb, part, obs_name):
                hits.append(f"{part}x{obs_name}")
                break
    clear_ok = not hits

    ok = (
        body_ok and roof_ok and truss_ok and louver_ok and end_ok
        and corner_ok and sign_ok and clear_ok
    )
    detail = (
        f"body {gym_w:.0f}x{gym_d:.0f} m at ({gym_cx:.1f},{gym_cy:.1f}); "
        f"vault roof {roof_span_ew:.1f}x{roof_span_ns:.1f} m, "
        f"{roof_size[1]:.2f} m rise (N-S asymmetric shed); "
        f"fascia E{fascia_n[2]:.1f}/W{fascia_s[2]:.1f} m, {fascia_n[0]:.2f} m deep; "
        f"{truss_n} trusses @ {truss_pitch:.1f} m, eave frames "
        f"{frame_n_count}/{frame_s_count} @ {frame_n_pitch:.1f} m, "
        f"{eave_diag_count} eave diagonals; diag mullions "
        f"{diag_l_count}+{diag_r_count}; "
        f"red NW volume {n_rect[1] - n_rect[0]:.0f} m, west glass wall "
        f"{part_size(bounds, 'gym_glass_w')[2]:.0f} m; "
        f"corner bay projects E+{corner_rect[1] - gym_rect[1]:.1f} "
        f"S{gym_rect[2] - corner_rect[2]:.1f} m; "
        f"no 3D volume overlap with pool/roads={clear_ok}"
        + (f" hits: {', '.join(hits[:4])}" if hits else "")
    )
    report.add("model.gym_refinement", ok, detail)


def verify_a_west(report: Report, glb: dict) -> None:
    """Ticket 02: art / shixun facade and roof detail."""
    bounds = glb["node_bounds"]

    # --- art / shixun -----------------------------------------------------
    west_required = (
        "art_glass_strip_e", "art_glass_strip_s", "art_slot_window",
        "art_parapet", "art_coping", "art_roof_ac", "art_tower_glass", "art_tower_band",
        "shixun_louver_slats", "shixun_louver_mullion",
        "shixun_brick_band_w", "shixun_brick_band_e", "shixun_cornice",
        "shixun_roof_pergola", "shixun_roof_ac", "shixun_bridge_col",
    )
    missing = missing_parts(bounds, west_required)
    if missing:
        report.add("model.a_west", False, "missing: " + ", ".join(missing))
    else:
        art_w, _, art_d = part_size(bounds, "art")
        shixun_w, _, shixun_d = part_size(bounds, "shixun")
        geom_ok = (
            43.8 <= art_w <= 44.2 and 25.8 <= art_d <= 26.2
            and 21.8 <= shixun_w <= 22.2 and 29.8 <= shixun_d <= 30.2
            and 1.0 <= part_bottom(bounds, "art_glass_strip_e") <= 2.2
            and part_top(bounds, "art_glass_strip_e") <= 21.0
            and 24.6 <= part_top(bounds, "art_parapet") <= 25.0
            and 1.0 <= part_bottom(bounds, "art_tower_glass") <= 2.2
            and 21.8 <= part_top(bounds, "shixun_louver_slats") <= 22.8
            and 22.6 <= part_top(bounds, "shixun_cornice") <= 23.3
            and part_top(bounds, "shixun_roof_pergola") <= 26.5
            and 0.5 <= part_bottom(bounds, "shixun_bridge_col") <= 0.8
            and 22.0 <= part_top(bounds, "shixun_bridge_col") <= 22.4
        )
        report.add(
            "model.a_west",
            geom_ok,
            f"art {art_w:.0f}x{art_d:.0f} m, glass strips z {part_bottom(bounds, 'art_glass_strip_e'):.1f}-"
            f"{part_top(bounds, 'art_glass_strip_e'):.1f}, parapet {part_top(bounds, 'art_parapet'):.1f}; "
            f"shixun {shixun_w:.0f}x{shixun_d:.0f} m, slats top {part_top(bounds, 'shixun_louver_slats'):.1f}, "
            f"bridge columns {part_size(bounds, 'shixun_bridge_col')[0]:.1f} m across",
        )


def verify_art_tower(report: Report, glb: dict) -> None:
    """Ticket 05: projecting white art circulation tower + deeper orange facade.

    The separate white annex and 2-3F glazed truss bridge are deferred because
    the only photo-supported side (east of the orange main volume) has a 9.0 m
    strip between the art facade trim (x=-65.0) and road_ns (west edge x=-56.0),
    closed to the north by the tree-canopy row at y 77..83 and flanked by road
    lamps at (-59,40) and (-59,80).  The tower stays inside that envelope.
    """
    bounds = glb["node_bounds"]
    mats = glb.get("node_materials", {})
    parts = (
        "art_tower_core", "art_tower_cap", "art_tower_glass", "art_tower_band",
        "art_tower_band_side", "art_tower_side_glass",
        "art_c_panel_rib_s", "art_c_panel_rib_e", "art_c_orange_seam_e",
    )
    missing = missing_parts(bounds, parts)
    if missing:
        report.add("model.art_tower", False, "missing: " + ", ".join(missing))
        return

    art_rect = model_xy_range(glb, "art")
    tower_rect = model_xy_range(glb, "art_tower_core")
    core_top = part_top(bounds, "art_tower_core")
    cap_top = part_top(bounds, "art_tower_cap")
    coping_top = part_top(bounds, "art_coping")
    tower_w = tower_rect[1] - tower_rect[0]
    tower_d = tower_rect[3] - tower_rect[2]
    tower_ok = (
        0.4 <= part_bottom(bounds, "art_tower_core") <= 0.7
        and 26.8 <= core_top <= 29.0
        and cap_top > core_top
        and cap_top - coping_top >= 2.0
        and 3.5 <= tower_w <= 5.0
        and 2.5 <= tower_d <= 4.0
        and tower_rect[2] < art_rect[2] - 2.0
        and art_rect[2] - 0.2 <= tower_rect[3] <= art_rect[2] + 1.0
        and art_rect[0] <= tower_rect[0] and tower_rect[1] <= art_rect[1] + 1.5
        and bool(mats.get("art_tower_core", set()) & {"white", "wall_white"})
        and "white" in mats.get("art_tower_cap", set())
        and "glass" in mats.get("art_tower_glass", set())
        and "glass" in mats.get("art_tower_side_glass", set())
        and "white" in mats.get("art_tower_band", set())
        and "white" in mats.get("art_tower_band_side", set())
        and 1.0 <= part_bottom(bounds, "art_tower_glass") <= 2.2
        and part_top(bounds, "art_tower_glass") >= 23.0
        and part_top(bounds, "art_tower_band") >= 23.0
        and "orange" in mats.get("art_c_panel_rib_s", set())
        and "orange" in mats.get("art_c_panel_rib_e", set())
        and "wall_seam" in mats.get("art_c_orange_seam_e", set())
        and part_size(bounds, "art_c_panel_rib_s")[0] >= 20.0
        and part_size(bounds, "art_c_panel_rib_e")[2] >= 18.0
        and part_size(bounds, "art_c_orange_seam_e")[2] >= 20.0
    )

    # New volumes may touch the art body/trim, never roads, neighbours,
    # trees, lamps, cars or the west gate.  Pre-existing landscape nodes that
    # already sit inside the art footprint are skipped rather than blamed on
    # the new facade/tower geometry.
    obstacles = {}
    for name in (
        "road_ns", "road_w", "west_drive", "shixun", "teach_3", "parking",
        "west_beam", "west_pier_1", "west_pier_2", "hall_report",
        "step_1", "step_2", "step_3",
    ):
        if name in bounds:
            obstacles[name] = model_xy_range(glb, name)
    for prefix in ("tree_round_", "tree_pine_", "palm_", "road_lamp_", "plaza_lamp_", "car_"):
        for name in glb["names"]:
            if name.startswith(prefix) and name in bounds:
                obstacles[name] = model_xy_range(glb, name)
    obstacles = {
        name: rect for name, rect in obstacles.items()
        if not rects_overlap(rect, art_rect)
    }

    hits = []
    for part in parts:
        rect = model_xy_range(glb, part)
        for obs_name, obs in obstacles.items():
            if rects_overlap(rect, obs):
                hits.append(f"{part}x{obs_name}")
                break
    clear_ok = not hits
    report.add(
        "model.art_tower",
        tower_ok and clear_ok,
        f"tower {tower_w:.1f}x{tower_d:.1f} m projecting south, z "
        f"{part_bottom(bounds, 'art_tower_core'):.1f}-{cap_top:.1f} "
        f"(+{cap_top - coping_top:.1f} m above coping); glass to "
        f"{part_top(bounds, 'art_tower_glass'):.1f}; orange ribs S/E "
        f"({part_size(bounds, 'art_c_panel_rib_s')[0]:.0f}/"
        f"{part_size(bounds, 'art_c_panel_rib_e')[2]:.0f} m span) + east floor seam; "
        f"clear of roads/trees/lamps/cars/neighbours={clear_ok}"
        + (f" hits: {', '.join(hits[:4])}" if hits else ""),
    )


def verify_shixun_courtyard(report: Report, glb: dict) -> None:
    """Ticket 04: stacked open bridges, round cream columns, readable louvers."""
    bounds = glb["node_bounds"]
    verts = glb["node_vertices"]
    mats = glb.get("node_materials", {})
    missing = missing_parts(bounds, SHIXUN_COURTYARD_PARTS)
    if missing:
        report.add("model.shixun_courtyard", False, "missing: " + ", ".join(missing))
        return

    body_rect = model_xy_range(glb, "shixun")
    body_ok = (
        abs(body_rect[0] + 99.0) <= 0.2 and abs(body_rect[1] + 77.0) <= 0.2
        and abs(body_rect[2] + 10.0) <= 0.2 and abs(body_rect[3] - 20.0) <= 0.2
    )
    structure_names = (
        "shixun_bridge", "shixun_bridge_col", "shixun_c_bridge_deck",
        "shixun_c_bridge_rail", "shixun_c_bridge_col_cap",
    )
    facade_names = ("shixun_louver_back", "shixun_court_louver_back")
    inside = all(
        rect[0] >= body_rect[0] - 0.05 and rect[1] <= body_rect[1] + 0.05
        and rect[2] >= body_rect[2] - 0.05 and rect[3] <= body_rect[3] + 0.05
        for rect in (model_xy_range(glb, name) for name in structure_names)
    ) and all(
        rect[0] >= body_rect[0] - 0.25 and rect[1] <= body_rect[1] + 0.25
        and rect[2] >= body_rect[2] - 0.25 and rect[3] <= body_rect[3] + 0.25
        for rect in (model_xy_range(glb, name) for name in facade_names)
    )

    deck_boxes = verts.get("shixun_bridge", 0) / 24.0
    deck_bottom = part_bottom(bounds, "shixun_bridge")
    deck_top = part_top(bounds, "shixun_bridge")
    rail_bottom = part_bottom(bounds, "shixun_c_bridge_rail")
    rail_top = part_top(bounds, "shixun_c_bridge_rail")
    rail_size = part_size(bounds, "shixun_c_bridge_rail")
    cap_bottom = part_bottom(bounds, "shixun_c_bridge_col_cap")
    cap_top = part_top(bounds, "shixun_c_bridge_col_cap")
    stack_ok = (
        5.5 <= deck_boxes <= 6.5
        and 3.3 <= deck_bottom <= 3.7
        and 21.1 <= deck_top <= 21.5
        and 22.0 <= rail_top <= 22.45
        and 3.7 <= rail_bottom <= 4.0
        and 1.8 <= rail_size[0] <= 2.1
        and verts.get("shixun_c_bridge_rail", 0) >= 6 * 8 * 24
        and 3.3 <= cap_bottom <= 3.5
        and 21.0 <= cap_top <= 21.2
    )

    col_size = part_size(bounds, "shixun_bridge_col")
    col_mats = mats.get("shixun_bridge_col", set())
    col_ok = (
        0.25 <= col_size[0] <= 0.35
        and 21.3 <= col_size[1] <= 21.8
        and 10.8 <= col_size[2] <= 11.8
        and 0.5 <= part_bottom(bounds, "shixun_bridge_col") <= 0.7
        and 22.0 <= part_top(bounds, "shixun_bridge_col") <= 22.4
        and verts.get("shixun_bridge_col", 0) >= 3 * 64
        and "cream" in col_mats
    )

    louver_back = bounds["shixun_louver_back"]
    slats = bounds["shixun_louver_slats"]
    court_back = bounds["shixun_court_louver_back"]
    court_slats = bounds["shixun_court_louvers"]
    louver_ok = (
        "glass" in mats.get("shixun_louver_back", set())
        and -98.7 <= louver_back[0][0] <= -77.3
        and louver_back[0][2] < slats[0][2]
        and "glass" in mats.get("shixun_court_louver_back", set())
        and -89.1 <= court_back[0][0] <= -89.0
        and court_back[0][0] > court_slats[1][0]
        and part_top(bounds, "shixun_court_louvers") >= 20.2
    )
    ok = body_ok and inside and stack_ok and col_ok and louver_ok
    report.add(
        "model.shixun_courtyard",
        ok,
        f"body {body_rect[1] - body_rect[0]:.0f}x{body_rect[3] - body_rect[2]:.0f} m "
        f"fixed={body_ok}, new parts inside={inside}; "
        f"{deck_boxes:.0f} stacked bridges z {deck_bottom:.1f}-{deck_top:.1f}, "
        f"rails z {rail_bottom:.1f}-{rail_top:.1f}; round cream columns "
        f"{col_size[2]:.1f} m span x {col_size[0]:.2f} m deep z "
        f"{part_bottom(bounds, 'shixun_bridge_col'):.1f}-{part_top(bounds, 'shixun_bridge_col'):.1f} "
        f"mats={sorted(col_mats)}; louvers backed={louver_ok}",
    )


def verify_a_gates(report: Report, glb: dict) -> None:
    """Ticket 02: east/west gate caps and wall seams."""
    bounds = glb["node_bounds"]

    # --- east / west gates (form unverified: no invented gatehouse/boom) ---
    gate_required = (
        "east_pier_cap_1", "east_pier_cap_2", "east_beam_cap",
        "east_wall_cap_n", "east_wall_cap_s", "east_wall_seam_n", "east_wall_seam_s",
        "west_pier_cap_1", "west_pier_cap_2", "west_beam_cap",
        "west_wall_cap_n", "west_wall_cap_s", "west_wall_seam_n", "west_wall_seam_s",
    )
    missing = missing_parts(bounds, gate_required)
    if missing:
        report.add("model.a_gates", False, "missing: " + ", ".join(missing))
    else:
        east_w, _, east_d = part_size(bounds, "east_beam")
        west_w, _, west_d = part_size(bounds, "west_beam")
        geom_ok = (
            2.8 <= east_w <= 3.2 and 7.8 <= east_d <= 8.2
            and 2.8 <= west_w <= 3.2 and 13.8 <= west_d <= 14.2
            and 6.3 <= part_top(bounds, "east_pier_cap_1") <= 6.8
            and 8.0 <= part_top(bounds, "east_beam_cap") <= 8.5
            and 2.9 <= part_bottom(bounds, "east_wall_cap_n") <= 3.1
            and 2.9 <= part_bottom(bounds, "west_wall_cap_n") <= 3.1
            and part_top(bounds, "east_wall_seam_n") <= 3.1
            and part_top(bounds, "west_wall_seam_n") <= 3.1
        )
        report.add(
            "model.a_gates",
            geom_ok,
            f"east beam {east_w:.1f}x{east_d:.1f} m, caps to {part_top(bounds, 'east_beam_cap'):.1f}; "
            f"west beam {west_w:.1f}x{west_d:.1f} m, caps to {part_top(bounds, 'west_beam_cap'):.1f}; "
            f"wall copings at {part_bottom(bounds, 'east_wall_cap_n'):.1f}; panel seams on both walls",
        )


def verify_a_landscape(report: Report, glb: dict) -> None:
    """Ticket 02: plaza/road lamps and stone bollards."""
    bounds = glb["node_bounds"]

    # --- landscape furniture ----------------------------------------------
    lamp_required = (
        "plaza_lamp_0", "plaza_lamp_7", "road_lamp_0", "road_lamp_18",
        "plaza_bollard_0", "plaza_bollard_10",
    )
    missing = missing_parts(bounds, lamp_required)
    plaza_n = instance_count(glb, "plaza_lamp")
    road_n = instance_count(glb, "road_lamp")
    bollard_n = instance_count(glb, "plaza_bollard")
    if missing:
        report.add("model.a_landscape", False, "missing: " + ", ".join(missing))
    else:
        lamps = (instance_names(glb, ("plaza_lamp", "road_lamp"))
                 + instance_names(glb, ("plaza_bollard",)))
        lamps = [name for name in lamps if name in bounds]
        loose = [name for name in lamps if not 0.45 <= part_bottom(bounds, name) <= 0.75]
        road_rects = [rect for rect in NO_TREE_RECTS if rect[0].startswith("road_")]
        on_road = []
        for name in instance_names(glb, ("road_lamp",)):
            if name not in bounds:
                continue
            cx, cy = inner_centre(model_xy_range(glb, name))
            for _, x0, x1, y0, y1 in road_rects:
                if x0 <= cx <= x1 and y0 <= cy <= y1:
                    on_road.append(name)
                    break
        height_ok = (
            all(4.2 <= part_top(bounds, name) <= 4.9 for name in instance_names(glb, ("road_lamp",)) if name in bounds)
            and all(4.0 <= part_top(bounds, name) <= 4.6 for name in instance_names(glb, ("plaza_lamp",)) if name in bounds)
            and all(1.1 <= part_top(bounds, name) <= 1.4 for name in instance_names(glb, ("plaza_bollard",)) if name in bounds)
        )
        ok = (plaza_n >= 6 and road_n >= 15 and bollard_n >= 8
              and not loose and not on_road and height_ok)
        report.add(
            "model.a_landscape",
            ok,
            f"{plaza_n} plaza lamps + {road_n} road lamps + {bollard_n} stone bollards; "
            f"grounded={len(lamps) - len(loose)}/{len(lamps)}; "
            + (f"on road: {', '.join(on_road[:4])}" if on_road else "clear of road lanes")
            + f"; height-ok={height_ok}",
        )


def _rotated_extent(length: float, width: float, angle_deg: float) -> tuple[float, float]:
    """AABB extents (x, z) of a length x width rectangle rotated by angle."""
    theta = math.radians(angle_deg)
    return (
        abs(length * math.cos(theta)) + abs(width * math.sin(theta)),
        abs(length * math.sin(theta)) + abs(width * math.cos(theta)),
    )


def _point_in_bounds(bounds, point, pad: float = 0.0) -> bool:
    low, high = bounds
    return (
        low[0] - pad <= point[0] <= high[0] + pad
        and low[2] - pad <= point[1] <= high[2] + pad
    )


def _point_aabb_gap(point, bounds) -> float:
    low, high = bounds
    dx = max(low[0] - point[0], 0.0, point[0] - high[0])
    dz = max(low[2] - point[1], 0.0, point[1] - high[2])
    return math.hypot(dx, dz)


def verify_all_c(report: Report, glb: dict) -> None:
    """Ticket 01: all remaining A buildings/close-ups reach C detail.

    Each zone must expose the C vocabulary (window sub-division/reveals,
    railings/columns, canopies/steps, roof plant, downpipes, lamps) as named
    parts, with counts and a few placement/size guards against stray geometry.
    """
    bounds = glb["node_bounds"]

    def zone(name: str, required, ok, detail: str) -> None:
        missing = missing_parts(bounds, required)
        report.add(
            name,
            not missing and ok,
            detail if not missing else "missing: " + ", ".join(missing[:10]),
        )

    # --- dormitories ------------------------------------------------------
    dorm_counts = {
        key: instance_count(glb, f"dorm_c_{key}")
        for key in (
            "stair_tower", "stair_win", "corridor_rail", "corridor_shadow",
            "corridor_coping", "band_seam", "wall_seam", "ac", "downpipe",
            "entry_canopy", "entry_step", "parapet_coping",
        )
    }
    dorm_geom = False
    if not missing_parts(bounds, C_DORM_PARTS):
        dorm_geom = (
            all(dorm_counts[key] == 8 for key in dorm_counts)
            and 0.44 <= part_bottom(bounds, "dorm_c_corridor_rail_0") <= 0.6
            and part_top(bounds, "dorm_c_corridor_rail_0") >= 19.4
            and 23.0 <= part_top(bounds, "dorm_c_stair_tower_0") <= 24.0
            and 24.4 <= part_top(bounds, "dorm_c_parapet_coping_0") <= 24.8
            and 0.8 <= part_bottom(bounds, "dorm_c_ac_0") <= 1.4
        )
    zone(
        "model.c_dorm", C_DORM_PARTS, dorm_geom,
        f"8 bodies x C kit: stair towers/windows, corridor parapets, red-band "
        f"seams, wall seams, AC units, downpipes, entrance canopies/steps, coping "
        f"(counts {sorted(set(dorm_counts.values()))})",
    )

    # --- canteens ---------------------------------------------------------
    canteen_geom = False
    if not missing_parts(bounds, C_CANTEEN_PARTS):
        canteen_geom = (
            part_size(bounds, "canteen_c_window_mullion_s")[0] >= 20
            and part_size(bounds, "canteen_c_window_mullion_e")[2] >= 18
            and part_size(bounds, "canteen_c_window_mullion_wing")[0] >= 7
            and part_size(bounds, "canteen_c_window_transom_s")[0] >= 20
            and part_size(bounds, "canteen_c_window_sill_s")[0] >= 21
            and 3.4 <= part_bottom(bounds, "canteen_c_entry_canopy") <= 3.8
            and part_top(bounds, "canteen_c_step_rail") <= 3.4
            and part_bottom(bounds, "canteen_c_downpipe") <= 0.6
        )
    zone(
        "model.c_canteen", C_CANTEEN_PARTS, canteen_geom,
        "window mullion/transom/sill rows on all four inferred facades; "
        "portal, canopy, step rails, wall seams, downpipes, roof vents "
        "(exterior still inferred)",
    )

    # --- gymnasium + pool/track C vocabulary -----------------------------
    gym_geom = False
    if not missing_parts(bounds, C_GYM_PARTS + C_SPORTS_PARTS):
        gym_geom = (
            max(part_size(bounds, "gym_c_window_mullion")[0],
                part_size(bounds, "gym_c_window_mullion")[2]) >= 58
            and max(part_size(bounds, "gym_c_window_transom")[0],
                    part_size(bounds, "gym_c_window_transom")[2]) >= 58
            and max(part_size(bounds, "gym_c_wall_seam")[0],
                    part_size(bounds, "gym_c_wall_seam")[2]) >= 70
            and part_top(bounds, "gym_c_downpipe") >= 16.0
            and part_top(bounds, "gym_c_wall_lamp") >= 5.0
            and part_top(bounds, "gym_c_roof_vent") >= 19.0
            and 1.7 <= part_bottom(bounds, "gym_c_window_sill") <= 2.0
            and 5.3 <= part_top(bounds, "gym_c_entry_canopy") <= 5.6
            and 2.3 <= part_top(bounds, "gym_c_step_rail") <= 2.9
            # pool: C kit stays inside the 48x28 m P0 deck
            and part_size(bounds, "pool_c_gutter")[0] >= 44
            and part_size(bounds, "pool_c_gutter")[2] >= 22
            and part_size(bounds, "pool_c_touch_pad")[0] >= 43
            and 1.5 <= part_top(bounds, "pool_c_start_rail") <= 1.6
            and part_size(bounds, "pool_c_ladder")[1] >= 0.9
            # track/stand: C kit stays inside the 90x60 m P0 ellipse/stand
            and max(part_size(bounds, "track_c_start_line")[0],
                    part_size(bounds, "track_c_start_line")[2]) >= 7
            and max(part_size(bounds, "track_c_curb")[0],
                    part_size(bounds, "track_c_curb")[2]) >= 74
            and part_size(bounds, "track_c_goal_net_n")[1] >= 2.3
            and part_size(bounds, "track_c_stand_seat")[2] >= 43
            and part_top(bounds, "track_c_stand_rail") >= 3.0
            and part_top(bounds, "track_c_stand_stair") >= 5.2
            and part_bottom(bounds, "track_c_corner_flag") <= 0.6
            and part_top(bounds, "track_c_corner_flag") <= 2.2
        )
    zone(
        "model.c_gym", C_GYM_PARTS + C_SPORTS_PARTS, gym_geom,
        "curtain-wall mullion/transom grid + sill; door frame/handles, entry "
        "canopy, step rails, red-base panel seams, downpipes, wall lamps, roof "
        "vents; P0 pool gets gutter/touch pads/backstroke rails/ladders/lane "
        "tiles; P0 track/stand get start line + lane ticks/kerb/goal nets/seat "
        "rows/front rail/aisle stairs/corner flags",
    )

    # --- art / shixun -----------------------------------------------------
    west_geom = False
    if not missing_parts(bounds, C_WEST_PARTS):
        west_geom = (
            part_size(bounds, "art_c_strip_mullion_e")[1] >= 16
            and part_size(bounds, "art_c_strip_mullion_s")[0] >= 28
            and max(part_size(bounds, "shixun_c_bridge_rail")) >= 15
            and max(part_size(bounds, "shixun_c_louver_transom")) >= 21
            and part_top(bounds, "shixun_c_downpipe") >= 21
            and part_top(bounds, "shixun_c_wall_lamp") >= 5
            and 1.8 <= part_bottom(bounds, "art_c_strip_mullion_e") <= 2.3
            and 3.3 <= part_bottom(bounds, "shixun_c_bridge_col_cap") <= 3.5
            and 21.0 <= part_top(bounds, "shixun_c_bridge_col_cap") <= 21.2
        )
    zone(
        "model.c_west", C_WEST_PARTS, west_geom,
        "art strip mullions + transoms/sills, orange seams, corner pilasters, "
        "entrance; shixun bridge rails/deck/caps, louver bands, slot frames, "
        "planters, roof rail",
    )

    # --- north gate + east/west gates -------------------------------------
    gates_geom = False
    if not missing_parts(bounds, C_GATE_PARTS):
        gates_geom = (
            part_size(bounds, "gate_wall_pilaster")[0] >= 30
            and part_size(bounds, "east_wall_pilaster")[2] >= 100
            and part_size(bounds, "west_wall_pilaster")[2] >= 90
            and 0.45 <= part_bottom(bounds, "gate_wall_plinth") <= 0.6
            and 0.45 <= part_bottom(bounds, "east_wall_plinth_n") <= 0.6
            and 5.9 <= part_bottom(bounds, "east_beam_soffit") <= 6.1
            and 4.7 <= part_top(bounds, "east_gate_lamp") <= 5.2
            and 4.7 <= part_top(bounds, "west_gate_lamp") <= 5.2
            and 23.0 <= part_top(bounds, "tower_col_cap") <= 23.3
        )
    zone(
        "model.c_gates", C_GATE_PARTS, gates_geom,
        "north gate: plinth, wall pilasters, gatehouse doors/windows, tower seams "
        "+ column caps; east/west: pier plinths, beam soffits, wall plinths, wall "
        "pilasters, pier panels, gate lamps (form still unverified)",
    )

    # --- landscape --------------------------------------------------------
    landscape_geom = False
    if not missing_parts(bounds, C_LANDSCAPE_PARTS):
        landscape_geom = (
            0.69 <= part_bottom(bounds, "plaza_center_ring") <= 0.8
            and part_top(bounds, "land_tree_grate") <= 0.8
            and part_top(bounds, "land_bench_0") <= 1.3
            and part_top(bounds, "land_bin_0") <= 1.2
            and part_size(bounds, "land_bollard_collar")[0] >= 55
            and part_top(bounds, "land_water_coping") <= 1.2
        )
    zone(
        "model.c_landscape", C_LANDSCAPE_PARTS, landscape_geom,
        "plaza centre ring, tree grates, 3 benches, 4 bins, bollard collars, "
        "drain grates, pond coping, bust/flute cornices, planter kerb",
    )

    # --- library + round hall --------------------------------------------
    library_geom = False
    if not missing_parts(bounds, C_LIBRARY_PARTS + C_HALL_PARTS):
        library_geom = (
            max(part_size(bounds, "library_c_window_mullion")[0],
                part_size(bounds, "library_c_window_mullion")[2]) >= 45
            and max(part_size(bounds, "library_c_window_transom")[0],
                part_size(bounds, "library_c_window_transom")[2]) >= 45
            and part_size(bounds, "library_c_wall_seam")[1] >= 19
            and part_top(bounds, "library_c_downpipe") >= 20
            and part_top(bounds, "library_c_wall_lamp") >= 5
            and part_top(bounds, "library_c_roof_vent") >= 21
            and 1.3 <= part_bottom(bounds, "library_c_window_mullion") <= 1.5
            and 0.45 <= part_bottom(bounds, "hall_c_col_base") <= 0.6
            and part_top(bounds, "hall_c_col_base") <= 0.9
            and 4.5 <= part_top(bounds, "hall_c_col_cap") <= 5.0
            and 0.45 <= part_bottom(bounds, "hall_c_glass_mullion") <= 0.6
            and 6.5 <= part_top(bounds, "hall_c_lamp") <= 7.4
        )
    zone(
        "model.c_library_hall", C_LIBRARY_PARTS + C_HALL_PARTS, library_geom,
        "library window mullions/transoms, wall/orange seams, corner pilasters, "
        "door frame/handles, downpipes, lamps, roof vents; hall column bases/caps, "
        "glass mullions/transoms, belt seams, door frame, canopy braces, step rails, "
        "lamps, coping",
    )


def verify_c_slice(report: Report, glb: dict) -> None:
    """Ticket 03: C close-up slice, corrected teaching facade and 5 corridors."""
    bounds = glb["node_bounds"]

    # --- named C-slice parts ----------------------------------------------
    missing = missing_parts(bounds, C_SLICE_REQUIRED_PARTS)
    details = []
    if missing:
        details.append("missing: " + ", ".join(missing[:10]))

    teach_win = {bar: instance_count(glb, f"teach_{bar}_win_frame") for bar in (1, 2, 3)}
    teach_pane = {bar: instance_count(glb, f"teach_{bar}_win_glass") for bar in (1, 2, 3)}
    hall_win = instance_count(glb, "hall_report_win_frame")
    teach_motto = {bar: instance_count(glb, f"teach_{bar}_motto") for bar in (1, 2, 3)}
    roof_circles = {bar: instance_count(glb, f"teach_{bar}_roof_circle") for bar in (1, 2, 3)}
    roof_ac = {bar: instance_count(glb, f"teach_{bar}_roof_ac") for bar in (1, 2, 3)}
    downpipes = {bar: instance_count(glb, f"teach_{bar}_downpipe") for bar in (1, 2, 3)}

    counts_ok = (
        all(teach_win[bar] >= 100 and teach_pane[bar] >= 100 for bar in (1, 2, 3))
        and hall_win >= 24
        and all(teach_motto[bar] == 8 for bar in (1, 2, 3))
        and all(roof_circles[bar] == 6 for bar in (1, 2, 3))
        and all(roof_ac[bar] >= 2 for bar in (1, 2, 3))
        and all(downpipes[bar] == 4 for bar in (1, 2, 3))
    )
    details.append(
        f"windows teach={teach_win[1]}/{teach_win[2]}/{teach_win[3]} "
        f"hall={hall_win}; motto={teach_motto[1]}; roof circles={roof_circles[1]}"
    )

    # --- corrected teaching facade / roofs --------------------------------
    facade_ok = True
    facade_bits = []
    if not missing:
        if any(f"teach_{bar}_bands" in bounds for bar in (1, 2, 3)):
            facade_ok = False
            facade_bits.append("continuous per-floor red bands still present")
        for bar in (1, 2, 3):
            cornice_h = part_size(bounds, f"teach_{bar}_cornice")[1]
            stair_h = part_size(bounds, f"teach_{bar}_stair_red")[1]
            circle_d = max(part_size(bounds, f"teach_{bar}_roof_circle_0")[0],
                           part_size(bounds, f"teach_{bar}_roof_circle_0")[2])
            if not (0.35 <= cornice_h <= 0.75 and 19.7 <= part_bottom(bounds, f"teach_{bar}_cornice") <= 20.2):
                facade_ok = False
                facade_bits.append(f"teach_{bar} cornice h {cornice_h:.2f}")
            if not (stair_h >= 15.0 and 19.55 <= part_top(bounds, f"teach_{bar}_stair_red") <= 20.7):
                facade_ok = False
                facade_bits.append(f"teach_{bar} stair red h {stair_h:.1f}")
            if not (1.8 <= circle_d <= 3.0 and 21.0 <= part_top(bounds, f"teach_{bar}_roof_circle_0") <= 21.8):
                facade_ok = False
                facade_bits.append(f"teach_{bar} roof circle d {circle_d:.1f}")
            motto_z = [part_bottom(bounds, f"teach_{bar}_motto_{i}") for i in range(8)]
            motto_h = [part_size(bounds, f"teach_{bar}_motto_{i}")[1] for i in range(8)]
            if not (max(motto_z) - min(motto_z) >= 6.0
                    and all(0.55 <= h <= 0.95 for h in motto_h)
                    and min(motto_z) >= 4.0):
                facade_ok = False
                facade_bits.append(f"teach_{bar} motto blocks")
        details.append("; ".join(facade_bits) if facade_bits else
                       "cornice + red stair wall + 2x4 motto blocks on all bars")

    # --- lecture hall / tiered classroom C kit ----------------------------
    kit_ok = True
    kit_bits = []
    if not missing:
        hall_2_top = part_top(bounds, "hall_report_roof_2")
        hall_3_top = part_top(bounds, "hall_report_roof_3")
        first_w, _, first_d = part_size(bounds, "step_first")
        t3_mid = _rect_centre(glb, "teach_3")
        report_mid = _rect_centre(glb, "hall_report")
        hall_rect = model_xy_range(glb, "hall_report")
        wing_rect = _union_rect(glb, ["step_1", "step_2", "step_3"])
        hall_se = (
            report_mid[0] > t3_mid[0] + 45.0
            and report_mid[1] < t3_mid[1] - 5.0
        )
        step_annex = (
            wing_rect is not None
            and -1.0 <= wing_rect[1] - hall_rect[0] <= 6.0
            and min(wing_rect[3], hall_rect[3]) - max(wing_rect[2], hall_rect[2]) >= 2.0
        )
        kit_ok = (
            part_bottom(bounds, "hall_report_canopy") <= 4.5
            and part_top(bounds, "hall_report_canopy") >= 3.6
            and part_bottom(bounds, "hall_report_step") <= 0.7
            and hall_2_top <= 10.8 and hall_3_top <= 11.6
            and part_top(bounds, "hall_report_louver") <= 9.6
            and hall_se and step_annex
            and 22.0 <= first_w <= 25.0 and 23.0 <= first_d <= 26.5
            and part_top(bounds, "step_first_roof_2") <= 8.2
            and part_bottom(bounds, "step_first_canopy") <= 4.2
        )
        if not kit_ok:
            kit_bits.append(
                f"hall roofs {hall_2_top:.1f}/{hall_3_top:.1f} at "
                f"({report_mid[0]:.1f},{report_mid[1]:.1f}) SE={hall_se} "
                f"step-annex={step_annex}; first classroom {first_w:.0f}x{first_d:.0f} m"
            )
        details.append("; ".join(kit_bits) if kit_bits else
                       f"report hall ({report_mid[0]:.1f},{report_mid[1]:.1f}) SE "
                       "+ stepped annex; first classroom present")

    # 2026-12-16: every corridor segment was removed with the admin building
    # and the unconfirmed teaching links.  No `cor_*` node may return.
    corridor_hits = sorted(name for name in bounds if name.startswith("cor_"))
    # 2026-12-29 user photo: corridors reinstated.  teach_1-2 and teach_2-3
    # connect on floors 1-5; teach_3-admin on floors 3 & 5; teach_1-zong
    # (entrance complex) on floors 1-4 (no 5th).  Named slabs are the contract.
    corr_slabs = {
        "corr_12_slab": (3.7, 19.52),
        "corr_23_slab": (3.7, 19.52),
        "corr_3admin_slab": (11.5, 19.52),
        "corr_1zong_slab": (3.7, 15.62),
    }
    corr_missing = [n for n in corr_slabs if n not in bounds]
    corr_floors_ok = True
    corr_floor_bits = []
    for name, (bot, top) in corr_slabs.items():
        if name not in bounds:
            corr_floor_bits.append(f"{name} missing")
            corr_floors_ok = False
            continue
        lo, hi = bounds[name]
        # each slab array is one stacked node; the first/last plate z (GLB
        # Y-up = index 1) prove the storey set: teach 1-5 (3.7..19.52),
        # admin floors 3+5 (11.5..19.52, two plates), zong 1-4 (3.7..15.62)
        ok = abs(lo[1] - bot) < 0.1 and abs(hi[1] - top) < 0.1
        corr_floors_ok = corr_floors_ok and ok
        corr_floor_bits.append(f"{name} {lo[1]:.1f}..{hi[1]:.1f}"
                               f" {'ok' if ok else 'expected ' + str((bot, top))}")
    details.append("corridors" if not corridor_hits else
                   "old corridors present: " + ", ".join(corridor_hits[:6]))
    details.append("corr slabs: " + ("; ".join(corr_floor_bits) if not corr_floors_ok
                                     else "teach 1-5 / admin 3+5 / zong 1-4"))
    report.add("model.c_detail", not missing and counts_ok and facade_ok and kit_ok,
               " | ".join(details[:3]))
    report.add("model.corridors", not corridor_hits and not corr_missing and corr_floors_ok,
               "no old cor_ segments; corridor slabs present (teach 1-5, "
               "admin 3+5, zong 1-4)" if not corr_missing and corr_floors_ok else
               ("corridor nodes: " + ", ".join(corr_missing[:4]) +
                ("; " + "; ".join(b for b in corr_floor_bits if "missing" in b or "/" in b) if not corr_floors_ok else "")))


def teaching_roof_signature(glb: dict) -> tuple[bool, str]:
    """Ticket 06: report-hall stepped roof/louver rhythm + 4-band classrooms.

    Shared by the main scene guard and the teaching close-up layout check so
    the two copies of the teaching cluster cannot drift.  The report hall keeps
    its 24x16 m body at (38,25) and the three stepped classrooms keep their
    10x9.2 m bodies; new roof plates/bands stay inside those envelopes.
    """
    bounds = glb["node_bounds"]
    mats = glb.get("node_materials", {})
    parts = (
        "hall_report_roof", "hall_report_roof_2", "hall_report_roof_3",
        "hall_report_roof_4", "hall_report_louver", "hall_report_louver_n",
        "hall_report_louver_mid",
        "step_1_roof", "step_2_roof", "step_3_roof", "step_4_roof",
        "step_1", "step_2", "step_3", "hall_report",
    )
    missing = missing_parts(bounds, parts)
    if missing:
        return False, "missing: " + ", ".join(missing)

    hall_rect = model_xy_range(glb, "hall_report")
    hall_cx, hall_cy = inner_centre(hall_rect)
    hall_w, hall_d = hall_rect[1] - hall_rect[0], hall_rect[3] - hall_rect[2]
    hall_ok = (
        abs(hall_w - 24.0) <= 0.1 and abs(hall_d - 16.0) <= 0.1
        and abs(hall_cx - 38.0) <= 0.15 and abs(hall_cy - 25.0) <= 0.15
    )

    roof_names = ("hall_report_roof", "hall_report_roof_2",
                  "hall_report_roof_3", "hall_report_roof_4")
    roof_sizes = [part_size(bounds, name) for name in roof_names]
    roof_tops = [part_top(bounds, name) for name in roof_names]
    roof_bottoms = [part_bottom(bounds, name) for name in roof_names]
    roof_steps = all(
        roof_sizes[i][0] > roof_sizes[i + 1][0] + 0.5
        and roof_sizes[i][2] > roof_sizes[i + 1][2] + 0.5
        and roof_tops[i] < roof_tops[i + 1] - 0.25
        and roof_bottoms[i + 1] <= roof_tops[i] + 0.06
        for i in range(3)
    ) and roof_tops[-1] <= 11.6
    roof_inside = all(
        model_xy_range(glb, inner)[0] >= model_xy_range(glb, "hall_report")[0] - 1.0
        and model_xy_range(glb, inner)[1] <= model_xy_range(glb, "hall_report")[1] + 1.0
        and model_xy_range(glb, inner)[2] >= model_xy_range(glb, "hall_report")[2] - 1.0
        and model_xy_range(glb, inner)[3] <= model_xy_range(glb, "hall_report")[3] + 1.0
        for inner in roof_names
    )
    roof_mats = all("roof" in mats.get(name, set()) for name in roof_names)

    louver_names = ("hall_report_louver", "hall_report_louver_n",
                    "hall_report_louver_mid")
    louver_ok = all(
        "louver" in mats.get(name, set())
        and part_size(bounds, name)[0] >= 18.0
        and 0.3 <= part_size(bounds, name)[1] <= 1.2
        for name in louver_names
    ) and (
        part_size(bounds, "hall_report_louver")[2] <= 0.6
        and part_size(bounds, "hall_report_louver_n")[2] <= 0.6
        and 14.0 <= part_size(bounds, "hall_report_louver_mid")[2] <= 20.0
    )
    south_y = _rect_centre(glb, "hall_report_louver")[1]
    north_y = _rect_centre(glb, "hall_report_louver_n")[1]
    louver_ok = (
        louver_ok
        and south_y < hall_cy - 6.0 and north_y > hall_cy + 6.0
        and 7.5 <= part_bottom(bounds, "hall_report_louver") <= 8.4
        and part_top(bounds, "hall_report_louver") <= 9.6
        and 7.5 <= part_bottom(bounds, "hall_report_louver_n") <= 8.4
        and part_top(bounds, "hall_report_louver_n") <= 9.6
        and 4.4 <= part_bottom(bounds, "hall_report_louver_mid") <= 5.2
        and part_top(bounds, "hall_report_louver_mid") <= 5.6
    )
    hall_win = instance_count(glb, "hall_report_win_frame")

    wing_rect = _union_rect(glb, ["step_1", "step_2", "step_3"]) or (0, 0, 0, 0)
    wing_w = wing_rect[1] - wing_rect[0]
    wing_d = wing_rect[3] - wing_rect[2]
    step_bodies = [
        (part_size(bounds, f"step_{i}")[0], part_size(bounds, f"step_{i}")[1],
         part_size(bounds, f"step_{i}")[2])
        for i in (1, 2, 3)
    ]
    wing_ok = (
        abs(wing_w - 10.0) <= 0.1 and abs(wing_d - 25.2) <= 0.1
        and all(abs(s[0] - 10.0) <= 0.1 and abs(s[2] - 9.2) <= 0.1
                for s in step_bodies)
        and abs(part_top(bounds, "step_1") - 6.5) <= 0.15
        and abs(part_top(bounds, "step_2") - 9.5) <= 0.15
        and abs(part_top(bounds, "step_3") - 12.5) <= 0.15
    )
    step_roofs = ("step_1_roof", "step_2_roof", "step_3_roof", "step_4_roof")
    step_tops = [part_top(bounds, name) for name in step_roofs]
    distinct_tops = len({round(top, 2) for top in step_tops}) == 4
    step_band_ok = (
        distinct_tops
        and max(step_tops) <= 12.95
        and all("roof" in mats.get(name, set()) for name in step_roofs)
        and all(
            min(model_xy_range(glb, name)[0] for name in step_roofs) >= wing_rect[0] - 0.5
            and max(model_xy_range(glb, name)[1] for name in step_roofs) <= wing_rect[1] + 0.5
            and min(model_xy_range(glb, name)[2] for name in step_roofs) >= wing_rect[2] - 0.5
            and max(model_xy_range(glb, name)[3] for name in step_roofs) <= wing_rect[3] + 0.5
            for name in step_roofs
        )
        and part_size(bounds, "step_4_roof")[0] >= 9.0
        and part_size(bounds, "step_4_roof")[2] >= 3.0
    )

    ok = (
        hall_ok and roof_steps and roof_inside and roof_mats
        and louver_ok and hall_win >= 32
        and wing_ok and step_band_ok
    )
    detail = (
        f"report hall {hall_w:.0f}x{hall_d:.0f} at ({hall_cx:.1f},{hall_cy:.1f}); "
        f"roof plates {len(roof_names)} tops "
        + "/".join(f"{top:.2f}" for top in roof_tops)
        + f" steps={roof_steps} inside={roof_inside}; louver bands "
        f"S/N/mid z {part_bottom(bounds, 'hall_report_louver'):.1f}/"
        f"{part_bottom(bounds, 'hall_report_louver_n'):.1f}/"
        f"{part_bottom(bounds, 'hall_report_louver_mid'):.1f}, "
        f"windows={hall_win}; step bodies {wing_w:.1f}x{wing_d:.1f}, "
        f"{len(step_tops)} roof bands tops "
        + "/".join(f"{top:.2f}" for top in sorted(step_tops))
        + f" distinct={distinct_tops}"
    )
    return ok, detail


def verify_teaching_roofs(report: Report, glb: dict) -> None:
    """Ticket 06: focused guard for report hall + stepped classroom roofs."""
    ok, detail = teaching_roof_signature(glb)
    report.add("model.teaching_roofs", ok, detail)


REMOVED_SIGN_NAMES = ("sign_activity_vertical", "sign_training_vertical")


def verify_removed_buildings(report: Report, glb: dict, doc: dict) -> None:
    """2026-12-16 cleanup: activity_center, training_center, canteen3 and all
    corridors (plus their two CJK signs) must stay absent.

    The admin building is no longer in this list: P0-10 (plan + photo evidence)
    re-added it south/south-west of teach_3 on 2026-12-28 and it is guarded by
    ``model.admin_building`` instead.  The other three still lack evidence.
    """
    removed_prefix = re.compile(r"^(?:activity|training|canteen3|cor_)")
    node_hits = sorted(name for name in glb["names"] if removed_prefix.match(name))
    mat_names = {str(m.get("name") or "") for m in doc.get("materials") or []}
    image_names = {str(i.get("name") or "") for i in doc.get("images") or []}
    texture_names = {str(t.get("name") or "") for t in doc.get("textures") or []}
    sign_hits = sorted(n for n in mat_names if n in REMOVED_SIGN_NAMES)
    image_hits = sorted(
        n for n in image_names | texture_names
        if any(removed in n for removed in REMOVED_SIGN_NAMES)
    )
    asset_hits = [
        f"tex_{name}.png" for name in REMOVED_SIGN_NAMES
        if (SIGN_ASSETS_DIR / f"tex_{name}.png").exists()
    ]
    ok = not node_hits and not sign_hits and not image_hits and not asset_hits
    report.add(
        "model.removed_buildings",
        ok,
        "activity_center, training_center, canteen3, corridors and "
        "sign_activity/training absent (admin re-added by P0-10)"
        if ok else
        "; ".join(filter(None, [
            f"nodes: {', '.join(node_hits[:8])}" if node_hits else "",
            f"materials: {', '.join(sign_hits)}" if sign_hits else "",
            f"images: {', '.join(image_hits)}" if image_hits else "",
            f"assets: {', '.join(asset_hits)}" if asset_hits else "",
        ])),
    )


def verify_public_details(report: Report, glb: dict, doc: dict) -> None:
    """Ticket 09: plaza ring consistency, restrained side gate and public signs.

    Evidence: the fan plaza has a ~12-15 m central circle in front of the
    crescent (research/gzwpc-campus-detail.md 3.3); gate.sculta is the same
    plan rotated 180 deg about the gate (x' = 48 - x, y' = 220 - y), so a gate
    local (0, 30) ring maps to main (48, 190). The NE side gate is a small
    service/pedestrian opening from the 2D plan only; its form stays a
    restrained opening (~6 m wide, ~4 m clear) without invented ornament.
    Canteens have no exterior sign evidence, so only clearance/massing is
    guarded.  The activity centre / training centre / canteen3 / admin were
    removed 2026-12-16 (guarded by ``verify_removed_buildings``).
    """
    bounds = glb["node_bounds"]
    mats = glb.get("node_materials", {})

    # --- plaza centre ring: main scene matches gate close-up + fan ----------
    ring_required = ("plaza_center_ring", "plaza_fan", "gate_wall")
    missing = missing_parts(bounds, ring_required)
    if missing:
        report.add("model.plaza_ring", False, "missing: " + ", ".join(missing))
    else:
        ring = model_xy_range(glb, "plaza_center_ring")
        ring_mid = inner_centre(ring)
        ring_w, _, ring_d = part_size(bounds, "plaza_center_ring")
        fan = model_xy_range(glb, "plaza_fan")
        # Same point as gate.sculta local (0, 30) under x'=48-x, y'=220-y.
        centre_ok = abs(ring_mid[0] - 48.0) <= 0.75 and abs(ring_mid[1] - 190.0) <= 0.75
        diam_ok = 11.8 <= ring_w <= 15.2 and 11.8 <= ring_d <= 15.2
        height_ok = 0.69 <= part_bottom(bounds, "plaza_center_ring") <= 0.8
        inside_fan = (
            ring[0] >= fan[0] + 0.5 and ring[1] <= fan[1] - 0.5
            and ring[2] >= fan[2] + 0.5 and ring[3] <= fan[3] - 0.5
        )
        hits = []
        fixed_obstacles = (
            "gate_wall", "gatehouse_l", "gatehouse_r", "tower_base",
            "road_drive", "road_north", "road_side", "road_e", "road_w",
            "road_ew", "road_ns", "road_s", "road_dorm", "road_west",
        )
        for name in fixed_obstacles:
            if name in bounds and rects_overlap(ring, model_xy_range(glb, name)):
                hits.append(name)
        for name in instance_names(glb, ("person_a", "person_b", "car")):
            if name in bounds and rects_overlap(ring, model_xy_range(glb, name)):
                hits.append(name)
        ok = centre_ok and diam_ok and height_ok and inside_fan and not hits
        report.add(
            "model.plaza_ring",
            ok,
            f"center ({ring_mid[0]:.1f},{ring_mid[1]:.1f}) "
            f"(matches gate local (0,30) -> main (48,190)); "
            f"{ring_w:.1f} m circle inside fan={inside_fan}; z "
            f"{part_bottom(bounds, 'plaza_center_ring'):.2f}-"
            f"{part_top(bounds, 'plaza_center_ring'):.2f}; "
            + (f"overlaps: {', '.join(hits[:5])}" if hits else "clear of gate/roads/people/cars"),
        )

    # --- NE side gate: restrained service/pedestrian opening --------------
    side_required = (
        "side_gate_pier_w", "side_gate_pier_e", "side_gate_beam",
        "side_gate_cap", "road_side", "north_wall_e", "north_wall_ne",
        "ground",
    )
    missing = missing_parts(bounds, side_required)
    if missing:
        report.add("model.side_gate", False, "missing: " + ", ".join(missing))
    else:
        piers = sorted(
            (model_xy_range(glb, "side_gate_pier_w"), model_xy_range(glb, "side_gate_pier_e")),
            key=lambda rect: (rect[0] + rect[1]) / 2,
        )
        west, east = piers
        opening = east[0] - west[1]
        beam = model_xy_range(glb, "side_gate_beam")
        wall_e = model_xy_range(glb, "north_wall_e")
        wall_ne = model_xy_range(glb, "north_wall_ne")
        road = model_xy_range(glb, "road_side")
        clear_height = part_bottom(bounds, "side_gate_beam") - part_top(bounds, "ground")
        cap_top = part_top(bounds, "side_gate_cap")
        side_ok = (
            5.0 <= opening <= 6.5
            and 3.8 <= clear_height <= 4.6
            and 5.5 <= cap_top <= 6.2
            and beam[0] <= west[1] + 0.15
            and beam[1] >= east[0] - 0.15
            and abs((west[1] + east[0]) / 2 - 110.0) <= 0.75
            and abs(west[0] - wall_e[1]) <= 0.4
            and abs(east[1] - wall_ne[0]) <= 0.4
            and road[0] >= west[1] - 0.3
            and road[1] <= east[0] + 0.3
            and abs((road[0] + road[1]) / 2 - 110.0) <= 0.5
        )
        report.add(
            "model.side_gate",
            side_ok,
            f"opening {opening:.1f} m (x {west[1]:.1f}..{east[0]:.1f}), clear "
            f"height {clear_height:.1f} m, cap top {cap_top:.1f}; piers fill wall "
            f"gaps x {west[0]:.1f}..{east[1]:.1f}; road_side x "
            f"{road[0]:.1f}..{road[1]:.1f}; beam spans opening="
            f"{beam[0] <= west[1] + 0.15 and beam[1] >= east[0] - 0.15}",
        )

    # --- main canteen clearances (no over-invented massing) ---------------
    clear_required = ("canteen", "canteen_wing", "library")
    missing = missing_parts(bounds, clear_required)
    if missing:
        report.add("model.public_clearance", False, "missing: " + ", ".join(missing))
    else:
        c_main = model_xy_range(glb, "canteen")
        c_wing = model_xy_range(glb, "canteen_wing")
        lib = model_xy_range(glb, "library")
        road_names = (
            "road_drive", "road_ew", "road_w", "road_e", "road_ns",
            "road_s", "road_dorm", "road_west", "road_north", "road_side",
        )
        road_rects = [(name, model_xy_range(glb, name)) for name in road_names if name in bounds]
        tree_hits = []
        for name in instance_names(glb, ("tree_round", "tree_pine", "dorm_court_tree", "palm")):
            if name not in bounds:
                continue
            cx, cy = inner_centre(model_xy_range(glb, name))
            for label, rect in (("canteen", c_main), ("canteen_wing", c_wing)):
                if rect[0] <= cx <= rect[1] and rect[2] <= cy <= rect[3]:
                    tree_hits.append(f"{name}@{label}")
        road_hits = []
        for label, rect in (("canteen", c_main), ("canteen_wing", c_wing)):
            for rname, rrect in road_rects:
                if rects_overlap(rect, rrect):
                    road_hits.append(f"{label}x{rname}")
        l_w = max(c_main[1], c_wing[1]) - min(c_main[0], c_wing[0])
        l_d = max(c_main[3], c_wing[3]) - min(c_main[2], c_wing[2])
        massing_ok = (
            34.0 <= l_w <= 45.5
            and 26.0 <= l_d <= 35.5
            and 8.5 <= part_size(bounds, "canteen")[1] <= 10.0
            and rect_gap(c_main, lib) >= 8.0
        )
        ok = not tree_hits and not road_hits and massing_ok
        report.add(
            "model.public_clearance",
            ok,
            f"canteen L footprint {l_w:.0f}x{l_d:.0f} m 2-storey; "
            f"library gap {rect_gap(c_main, lib):.1f} m; "
            + (f"tree hits: {', '.join(tree_hits[:3])}" if tree_hits else "clear of trees")
            + "; "
            + (f"road hits: {', '.join(road_hits[:3])}" if road_hits else "clear of roads"),
        )


def verify_facade_rhythm(report: Report, glb: dict) -> None:
    """Ticket 03 (batch 2): lock the key-facade rhythm against the photo specs.

    Batch 1 corrected plan *positions*; batch 2 pins the *facade* rhythm of the
    buildings the official plan/3D map and photos document as [V]/[I]: the
    library's orange end wall + 4x10 window grid, the zonghelou's 12-bay
    segment/band/fin/pier rhythm, the three teaching bars' 11x5 window grids,
    the art building's orange body + white strip glazing, and the training
    building's louver curtain + brick end walls.  [?] items (gate form, canteen
    exterior, statue identity, dorm numbering) stay untouched.  Each check reads
    the built GLB's named nodes (counts + pitches + material), never the source
    string or hard-coded coordinates.
    """
    bounds = glb["node_bounds"]
    mats = glb.get("node_materials", {})

    # --- library: orange end wall + 4x10 window grid + spandrels --------------
    required_lib = (
        "library_orange", "library_spandrel", "library_glass", "library_sign",
        "library_pergola_slat", "library_trellis_post", "library_mullion",
    )
    missing = missing_parts(bounds, required_lib)
    if missing:
        report.add("model.facade_library", False, "missing: " + ", ".join(missing))
    else:
        problems = []
        orange = model_xy_range(glb, "library_orange")
        orange_ok = (
            "orange" in mats.get("library_orange", set())
            and 9.0 <= orange[3] - orange[2] <= 11.0      # ~10 m end-wing depth
            and part_top(bounds, "library_orange") >= 20.0  # full height
        )
        if not orange_ok:
            problems.append(f"orange end wall {orange[3]-orange[2]:.1f} m deep, "
                            f"z-top {part_top(bounds, 'library_orange'):.1f}")
        # 4 floor rows x 10 bays on the long (south) face.
        lib_bays = count_names(glb, r"^library_win_frame_s\d+_\d+$")
        if lib_bays != 40:
            problems.append(f"south window frames {lib_bays} (want 40)")
        lib_rows = sorted({round(bounds[n][1][1], 2) for n in glb["names"]
                           if re.match(r"^library_win_frame_s\d+_\d+$", n)})
        if len(lib_rows) != 4:
            problems.append(f"south window rows {len(lib_rows)} (want 4)")
        else:
            pitches = [lib_rows[i + 1] - lib_rows[i] for i in range(3)]
            if not all(3.7 <= p <= 4.1 for p in pitches):
                problems.append(f"floor pitch {pitches}")
        # Orange spandrel bands ride the full 4-storey south face.
        spandrel = model_xy_range(glb, "library_spandrel")
        spandrel_ok = (
            "orange" in mats.get("library_spandrel", set())
            and spandrel[1] - spandrel[0] >= 30.0
            and part_top(bounds, "library_spandrel") >= 13.0
        )
        if not spandrel_ok:
            problems.append("orange spandrel band too small")
        # Full-height glass slot + roof pergola + vertical sign.
        if part_top(bounds, "library_glass") < 20.0:
            problems.append("glass slot not full height")
        if "white" not in mats.get("library_trellis_post", set()):
            problems.append("roof trellis missing")
        if "sign_library_vertical" not in mats.get("library_sign", set()):
            problems.append("vertical sign missing")
        report.add("model.facade_library", not problems, "; ".join(problems)
                   if problems else f"south grid {lib_bays} frames / {len(lib_rows)} rows, "
                   f"orange end wall + spandrels + glass slot + pergola + sign")

    # --- zonghelou: 12-bay segment/band/fin/pier rhythm + green cylinder ------
    zong_required = ("zong_glass", "zong_sign_l", "zong_sign_r", "zong_badge")
    missing = missing_parts(bounds, zong_required)
    if missing:
        report.add("model.facade_zong", False, "missing: " + ", ".join(missing))
    else:
        counts = {label: count_names(glb, pattern) for label, pattern in (
            ("segments", r"^zong_seg_\d+$"),
            ("bands", r"^zong_band_\d+$"),
            ("fins", r"^zong_fin_\d+$"),
            ("piers", r"^zong_pier_\d+$"),
        )}
        problems = [f"{k} {v} (want 12)" for k, v in counts.items() if v != 12]
        if "green_glass" not in mats.get("zong_glass", set()):
            problems.append("green glass cylinder missing")
        if part_top(bounds, "zong_glass") < 24.0:
            problems.append("green cylinder not full height")
        if "red" not in mats.get("zong_badge", set()):
            problems.append("roof badge missing")
        if not ("sign_zong_left_cn" in mats.get("zong_sign_l", set())
                and "sign_zong_right_cn" in mats.get("zong_sign_r", set())):
            problems.append("roof name signs missing")
        report.add("model.facade_zong", not problems, "; ".join(problems)
                   if problems else "12 seg/band/fin/pier + green cylinder + name signs + badge")

    # --- teaching bars: 11 x 5 window grid + red cornice + pergola + motto ----
    teach_problems = []
    for bar in ("teach_1", "teach_2", "teach_3"):
        frames = count_names(glb, rf"^{bar}_win_frame_s\d+_\d+$")
        if frames != 55:
            teach_problems.append(f"{bar} frames {frames} (want 55)")
        cornice = f"{bar}_cornice"
        if cornice not in bounds:
            teach_problems.append(f"{bar} cornice missing")
        elif "red" not in mats.get(cornice, set()):
            teach_problems.append(f"{bar} cornice not red")
        pergola = f"{bar}_pergola"
        if pergola not in bounds:
            teach_problems.append(f"{bar} pergola missing")
        elif part_top(bounds, pergola) < 22.0:
            teach_problems.append(f"{bar} pergola not roof-height")
        if not count_names(glb, rf"^{bar}_motto_\d+$"):
            teach_problems.append(f"{bar} motto missing")
    report.add("model.facade_teach", not teach_problems, "; ".join(teach_problems)
               if teach_problems else "3 bars x 55 window frames (11 bays x 5 floors) + "
               "red cornice + roof pergola + motto")

    # --- art building: orange body + white strip glazing + tower --------------
    art_required = ("art", "art_glass_strip_e", "art_glass_strip_s",
                    "art_windows", "art_windows_s", "art_tower_core",
                    "art_tower_glass", "art_c_strip_mullion_e")
    missing = missing_parts(bounds, art_required)
    if missing:
        report.add("model.facade_art", False, "missing: " + ", ".join(missing))
    else:
        problems = []
        if "orange" not in mats.get("art", set()):
            problems.append("body not orange")
        strip = model_xy_range(glb, "art_glass_strip_e")
        if part_top(bounds, "art_glass_strip_e") < 18.0:
            problems.append("east strip glazing not full height")
        if not (21.0 <= strip[3] - strip[2] <= 23.0):
            problems.append(f"east strip {strip[3]-strip[2]:.1f} m long")
        if "glass" not in mats.get("art_glass_strip_e", set()):
            problems.append("east strip not glass")
        if "glass" not in mats.get("art_tower_glass", set()):
            problems.append("tower glazing missing")
        if part_top(bounds, "art_tower_core") < 27.0:
            problems.append("tower not tall")
        report.add("model.facade_art", not problems, "; ".join(problems)
                   if problems else "orange body + full-height white strip glazing + glazed tower")

    # --- training building: louver curtain + brick end walls + bridge ---------
    shixun_required = ("shixun_end_e", "shixun_end_w", "shixun_louver_slats",
                       "shixun_c_bridge_deck", "shixun_c_bridge_rail",
                       "shixun_c_roof_rail")
    missing = missing_parts(bounds, shixun_required)
    if missing:
        report.add("model.facade_shixun", False, "missing: " + ", ".join(missing))
    else:
        problems = []
        if "brick_red" not in mats.get("shixun_end_e", set()) or \
           "brick_red" not in mats.get("shixun_end_w", set()):
            problems.append("brick end walls not brick_red")
        if part_top(bounds, "shixun_louver_slats") < 21.0:
            problems.append("louver curtain too short")
        # Elevated connector deck spans the two blocks; roof rail runs the roof.
        # 2026-12-29: shixun rotated -90 deg (U opening west), so the long axis
        # is Y; use the max footprint dimension.
        if max(part_size(bounds, "shixun_c_bridge_deck")) < 15.0:
            problems.append("bridge deck too short")
        if part_top(bounds, "shixun_c_bridge_rail") < 20.0:
            problems.append("bridge rail not elevated")
        if max(part_size(bounds, "shixun_c_roof_rail")) < 30.0:
            problems.append("roof rail too short")
        report.add("model.facade_shixun", not problems, "; ".join(problems)
                   if problems else "louver curtain + brick end walls + elevated bridge + roof rail")


ROOF_AC_SPECS = {
    # 2026-12-28: bars re-spaced to the plan gap.  The step now runs along
    # ~73 deg (nearly perpendicular to the 33 deg bars) about teach_2, giving
    # ~7 m clear along the bar normal instead of the fused 0.54 m.  Centres
    # below are the measured GLB bar centres after the re-spacing.
    "teach_1": {"centre": (3.472, 100.760), "size": (60.0, 15.0), "angle": 33.0},
    "teach_2": {"centre": (-6.298, 68.196), "size": (60.0, 15.0), "angle": 33.0},
    "teach_3": {"centre": (-16.068, 35.641), "size": (60.0, 15.0), "angle": 33.0},
}


def verify_roof_ac(report: Report, glb: dict) -> None:
    """Roof AC units must sit on their building roof, inset from the parapet.

    The instances are placed in world coordinates; this guards against the
    local-offset-as-absolute bug that left units hovering over courtyards.
    """
    bounds = glb["node_bounds"]
    names = glb["names"]
    issues = []
    counts = []
    for building, spec in ROOF_AC_SPECS.items():
        instances = sorted(name for name in names if name.startswith(f"{building}_roof_ac_"))
        counts.append(f"{building}={len(instances)}")
        if not instances:
            issues.append(f"{building}: no roof AC instances")
            continue
        cx0, cy0 = spec["centre"]
        half_length, half_width = spec["size"][0] / 2, spec["size"][1] / 2
        angle = math.radians(spec.get("angle", 15.0))
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        for name in instances:
            cx, cy = inner_centre(model_xy_range(glb, name))
            dx, dy = cx - cx0, cy - cy0
            local_x = dx * cos_a + dy * sin_a
            local_y = -dx * sin_a + dy * cos_a
            base = part_bottom(bounds, name)
            if (
                abs(local_x) > half_length - 1.0
                or abs(local_y) > half_width - 1.0
                or not 21.0 <= base <= 21.2
            ):
                issues.append(
                    f"{name} at ({cx:.1f},{cy:.1f}) local ({local_x:.1f},{local_y:.1f}) "
                    f"base {base:.1f}"
                )
    report.add(
        "model.roof_ac",
        not issues,
        "roof AC on teach_1/2/3 roofs, inset from parapets; " + ", ".join(counts)
        if not issues
        else "; ".join(issues[:6]),
    )

def _material_factors(material: dict) -> tuple:
    pbr = material.get("pbrMetallicRoughness") or {}
    return (
        pbr.get("baseColorFactor"),
        pbr.get("metallicFactor"),
        pbr.get("roughnessFactor"),
    )


def verify_texture_contract(
    report: Report,
    metrics: dict,
    raw_doc: dict | None,
    doc: dict,
    blob: bytes,
) -> None:
    """Texture seam: counts/UV, preserved factors, baked assets, sign UVs."""
    stats = texture_document_stats(doc)
    metrics["textures"] = stats["textures"]
    metrics["uv_primitives"] = stats["uv_primitives"]
    image_names = set(stats["image_names"])
    expected_sign_images = {f"tex_{name}" for name in SIGN_MATERIAL_NAMES}
    expected_tile_images = {
        "tex_asphalt", "tex_ground", "tex_paint", "tex_panel",
        "tex_paving", "tex_roof", "tex_tile", "tex_water",
    }
    counts_ok = (
        stats["textures"] == MAIN_TEXTURE_CONTRACT["textures"]
        and stats["images"] == stats["textures"]
        and stats["tile_textures"] == MAIN_TEXTURE_CONTRACT["tile_textures"]
        and stats["sign_textures"] == MAIN_TEXTURE_CONTRACT["sign_textures"]
        and stats["uv_primitives"] == MAIN_TEXTURE_CONTRACT["uv_primitives"]
        and stats["sign_uv_primitives"] == MAIN_TEXTURE_CONTRACT["sign_textures"]
        and expected_sign_images <= image_names
        and expected_tile_images <= image_names
    )
    report.add(
        "model.textures",
        counts_ok,
        f"{stats['textures']} textures ({stats['tile_textures']} tile + "
        f"{stats['sign_textures']} sign), {stats['uv_primitives']} UV primitives "
        f"({stats['sign_uv_primitives']} sign); expected "
        f"{MAIN_TEXTURE_CONTRACT['textures']}/"
        f"{MAIN_TEXTURE_CONTRACT['uv_primitives']}",
    )

    factor_problems: list[str] = []
    if raw_doc is None:
        factor_problems.append("raw sculta export unavailable")
    else:
        # sculta may emit several materials with the same name and different
        # factors, so compare by index/order rather than collapsing by name.
        raw_mats = raw_doc.get("materials") or []
        tex_mats = doc.get("materials") or []
        if len(raw_mats) != len(tex_mats):
            factor_problems.append(
                f"material count {len(raw_mats)} -> {len(tex_mats)}"
            )
        else:
            for index, (raw, material) in enumerate(zip(raw_mats, tex_mats)):
                name = str(material.get("name") or "")
                if str(raw.get("name") or "") != name:
                    factor_problems.append(
                        f"material {index}: name {raw.get('name')} -> {name}"
                    )
                    continue
                if _material_factors(material) != _material_factors(raw):
                    factor_problems.append(
                        f"{name}#{index}: {_material_factors(raw)} -> "
                        f"{_material_factors(material)}"
                    )
        for material in tex_mats:
            name = str(material.get("name") or "")
            if name in SIGN_MATERIAL_NAMES:
                pbr = material.get("pbrMetallicRoughness") or {}
                factor = pbr.get("baseColorFactor")
                if factor is not None and any(
                    abs(float(v) - 1.0) > 1e-6 for v in factor[:3]
                ):
                    factor_problems.append(f"{name}: factor {factor} not white")
    report.add(
        "model.material_factors",
        not factor_problems,
        f"all source baseColorFactor/metallic/roughness preserved; "
        f"{len(SIGN_MATERIAL_NAMES)} sign materials carry white factors"
        if not factor_problems
        else "; ".join(factor_problems[:6]),
    )

    asset_problems: list[str] = []
    images = {str(image.get("name") or ""): image for image in doc.get("images") or []}
    buffer_views = doc.get("bufferViews") or []
    for material_name in SIGN_MATERIAL_NAMES:
        image_name = f"tex_{material_name}"
        asset_path = SIGN_ASSETS_DIR / f"{image_name}.png"
        if not asset_path.is_file():
            asset_problems.append(f"{image_name}.png missing asset")
            continue
        image = images.get(image_name)
        if image is None:
            asset_problems.append(f"{image_name} not embedded")
            continue
        bv_idx = image.get("bufferView")
        if not isinstance(bv_idx, int) or not (0 <= bv_idx < len(buffer_views)):
            asset_problems.append(f"{image_name} bad bufferView")
            continue
        bv = buffer_views[bv_idx]
        start = int(bv.get("byteOffset", 0))
        end = start + int(bv.get("byteLength", 0))
        if blob[start:end] != asset_path.read_bytes():
            asset_problems.append(f"{image_name} differs from assets/signs")
    report.add(
        "model.sign_assets",
        not asset_problems,
        f"{len(SIGN_MATERIAL_NAMES)} committed sign PNGs embedded byte-identically"
        if not asset_problems
        else "; ".join(asset_problems[:6]),
    )

    wiring_problems: list[str] = []
    for material_name in SIGN_MATERIAL_NAMES:
        info = material_texture_uv(doc, material_name)
        if info["mat_idx"] is None:
            wiring_problems.append(f"{material_name}: missing material")
        elif info["texture"] != f"tex_{material_name}":
            wiring_problems.append(f"{material_name}: texture {info['texture']}")
        elif not info["alpha_blend"] or info["double_sided"] or not info["uv_ok"]:
            wiring_problems.append(
                f"{material_name}: alpha={info['alpha_blend']} ds={info['double_sided']} uv={info['uv_ok']}"
            )
    orientation_ok, faces_checked, orient_problems = sign_uv_orientation(doc, blob)
    report.add(
        "model.sign_wiring",
        not wiring_problems,
        f"{len(SIGN_MATERIAL_NAMES)} sign materials -> tex_sign_* textures, "
        "BLEND, single-sided (doubleSided=false), TEXCOORD_0"
        if not wiring_problems
        else "; ".join(wiring_problems[:6]),
    )
    report.add(
        "model.sign_uv_orientation",
        orientation_ok,
        f"{faces_checked} vertical sign faces: +u viewer-right, v downward"
        if orientation_ok
        else "; ".join(orient_problems[:6]),
    )


def verify_model(report: Report, metrics: dict) -> None:
    # 1. scene lint ---------------------------------------------------------
    lint = run([*SCULTA, "lint", "--unit", "m", "gzwpc.sculta"], "model-lint", timeout=300)
    lint_errors = error_lines(lint.stdout + lint.stderr)
    warning_count = len(re.findall(r"^\s*-\s*\[WARN", lint.stdout, re.MULTILINE))
    report.add(
        "model.lint",
        lint.returncode == 0 and not lint_errors,
        f"exit {lint.returncode}; {len(lint_errors)} errors, {warning_count} warnings"
        + (f"; {lint_errors[0]}" if lint_errors else ""),
    )

    # 2. strict scene evaluation + GLB export + iso render ------------------
    eval_result = run(
        [
            *SCULTA, "eval", "--scene", "--strict", "--unit", "m",
            "--out", ".verify/gzwpc.glb",
            "--render", ".verify/gzwpc-iso.png", "--view", "iso", "--size", "2000",
            "--json", "gzwpc.sculta",
        ],
        "model-eval",
        timeout=600,
    )
    observation = parse_eval_json(eval_result.stdout)
    counts = parse_counts(observation)
    eval_errors = error_lines(eval_result.stdout + eval_result.stderr)
    warnings = (observation or {}).get("warnings", [])
    warning_errors = [warning for warning in warnings if "error" in str(warning).lower()]
    eval_ok = (
        eval_result.returncode == 0
        and observation is not None
        and observation.get("ok") is True
        and not eval_errors
        and not warning_errors
    )
    report.add(
        "model.eval",
        eval_ok,
        f"exit {eval_result.returncode}; strict=yes; "
        f"ok={None if observation is None else observation.get('ok')}; "
        f"warnings={len(warnings)}"
        + (f"; {tail(eval_result.stderr, 3)}" if not eval_ok else ""),
    )

    if counts is None:
        report.add("model.counts", False, "CLI output did not contain parts=... insts=...")
    else:
        metrics["parts"], metrics["insts"] = counts
        report.add("model.counts", True, f"parts={counts[0]} insts={counts[1]}")

    # The page/build/rebuild tools share scripts/showcase-meta.json; keep it
    # honest against the freshly evaluated model and the canonical GLB.
    try:
        meta = json.loads(META.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        meta = {}
        report.add("model.meta", False, f"{META.name}: {exc}")
    else:
        canonical_glb = ROOT / "gzwpc.glb"
        glb_kb = round(canonical_glb.stat().st_size / 1024) if canonical_glb.exists() else -1
        compressed_kb = (
            round(COMPRESSED_GLB.stat().st_size / 1024)
            if COMPRESSED_GLB.exists() else -1
        )
        meta_ok = (
            counts is not None
            and meta.get("parts") == counts[0]
            and meta.get("insts") == counts[1]
            and meta.get("glb_kb") == glb_kb
            and meta.get("glb_compressed_kb") == compressed_kb
        )
        report.add(
            "model.meta",
            meta_ok,
            f"{META.name}: parts={meta.get('parts')} insts={meta.get('insts')} "
            f"glb={meta.get('glb_kb')} KB (eval {counts}, canonical {glb_kb} KB), "
            f"compressed={meta.get('glb_compressed_kb')} KB (canonical {compressed_kb} KB)",
        )

    # The shipped viewer must not carry test-only switches (the page harness
    # loads the page without query parameters).
    viewer_path = ROOT / "assets" / "campus-viewer.bundle.js"
    try:
        viewer_js = viewer_path.read_text(encoding="utf-8")
    except OSError as exc:
        report.add("page.viewer_source", False, str(exc))
    else:
        report.add(
            "page.viewer_source",
            "noshadow" not in viewer_js,
            "shipped viewer has no test-only query switch"
            if "noshadow" not in viewer_js
            else "viewer bundle still contains ?noshadow handling",
        )

    # 3. parse the exported GLB --------------------------------------------
    glb_path = VERIFY / "gzwpc.glb"
    if not glb_path.exists() or glb_path.stat().st_size == 0:
        report.add("model.glb", False, "exported GLB missing")
        report.add("model.bbox", False, "no GLB to inspect")
    else:
        raw_doc = None
        try:
            raw_doc, _ = read_glb(glb_path)
        except (OSError, GlbFormatError):
            pass
        texture_result = run(
            [sys.executable, str(ROOT / "scripts" / "texture-glb.py"),
             "--input", str(glb_path)],
            "model-texture",
            timeout=300,
        )
        try:
            glb = inspect_glb(glb_path)
            doc, blob = read_glb(glb_path)
            metrics["glb_kb"] = f"{glb_path.stat().st_size / 1024:.0f} KB"
            report.add(
                "model.glb",
                True,
                f"{metrics['glb_kb']}, {glb['nodes']} nodes, {glb['meshes']} meshes",
            )
            metrics["bbox"] = bbox_text(glb["bbox"])
            bbox_ok = bbox_is_sane(glb["bbox"], 100.0, 1000.0, 5.0, 200.0)
            envelope_ok = node_bounds_are_sane(glb)
            report.add(
                "model.bbox",
                bbox_ok and envelope_ok,
                f"{metrics['bbox']} (x/y/z); {glb['mesh_nodes']} node bounds, "
                f"envelope={'ok' if envelope_ok else 'FAIL'}",
            )
            missing = sorted(set(MAIN_REQUIRED_PARTS) - glb["names"])
            report.add(
                "model.landmarks",
                not missing,
                f"{len(MAIN_REQUIRED_PARTS)} required parts present"
                if not missing
                else "missing: " + ", ".join(missing[:8]),
            )
            if texture_result.returncode != 0:
                report.add(
                    "model.textures",
                    False,
                    f"texture-glb exit {texture_result.returncode}: "
                    f"{tail(texture_result.stderr or texture_result.stdout, 2)}",
                )
                for check in (
                    "model.material_factors", "model.sign_assets",
                    "model.sign_wiring", "model.sign_uv_orientation",
                ):
                    report.add(check, False, "texture postprocess failed")
            else:
                verify_texture_contract(report, metrics, raw_doc, doc, blob)
            verify_layout(report, glb)
            verify_west_axis(report, glb)
            verify_east_axis(report, glb)
            verify_greenery(report, glb)
            verify_props(report, glb)
            verify_landscape(report, glb)
            verify_sign_geometry(report, glb)
            verify_landscape_detail(report, glb)
            verify_musician_statue_count(report, glb)
            verify_glass_innovation_building(report, glb)
            verify_plaza_radial(report, glb)
            verify_title_compass(report, glb)
            verify_a_detail(report, glb)
            verify_entry_landmarks(report, glb)
            verify_tower_bar_colour_order(report, glb)
            verify_slogan_east_wing(report, glb)
            verify_a_dorm(report, glb)
            verify_dorm_facade(report, glb)
            verify_dorm_bands(report, glb)
            verify_a_canteen(report, glb)
            verify_a_gym(report, glb)
            verify_gym_refinement(report, glb)
            verify_a_west(report, glb)
            verify_art_tower(report, glb)
            verify_a_gates(report, glb)
            verify_a_landscape(report, glb)
            verify_c_slice(report, glb)
            verify_teaching_roofs(report, glb)
            verify_all_c(report, glb)
            verify_shixun_courtyard(report, glb)
            verify_removed_buildings(report, glb, doc)
            verify_public_details(report, glb, doc)
            verify_facade_rhythm(report, glb)
            verify_roof_ac(report, glb)

            stats = texture_document_stats(doc)
            bounds = glb["node_bounds"]
            hall_height = round(
                part_top(bounds, "hall_finial") - part_bottom(bounds, "hall_body"), 2
            )
            piers = sorted(
                (model_xy_range(glb, "side_gate_pier_w"),
                 model_xy_range(glb, "side_gate_pier_e")),
                key=lambda rect: (rect[0] + rect[1]) / 2,
            )
            side_gate_width = round(piers[1][0] - piers[0][1], 1)
            canonical_source = ROOT / "gzwpc.glb"
            ratio = (
                round(COMPRESSED_GLB.stat().st_size / canonical_source.stat().st_size * 100, 1)
                if canonical_source.exists() and COMPRESSED_GLB.exists() else -1
            )
            expected_meta = {
                "glb_ratio_pct": ratio,
                "textures": stats["textures"],
                "uv_primitives": stats["uv_primitives"],
                "tile_textures": stats["tile_textures"],
                "sign_textures": stats["sign_textures"],
                "hall_height_m": hall_height,
                "side_gate_width_m": side_gate_width,
            }
            page_meta_problems = [
                f"{key}={meta.get(key)} (fresh {value})"
                for key, value in expected_meta.items()
                if meta.get(key) != value
            ]
            report.add(
                "model.meta_page",
                not page_meta_problems,
                f"{META.name}: ratio={ratio}%, textures={stats['textures']}/"
                f"{stats['uv_primitives']} UV, hall={hall_height} m, "
                f"side gate={side_gate_width} m"
                if not page_meta_problems
                else "; ".join(page_meta_problems),
            )
        except (GlbError, ValueError) as exc:
            report.add("model.glb", False, str(exc))
            report.add("model.bbox", False, "GLB could not be parsed")
            report.add("model.landmarks", False, "GLB could not be parsed")
            for check in ("model.greenery", "model.props", "model.landscape",
                          "model.sign_geometry", "model.landscape_detail",
                          "model.plaza_radial",
                          "model.title_compass", "model.a_detail",
                          "model.entry_landmarks",
                          "model.tower_bar_colour_order", "model.slogan_east_wing",
                          "model.textures", "model.material_factors",
                          "model.sign_assets", "model.sign_wiring",
                          "model.sign_uv_orientation", "model.meta_page",
                          "model.a_dorm", "model.dorm_corridor",
                          "model.dorm_band_count",
                          "model.a_canteen", "model.a_gym", "model.gym_refinement",
                          "model.a_west", "model.art_tower", "model.a_gates", "model.a_landscape",
                          "model.c_detail", "model.corridors", "model.roof_ac",
                          "model.c_dorm", "model.c_canteen", "model.c_gym",
                          "model.c_west", "model.c_gates", "model.c_landscape",
                          "model.c_library_hall", "model.shixun_courtyard",
                          "model.teaching_roofs", "model.plaza_ring",
                          "model.side_gate", "model.removed_buildings",
                          "model.public_clearance"):
                report.add(check, False, "GLB could not be parsed")

    # 4. top + iso renders --------------------------------------------------
    top_result = run(
        [*SCULTA, "render", "--scene", "--size", "1800", "--view", "top",
         "--out", ".verify/gzwpc-top.png", "gzwpc.sculta"],
        "model-top-render",
        timeout=600,
    )
    try:
        iso_text = png_text(VERIFY / "gzwpc-iso.png")
        top_text = png_text(VERIFY / "gzwpc-top.png")
        iso_width, iso_height = png_dimensions(VERIFY / "gzwpc-iso.png")
        top_width, top_height = png_dimensions(VERIFY / "gzwpc-top.png")
        renders_ok = (
            top_result.returncode == 0
            and max(iso_width, iso_height) == 2000
            and max(top_width, top_height) == 1800
        )
        report.add(
            "model.renders",
            renders_ok,
            f"iso {iso_text}; top {top_text}; top exit {top_result.returncode}",
        )
    except (OSError, ValueError) as exc:
        report.add("model.renders", False, str(exc))

    # 5. gate + library close-ups ------------------------------------------
    check_closeup(
        report,
        "model.gate",
        "gate",
        GATE_REQUIRED_PARTS,
        (10.0, 800.0, 2.0, 200.0),
        layout=gate_closeup_layout,
    )
    check_closeup(
        report,
        "model.library",
        "library",
        LIBRARY_REQUIRED_PARTS,
        (10.0, 800.0, 2.0, 200.0),
        layout=library_closeup_layout,
    )
    check_closeup(
        report,
        "model.teach_closeup",
        "teach-closeup",
        TEACH_REQUIRED_PARTS,
        (10.0, 800.0, 2.0, 200.0),
        layout=teach_closeup_layout,
    )


def gate_closeup_layout(glb: dict) -> tuple[bool, str]:
    """Ticket 04: street-side gate frame keeps the new entrance composition.

    Local frame: gate wall at y=0 (x 8..44), fan behind (y 8..50), crescent
    centre (0,10), hall at the crescent's north-east end (-56,16).
    """
    gate = model_xy_range(glb, "gate_wall")
    fan = model_xy_range(glb, "plaza_fan")
    hall = model_xy_range(glb, "hall_body")
    glass = model_xy_range(glb, "zong_glass")
    gate_mid = inner_centre(gate)
    fan_mid = inner_centre(fan)
    hall_mid = inner_centre(hall)
    glass_mid = inner_centre(glass)
    hall_ok, hall_detail = hall_entry_signature(glb, center=(-56.0, 16.0))
    tower_ok, tower_detail = tower_bar_colour_signature(glb)
    ring = model_xy_range(glb, "plaza_center_ring") if "plaza_center_ring" in glb["node_bounds"] else (0.0, 0.0, 0.0, 0.0)
    ring_mid = inner_centre(ring)
    ring_w, _, ring_d = (part_size(glb["node_bounds"], "plaza_center_ring")
                         if "plaza_center_ring" in glb["node_bounds"] else (0.0, 0.0, 0.0))
    # Ticket 09: local (0,30) maps to main (48,190) under x'=48-x, y'=220-y.
    ring_ok = (
        "plaza_center_ring" in glb["node_bounds"]
        and abs(ring_mid[0] - 0.0) <= 0.5
        and abs(ring_mid[1] - 30.0) <= 0.5
        and 11.8 <= ring_w <= 15.2
        and 11.8 <= ring_d <= 15.2
        and ring[0] >= fan[0] + 0.5 and ring[1] <= fan[1] - 0.5
        and ring[2] >= fan[2] + 0.5 and ring[3] <= fan[3] - 0.5
    )
    ok = (
        7.0 <= gate[0] <= 9.0
        and 43.0 <= gate[1] <= 45.0
        and abs(gate_mid[1]) < 1.0
        and 7.0 <= fan[2] <= 9.5
        and 49.0 <= fan[3] <= 51.0
        and hall_mid[0] < fan_mid[0] - 30.0
        and hall_mid[1] < 20.0
        and glass_mid[0] < hall_mid[0] + 10.0
        and glass_mid[1] < 20.0
        and hall_ok
        and ring_ok
        and tower_ok
    )
    return ok, (
        f"gate wall x {gate[0]:.1f}..{gate[1]:.1f} y {gate_mid[1]:.1f}; "
        f"fan y {fan[2]:.1f}..{fan[3]:.1f}; hall "
        f"({hall_mid[0]:.1f},{hall_mid[1]:.1f}); zong glass "
        f"({glass_mid[0]:.1f},{glass_mid[1]:.1f}); ring "
        f"({ring_mid[0]:.1f},{ring_mid[1]:.1f}) {ring_w:.1f} m -> main "
        f"({48.0 - ring_mid[0]:.1f},{220.0 - ring_mid[1]:.1f}); "
        f"mirrored hall: {hall_detail}; crossbars: {tower_detail}"
    )


def library_closeup_layout(glb: dict) -> tuple[bool, str]:
    """Ticket 04: the close-up library is the N-S mass, orange south end.

    The body must be longer N-S than E-W, the orange end wall must sit on the
    south end, and the glass slot/door on the west facade.
    """
    body = model_xy_range(glb, "library")
    orange = model_xy_range(glb, "library_orange")
    glass = model_xy_range(glb, "library_glass")
    door = model_xy_range(glb, "library_door")
    body_mid = inner_centre(body)
    orange_mid = inner_centre(orange)
    glass_mid = inner_centre(glass)
    door_mid = inner_centre(door)
    width, depth = body[1] - body[0], body[3] - body[2]
    tower_ok, tower_detail = library_tower_signature(glb)
    ok = (
        depth > 1.3 * width
        and 34.0 <= width <= 38.0
        and 53.0 <= depth <= 57.0
        and orange_mid[1] < body_mid[1] - 20.0
        and glass_mid[0] < body_mid[0] - 15.0
        and door_mid[0] < body_mid[0] - 15.0
        and tower_ok
    )
    return ok, (
        f"library {width:.1f} E-W x {depth:.1f} N-S; orange "
        f"({orange_mid[0]:.1f},{orange_mid[1]:.1f}) south of centre "
        f"({body_mid[0]:.1f},{body_mid[1]:.1f}); glass/door x "
        f"{glass_mid[0]:.1f}/{door_mid[0]:.1f} west; mirrored tower: {tower_detail}"
    )


def teach_closeup_layout(glb: dict) -> tuple[bool, str]:
    """Ticket 06: the close-up copy keeps the shared 33 deg cluster.

    The relative arrangement (bars, report hall, first classroom) is
    asserted by ``teaching_cluster_layout``, the same helper used for the main
    scene; this wrapper only adds the close-up's own roof signature.
    """
    cluster_ok, cluster = teaching_cluster_layout(glb)
    bars = cluster["bars"]
    aspects = cluster["aspects"]
    roofs_ok, roofs_detail = teaching_roof_signature(glb)
    corridor_hits = sorted(name for name in glb["names"] if name.startswith("cor_"))
    ok = cluster_ok and roofs_ok and not corridor_hits
    return ok, (
        f"bars aspects {aspects[1]:.2f}/{aspects[2]:.2f}/{aspects[3]:.2f} (~33 deg); "
        f"teach_1 ({bars[1][0]:.1f},{bars[1][1]:.1f}); "
        f"report ({cluster['report'][0]:.1f},{cluster['report'][1]:.1f}) "
        f"SE={cluster['report_se']}; first classroom "
        f"({cluster['step'][0]:.1f},{cluster['step'][1]:.1f}) NE="
        f"{cluster['step_ne']}; mirrored roofs="
        f"{roofs_ok} ({roofs_detail}); no corridors={not corridor_hits}"
        + (f" ({', '.join(corridor_hits[:6])})" if corridor_hits else "")
    )


def check_closeup(
    report: Report,
    check_name: str,
    scene: str,
    required: list[str],
    limits: tuple[float, float, float, float],
    layout=None,
) -> None:
    result = run(
        [
            *SCULTA, "eval", "--scene", "--strict", "--unit", "m",
            "--out", f".verify/{scene}.glb",
            "--render", f".verify/{scene}.png", "--view", "iso", "--size", "1200",
            "--json", f"{scene}.sculta",
        ],
        f"{check_name}-eval",
        timeout=600,
    )
    observation = parse_eval_json(result.stdout)
    counts = parse_counts(observation)
    glb_path = VERIFY / f"{scene}.glb"
    png_path = VERIFY / f"{scene}.png"
    texture_result = run(
        [sys.executable, str(ROOT / "scripts" / "texture-glb.py"),
         "--input", str(glb_path)],
        f"{check_name}-texture",
        timeout=300,
    )
    details = [f"exit {result.returncode}"]
    texture_ok = False
    texture_detail = ""
    try:
        if counts:
            details.append(f"parts={counts[0]} insts={counts[1]}")
        glb = inspect_glb(glb_path)
        doc, blob = read_glb(glb_path)
        stats = texture_document_stats(doc)
        expected_textures = CLOSEUP_TEXTURE_CONTRACT.get(scene, {})
        orient_ok, faces_checked, orient_problems = (
            sign_uv_orientation(doc, blob) if stats["sign_textures"] else (True, 0, [])
        )
        texture_ok = (
            texture_result.returncode == 0
            and all(stats.get(key) == value for key, value in expected_textures.items())
            and stats["sign_uv_primitives"] == stats["sign_textures"]
            and orient_ok
        )
        texture_detail = (
            f"textures={stats['textures']} "
            f"(tile {stats['tile_textures']} + sign {stats['sign_textures']}), "
            f"UV primitives={stats['uv_primitives']} "
            f"(sign {stats['sign_uv_primitives']}), "
            f"sign orientation={orient_ok} ({faces_checked} faces)"
            + (f"; {'; '.join(orient_problems[:3])}" if orient_problems else "")
            + (
                f"; texture exit {texture_result.returncode}: "
                f"{tail(texture_result.stderr or texture_result.stdout, 1)}"
                if texture_result.returncode != 0 else ""
            )
        )
        details.append(texture_detail)
        missing = sorted(set(required) - glb["names"])
        sane = bbox_is_sane(glb["bbox"], *limits) and node_bounds_are_sane(glb)
        details.append(f"bbox {bbox_text(glb['bbox'])}")
        details.append(png_text(png_path))
        layout_ok, layout_detail = (True, "")
        if layout is not None:
            layout_ok, layout_detail = layout(glb)
            details.append(layout_detail)
        ok = (
            result.returncode == 0
            and observation is not None
            and observation.get("ok") is True
            and counts is not None
            and not missing
            and sane
            and layout_ok
            and texture_ok
        )
        if missing:
            details.append("missing: " + ", ".join(missing[:6]))
    except (OSError, GlbError, ValueError) as exc:
        ok = False
        texture_detail = texture_detail or str(exc)
        details.append(str(exc))
    report.add(check_name, ok, "; ".join(details))
    report.add(check_name + "_textures", texture_ok, texture_detail)


# --------------------------------------------------------------------------
# page seam
# --------------------------------------------------------------------------

def verify_compression(report: Report, page_path: Path) -> None:
    """Compressed page artifact: extensions, decoder, ratio, embedded bytes."""
    source = ROOT / "gzwpc.glb"
    try:
        doc = read_glb_document(COMPRESSED_GLB)
    except (OSError, GlbError) as exc:
        for name in ("page.compressed-glb", "page.compressed-ratio", "page.embedded-glb"):
            report.add(name, False, str(exc))
    else:
        used = set(doc.get("extensionsUsed") or [])
        required = set(doc.get("extensionsRequired") or [])
        generator = str(doc.get("asset", {}).get("generator", ""))
        ok = REQUIRED_COMPRESSION <= used and REQUIRED_COMPRESSION <= required
        report.add(
            "page.compressed-glb",
            ok,
            f"{COMPRESSED_GLB.name}: {COMPRESSED_GLB.stat().st_size / 1024:.0f} KB, "
            f"used={sorted(used)}, required={sorted(required)}, generator={generator}",
        )
        if source.exists():
            source_bytes = source.stat().st_size
            compressed_bytes = COMPRESSED_GLB.stat().st_size
            ratio = compressed_bytes / source_bytes if source_bytes else 0
            report.add(
                "page.compressed-ratio",
                0 < ratio < 0.75,
                f"{source_bytes / 1024 / 1024:.2f} MiB -> "
                f"{compressed_bytes / 1024 / 1024:.2f} MiB ({ratio:.0%} of source)",
            )
        else:
            report.add("page.compressed-ratio", False, f"{source.name} missing")

        try:
            html = page_path.read_text(encoding="utf-8")
            match = re.search(
                r'<script id="glb-base64" type="text/plain">([^<]*)</script>', html
            )
            if not match:
                raise ValueError("glb-base64 script block missing")
            embedded = base64.b64decode(re.sub(r"\s+", "", match.group(1)))
            expected = COMPRESSED_GLB.read_bytes()
            report.add(
                "page.embedded-glb",
                embedded == expected,
                f"embedded {len(embedded)} bytes; "
                f"{'identical to' if embedded == expected else 'differs from'} "
                f"{COMPRESSED_GLB.name} ({len(expected)} bytes)",
            )
        except (OSError, ValueError) as exc:
            report.add("page.embedded-glb", False, str(exc))

    try:
        viewer_js = (ROOT / "assets" / "campus-viewer.bundle.js").read_text(encoding="utf-8")
    except OSError as exc:
        report.add("page.decoder-embedded", False, str(exc))
    else:
        has_decoder = MESHOPT_WASM_MARKER in viewer_js and "meshopt" in viewer_js.lower()
        report.add(
            "page.decoder-embedded",
            has_decoder,
            "meshopt decoder + inline wasm in viewer bundle"
            if has_decoder else "meshopt decoder or embedded wasm missing from viewer bundle",
        )


def graded_render_targets() -> set[str]:
    """Read grade-renders.py TARGETS without importing its CLI side effects."""
    try:
        tree = ast.parse((ROOT / "scripts" / "grade-renders.py").read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return set()
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "TARGETS"
                    for target in node.targets)
            and isinstance(node.value, ast.Tuple)
        ):
            return {str(item.value) for item in node.value.elts}
    return set()


def check_viewer_lighting_source(report: Report) -> None:
    """Readable viewer source: the real renderer/light settings, no test flag."""
    try:
        source = VIEWER_SOURCE.read_text(encoding="utf-8")
    except OSError as exc:
        report.add("lighting.viewer-source", False, str(exc))
        return

    source_markers = {
        "ACES tone mapping": "THREE.ACESFilmicToneMapping" in source,
        "exposure 1.0": bool(
            re.search(r"toneMappingExposure\s*=\s*1(?:\.0+)?\s*;", source)
        ),
        "PCF soft high preset": "THREE.PCFSoftShadowMap" in source,
        "2048 high shadow preset": bool(re.search(r"shadowMapSize:\s*2048", source)),
        "hemisphere light": "new THREE.HemisphereLight" in source,
        "directional key/fill": source.count("new THREE.DirectionalLight") >= 2,
        "named lights": all(
            name in source
            for name in ("lighting-key", "lighting-fill", "lighting-hemisphere")
        ),
        "contact shadow": "'contact-shadow'" in source,
        "viewer backdrop + fog": (
            "makeStageBackdrop" in source
            and "texture.name = 'stage-backdrop'" in source
            and "new THREE.Fog(" in source
        ),
        "no test-only scene flag": "userData" not in source,
    }
    missing = [label for label, ok in source_markers.items() if not ok]
    report.add(
        "lighting.viewer-source",
        not missing,
        "ACES/1.0 + PCFSoft 2048 + key/fill/hemi + contact shadow + fog; no test-only scene flag"
        if not missing else "missing: " + ", ".join(missing),
    )


def check_viewer_lighting_bundle(report: Report) -> None:
    """The shipped bundle actually carries the tuned renderer/light names."""
    try:
        bundle = VIEWER_BUNDLE.read_text(encoding="utf-8")
    except OSError as exc:
        report.add("lighting.viewer-bundle", False, str(exc))
        return

    # Minification keeps property names and the runtime light/texture names but
    # inlines enum constants (PCFSoftShadowMap becomes a number), so the bundle
    # check targets strings that survive; the source check above owns the enum.
    bundle_markers = (
        "ACESFilmicToneMapping",
        "toneMappingExposure",
        "shadowMap",
        "lighting-key",
        "lighting-fill",
        "lighting-hemisphere",
        "contact-shadow",
        "stage-backdrop",
    )
    missing = [marker for marker in bundle_markers if marker not in bundle]
    report.add(
        "lighting.viewer-bundle",
        not missing,
        "shipped bundle carries ACES exposure, shadow map, named key/fill/hemi, "
        "contact shadow and stage backdrop"
        if not missing else "missing from bundle: " + ", ".join(missing),
    )


def load_json_object(
    report: Report, check_name: str, path: Path, label: str,
) -> dict | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        report.add(check_name, False, f"{label} unreadable: {exc}")
        return None
    if not isinstance(value, dict):
        report.add(check_name, False, f"{label} is not a JSON object")
        return None
    return value


def finish_check(report: Report, name: str, problems: list[str], ok_detail: str) -> None:
    report.add(name, not problems, ok_detail if not problems else "; ".join(problems))


def marker_problems(markers: dict[str, bool]) -> list[str]:
    return [label for label, ok in markers.items() if not ok]


def engine_version_problems(delivered_html: str) -> list[str]:
    """Problems for a delivered page that does not report the pinned engine.

    The template carries a ``__SCULTA_VERSION__`` placeholder filled from
    scripts/engine_pin.py, so this only reddens when the placeholder never got
    substituted or the pin moved without rebuilding the page.
    """
    problems = []
    footer = f"SCULTA {SCULTA_VERSION}"
    if footer not in delivered_html:
        problems.append(f"page footer does not report {footer}")
    callout = f"sculta {SCULTA_VERSION}"
    if callout not in delivered_html:
        problems.append(f"page callouts do not report {callout}")
    return problems


def load_browser_report(report: Report, check_name: str) -> dict | None:
    return load_json_object(
        report, check_name, BROWSER_REPORT, "docs/browser-evidence/report.json",
    )


def check_viewer_runtime_evidence(report: Report, contract: dict | None) -> None:
    """Ticket 03/04: report evidence for on-demand rendering, static shadows, recovery and presets."""
    name = "runtime.viewer-evidence"
    data = load_browser_report(report, name)
    if data is None:
        return
    problems = report_check_problems(data, contract_group(contract, "runtime"))
    desktop_runtime = (data.get("desktop") or {}).get("runtime") or {}
    idle = desktop_runtime.get("idle") or {}
    orbit = desktop_runtime.get("orbit") or {}
    visibility = desktop_runtime.get("visibility") or {}
    resize = desktop_runtime.get("resize") or {}
    refresh = desktop_runtime.get("refresh") or {}
    stats = desktop_runtime.get("stats") or {}
    quality = stats.get("quality") or {}
    if idle.get("scheduled") != 0 or idle.get("fired") != 0:
        problems.append(f"desktop idle rAF {idle.get('scheduled')}/{idle.get('fired')}")
    if orbit.get("shadow_delta") != 0 or orbit.get("settled_scheduled") != 0 or orbit.get("settled_fired") != 0:
        problems.append("desktop orbit did not settle idle without shadow binds")
    for label, section, field in (
        ("visibility", visibility, "fired"),
        ("resize", resize, "fired"),
        ("shadow refresh", refresh, "shadow_delta"),
        ("shadow refresh", refresh, "frame_delta"),
    ):
        value = section.get(field)
        if not (is_number(value) and value > 0):
            problems.append(f"desktop {label} {field}={value}")
    if stats.get("shadowAutoUpdate") is not False:
        problems.append("desktop shadowAutoUpdate is not false")
    if (quality.get("mode"), quality.get("maxPixelRatio"), quality.get("shadowMapSize"), quality.get("shadowType")) != (
        "high", 2, 2048, "PCFSoft",
    ):
        problems.append(f"desktop quality preset={quality}")
    mobile_runtime = (data.get("mobile") or {}).get("runtime") or {}
    mobile_idle = mobile_runtime.get("idle") or {}
    mobile_quality = (mobile_runtime.get("stats") or {}).get("quality") or {}
    if mobile_idle.get("scheduled") != 0 or mobile_idle.get("fired") != 0:
        problems.append(f"mobile idle rAF {mobile_idle.get('scheduled')}/{mobile_idle.get('fired')}")
    if (mobile_quality.get("mode"), mobile_quality.get("maxPixelRatio"), mobile_quality.get("shadowMapSize"), mobile_quality.get("shadowType")) != (
        "low", 1.5, 1024, "PCF",
    ):
        problems.append(f"mobile quality preset={mobile_quality}")
    override_quality = ((data.get("qualityOverride") or {}).get("stats") or {}).get("quality") or {}
    if (override_quality.get("mode"), override_quality.get("maxPixelRatio"), override_quality.get("shadowMapSize")) != (
        "low", 1.5, 1024,
    ):
        problems.append(f"quality override preset={override_quality}")
    loss = data.get("contextLoss") or {}
    lost_state = loss.get("lostState") or {}
    restored_state = loss.get("restoredState") or {}
    if lost_state.get("state") != "lost" or lost_state.get("noticeVisible") is not True:
        problems.append("context loss notice state")
    if restored_state.get("state") != "active" or restored_state.get("noticeHidden") is not True:
        problems.append("context restore state")
    finish_check(
        report, name, problems,
        "report: desktop/mobile idle rAF +0, static shadows, refresh/visibility/resize render, "
        "context loss/restore, high/low presets and window override",
    )


def _tag_with_id(html: str, tag_id: str) -> str:
    match = re.search(rf"<[^>]*\bid=\"{re.escape(tag_id)}\"[^>]*>", html)
    return match.group(0) if match else ""


def _reduced_motion_css_block(template: str) -> str:
    match = re.search(r"@media\s*\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)\s*\{", template)
    if not match:
        return ""
    start = template.find("{", match.start())
    depth = 0
    for index in range(start, len(template)):
        char = template[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return template[start:index + 1]
    return template[start:]


def check_accessibility_reduced_motion(report: Report, contract: dict | None) -> None:
    """Ticket 04: reduced-motion CSS and report evidence disable transitions/damping, keep manual drag."""
    name = "a11y.reduced-motion"
    data = load_browser_report(report, name)
    if data is None:
        return
    try:
        template = TEMPLATE_SOURCE.read_text(encoding="utf-8")
    except OSError as exc:
        report.add(name, False, str(exc))
        return

    block = _reduced_motion_css_block(template)
    compact = re.sub(r"\s+", "", block)
    problems = marker_problems({
        "template @media prefers-reduced-motion": bool(block),
        "CSS scroll-behavior auto": "scroll-behavior:auto" in compact,
        "CSS transitions disabled": "transition:none" in compact,
        "CSS animations disabled": "animation:none" in compact,
        "CSS gallery hover transform off": ".shot:hoverimg{transform:none}" in compact,
    })
    problems = [f"CSS {label}" for label in problems]
    problems.extend(report_check_problems(data, contract_group(contract, "reduced-motion")))
    rm = data.get("reducedMotion") or {}
    if rm.get("matches") is not True:
        problems.append("reduced-motion emulation not active")
    if (rm.get("html") or {}).get("scroll_behavior") != "auto":
        problems.append("scroll-behavior not auto")
    for label in ("v_btn", "loading", "hotspot", "shot_img"):
        if not zero_times((rm.get(label) or {}).get("transition_duration")):
            problems.append(f"{label} transition still enabled")
    if (rm.get("spinner") or {}).get("animation_name") != "none":
        problems.append("spinner animation still enabled")
    stats = rm.get("stats") or {}
    if stats.get("reducedMotion") is not True or stats.get("damping") is not False:
        problems.append("viewer reducedMotion/damping stats")
    if (rm.get("dataset") or {}).get("reducedMotion") != "true":
        problems.append("viewer reduced-motion dataset")
    interaction = rm.get("interaction") or {}
    if not (is_number(interaction.get("frames_rendered_delta"))
            and interaction["frames_rendered_delta"] > 0):
        problems.append("manual drag rendered no frames")
    if not (is_number(interaction.get("camera_position_delta"))
            and interaction["camera_position_delta"] > 0.01):
        problems.append("manual drag did not move camera")
    live = rm.get("live_change") or {}
    if (live.get("matches") is not False or live.get("reduced_motion") is not False
            or live.get("damping") is not True or live.get("dataset") != "false"):
        problems.append("live preference change not applied")
    finish_check(
        report, name, problems,
        "CSS media query disables transitions/animations; report shows emulated reduce with "
        "damping off, live change re-enables damping and manual drag still renders",
    )


def check_accessibility_semantics(report: Report, contract: dict | None) -> None:
    """Ticket 04: template ARIA/DOM contract + browser report semantics (counts from meta)."""
    name = "a11y.semantics"
    data = load_browser_report(report, name)
    if data is None:
        return
    try:
        template = TEMPLATE_SOURCE.read_text(encoding="utf-8")
    except OSError as exc:
        report.add(name, False, str(exc))
        return
    meta = load_json_object(report, name, META, "scripts/showcase-meta.json")
    if meta is None:
        return

    problems: list[str] = []
    expected_shots = required_meta_int(meta, "images", "scripts/showcase-meta.json", problems)
    expected_hotspots = required_meta_int(meta, "hotspots", "scripts/showcase-meta.json", problems)
    viewer_tag = _tag_with_id(template, "viewer3d")
    landmark_tag = _tag_with_id(template, "landmark-copy")
    lightbox_tag = _tag_with_id(template, "lightbox")
    toggle_tag = _tag_with_id(template, "toggle-hotspots")
    shot_tags = re.findall(r"<figure class=\"shot\"[^>]*>", template)
    if expected_shots is not None:
        if len(shot_tags) != expected_shots:
            problems.append(f"template gallery figures {len(shot_tags)}/{expected_shots}")
        if not all(
            'role="button"' in tag
            and 'tabindex="0"' in tag
            and 'aria-haspopup="dialog"' in tag
            and 'aria-label="放大查看' in tag
            for tag in shot_tags
        ):
            problems.append("template gallery figure roles/labels")
    legend_pressed = len(re.findall(r'class="lm-btn[^"]*"[^>]*aria-pressed="(?:true|false)"', template))
    legend_total = len(re.findall(r'class="lm-btn', template))
    problems.extend(f"template {label}" for label in marker_problems({
        "viewer container is labeled region, not role=img": bool(viewer_tag)
        and 'role="region"' in viewer_tag
        and 'role="img"' not in viewer_tag
        and 'aria-label="' in viewer_tag
        and "全校 C" in viewer_tag,
        "landmark panel aria-live": bool(landmark_tag)
        and 'aria-live="polite"' in landmark_tag
        and 'aria-atomic="true"' in landmark_tag,
        "hotspot toggle controls viewer": bool(toggle_tag) and 'aria-controls="viewer3d"' in toggle_tag,
        "legend buttons pressed state": legend_total > 0 and legend_pressed == legend_total,
        "lightbox dialog naming": bool(lightbox_tag)
        and 'role="dialog"' in lightbox_tag
        and 'aria-modal="true"' in lightbox_tag
        and 'aria-labelledby="lightbox-cap"' in lightbox_tag
        and 'tabindex="-1"' in lightbox_tag,
    }))

    problems.extend(report_check_problems(data, contract_group(contract, "a11y-semantics")))
    a11y = data.get("accessibility") or {}
    viewer = a11y.get("viewer") or {}
    canvas = a11y.get("canvas") or {}
    layer = a11y.get("layer") or {}
    panel = a11y.get("panel") or {}
    dialog = a11y.get("dialog") or {}
    close = a11y.get("close") or {}
    hotspots = a11y.get("hotspots") or []
    legend = a11y.get("legend") or []
    shots = a11y.get("shots") or []
    if viewer.get("role") != "region" or not str(viewer.get("label") or "").strip():
        problems.append("viewer region role/label")
    if viewer.get("describedby") != "stage-hint":
        problems.append("viewer describedby")
    if canvas.get("role") != "img" or not str(canvas.get("label") or "").strip():
        problems.append("canvas role/label")
    if layer.get("role") != "group" or not str(layer.get("label") or "").strip():
        problems.append("hotspot layer group/label")
    if panel.get("live") != "polite" or panel.get("atomic") != "true":
        problems.append("panel aria-live/atomic")
    if expected_hotspots is not None and len(hotspots) != expected_hotspots:
        problems.append(f"hotspots {len(hotspots)}/{expected_hotspots}")
    if not all(
        isinstance(b, dict) and str(b.get("label") or "").strip()
        and b.get("type") == "button" and b.get("pressed") in ("true", "false")
        for b in hotspots
    ):
        problems.append("hotspot names/states")
    if sum(1 for b in hotspots if isinstance(b, dict) and b.get("pressed") == "true") != 1:
        problems.append("one active hotspot")
    if not legend or not all(
        isinstance(b, dict) and b.get("pressed") in ("true", "false") for b in legend
    ):
        problems.append("legend pressed states")
    if sum(1 for b in legend if isinstance(b, dict) and b.get("pressed") == "true") != 1:
        problems.append("one active legend")
    if expected_shots is not None and len(shots) != expected_shots:
        problems.append(f"shots {len(shots)}/{expected_shots}")
    if not all(
        isinstance(s, dict) and s.get("tabindex") == "0" and s.get("role") == "button"
        and s.get("haspopup") == "dialog" and "放大查看" in str(s.get("label") or "")
        for s in shots
    ):
        problems.append("gallery figure roles/labels")
    if (dialog.get("role") != "dialog" or dialog.get("modal") != "true"
            or dialog.get("labelTargetExists") is not True
            or dialog.get("tabindex") != "-1"):
        problems.append("lightbox dialog semantics")
    if not str(close.get("label") or "").strip() or close.get("type") != "button":
        problems.append("lightbox close label")
    finish_check(
        report, name, problems,
        f"template + report: labeled region/canvas/layer, {len(hotspots)} hotspots with aria-pressed, "
        f"aria-live panel, {len(shots)} gallery buttons, dialog naming",
    )


def check_accessibility_lightbox_focus(report: Report, contract: dict | None) -> None:
    """Ticket 04: report evidence for keyboard gallery activation, dialog focus trap, Escape and focus return."""
    name = "a11y.lightbox-focus"
    data = load_browser_report(report, name)
    if data is None:
        return
    problems = report_check_problems(data, contract_group(contract, "lightbox-focus"))
    lb = data.get("lightbox") or {}
    opened = lb.get("opened") or {}
    after_tab = lb.get("afterTab") or {}
    after_shift = lb.get("afterShiftTab") or {}
    after_escape = lb.get("afterEscape") or {}
    opened_second = lb.get("openedSecond") or {}
    after_close = lb.get("afterCloseButton") or {}
    if lb.get("openerActive") is not True:
        problems.append("gallery opener not focusable")
    if (opened.get("open") is not True or opened.get("activeInside") is not True
            or opened.get("activeId") != "lightbox-close"):
        problems.append("focus does not enter dialog close button")
    if (opened.get("role") != "dialog" or opened.get("modal") != "true"
            or opened.get("labelledby") != "lightbox-cap" or not opened.get("accessibleLabel")
            or opened.get("accessibleLabel") != opened.get("caption")):
        problems.append("dialog accessible naming")
    if not str(opened.get("imgAlt") or "").strip():
        problems.append("dialog image alt")
    if after_tab.get("activeInside") is not True or after_shift.get("activeInside") is not True:
        problems.append("Tab/Shift+Tab focus trap")
    if after_escape.get("open") is not False or after_escape.get("focusReturned") is not True:
        problems.append("Escape close/focus return")
    if (opened_second.get("open") is not True or opened_second.get("activeInside") is not True
            or "总平面" not in str(opened_second.get("caption") or "")):
        problems.append("Space opens second gallery item")
    if after_close.get("open") is not False or after_close.get("focusReturned") is not True:
        problems.append("close button focus return")
    if lb.get("focusReturned") is not True:
        problems.append("lightbox focusReturned summary")
    finish_check(
        report, name, problems,
        "report: Enter/Space open gallery, focus enters/traps in dialog, Escape/close "
        "restore focus to opener",
    )


def check_review_metrics_coverage(report: Report, contract: dict | None) -> None:
    """Ticket 04: report evidence for load timing, FPS, touch gestures and recorded thresholds."""
    name = "review.metrics-coverage"
    data = load_browser_report(report, name)
    if data is None:
        return
    problems = report_check_problems(data, contract_group(contract, "metrics"))
    thresholds = data.get("thresholds") or {}
    for key in ("load_ms", "viewer_ready_ms", "idle_fps_max", "interaction_fps_min"):
        if not is_number(thresholds.get(key)):
            problems.append(f"thresholds missing {key}")
    if not isinstance(thresholds.get("enforce"), bool):
        problems.append("thresholds missing enforce flag")
    perf = data.get("performance") or {}
    desktop = perf.get("desktop") or {}
    mobile = perf.get("mobile") or {}
    for label, section in (("desktop", desktop), ("mobile", mobile)):
        timing = section.get("load_timing") or {}
        for field in (
            "dom_content_loaded_ms", "load_event_ms", "response_end_ms",
            "first_paint_ms", "first_contentful_paint_ms", "viewer_ready_ms",
        ):
            if not is_number(timing.get(field)):
                problems.append(f"{label} load_timing.{field}")
    for field in (
        "idle_fps", "idle_frames_rendered", "idle_window_ms",
        "interaction_fps", "interaction_frames_rendered", "interaction_ms",
    ):
        if not is_number(desktop.get(field)):
            problems.append(f"desktop performance.{field}")
    if is_number(desktop.get("idle_fps")) and is_number(thresholds.get("idle_fps_max")):
        if desktop["idle_fps"] > thresholds["idle_fps_max"]:
            problems.append(f"idle FPS {desktop['idle_fps']} exceeds {thresholds['idle_fps_max']}")
    if is_number(desktop.get("idle_frames_rendered")) and desktop["idle_frames_rendered"] != 0:
        problems.append(f"idle frames rendered {desktop['idle_frames_rendered']}")
    if is_number(desktop.get("interaction_frames_rendered")) and desktop["interaction_frames_rendered"] <= 0:
        problems.append("interaction rendered no frames")
    if is_number(desktop.get("interaction_ms")) and desktop["interaction_ms"] <= 0:
        problems.append("interaction_ms <= 0")

    results = data.get("threshold_results") or {}
    expected_results = (
        ("load_ms", "load_ms", "le"),
        ("viewer_ready_ms", "viewer_ready_ms", "le"),
        ("idle_fps", "idle_fps_max", "le"),
        ("interaction_fps", "interaction_fps_min", "ge"),
    )
    for result_key, threshold_key, direction in expected_results:
        item = results.get(result_key) or {}
        value = item.get("value")
        threshold = item.get("threshold")
        within = item.get("within")
        if not is_number(value) or not is_number(threshold) or not isinstance(within, bool):
            problems.append(f"threshold_results.{result_key} malformed")
            continue
        if is_number(thresholds.get(threshold_key)) and threshold != thresholds[threshold_key]:
            problems.append(f"threshold_results.{result_key} threshold mismatch")
        expected_within = value <= threshold if direction == "le" else value >= threshold
        if within != expected_within:
            problems.append(f"threshold_results.{result_key} within mismatch")

    touch = data.get("touch") or {}
    if (data.get("mobile") or {}).get("touch") != touch:
        problems.append("report.touch differs from mobile.touch")
    drag = touch.get("drag") or {}
    pinch = touch.get("pinch") or {}
    for label, gesture in (("drag", drag), ("pinch", pinch)):
        if gesture.get("ok") is not True:
            problems.append(f"touch {label} failed: {gesture.get('reason')}")
        if not (is_number(gesture.get("elapsed_ms")) and gesture["elapsed_ms"] > 0):
            problems.append(f"touch {label} elapsed_ms")
        if not (is_number(gesture.get("frames_rendered_delta")) and gesture["frames_rendered_delta"] > 0):
            problems.append(f"touch {label} frames")
    if not (is_number(drag.get("camera_position_delta")) and drag["camera_position_delta"] > 0.01):
        problems.append("touch drag camera delta")
    if not is_number(pinch.get("camera_distance_delta")) or abs(pinch["camera_distance_delta"]) <= 0.5:
        problems.append("touch pinch distance delta")
    finish_check(
        report, name, problems,
        f"report: load={desktop.get('load_timing', {}).get('load_event_ms')}ms "
        f"ready={desktop.get('load_timing', {}).get('viewer_ready_ms')}ms "
        f"idle_fps={desktop.get('idle_fps')} interaction_fps={desktop.get('interaction_fps')}; "
        f"touch drag delta={drag.get('camera_position_delta')} pinch delta={pinch.get('camera_distance_delta')}; "
        "thresholds recorded and consistent",
    )


def check_review_accessibility_coverage(report: Report, contract: dict | None) -> None:
    """Ticket 04: report evidence for semantics, keyboard path, lightbox focus and reduced motion."""
    name = "review.a11y-coverage"
    data = load_browser_report(report, name)
    if data is None:
        return
    problems = report_check_problems(data, contract_group(contract, "a11y-coverage"))
    keys = list(HOTSPOT_ZONES)
    keyboard = data.get("keyboard") or {}
    tab_order = keyboard.get("tabOrder")
    expected_order = keyboard.get("expectedTabOrder")
    if tab_order != keys or expected_order != keys:
        problems.append(f"keyboard tab order {tab_order!r} expected {keys!r}")
    expected_index = {
        key: f"SPOT {index + 1:02d} / {len(keys):02d}" for index, key in enumerate(keys)
    }
    for label, field, key, title in (
        ("Enter", "enterLibrary", "library", "图书馆"),
        ("Space", "spaceTeaching", "teaching", "教学"),
    ):
        item = keyboard.get(field) or {}
        if (item.get("index") != expected_index[key]
                or title not in str(item.get("name") or "")
                or item.get("hotspotPressed") != "true"
                or item.get("legendPressed") != "true"):
            problems.append(f"{label} {key} activation")
        if field == "enterLibrary" and item.get("panelLive") != "polite":
            problems.append("Enter panelLive")
    finish_check(
        report, name, problems,
        f"report: ARIA semantics, Tab reaches {len(keys)} hotspots, Enter/Space activation, "
        "lightbox focus trap/return and reduced motion all pass",
    )


def check_review_evidence(report: Report, contract: dict | None) -> None:
    """Committed browser evidence is complete, reproducible and machine-independent."""
    name = "review.evidence"
    try:
        raw = BROWSER_REPORT.read_text(encoding="utf-8")
    except OSError as exc:
        report.add(name, False, f"docs/browser-evidence/report.json unreadable: {exc}")
        return
    try:
        data = json.loads(raw)
    except ValueError as exc:
        report.add(name, False, f"docs/browser-evidence/report.json invalid: {exc}")
        return
    if not isinstance(data, dict):
        report.add(name, False, "docs/browser-evidence/report.json is not an object")
        return
    problems = []
    if contract is None:
        problems.append("showcase contract unavailable")
    if data.get("ok") is not True:
        problems.append("report.ok is not true")
    required = contract_checks(contract)
    checks = data.get("checks")
    if not isinstance(checks, list) or not checks:
        problems.append("checks missing")
    else:
        names = []
        for item in checks:
            if (not isinstance(item, dict) or not isinstance(item.get("name"), str)
                    or not item.get("name") or not isinstance(item.get("ok"), bool)
                    or not isinstance(item.get("detail"), str)):
                problems.append("malformed check entry")
                continue
            names.append(item["name"])
            if item["ok"] is not True:
                problems.append(f"failed check {item['name']}")
        problems.extend(duplicate_check_problems(names))
        missing = sorted(set(required) - set(names))
        if missing:
            problems.append("missing contract-required checks " + ", ".join(missing))
    page_rel = data.get("page")
    out_rel = data.get("outDir")
    if (not isinstance(page_rel, str) or not page_rel or Path(page_rel).is_absolute()
            or "\\" in page_rel or not (ROOT / page_rel).is_file()):
        problems.append(f"unstable page path {page_rel!r}")
    if (not isinstance(out_rel, str) or not out_rel or Path(out_rel).is_absolute()
            or "\\" in out_rel or (ROOT / out_rel).resolve() != BROWSER_EVIDENCE.resolve()):
        problems.append(f"unstable outDir path {out_rel!r}")
    problems.extend(absolute_path_problems(data))
    diagnostics = data.get("diagnostics")
    if not isinstance(diagnostics, dict) or not diagnostics:
        problems.append("diagnostics missing")
    else:
        for context_name, bucket in diagnostics.items():
            if not isinstance(bucket, dict):
                problems.append(f"diagnostics.{context_name} malformed")
                continue
            for field in ("page_errors", "console_errors", "external_requests", "failed_requests"):
                if bucket.get(field) != 0:
                    problems.append(f"diagnostics.{context_name}.{field}={bucket.get(field)}")
    screenshots = data.get("screenshots")
    if not isinstance(screenshots, list) or not screenshots:
        problems.append("screenshots missing")
    else:
        expected_shots = set(contract_screenshots(contract))
        found = set()
        for shot in screenshots:
            if not isinstance(shot, dict) or not isinstance(shot.get("name"), str):
                problems.append("malformed screenshot entry")
                continue
            shot_name = shot["name"]
            found.add(shot_name)
            if Path(shot_name).is_absolute() or "/" in shot_name or "\\" in shot_name:
                problems.append(f"unstable screenshot path {shot_name!r}")
                continue
            file_path = BROWSER_EVIDENCE / shot_name
            if not file_path.is_file():
                problems.append(f"missing screenshot {shot_name}")
            elif file_path.stat().st_size != shot.get("bytes"):
                problems.append(f"screenshot size mismatch {shot_name}")
        missing_shots = sorted(expected_shots - found)
        if missing_shots:
            problems.append("missing screenshots " + ", ".join(missing_shots))
    finish_check(
        report, name, problems,
        f"report.json ok with {len(checks) if isinstance(checks, list) else 0} checks, "
        f"stable paths ({page_rel}, {out_rel}), "
        f"{len(screenshots) if isinstance(screenshots, list) else 0} screenshots with matching sizes, "
        f"{len(diagnostics) if isinstance(diagnostics, dict) else 0} contexts with 0 diagnostics",
    )


def check_showcase_contract(report: Report) -> dict | None:
    """The shared contract guards the showcase runner and the committed report."""
    name = "review.showcase-contract"
    try:
        contract = load_showcase_contract()
    except ShowcaseContractError as exc:
        report.add(name, False, str(exc))
        return None
    problems: list[str] = []
    rel = SHOWCASE_CONTRACT.relative_to(ROOT).as_posix()
    if rel != "scripts/showcase-contract.json":
        problems.append(f"contract path {rel} is not scripts/showcase-contract.json")
    try:
        data = json.loads(BROWSER_REPORT.read_text(encoding="utf-8"))
    except OSError as exc:
        report.add(name, False, f"docs/browser-evidence/report.json unreadable: {exc}")
        return contract
    except ValueError as exc:
        report.add(name, False, f"docs/browser-evidence/report.json invalid: {exc}")
        return contract
    if not isinstance(data, dict):
        report.add(name, False, "docs/browser-evidence/report.json is not an object")
        return contract

    required = contract_checks(contract)
    checks = data.get("checks")
    if not isinstance(checks, list) or not checks:
        problems.append("report checks missing")
    else:
        names = [
            item["name"] for item in checks
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        ]
        problems.extend(duplicate_check_problems(names))
        missing = sorted(set(required) - set(names))
        if missing:
            problems.append("missing contract-required checks: " + ", ".join(missing))

    recorded = data.get("thresholds") or {}
    for key, value in contract_thresholds(contract).items():
        if not is_number(recorded.get(key)) or recorded[key] != value:
            problems.append(f"threshold {key} {recorded.get(key)!r} != contract {value!r}")

    shots = data.get("screenshots")
    shot_names = sorted(
        shot.get("name") for shot in shots if isinstance(shot, dict)
    ) if isinstance(shots, list) else []
    if shot_names != sorted(contract_screenshots(contract)):
        problems.append("report screenshots do not match the contract")

    finish_check(
        report, name, problems,
        f"{rel} v{contract['version']}: {len(required)} required checks, "
        f"{len(contract['thresholds'])} thresholds, {len(contract['screenshots'])} screenshots; "
        f"committed report has {len(checks) if isinstance(checks, list) else 0} checks",
    )
    return contract


def check_walkthrough_review_evidence(report: Report, contract: dict | None) -> None:
    """Ticket 05: committed real-browser evidence for the walkthrough page."""
    name = "review.walkthrough-evidence"
    if contract is None:
        report.add(name, False, "walkthrough contract unavailable")
        return
    try:
        raw = WALK_BROWSER_REPORT.read_text(encoding="utf-8")
    except OSError as exc:
        report.add(name, False, f"docs/browser-evidence/walkthrough-report.json unreadable: {exc}")
        return
    try:
        data = json.loads(raw)
    except ValueError as exc:
        report.add(name, False, f"docs/browser-evidence/walkthrough-report.json invalid: {exc}")
        return
    if not isinstance(data, dict):
        report.add(name, False, "docs/browser-evidence/walkthrough-report.json is not an object")
        return
    problems: list[str] = []
    if data.get("ok") is not True:
        problems.append("report.ok is not true")
    checks = data.get("checks")
    if not isinstance(checks, list) or not checks:
        problems.append("checks missing")
        checks = []
    else:
        names: list[str] = []
        advisory = {item["name"] for item in contract["checks"] if item.get("advisory")}
        for item in checks:
            if (not isinstance(item, dict) or not isinstance(item.get("name"), str)
                    or not item.get("name") or not isinstance(item.get("ok"), bool)
                    or not isinstance(item.get("detail"), str)):
                problems.append("malformed check entry")
                continue
            names.append(item["name"])
            if item["ok"] is not True and item["name"] not in advisory:
                problems.append(f"failed check {item['name']}")
        problems.extend(duplicate_check_problems(names))
        emitted = set(names)
        for check_name in contract_required_checks(contract, "review"):
            if check_name not in emitted:
                problems.append(f"missing browser check {check_name}")
    if data.get("page") != "walkthrough.html":
        problems.append(f"page {data.get('page')!r} is not walkthrough.html")
    out_rel = data.get("outDir")
    if (not isinstance(out_rel, str) or Path(out_rel).is_absolute()
            or "\\" in out_rel or (ROOT / out_rel).resolve() != BROWSER_EVIDENCE.resolve()):
        problems.append(f"unstable outDir path {out_rel!r}")

    # Real-browser evidence must stay machine-independent.
    problems.extend(absolute_path_problems(data))

    # Every context must be clean; the no-WebGL page logs its own failure with
    # console.error, so only its page/external/failed counters must be zero.
    diagnostics = data.get("diagnostics")
    if not isinstance(diagnostics, dict) or not diagnostics:
        problems.append("diagnostics missing")
    else:
        for context_name, bucket in diagnostics.items():
            if not isinstance(bucket, dict):
                problems.append(f"diagnostics.{context_name} malformed")
                continue
            for field in ("page_errors", "external_requests", "failed_requests"):
                if bucket.get(field) != 0:
                    problems.append(f"diagnostics.{context_name}.{field}={bucket.get(field)}")
            if context_name != "fallback" and bucket.get("console_errors") != 0:
                problems.append(f"diagnostics.{context_name}.console_errors={bucket.get('console_errors')}")

    screenshots = data.get("screenshots")
    if not isinstance(screenshots, list) or not screenshots:
        problems.append("screenshots missing")
    else:
        found = set()
        for shot in screenshots:
            if not isinstance(shot, dict) or not isinstance(shot.get("name"), str):
                problems.append("malformed screenshot entry")
                continue
            shot_name = shot["name"]
            found.add(shot_name)
            if Path(shot_name).is_absolute() or "/" in shot_name or "\\" in shot_name:
                problems.append(f"unstable screenshot path {shot_name!r}")
                continue
            file_path = BROWSER_EVIDENCE / shot_name
            if not file_path.is_file():
                problems.append(f"missing screenshot {shot_name}")
            elif file_path.stat().st_size != shot.get("bytes"):
                problems.append(f"screenshot size mismatch {shot_name}")
        missing = sorted(set(contract["screenshots"]) - found)
        if missing:
            problems.append("missing screenshots " + ", ".join(missing))

    # Recorded acceptance thresholds: load time and interaction frame rate.
    results = data.get("threshold_results")
    if not isinstance(results, dict):
        problems.append("threshold_results missing")
    else:
        for key, spec in contract["thresholds"].items():
            item = results.get(key)
            if not isinstance(item, dict):
                problems.append(f"threshold {key} missing")
                continue
            value = item.get("value")
            if not is_number(value):
                problems.append(f"threshold {key} has no numeric value")
                continue
            if spec.get("advisory"):
                # Advisory thresholds are recorded for the human review but do
                # not gate acceptance (matching the runner's ok semantics).
                continue
            expected_within = (
                value <= spec["value"] if spec["comparator"] == "max"
                else value >= spec["value"]
            )
            if item.get("within") is not expected_within:
                problems.append(f"threshold {key} within mismatch")
            if not expected_within:
                problems.append(f"threshold {key} not within: {value} vs {spec['value']}")

    finish_check(
        report, name, problems,
        f"walkthrough-report.json ok with {len(checks)} checks "
        f"({len(contract_required_checks(contract, 'review'))} required), stable paths, "
        f"{len(screenshots) if isinstance(screenshots, list) else 0} screenshots with matching sizes, "
        f"desktop/mobile load within thresholds; interaction fps recorded "
        f"({'advisory' if contract['thresholds'].get('interaction_fps', {}).get('advisory') else 'gated'})",
    )


def check_walkthrough_contract(report: Report) -> dict | None:
    """The shared contract guards both walkthrough runners and the committed report."""
    name = "review.walkthrough-contract"
    try:
        contract = load_walk_contract()
    except WalkContractError as exc:
        report.add(name, False, str(exc))
        return None
    problems: list[str] = []
    rel = WALK_CONTRACT.relative_to(ROOT).as_posix()
    if rel != "scripts/walkthrough-contract.json":
        problems.append(f"contract path {rel} is not scripts/walkthrough-contract.json")
    try:
        data = json.loads(WALK_BROWSER_REPORT.read_text(encoding="utf-8"))
    except OSError as exc:
        report.add(name, False, f"docs/browser-evidence/walkthrough-report.json unreadable: {exc}")
        return contract
    except ValueError as exc:
        report.add(name, False, f"docs/browser-evidence/walkthrough-report.json invalid: {exc}")
        return contract
    if not isinstance(data, dict):
        report.add(name, False, "docs/browser-evidence/walkthrough-report.json is not an object")
        return contract

    for key in ("page", "ok", "checks", "thresholds", "threshold_results"):
        if key not in data:
            problems.append(f"report envelope missing {key}")
    if data.get("page") != "walkthrough.html":
        problems.append(f"page {data.get('page')!r} is not walkthrough.html")

    required = contract_required_checks(contract, "review")
    checks = data.get("checks")
    if not isinstance(checks, list) or not checks:
        problems.append("report checks missing")
    else:
        names = [
            item["name"] for item in checks
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        ]
        problems.extend(duplicate_check_problems(names))
        missing = sorted(set(required) - set(names))
        if missing:
            problems.append("missing contract-required review checks: " + ", ".join(missing))

    if data.get("thresholds") != contract["thresholds"]:
        problems.append("report thresholds do not match the contract")

    shots = data.get("screenshots")
    shot_names = [
        shot.get("name") for shot in shots if isinstance(shot, dict)
    ] if isinstance(shots, list) else []
    if sorted(shot_names) != sorted(contract["screenshots"]):
        problems.append("report screenshots do not match the contract")

    finish_check(
        report, name, problems,
        f"{rel} v{contract['version']}: {len(contract['checks'])} checks "
        f"({len(required)} required for review), {len(contract['thresholds'])} thresholds, "
        f"{len(contract['screenshots'])} screenshots; committed report matches",
    )
    return contract


def verify_accessibility(report: Report) -> None:
    # The contract guard runs first so the six seams below read one validated
    # contract instead of duplicating check names.
    contract = check_showcase_contract(report)
    check_accessibility_reduced_motion(report, contract)
    check_accessibility_semantics(report, contract)
    check_accessibility_lightbox_focus(report, contract)
    check_review_metrics_coverage(report, contract)
    check_review_accessibility_coverage(report, contract)
    check_review_evidence(report, contract)


def check_gallery_font(report: Report) -> None:
    """The gallery text font is a tracked, pinned development fixture."""
    rel = PINNED_FONT.relative_to(ROOT).as_posix()
    if not PINNED_FONT.is_file():
        report.add("gallery.font-pinned", False, f"missing {rel}")
        return
    digest = hashlib.sha256(PINNED_FONT.read_bytes()).hexdigest()
    ok = digest == PINNED_FONT_SHA256
    report.add(
        "gallery.font-pinned",
        ok,
        f"{rel} sha256 {digest[:12]} ({PINNED_FONT.stat().st_size} B)"
        if ok
        else f"{rel} sha256 {digest} != pinned {PINNED_FONT_SHA256}",
    )


def check_gallery_font_override(report: Report) -> None:
    """Explicit --font override wins over SHOWCASE_FONT and stays byte-stable."""
    if not PINNED_FONT.is_file():
        report.add("gallery.font-override", False, "pinned font missing")
        return
    tracked = GALLERY_DIR / "teach.webp"
    alt = VERIFY / "override-font.ttf"
    out = VERIFY / "gallery-override"
    if out.exists():
        shutil.rmtree(out)
    shutil.copyfile(PINNED_FONT, alt)
    env = os.environ.copy()
    env["SHOWCASE_FONT"] = str(VERIFY / "missing-font.ttf")
    result = run(
        [sys.executable, str(PREPARE_IMAGES),
         "--render-dir", str(ROOT), "--out-dir", str(out),
         "--font", str(alt)],
        "gallery-override", timeout=300, env=env,
    )
    fresh = out / "teach.webp"
    used_override = "font: .verify/override-font.ttf" in result.stdout.replace("\\", "/")
    bytes_ok = (
        fresh.is_file() and tracked.is_file()
        and hashlib.sha256(fresh.read_bytes()).digest()
        == hashlib.sha256(tracked.read_bytes()).digest()
    )
    ok = result.returncode == 0 and used_override and bytes_ok
    detail = (
        "--font override selected ahead of SHOWCASE_FONT; teach.webp bytes identical"
        if ok else
        f"exit {result.returncode}, font_selected={used_override}, teach_equal={bytes_ok}"
    )
    report.add("gallery.font-override", ok, detail)


def check_viewer_build_manifest(report: Report) -> None:
    """Viewer bundle toolchain is pinned in-repo and matches its lockfile."""
    expected = {"three": "0.185.0", "esbuild": "0.25.10"}
    package_path = ROOT / "package.json"
    lock_path = ROOT / "package-lock.json"
    builder_path = ROOT / "scripts" / "build-viewer.mjs"
    try:
        package = json.loads(package_path.read_text(encoding="utf-8"))
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        report.add("viewer.build-manifest", False, f"manifest/lock unreadable: {exc}")
        return
    problems = []
    deps = package.get("dependencies") or {}
    dev_deps = package.get("devDependencies") or {}
    if deps:
        problems.append(f"package.json dependencies must stay empty (build/test-only): {sorted(deps)}")
    for name, version in expected.items():
        declared = dev_deps.get(name)
        if declared != version:
            problems.append(f"package.json devDependencies.{name}={declared!r} != {version!r}")
    scripts = package.get("scripts") or {}
    if "scripts/build-viewer.mjs" not in str(scripts.get("build:viewer", "")):
        problems.append("package.json scripts.build:viewer does not invoke scripts/build-viewer.mjs")
    if "scripts/build-viewer.mjs" not in str(scripts.get("check:viewer", "")):
        problems.append("package.json scripts.check:viewer does not invoke scripts/build-viewer.mjs")
    if not builder_path.exists():
        problems.append("scripts/build-viewer.mjs missing")
    packages = lock.get("packages") or {}
    root_pkg = packages.get("") or {}
    lock_deps = root_pkg.get("dependencies") or {}
    lock_dev = root_pkg.get("devDependencies") or {}
    if lock_deps:
        problems.append(f"package-lock root dependencies must stay empty: {sorted(lock_deps)}")
    for name, version in expected.items():
        installed_pkg = packages.get(f"node_modules/{name}") or {}
        installed = installed_pkg.get("version")
        if lock_dev.get(name) != version or installed != version:
            problems.append(
                f"package-lock {name}: dev={lock_dev.get(name)!r}, installed={installed!r}, expected {version!r}"
            )
        if installed_pkg.get("dev") is not True:
            problems.append(f"package-lock {name} is not marked dev")
    report.add(
        "viewer.build-manifest",
        not problems,
        "package.json + package-lock.json pin three 0.185.0 and esbuild 0.25.10 as "
        "devDependencies only; build/check scripts run scripts/build-viewer.mjs"
        if not problems else "; ".join(problems),
    )


def check_gallery_rebuild(report: Report) -> None:
    """Regenerate the gallery from the tracked graded renders and compare bytes."""
    gallery_dir = VERIFY / "gallery"
    if gallery_dir.exists():
        shutil.rmtree(gallery_dir)
    env = os.environ.copy()
    env.pop("SHOWCASE_FONT", None)
    gallery_build = run(
        [sys.executable, str(PREPARE_IMAGES),
         "--render-dir", str(ROOT), "--out-dir", str(gallery_dir)],
        "gallery-rebuild",
        timeout=300,
        env=env,
    )
    pinned_used = (
        "font: scripts/fonts/DroidSansFallbackFull-subset.ttf"
        in gallery_build.stdout.replace("\\", "/")
    )
    drift = []
    for stem in GALLERY_STEMS:
        fresh = gallery_dir / f"{stem}.webp"
        tracked = GALLERY_DIR / f"{stem}.webp"
        if not fresh.exists():
            drift.append(f"{stem} (not regenerated)")
        elif not tracked.exists():
            drift.append(f"{stem} (missing)")
        elif hashlib.sha256(fresh.read_bytes()).digest() != hashlib.sha256(tracked.read_bytes()).digest():
            drift.append(stem)

    # Every tracked formal PNG must pass through the shared grade: the five
    # gallery sources plus the quad (kept as a render, not a gallery image).
    expected_renders = {name for name in CANONICAL_FILES if name.endswith(".png")}
    graded = graded_render_targets()
    ungraded = sorted(expected_renders - graded)
    report.add(
        "gallery.rebuild",
        gallery_build.returncode == 0 and pinned_used and not drift and not ungraded,
        "5 images regenerate byte-identically from the pinned font; all "
        f"{len(expected_renders)} formal renders graded"
        if pinned_used and not drift and not ungraded and gallery_build.returncode == 0
        else ("pinned font not used; " if not pinned_used else "")
        + "drift: " + ", ".join(drift)
        + (f"; ungraded: {', '.join(ungraded)}" if ungraded else "")
        + (f"; exit {gallery_build.returncode}" if gallery_build.returncode != 0 else ""),
    )


def check_gallery_images(report: Report, metrics: dict) -> None:
    """Gallery file set, dimensions and shared warm paper border."""
    try:
        from PIL import Image
    except ImportError as exc:
        report.add("gallery.files", False, f"Pillow unavailable: {exc}")
        report.add("gallery.paper", False, f"Pillow unavailable: {exc}")
        return

    present = sorted(path.name for path in GALLERY_DIR.glob("*.webp"))
    expected = sorted(f"{stem}.webp" for stem in GALLERY_STEMS)
    files_ok = present == expected
    details = []
    paper_ok = True
    for stem in GALLERY_STEMS:
        path = GALLERY_DIR / f"{stem}.webp"
        try:
            with Image.open(path) as image:
                image = image.convert("RGB")
                width, height = image.size
                samples = (
                    image.getpixel((0, 0)),
                    image.getpixel((width - 1, 0)),
                    image.getpixel((0, height - 1)),
                    image.getpixel((width - 1, height - 1)),
                    image.getpixel((width // 2, 0)),
                    image.getpixel((width // 2, height - 1)),
                )
        except (OSError, ValueError) as exc:
            files_ok = False
            paper_ok = False
            details.append(f"{stem}: {exc}")
            continue
        files_ok = files_ok and width >= 800 and height >= 600
        worst = max(
            max(abs(channel - target) for channel, target in zip(px, GALLERY_PAPER))
            for px in samples
        )
        paper_ok = paper_ok and worst <= GALLERY_PAPER_TOLERANCE
        details.append(f"{stem} {width}x{height} paper±{worst}")
    metrics["gallery"] = details
    report.add(
        "gallery.files",
        files_ok,
        f"{len(expected)} WebP images" if files_ok else "; ".join(details),
    )
    report.add(
        "gallery.paper",
        paper_ok,
        "shared warm paper background on all five images"
        if paper_ok else "border paper mismatch: " + "; ".join(details),
    )


def verify_lighting(report: Report, metrics: dict) -> None:
    """One lighting seam split into focused checks.

    Viewer source -> shipped bundle -> deterministic gallery -> image borders.
    Static renders use sculta's fixed studio light; only a deterministic grade
    is possible, which is documented in README and checked by byte comparison.
    """
    check_viewer_lighting_source(report)
    check_viewer_lighting_bundle(report)
    check_viewer_runtime_evidence(report, showcase_contract_for_seams())
    check_viewer_build_manifest(report)
    check_gallery_font(report)
    check_gallery_font_override(report)
    check_gallery_rebuild(report)
    check_gallery_images(report, metrics)


def check_subprocess_encoding(report: Report) -> None:
    """Subprocess text decodes as UTF-8 on every locale (including Windows GBK)."""
    probe = (
        "import sys; "
        "sys.stdout.buffer.write(b'probe \\xe6\\xa0\\xa1\\xe9\\xaa\\x8c\\n\\xff\\n'); "
        "sys.stderr.buffer.write(b'err \\xe6\\x95\\x99\\xe5\\xad\\xa6\\n')"
    )
    try:
        result = run([sys.executable, "-c", probe], "encoding-probe", timeout=60)
        log_path = LOGS / "encoding-probe.log"
        log_text = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""
        ok = (
            result.returncode == 0
            and "probe 校验" in result.stdout
            and "\ufffd" in result.stdout
            and "err 教学" in result.stderr
            and "probe 校验" in log_text
        )
        detail = "UTF-8 decoded, invalid byte replaced, log readable" if ok else (
            f"exit {result.returncode}; stdout={result.stdout!r}; stderr={result.stderr!r}"
        )
    except Exception as exc:  # decode crashes used to bubble out of subprocess.run
        ok = False
        detail = f"probe crashed: {type(exc).__name__}: {exc}"
    report.add("portability.subprocess-encoding", ok, detail)


def verify_portability(report: Report) -> None:
    check_subprocess_encoding(report)


def verify_page_copy(report: Report) -> None:
    """Ticket 04 page contract: hotspot anchors and the canonical homepage.

    Visible page copy is asserted once, on ``body.innerText``, by
    ``verify-page.js``; this function keeps the source/zone consistency, the
    index mirror and the ``--out``/``--index`` output contract.
    """
    try:
        source = VIEWER_SOURCE.read_text(encoding="utf-8")
        glb = inspect_glb(ROOT / "gzwpc.glb")
    except (OSError, GlbError, ValueError) as exc:
        report.add("page.hotspot-source", False, str(exc))
    else:
        problems = []
        seen: dict[str, tuple[float, float, float]] = {}
        for key, _label, numbers in re.findall(
            r"\{ key: '([^']+)', label: '([^']+)', pos: \[([-\d.,\s]+)\] \}",
            source,
        ):
            try:
                actual = tuple(float(part) for part in numbers.split(","))
            except ValueError:
                problems.append(f"{key} unparsable")
                continue
            if len(actual) != 3:
                problems.append(f"{key} pos {actual} is not x/y/z")
                continue
            if key in seen:
                problems.append(f"{key} duplicated")
            seen[key] = actual
            zone = HOTSPOT_ZONES.get(key)
            rect = _union_rect(glb, zone) if zone else None
            if rect is None:
                problems.append(f"{key} has no zone parts")
                continue
            x, _height, z = actual
            if not (rect[0] <= x <= rect[1] and rect[2] <= -z <= rect[3]):
                problems.append(
                    f"{key} ({x:.0f},{-z:.0f}) outside {zone[0]} "
                    f"x {rect[0]:.0f}..{rect[1]:.0f} y {rect[2]:.0f}..{rect[3]:.0f}"
                )
        if set(seen) != set(HOTSPOT_ZONES):
            problems.append(
                f"keys {sorted(seen)} != {sorted(HOTSPOT_ZONES)}"
            )
        report.add(
            "page.hotspot-source",
            not problems,
            "7 viewer anchors land on the gate/fan/library/teaching/dorm/gym/track "
            "GLB zones"
            if not problems
            else "; ".join(problems),
        )

    try:
        template = (ROOT / "scripts" / "showcase-template.html").read_text(encoding="utf-8")
    except OSError as exc:
        report.add("page.template-meta", False, str(exc))
    else:
        required_placeholders = (
            "__GLB_RATIO_PCT__", "__TEXTURE_COUNT__", "__UV_PRIMITIVE_COUNT__",
            "__TILE_TEXTURE_COUNT__", "__SIGN_TEXTURE_COUNT__",
            "__HALL_HEIGHT__", "__SIDE_GATE_WIDTH__",
        )
        mutable_literals = (
            "11.93", "49.7%", "15 张/372", "平铺纹理 8 类", "6.0 m 侧门",
        )
        missing_placeholders = [
            token for token in required_placeholders if token not in template
        ]
        stale_literals = [
            token for token in mutable_literals if token in template
        ]
        report.add(
            "page.template-meta",
            not missing_placeholders and not stale_literals,
            f"template carries {len(required_placeholders)} meta placeholders; "
            "no hardcoded texture/ratio/hall/side-gate stats"
            if not missing_placeholders and not stale_literals
            else "missing placeholders: "
            + (", ".join(missing_placeholders) or "none")
            + "; hardcoded: " + (", ".join(stale_literals) or "none"),
        )

    index = ROOT / "index.html"
    canonical = ROOT / "gzwpc-showcase.html"
    nojekyll = ROOT / ".nojekyll"
    index_ok = (
        index.exists()
        and canonical.exists()
        and index.read_bytes() == canonical.read_bytes()
        and nojekyll.exists()
        and nojekyll.stat().st_size == 0
    )
    report.add(
        "page.index",
        index_ok,
        f"index.html {index.stat().st_size if index.exists() else 'missing'} bytes, "
        f"identical to gzwpc-showcase.html={index.exists() and canonical.exists() and index.read_bytes() == canonical.read_bytes()}, "
        f".nojekyll={'present' if nojekyll.exists() else 'missing'}",
    )

    # Exercise the output contract: a non-default --out (and no --index) must
    # build the scratch page and leave the tracked homepage byte-identical.  A
    # one-line template marker makes the probe page differ, so an accidental
    # index.html rewrite cannot hide behind identical bytes.
    probe_template = VERIFY / "template-probe.html"
    probe_page = VERIFY / "index-probe.html"
    before = index.read_bytes() if index.exists() else None
    try:
        template = (ROOT / "scripts" / "showcase-template.html").read_text(encoding="utf-8")
        probe_template.write_text(
            template + "\n<!-- index-pipeline probe: --out must not write index.html -->\n",
            encoding="utf-8",
        )
        build = run(
            [sys.executable, str(BUILD_SCRIPT),
             "--template", str(probe_template),
             "--out", str(probe_page)],
            "page-index-probe",
            timeout=300,
        )
        after = index.read_bytes() if index.exists() else None
        probe_ok = (
            build.returncode == 0
            and probe_page.exists()
            and before is not None
            and after == before
            and probe_page.read_bytes() != before
        )
        detail = (
            "build-showcase.py --out <scratch> built a different page and left "
            "index.html untouched"
            if probe_ok
            else f"exit {build.returncode}; index before/after equal="
            f"{before == after}; probe differs={probe_page.exists() and probe_page.read_bytes() != before}"
        )
    except OSError as exc:
        probe_ok = False
        detail = str(exc)
    report.add("page.index-pipeline", probe_ok, detail)


def _walkthrough_config(html: str) -> dict | None:
    """Read the walkthrough page's machine-readable start config."""
    match = re.search(
        r'<script[^>]*id="walkthrough-config"[^>]*>(.*?)</script>', html, re.S,
    )
    if not match:
        return None
    try:
        value = json.loads(match.group(1).strip())
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _absolute_ref_problems(html: str) -> list[str]:
    """Absolute URLs that would make the walkthrough page need a network."""
    problems: list[str] = []
    for attr, value in re.findall(r'\b(src|href)\s*=\s*"([^"]*)"', html):
        raw = value.strip()
        if not raw or raw.startswith("#"):
            continue
        if re.match(r"^(https?:)?//", raw, re.I):
            problems.append(f"{attr}={raw}")
    for raw in re.findall(r"https?://[^\s\"'<>)]+", html):
        problems.append(raw)
    return sorted(set(problems))


def verify_walkthrough(report: Report) -> None:
    """Ticket 01: separate first-person page, shared GLB, north-gate start.

    The walkthrough page is a second offline entry beside the showcase page.
    These checks keep the entry, the resource wiring, the 1.6 m gate start,
    the return path, the offline contract and (ticket 04) the minimal HUD
    contract at the page seam; movement, baked lighting and HUD behaviour are
    covered by verify-walkthrough.js.
    """
    html = ""
    page_ok = False
    detail = "walkthrough.html missing"
    try:
        html = WALKTHROUGH.read_text(encoding="utf-8")
        size = WALKTHROUGH.stat().st_size
        page_ok = size > 0 and html.lstrip().lower().startswith("<!doctype html")
        detail = f"{size} bytes, doctype {'ok' if page_ok else 'missing'}"
    except OSError as exc:
        detail = str(exc)
    report.add("page.walkthrough-page", page_ok, detail)

    meta: dict = {}
    try:
        meta = json.loads(META.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    config = _walkthrough_config(html) or {}
    problems: list[str] = []
    if "assets/campus-viewer.bundle.js" not in html:
        problems.append("viewer bundle not referenced")
    if WALK_GLB.name not in html:
        problems.append(f"{WALK_GLB.name} not referenced")
    if config.get("glb") != WALK_GLB.name:
        problems.append(f"config glb={config.get('glb')!r}")
    if not VIEWER_BUNDLE.exists():
        problems.append("assets/campus-viewer.bundle.js missing")
    if not WALK_GLB.exists():
        problems.append(f"{WALK_GLB.name} missing")
    else:
        glb_kb = round(WALK_GLB.stat().st_size / 1024)
        if meta.get("glb_walk_compressed_kb") != glb_kb:
            problems.append(
                f"meta glb_walk_compressed_kb={meta.get('glb_walk_compressed_kb')} != {glb_kb} KB"
            )
        if config.get("glbKb") not in (None, glb_kb):
            problems.append(f"config glbKb={config.get('glbKb')} != {glb_kb} KB")
    finish_check(
        report,
        "page.walkthrough-resources",
        problems,
        "page loads the shared viewer bundle and its baked walkthrough GLB",
    )

    return_problems: list[str] = []
    link = re.search(
        r'<a\b[^>]*href="index\.html"[^>]*>(.*?)</a>', html, re.S,
    )
    if not link:
        return_problems.append("no <a href=\"index.html\"> return link")
    else:
        text = re.sub(r"<[^>]+>", " ", link.group(1))
        if WALKTHROUGH_RETURN not in re.sub(r"\s+", "", text):
            return_problems.append(f"return link text is not {WALKTHROUGH_RETURN}")
        if 'target="_blank"' in link.group(0):
            return_problems.append("return link opens a new tab")
        if 'tabindex="-1"' in link.group(0):
            return_problems.append("return link is not keyboard reachable")
    finish_check(
        report,
        "page.walkthrough-return",
        return_problems,
        "focusable <a> returns to index.html in the same tab",
    )

    report.add(
        "page.walkthrough-disclaimer",
        "示意 · 非测绘" in html,
        "示意 · 非测绘 kept on the walkthrough page"
        if "示意 · 非测绘" in html
        else "missing 示意 · 非测绘 statement",
    )

    external = _absolute_ref_problems(html)
    finish_check(
        report,
        "page.walkthrough-no-external",
        external,
        "no absolute http(s) src/href: the page stays offline",
    )

    # Ticket 04 HUD contract: crosshair, one control hint, the 7 bottom hotspot
    # buttons with one aria-live panel, the lighting toggle and the gate reset.
    # No gallery, minimap, compass or FPS panel is allowed on this page.
    hud_problems: list[str] = []
    for marker in (
        'id="walk-crosshair"',
        'id="walk-hint"',
        'id="walk-hotspots"',
        'id="walk-panel"',
        'id="walk-lighting"',
        'id="walk-reset"',
    ):
        if marker not in html:
            hud_problems.append(f"{marker} missing")
    buttons = re.findall(r'<button[^>]*class="walk-spot"[^>]*data-landmark="([^"]+)"', html)
    if buttons != list(HOTSPOT_ZONES):
        hud_problems.append(f"hotspot buttons {buttons} != {list(HOTSPOT_ZONES)}")
    panel_tag = _tag_with_id(html, "walk-panel")
    if not panel_tag or 'aria-live="polite"' not in panel_tag or 'aria-atomic="true"' not in panel_tag:
        hud_problems.append("landmark panel is not aria-live=polite/atomic")
    hint_match = re.search(r'<p[^>]*\bid="walk-hint"[^>]*>(.*?)</p>', html, re.S)
    hint_text = re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", hint_match.group(1) if hint_match else ""))
    for token in ("WASD", "Shift", "L", "R", "Esc"):
        if token not in hint_text:
            hud_problems.append(f"control hint does not mention {token}")
    if "prefers-reduced-motion" not in html:
        hud_problems.append("no prefers-reduced-motion handling")
    forbidden = [name for name in ("gallery", "minimap", "compass", "fps") if re.search(rf'class="[^"]*\b{name}\b', html)]
    forbidden += [word for word in ("图集", "小地图", "罗盘", "帧率") if word in html]
    if forbidden:
        hud_problems.append("forbidden panels: " + ", ".join(forbidden))
    finish_check(
        report,
        "page.walkthrough-hud",
        hud_problems,
        "crosshair, control hint, 7 bottom hotspot buttons with one panel, lighting toggle and gate reset; no gallery/minimap/fps",
    )

    start_problems: list[str] = []
    eye = config.get("eyeHeight")
    ground = config.get("groundY")
    spawn = config.get("spawn") if isinstance(config.get("spawn"), dict) else {}
    yaw = config.get("yawDeg")
    try:
        scene = inspect_glb(ROOT / "gzwpc.glb")
        bounds = scene["node_bounds"]
    except (OSError, GlbError, ValueError) as exc:
        start_problems.append(f"GLB unreadable: {exc}")
        bounds = None
    if not isinstance(eye, (int, float)) or abs(float(eye) - 1.6) > 1e-9:
        start_problems.append(f"eyeHeight={eye!r} is not 1.6 m")
    if bounds is not None:
        ground_top = bounds["ground"][1][1]
        if not isinstance(ground, (int, float)) or abs(float(ground) - ground_top) > 0.01:
            start_problems.append(f"groundY={ground!r} != ground top {ground_top:.2f} m")
        low, high = bounds["gatehouse_l"], bounds["gatehouse_r"]
        wall = bounds["gate_wall"]
        x = spawn.get("x")
        z = spawn.get("z")
        if not isinstance(x, (int, float)) or not isinstance(z, (int, float)):
            start_problems.append(f"spawn={spawn!r} is not x/z metres")
        else:
            opening = (low[1][0], high[0][0])
            if not (opening[0] < float(x) < opening[1]):
                start_problems.append(
                    f"spawn x={float(x):.1f} outside the north gate opening "
                    f"{opening[0]:.1f}..{opening[1]:.1f}"
                )
            inside = (wall[1][2], wall[1][2] + 12.0)
            if not (inside[0] < float(z) < inside[1]):
                start_problems.append(
                    f"spawn z={float(z):.1f} is not {inside[0]:.1f}..{inside[1]:.1f} "
                    "(inside the north gate)"
                )
            world_y = float(ground if isinstance(ground, (int, float)) else ground_top) + float(eye or 0)
            blockers = [
                name for name, (lo, hi) in bounds.items()
                if lo[0] <= float(x) <= hi[0]
                and lo[1] <= world_y <= hi[1]
                and lo[2] <= float(z) <= hi[2]
            ]
            if blockers:
                start_problems.append("spawn inside " + ", ".join(sorted(blockers)[:4]))
            if not isinstance(yaw, (int, float)):
                start_problems.append(f"yawDeg={yaw!r} missing")
            else:
                forward = (
                    math.sin(math.radians(float(yaw))),
                    0.0,
                    -math.cos(math.radians(float(yaw))),
                )
                if forward[2] < 0.98:
                    start_problems.append(
                        f"yawDeg={float(yaw):.1f} does not face the campus axis (+z)"
                    )
    finish_check(
        report,
        "page.walkthrough-start",
        start_problems,
        "1.6 m eye height inside the north gate, facing the central axis",
    )

    verify_walkthrough_bake(report, html, config)
    walk_contract = check_walkthrough_contract(report)
    check_walkthrough_review_evidence(report, walk_contract)

    entry_problems: list[str] = []
    try:
        template = TEMPLATE_SOURCE.read_text(encoding="utf-8")
        index_html = (ROOT / "index.html").read_text(encoding="utf-8")
    except OSError as exc:
        entry_problems.append(str(exc))
    else:
        entry_pattern = re.compile(
            r'<a\b[^>]*href="walkthrough\.html"[^>]*>(.*?)</a>', re.S,
        )
        for label, doc in (("showcase template", template), ("index.html", index_html)):
            match = entry_pattern.search(doc)
            if not match:
                entry_problems.append(f"{label}: no <a href=\"walkthrough.html\">")
                continue
            text = re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", match.group(1)))
            if WALKTHROUGH_ENTRY not in text:
                entry_problems.append(f"{label}: link text is not {WALKTHROUGH_ENTRY}")
            main_at = doc.find("<main")
            if main_at >= 0 and match.start() > main_at:
                entry_problems.append(f"{label}: entry sits below <main>, not at the page head")
            if 'tabindex="-1"' in match.group(0):
                entry_problems.append(f"{label}: entry is not keyboard reachable")
    finish_check(
        report,
        "page.walkthrough-entry",
        entry_problems,
        "showcase page head links to the walkthrough in the same tab",
    )

    engine_problems: list[str] = []
    try:
        delivered_html = (ROOT / "gzwpc-showcase.html").read_text(encoding="utf-8")
    except OSError as exc:
        engine_problems.append(str(exc))
    else:
        engine_problems = engine_version_problems(delivered_html)
    finish_check(
        report,
        "page.engine-version",
        engine_problems,
        "delivered page reports the pinned sculta engine version",
    )

    build_problems: list[str] = []
    try:
        rebuild_source = (ROOT / "scripts" / "rebuild.py").read_text(encoding="utf-8")
    except OSError as exc:
        build_problems.append(str(exc))
        rebuild_source = ""
    if "walkthrough.html" not in rebuild_source:
        build_problems.append("walkthrough.html missing from rebuild.py ARTIFACTS")
    if not WALKTHROUGH_TEMPLATE.exists():
        build_problems.append("scripts/walkthrough-template.html missing")
    if not WALKTHROUGH_BUILD.exists():
        build_problems.append("scripts/build-walkthrough.py missing")
    elif page_ok:
        probe = VERIFY / "walkthrough.html"
        result = run(
            [sys.executable, str(WALKTHROUGH_BUILD), "--out", str(probe)],
            "walkthrough-build",
            timeout=120,
        )
        if result.returncode != 0:
            build_problems.append(f"build exit {result.returncode}: {tail(result.stderr or result.stdout, 3)}")
        elif not probe.exists() or probe.read_bytes() != WALKTHROUGH.read_bytes():
            build_problems.append("rebuild differs from tracked walkthrough.html")
    finish_check(
        report,
        "page.walkthrough-build",
        build_problems,
        "walkthrough.html is reproduced byte-for-byte by scripts/build-walkthrough.py and tracked by rebuild.py",
    )

    smoke_cmd = ["node", str(WALKTHROUGH_SMOKE), str(WALKTHROUGH)]
    smoke = run(smoke_cmd, "walkthrough-smoke", timeout=360)
    result = parse_eval_json(smoke.stdout)
    checks: list = []
    if result is None:
        report.add(
            "page.walkthrough-runner",
            False,
            f"smoke test did not emit JSON (exit {smoke.returncode}); {tail(smoke.stderr, 4)}",
        )
    else:
        checks = result.get("checks") if isinstance(result.get("checks"), list) else []
        checks_ok = bool(checks) and all(bool(item.get("ok")) for item in checks)
        expected_code = 0 if checks_ok else 1
        envelope_problems: list[str] = []
        if result.get("page") != "walkthrough.html":
            envelope_problems.append(f"page {result.get('page')!r}")
        if not isinstance(result.get("thresholds"), dict):
            envelope_problems.append("thresholds not an object")
        if not isinstance(result.get("threshold_results"), dict):
            envelope_problems.append("threshold_results not an object")
        report.add(
            "page.walkthrough-runner",
            smoke.returncode == expected_code
            and bool(result.get("ok")) == checks_ok
            and not envelope_problems,
            f"exit {smoke.returncode} (expected {expected_code}), {len(checks)} checks"
            + (f"; envelope: {', '.join(envelope_problems)}" if envelope_problems else ""),
        )
    for item in checks:
        report.add(
            "page." + str(item.get("name", "unknown")),
            bool(item.get("ok")),
            str(item.get("detail", "")),
        )
    verify_walkthrough_collision(report, html, config, result)


def verify_walkthrough_collision(
    report: Report, html: str, config: dict, smoke_result: dict | None = None,
) -> None:
    """Ticket 02: build-time AABB manifest, derived from named volumes only.

    The walkthrough page must not scan meshes at runtime, so the manifest is a
    committed artifact: this seam proves it parses, is derived from the named
    GLB nodes it lists, stays inside the building/wall/canopy contract, and is
    reproduced byte-for-byte by ``scripts/build-collision-manifest.py``. The
    capsule metres are read from the manifest itself (the single source), not
    duplicated as a literal, and the page config is cross-checked against them.
    Walkability is proved at the runtime seam: the smoke result's
    ``walk.collision`` stats must report the same capsule/box count and no
    blocker at the spawn, instead of a Python re-derivation of the capsule test.
    """
    problems: list[str] = []
    boxes: list[dict] = []
    doc: dict | None = None
    capsule: dict | None = None
    try:
        raw_doc = json.loads(WALKTHROUGH_COLLISION.read_text(encoding="utf-8"))
        doc = raw_doc if isinstance(raw_doc, dict) else None
    except OSError as exc:
        problems.append(str(exc))
    except ValueError as exc:
        problems.append(f"not JSON: {exc}")
    if doc is None:
        problems.append("walkthrough-collision.json missing or not a JSON object")
    else:
        if doc.get("version") != 1:
            problems.append(f"version={doc.get('version')!r} is not 1")
        if doc.get("units") != "m":
            problems.append(f"units={doc.get('units')!r} is not m")
        if doc.get("source") != "gzwpc.glb":
            problems.append(f"source={doc.get('source')!r} is not gzwpc.glb")
        # The capsule is the manifest's single source of truth: it must be a
        # positive finite metre pair, and every other consumer (page config,
        # runtime default, spawn check) is cross-checked against it below.
        capsule = doc.get("capsule") if isinstance(doc.get("capsule"), dict) else None
        if capsule is None:
            problems.append("capsule is missing or not an object")
        else:
            for key in ("radius", "height"):
                value = capsule.get(key)
                if not isinstance(value, (int, float)) or not math.isfinite(float(value)) or float(value) <= 0:
                    problems.append(f"capsule {key}={value!r} is not a positive finite metre value")
        raw_boxes = doc.get("boxes")
        if not isinstance(raw_boxes, list) or not raw_boxes:
            problems.append("boxes is missing or empty")
        else:
            boxes = [item for item in raw_boxes if isinstance(item, dict)]
            if len(boxes) != len(raw_boxes):
                problems.append(f"{len(raw_boxes) - len(boxes)} boxes are not objects")
            counts = {kind: 0 for kind in COLLISION_KINDS}
            names: list[str] = []
            for item in boxes:
                name = str(item.get("name", ""))
                kind = str(item.get("kind", ""))
                nodes = item.get("nodes")
                low, high = item.get("min"), item.get("max")
                names.append(name)
                if not name:
                    problems.append("box without a name")
                if kind not in COLLISION_KINDS:
                    problems.append(f"{name}: kind={kind!r}")
                else:
                    counts[kind] += 1
                if not isinstance(nodes, list) or not nodes or not all(isinstance(n, str) and n for n in nodes):
                    problems.append(f"{name}: nodes is not a non-empty list of names")
                if COLLISION_DETAIL_NAMES.match(name):
                    problems.append(f"{name}: road/detail volume in the manifest")
                if not (
                    isinstance(low, list) and isinstance(high, list)
                    and len(low) == 3 and len(high) == 3
                    and all(isinstance(v, (int, float)) for v in low + high)
                ):
                    problems.append(f"{name}: min/max are not 3-number arrays")
                elif any(float(a) >= float(b) for a, b in zip(low, high)):
                    problems.append(f"{name}: min is not below max")
            if len(set(names)) != len(names):
                problems.append("box names are not unique")
            order = [(COLLISION_KINDS.index(box["kind"]), box["name"]) for box in boxes if box.get("kind") in COLLISION_KINDS]
            if order != sorted(order):
                problems.append("boxes are not sorted by kind then name")
            for kind, minimum in COLLISION_MIN_BOXES.items():
                if counts[kind] < minimum:
                    problems.append(f"{counts[kind]} {kind} boxes (< {minimum})")
    finish_check(
        report,
        "page.walkthrough-collision-manifest",
        problems,
        "walkthrough-collision.json: versioned metre AABB boxes for buildings, walls and tree canopies",
    )

    derived: list[str] = []
    try:
        bounds = inspect_glb(ROOT / "gzwpc.glb")["node_bounds"]
    except (OSError, GlbError, ValueError) as exc:
        derived.append(f"GLB unreadable: {exc}")
        bounds = None
    if bounds is not None and boxes:
        for item in boxes:
            name = str(item.get("name", ""))
            nodes = [n for n in (item.get("nodes") or []) if isinstance(n, str)]
            missing = [n for n in nodes if n not in bounds]
            if missing:
                derived.append(f"{name}: unknown nodes {', '.join(missing[:3])}")
                continue
            if not nodes:
                continue
            low = [min(bounds[n][0][i] for n in nodes) for i in range(3)]
            high = [max(bounds[n][1][i] for n in nodes) for i in range(3)]
            for got, want, edge in (
                (item.get("min"), low, "min"), (item.get("max"), high, "max"),
            ):
                if not isinstance(got, list) or len(got) != 3:
                    continue
                if any(abs(float(g) - float(w)) > COLLISION_BOX_TOLERANCE for g, w in zip(got, want)):
                    derived.append(
                        f"{name}: {edge} {got} != node bounds "
                        f"[{', '.join(f'{w:.3f}' for w in want)}]"
                    )
    finish_check(
        report,
        "page.walkthrough-collision-source",
        derived,
        "every box is the union of the named GLB nodes it lists (no hand-typed geometry)",
    )

    build: list[str] = []
    if not COLLISION_BUILD.exists():
        build.append("scripts/build-collision-manifest.py missing")
    elif boxes:
        probe = VERIFY / "walkthrough-collision.json"
        result = run(
            [sys.executable, str(COLLISION_BUILD), "--out", str(probe)],
            "walkthrough-collision-build",
            timeout=120,
        )
        if result.returncode != 0:
            build.append(f"build exit {result.returncode}: {tail(result.stderr or result.stdout, 3)}")
        elif not probe.exists() or probe.read_bytes() != WALKTHROUGH_COLLISION.read_bytes():
            build.append("rebuild differs from tracked walkthrough-collision.json")
    try:
        rebuild_source = (ROOT / "scripts" / "rebuild.py").read_text(encoding="utf-8")
    except OSError as exc:
        build.append(str(exc))
        rebuild_source = ""
    if WALKTHROUGH_COLLISION.name not in rebuild_source:
        build.append(f"{WALKTHROUGH_COLLISION.name} missing from rebuild.py ARTIFACTS")
    finish_check(
        report,
        "page.walkthrough-collision-build",
        build,
        "scripts/build-collision-manifest.py reproduces the committed manifest byte-for-byte",
    )

    wiring: list[str] = []
    collision = config.get("collision") if isinstance(config.get("collision"), dict) else {}
    if collision.get("url") != WALKTHROUGH_COLLISION.name:
        wiring.append(f"config collision.url={collision.get('url')!r}")
    if capsule:
        for key, value in capsule.items():
            if not isinstance(collision.get(key), (int, float)) or abs(float(collision[key]) - float(value)) > 1e-9:
                wiring.append(f"config collision.{key}={collision.get(key)!r} is not {value}")
    if WALKTHROUGH_COLLISION.name not in html:
        wiring.append(f"{WALKTHROUGH_COLLISION.name} not referenced by the page")
    if not VIEWER_BUNDLE.exists():
        wiring.append("assets/campus-viewer.bundle.js missing")
    stats: dict = {}
    if isinstance(smoke_result, dict):
        metrics = smoke_result.get("metrics") if isinstance(smoke_result.get("metrics"), dict) else {}
        state = metrics.get("state") if isinstance(metrics.get("state"), dict) else {}
        state_stats = state.get("stats") if isinstance(state.get("stats"), dict) else {}
        walk = state_stats.get("walk") if isinstance(state_stats.get("walk"), dict) else {}
        stats = walk.get("collision") if isinstance(walk.get("collision"), dict) else {}
    if not stats:
        wiring.append("smoke metrics.state.stats.walk.collision is missing")
    else:
        if stats.get("available") is not True:
            wiring.append(f"runtime collision.available={stats.get('available')!r}")
        if stats.get("source") != "gzwpc.glb":
            wiring.append(f"runtime collision.source={stats.get('source')!r}")
        if stats.get("url") != WALKTHROUGH_COLLISION.name:
            wiring.append(f"runtime collision.url={stats.get('url')!r}")
        if boxes and stats.get("boxes") != len(boxes):
            wiring.append(f"runtime collision.boxes={stats.get('boxes')!r} is not {len(boxes)}")
        if capsule:
            for key, value in capsule.items():
                got = stats.get(key)
                if not isinstance(got, (int, float)) or abs(float(got) - float(value)) > 1e-9:
                    wiring.append(f"runtime collision.{key}={got!r} is not {value}")
    finish_check(
        report,
        "page.walkthrough-collision-runtime",
        wiring,
        "page hands the manifest to the viewer; runtime stats report the same capsule and box count",
    )

    start: list[str] = []
    spawn = config.get("spawn") if isinstance(config.get("spawn"), dict) else {}
    ground = config.get("groundY")
    x, z = spawn.get("x"), spawn.get("z")
    if not all(isinstance(v, (int, float)) for v in (x, z, ground)):
        start.append(f"spawn/ground are not metres: spawn={spawn!r}, groundY={ground!r}")
    elif not capsule:
        start.append("capsule missing; cannot prove the spawn against the runtime")
    elif not stats:
        start.append("runtime collision stats missing; cannot prove the spawn is walkable")
    else:
        if stats.get("inside") != 0:
            start.append(f"runtime reports {stats.get('inside')} blockers at the spawn")
        if stats.get("blocked") != 0:
            start.append(f"runtime reports blocked={stats.get('blocked')} at the spawn")
    finish_check(
        report,
        "page.walkthrough-collision-start",
        start,
        "north-gate spawn is metres and the runtime reports no blocker at the spawn",
    )


def verify_walkthrough_bake(report: Report, html: str, config: dict) -> None:
    """Ticket 03: baked AO/ORM assets, hash manifest and three lighting presets.

    The walkthrough GLB carries AO/ORM maps baked in the existing box-projected
    UV space.  The committed PNGs are guarded by a sha256 manifest; the GLB wires
    them into the metallicRoughness and occlusion channels; the viewer exposes a
    three-preset lighting cycle that never reloads the GLB.  The showcase GLB
    (``gzwpc.compressed.glb``) is deliberately left untouched.
    """
    problems: list[str] = []
    manifest: dict = {}
    try:
        manifest = json.loads(BAKE_MANIFEST.read_text(encoding="utf-8"))
    except OSError as exc:
        problems.append(str(exc))
    except ValueError as exc:
        problems.append(f"bake-manifest.json not JSON: {exc}")
    families = manifest.get("textures") if isinstance(manifest.get("textures"), dict) else {}
    glb_materials: set[str] = set()
    try:
        glb_materials = {
            str(m.get("name", "")) for m in read_glb_json(ROOT / "gzwpc.glb").get("materials", [])
        }
    except (OSError, GlbFormatError, ValueError) as exc:
        problems.append(f"gzwpc.glb unreadable: {exc}")
    if not families:
        problems.append("bake-manifest.json has no textures")
    else:
        if manifest.get("version") != 1:
            problems.append(f"bake manifest version={manifest.get('version')!r} is not 1")
        if manifest.get("channels") != {"R": "ambient-occlusion", "G": "roughness", "B": "metallic"}:
            problems.append(f"bake channels={manifest.get('channels')!r}")
        expected_families = {"tile", "panel", "paint", "roof", "paving", "asphalt", "ground", "water"}
        missing = expected_families - set(families)
        if missing:
            problems.append("missing bake families: " + ", ".join(sorted(missing)))
        for family, spec in families.items():
            path = BAKE_DIR / str(spec.get("file", ""))
            if not path.is_file():
                problems.append(f"{family}: {spec.get('file')!r} missing")
                continue
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != spec.get("sha256"):
                problems.append(f"{family}: sha256 mismatch")
            if spec.get("size") not in (1024, 2048):
                problems.append(f"{family}: size={spec.get('size')!r}")
            if spec.get("bucket") == "building" and spec.get("size") != 1024:
                problems.append(f"{family}: building size is not 1024")
            if spec.get("bucket") == "ground" and spec.get("size") != 2048:
                problems.append(f"{family}: ground size is not 2048")
            mats = [str(n) for n in spec.get("materials") or []]
            unknown = [n for n in mats if n not in glb_materials]
            if unknown:
                problems.append(f"{family}: unknown materials {', '.join(unknown[:3])}")
            if not mats:
                problems.append(f"{family}: no materials")
        # Coverage: walls (panel), canopies (ground), buildings (tile/paint/roof).
        canopy = {"tree", "pine", "palm", "lily", "hedge", "lawn", "field"}
        if not canopy & set(families.get("ground", {}).get("materials") or []):
            problems.append("ground bake family does not cover tree canopies")
        wall = {"wall_gray", "wall_seam", "concrete", "stone_grey", "black_stone", "planter"}
        if not wall & set(families.get("panel", {}).get("materials") or []):
            problems.append("panel bake family does not cover walls")
        building = {"wall_white", "tile", "dorm_wall", "hall_white", "stone_white"}
        if not building & set(families.get("tile", {}).get("materials") or []):
            problems.append("tile bake family does not cover buildings")
    finish_check(
        report,
        "page.walkthrough-bake-assets",
        problems,
        "assets/bake: building 1024 / ground 2048 AO/ORM maps, sha256 manifest, wall+canopy coverage",
    )

    channels: list[str] = []
    doc: dict | None = None
    try:
        doc = read_glb_json(WALK_GLB)
    except (OSError, GlbFormatError, ValueError) as exc:
        channels.append(f"{WALK_GLB.name} unreadable: {exc}")
    if doc is not None:
        mats = doc.get("materials", [])
        textures = doc.get("textures", [])
        images = doc.get("images", [])

        def image_name(index):
            if not isinstance(index, int) or not (0 <= index < len(textures)):
                return ""
            source = textures[index].get("source")
            if not isinstance(source, int) or not (0 <= source < len(images)):
                return ""
            return str(images[source].get("name", ""))

        bake_tex = {index for index in range(len(textures)) if image_name(index).startswith("bake_")}
        if len(bake_tex) != 8:
            channels.append(f"{len(bake_tex)} bake maps embedded (expected 8 families)")
        occ = [m for m in mats if isinstance(m.get("occlusionTexture"), dict)]
        mr = [
            m for m in mats
            if isinstance(m.get("pbrMetallicRoughness", {}).get("metallicRoughnessTexture"), dict)
        ]
        if len(occ) < 20:
            channels.append(f"only {len(occ)} materials carry occlusionTexture")
        if len(mr) < 20:
            channels.append(f"only {len(mr)} materials carry metallicRoughnessTexture")
        occ_indices = set()
        for mat in occ:
            index = mat["occlusionTexture"].get("index")
            occ_indices.add(index)
            if index not in bake_tex:
                channels.append(f"{mat.get('name')}: occlusionTexture is not a bake map")
                break
        mr_indices = set()
        for mat in mr:
            index = mat["pbrMetallicRoughness"]["metallicRoughnessTexture"].get("index")
            mr_indices.add(index)
            if index not in bake_tex:
                channels.append(f"{mat.get('name')}: metallicRoughnessTexture is not a bake map")
                break
        if occ_indices != mr_indices:
            channels.append("occlusionTexture and metallicRoughnessTexture do not share maps")
        base_indices = {
            m.get("pbrMetallicRoughness", {}).get("baseColorTexture", {}).get("index")
            for m in mats
        }
        if occ_indices & base_indices:
            channels.append("an AO/ORM channel reuses a base-colour texture")
        # Every baked primitive must have UVs for the maps to land.
        baked_materials = {
            index for index, mat in enumerate(mats) if isinstance(mat.get("occlusionTexture"), dict)
        }
        for mesh in doc.get("meshes", []):
            for prim in mesh.get("primitives", []):
                if prim.get("material") in baked_materials:
                    if "TEXCOORD_0" not in (prim.get("attributes") or {}):
                        channels.append("a baked primitive has no TEXCOORD_0")
                        break
    finish_check(
        report,
        "page.walkthrough-bake-channels",
        channels,
        "walk GLB writes AO/ORM into the metallicRoughness + occlusion channels on the box UVs",
    )

    wiring: list[str] = []
    for marker in ('id="walk-lighting"', "walk-lighting-name"):
        if marker not in html:
            wiring.append(f"page has no {marker!r}")
    if "assets/bake/bake-manifest.json" not in html:
        wiring.append("page does not reference assets/bake/bake-manifest.json")
    if config.get("glb") != WALK_GLB.name:
        wiring.append(f"config glb={config.get('glb')!r} is not the baked walk GLB")
    finish_check(
        report,
        "page.walkthrough-lighting-wiring",
        wiring,
        "page wires the lighting control and baked walk GLB; behaviour is proved by the smoke checks",
    )


def verify_page(report: Report, metrics: dict, page_arg: str | None) -> None:
    verify_walkthrough(report)
    page_path = Path(page_arg).expanduser().resolve() if page_arg else VERIFY / "gzwpc-showcase.html"

    if page_arg:
        report.add("page.source", page_path.exists(), str(page_path))
    else:
        build = run(
            [sys.executable, str(BUILD_SCRIPT),
             "--out", str(page_path),
             "--index", str(VERIFY / "index.html")],
            "page-build",
            timeout=300,
        )
        report.add(
            "page.build",
            build.returncode == 0 and page_path.exists(),
            f"exit {build.returncode}; {tail(build.stderr or build.stdout, 3)}"
            if build.returncode != 0
            else "built from current sources",
        )

    if not page_path.exists():
        report.add("page.size", False, "built page missing")
        return

    size = page_path.stat().st_size
    metrics["page_bytes"] = size
    report.add(
        "page.size",
        size <= MAX_PAGE_BYTES,
        f"{size / 1024 / 1024:.2f} MiB (limit 10 MiB)",
    )
    verify_page_copy(report)
    verify_compression(report, page_path)

    smoke_cmd = ["node", str(PAGE_SCRIPT), str(page_path)]
    if "parts" in metrics:
        smoke_cmd.append(f"--parts={metrics['parts']}")
    if "insts" in metrics:
        smoke_cmd.append(f"--insts={metrics['insts']}")
    if COMPRESSED_GLB.exists():
        smoke_cmd.append(f"--glb-kb={round(COMPRESSED_GLB.stat().st_size / 1024)}")
    source_glb = ROOT / "gzwpc.glb"
    if source_glb.exists():
        smoke_cmd.append(f"--source-glb-kb={round(source_glb.stat().st_size / 1024)}")
    smoke = run(smoke_cmd, "page-smoke", timeout=360)
    result = parse_eval_json(smoke.stdout)
    if result is None:
        report.add(
            "page.runner",
            False,
            f"smoke test did not emit JSON (exit {smoke.returncode}); {tail(smoke.stderr, 4)}",
        )
        return

    checks = result.get("checks")
    if not isinstance(checks, list):
        checks = []
    checks_ok = bool(checks) and all(bool(item.get("ok")) for item in checks)
    expected_code = 0 if checks_ok else 1
    report.add(
        "page.runner",
        smoke.returncode == expected_code and bool(result.get("ok")) == checks_ok,
        f"exit {smoke.returncode} (expected {expected_code}), {len(checks)} checks",
    )
    for item in checks:
        report.add(
            "page." + str(item.get("name", "unknown")),
            bool(item.get("ok")),
            str(item.get("detail", "")),
        )

    page_metrics = result.get("metrics") or {}
    metrics["hotspots"] = page_metrics.get("hotspots")
    metrics["images"] = page_metrics.get("images") or []
    metrics["console_errors"] = page_metrics.get("console_errors") or []
    metrics["external_requests"] = page_metrics.get("external_requests") or []
    metrics["viewer_ready"] = page_metrics.get("viewer_ready")
    metrics["page_stats"] = page_metrics.get("stats") or {}
    metrics["page_mobile"] = page_metrics.get("mobile") or {}
    metrics["page_fallback"] = page_metrics.get("fallback") or {}
    metrics["screenshots"] = page_metrics.get("screenshots") or []


# --------------------------------------------------------------------------
# canonical artifact protection
# --------------------------------------------------------------------------

def hash_canonical() -> dict[str, str]:
    hashes = {}
    for relative in CANONICAL_FILES:
        path = ROOT / relative
        if path.exists():
            hashes[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


# --------------------------------------------------------------------------
# repo seam
# --------------------------------------------------------------------------

def verify_plan_compare_artifact(report: Report) -> None:
    """docs.plan-compare-artifact: the committed overlay matches its calibration.

    plan-compare.py downsizes the north-up sheet to PLAN_COMPARE_OUT_WIDTH, draws
    the batch-1 masses on it and commits the result as evidence.  A stale or
    wrongly calibrated overlay (the whole-image-scaling bug it used to ship)
    changes the derived dimensions, so pin them here.  Pure Pillow: numpy is
    only needed to draw the overlay, never to check it.
    """
    from PIL import Image

    rel = PLAN_COMPARE_OUT.relative_to(ROOT)
    if not PLAN_COMPARE_OUT.exists():
        report.add("docs.plan-compare-artifact", False, f"missing {rel}")
        return
    try:
        with Image.open(PLAN_NORTH_UP) as sheet:
            sheet_w, sheet_h = sheet.size
        with Image.open(PLAN_COMPARE_OUT) as out:
            size = out.size
    except OSError as exc:
        report.add("docs.plan-compare-artifact", False, f"{rel} unreadable: {exc}")
        return
    expected = plan_compare_out_size(sheet_w, sheet_h)
    report.add(
        "docs.plan-compare-artifact",
        size == expected,
        (f"{rel} {size[0]}x{size[1]} from the {sheet_w}x{sheet_h} sheet"
         if size == expected else
         f"{rel} {size[0]}x{size[1]} != expected {expected[0]}x{expected[1]} "
         f"(stale calibration; rerun scripts/plan-compare.py)"),
    )


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skip-model", action="store_true", help="run only the page seam")
    parser.add_argument("--skip-page", action="store_true",
                        help="run the model/lighting seams only (fast layout iteration)")
    parser.add_argument("--page", metavar="FILE", help="page seam against an existing HTML instead of building")
    args = parser.parse_args()

    if not args.page:
        if VERIFY.exists():
            shutil.rmtree(VERIFY)
    VERIFY.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)

    before = hash_canonical()
    report = Report()
    metrics: dict = {}

    print("sculta campus showcase verification")
    print(f"repo: {ROOT}")
    print(f"scratch: {VERIFY}")

    if not args.skip_model:
        print("\n[model seam]")
        verify_model(report, metrics)

    print("\n[lighting seam]")
    verify_lighting(report, metrics)

    print("\n[accessibility seam]")
    verify_accessibility(report)

    print("\n[portability seam]")
    verify_portability(report)

    if not args.skip_page:
        print("\n[page seam]")
        verify_page(report, metrics, args.page)

    after = hash_canonical()
    changed = sorted(name for name in set(before) | set(after) if before.get(name) != after.get(name))
    print("\n[repo]")
    verify_plan_compare_artifact(report)
    report.add(
        "artifacts.unchanged",
        not changed,
        "tracked artifacts untouched" if not changed else "changed: " + ", ".join(changed),
    )

    print("\n[summary]")
    if "parts" in metrics:
        print(
            f"  model   parts={metrics.get('parts')} insts={metrics.get('insts')} "
            f"glb={metrics.get('glb_kb', '')} bbox={metrics.get('bbox', 'n/a')}"
        )
    if "page_bytes" in metrics:
        images = ", ".join(f"{img.get('width')}x{img.get('height')}" for img in metrics.get("images", []))
        print(
            f"  page    {metrics['page_bytes'] / 1024 / 1024:.2f} MiB, "
            f"hotspots={metrics.get('hotspots')}, images={images or 'n/a'}, "
            f"viewer={'ready' if metrics.get('viewer_ready') == 'ready' else metrics.get('viewer_ready')}"
        )
        mobile = metrics.get("page_mobile") or {}
        fallback = metrics.get("page_fallback") or {}
        scroll = mobile.get("scroll") or {}
        print(
            f"  mobile  390x844 touch, viewer={mobile.get('viewer_ready')}, "
            f"hscroll={scroll.get('doc_scroll_width', 'n/a')}/{scroll.get('inner_width', 'n/a')}, "
            f"targets={len(mobile.get('targets') or [])}"
        )
        print(
            f"  fallback  no-WebGL message={'yes' if fallback.get('done') is False and fallback.get('message') else 'n/a'}, "
            f"screenshots={len(metrics.get('screenshots') or [])}"
        )
        print(
            f"  network external={len(metrics.get('external_requests', []))}, "
            f"console-errors={len(metrics.get('console_errors', []))}, page-errors counted above"
        )

    failures = report.failed
    total = len(report.checks)
    if failures:
        print(f"\nRESULT: FAIL ({len(failures)} of {total} checks failed)")
        for name, _, detail in failures:
            print(f"  - {name}: {detail}")
        print(f"logs: {LOGS}")
        return 1

    print(f"\nRESULT: PASS ({total} checks)")
    print(f"renders: {VERIFY / 'gzwpc-iso.png'}, {VERIFY / 'gzwpc-top.png'}, "
          f"{VERIFY / 'gate.png'}, {VERIFY / 'library.png'}, "
          f"{VERIFY / 'teach-closeup.png'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
