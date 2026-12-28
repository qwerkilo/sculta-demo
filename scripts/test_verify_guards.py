"""Unit tests for verify.py's geometry-guard helpers.

The guards (plan_overlay, facade_*, sign_geometry, landscape_detail,
plaza_radial, ...) all read GLB node bounds through this helper layer.  Two
failures in that layer were caught only by manual probes, not by the suite:
the empty-set IndexError in the plaza_radial guard, and the duplicate
``missing_parts`` definition (the second one silently shadows the first).  These
tests pin the helpers' contracts so a regression there reddens here first.
"""
import re
import unittest
from pathlib import Path

from glb_json import strip_sculta_extras
import verify as V


def make_glb(names=(), bounds=None):
    return {"names": list(names), "node_bounds": dict(bounds or {})}


def box(x0, y0, z0, x1, y1, z1):
    """A node_bounds entry: (low, high) with y = model north as -glb z."""
    return ((x0, y0, z0), (x1, y1, z1))


class MissingPartsTest(unittest.TestCase):
    def test_returns_only_missing(self):
        bounds = {"a": box(0, 0, 0, 1, 1, 1), "b": box(0, 0, 0, 2, 2, 2)}
        self.assertEqual(V.missing_parts(bounds, ("a", "b", "c")), ["c"])

    def test_empty_when_all_present(self):
        bounds = {"a": box(0, 0, 0, 1, 1, 1)}
        self.assertEqual(V.missing_parts(bounds, ("a",)), [])

    def test_empty_bounds_returns_all(self):
        self.assertEqual(V.missing_parts({}, ("a", "b")), ["a", "b"])

    def test_defined_once(self):
        """Only one definition: a re-added copy would silently shadow the first."""
        with open(V.__file__, encoding="utf-8") as fh:
            src = fh.read()
        self.assertEqual(len(re.findall(r"^def missing_parts\(", src, re.M)), 1)


class EnginePinTest(unittest.TestCase):
    """The delivery engine version is single-sourced (scripts/engine_pin.py).

    The literal used to be hand-synced across rebuild.py, verify.py and three
    template callouts; the 0.5.0 upgrade left the page footer at 0.4.6 until a
    manual pass caught it.  These tests pin the contract so a hand-synced copy
    reddens here instead of silently drifting.
    """

    def test_version_literal_defined_once(self):
        import engine_pin as ep
        with open(ep.__file__, encoding="utf-8") as fh:
            src = fh.read()
        self.assertEqual(len(re.findall(r'SCULTA_VERSION = "', src)), 1)

    def test_pin_not_redeclared_in_callers(self):
        scripts = Path(__file__).resolve().parent
        for rel in ("rebuild.py", "verify.py"):
            with open(scripts / rel, encoding="utf-8") as fh:
                self.assertNotIn(
                    "sculta-3d@", fh.read(), f"{rel} re-declares the engine pin"
                )

    def test_template_uses_placeholder(self):
        template = V.TEMPLATE_SOURCE.read_text(encoding="utf-8")
        self.assertIn("__SCULTA_VERSION__", template)
        self.assertNotIn(f"SCULTA {V.SCULTA_VERSION}", template)

    def test_guard_reddens_on_stale_version(self):
        stale = V.engine_version_problems(
            "SCULTA 0.4.6 · THREE.JS\nsculta 0.4.6"
        )
        self.assertTrue(stale)

    def test_guard_passes_on_current_version(self):
        self.assertEqual(
            V.engine_version_problems(
                f"SCULTA {V.SCULTA_VERSION} · THREE.JS\nsculta {V.SCULTA_VERSION}"
            ),
            [],
        )

    def test_guard_flags_missing_footer(self):
        self.assertIn(
            "page footer",
            V.engine_version_problems("some page without any engine callout")[0],
        )


class CountNamesTest(unittest.TestCase):
    def test_anchored_count(self):
        glb = make_glb(["court_1", "court_2", "court_3", "court_10", "court_0"])
        self.assertEqual(V.count_names(glb, r"^court_\d+$"), 5)

    def test_no_prefix_false_match(self):
        # "court_1" must not match "court_" prefix of "court_10".
        glb = make_glb(["court_1", "court_10"])
        self.assertEqual(V.count_names(glb, r"^court_1_\d+$"), 0)

    def test_empty_names(self):
        self.assertEqual(V.count_names(make_glb(), r"^court_\d+$"), 0)


class InstanceNamesTest(unittest.TestCase):
    def test_sorted_matching(self):
        glb = make_glb(["tree_5", "court_2", "tree_1", "court_1", "other"])
        self.assertEqual(V.instance_names(glb, ("tree", "court")),
                         ["court_1", "court_2", "tree_1", "tree_5"])

    def test_requires_numeric_suffix(self):
        glb = make_glb(["tree_a", "tree_1"])
        self.assertEqual(V.instance_names(glb, ("tree",)), ["tree_1"])


class BoundsHelpersTest(unittest.TestCase):
    def test_part_top_bottom_size(self):
        bounds = {"n": box(0, 0, 0, 4, 6, 2)}
        self.assertEqual(V.part_top(bounds, "n"), 6.0)
        self.assertEqual(V.part_bottom(bounds, "n"), 0.0)
        self.assertEqual(V.part_size(bounds, "n"), (4.0, 6.0, 2.0))

    def test_model_xy_range_flips_glb_z(self):
        # Model y = -glb z: a node spanning glb z 1..5 reads as model y -5..-1.
        glb = make_glb(["n"], {"n": box(2, 0, 1, 10, 0, 5)})
        self.assertEqual(V.model_xy_range(glb, "n"), (2.0, 10.0, -5.0, -1.0))


class UnionRectTest(unittest.TestCase):
    def test_union_of_present(self):
        glb = make_glb(["a", "b"], {
            "a": box(0, 0, 0, 2, 0, 4),
            "b": box(1, 0, 3, 5, 0, 7),
        })
        # a -> (0,2,-4,0), b -> (1,5,-7,-3); union x0=0,x1=5,y0=-7,y1=0.
        self.assertEqual(V._union_rect(glb, ("a", "b")), (0.0, 5.0, -7.0, 0.0))

    def test_ignores_missing_names(self):
        glb = make_glb(["a"], {"a": box(0, 0, 0, 2, 0, 4)})
        self.assertEqual(V._union_rect(glb, ("a", "zz")), (0.0, 2.0, -4.0, 0.0))

    def test_none_on_no_present(self):
        """The empty-set case that threw IndexError in the plaza_radial guard."""
        self.assertIsNone(V._union_rect(make_glb(), ("a", "b")))


class InnerCentreTest(unittest.TestCase):
    def test_midpoint(self):
        self.assertEqual(V.inner_centre((0.0, 10.0, -5.0, -1.0)), (5.0, -3.0))


class StripScultaExtrasTest(unittest.TestCase):
    """Pins the provenance strip that keeps the delivery GLBs small.

    sculta 0.5.0 embeds per-mesh/per-primitive/per-node provenance as glTF
    ``extras`` (about 2.7 MB of JSON for the campus scene). meshopt does not
    compress the JSON chunk, so without the strip the compressed page GLB grows
    from about 2.8 MB to 5.0 MB.
    """

    def _doc(self):
        return {
            "meshes": [
                {"name": "art", "extras": {"sculta_surfaces": [{"k": "plane"}]},
                 "primitives": [
                     {"attributes": {"POSITION": 0},
                      "extras": {"sculta_tri_surfaces": [[1, 1]], "quad_tris": [[0, 6]]}},
                 ]},
            ],
            "nodes": [
                {"name": "art", "extras": {"sculta": {"watertight": True, "tris": 12}}},
                {"name": "other", "extras": {"asset_title": "keep me"}},
            ],
            "accessors": [{"bufferView": 0, "extras": {"sculta_scale": 1}}],
        }

    def test_drops_provenance_keeps_other_extras(self):
        doc = self._doc()
        removed = strip_sculta_extras(doc)
        self.assertEqual(removed, 5)
        self.assertNotIn("extras", doc["meshes"][0])
        self.assertNotIn("extras", doc["meshes"][0]["primitives"][0])
        self.assertNotIn("extras", doc["nodes"][0])
        # Unrelated metadata is preserved, not blanket-deleted.
        self.assertEqual(doc["nodes"][1]["extras"], {"asset_title": "keep me"})

    def test_strips_unknown_sculta_prefixed_keys(self):
        doc = {"meshes": [{"extras": {"sculta_next_feature": [1, 2]}}], "nodes": []}
        strip_sculta_extras(doc)
        self.assertNotIn("extras", doc["meshes"][0])

    def test_idempotent_and_safe_on_plain_doc(self):
        doc = self._doc()
        strip_sculta_extras(doc)
        self.assertEqual(strip_sculta_extras(doc), 0)
        # A document with no extras at all must be untouched and report 0.
        plain = {"meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}], "nodes": []}
        self.assertEqual(strip_sculta_extras(plain), 0)
        self.assertEqual(plain["meshes"][0]["primitives"][0],
                         {"attributes": {"POSITION": 0}})

    def test_non_dict_extras_is_ignored(self):
        doc = {"meshes": [{"extras": "sculta_surfaces", "primitives": []}], "nodes": []}
        strip_sculta_extras(doc)
        # A non-dict extras value is neither sculta provenance nor removable.
        self.assertEqual(doc["meshes"][0]["extras"], "sculta_surfaces")


class TowerBarColourTest(unittest.TestCase):
    """Ticket 02: entry tower crossbars read blue/yellow/red/green bottom -> top.

    The guard reads the material colour of each named GLB node ordered by height,
    so a reorder of the shared crossbar kit (the order the kit shipped before the
    ticket) reddens here in memory without touching the committed scenes.
    """

    def _glb(self, order):
        bounds, colours = {}, {}
        for index, (node, colour) in enumerate(zip(V.TOWER_BAR_NODES, order)):
            bottom = 13.4 + 2.4 * index
            bounds[node] = box(40, bottom, 0, 44, bottom + 0.65, 4)
            # A GLB holds baseColorFactor in linear space.
            colours[node] = [list(V._TOWER_BAR_COLOUR_LINEAR[colour])]
        return {
            "names": list(bounds),
            "node_bounds": bounds,
            "node_colour_factors": colours,
        }

    def test_expected_order_passes(self):
        ok, detail = V.tower_bar_colour_signature(
            self._glb(("blue", "yellow", "red", "green"))
        )
        self.assertTrue(ok, detail)

    def test_pre_ticket_order_reddens(self):
        """The old blue/green/yellow/red order must fail, not just be absent."""
        ok, detail = V.tower_bar_colour_signature(
            self._glb(("blue", "green", "yellow", "red"))
        )
        self.assertFalse(ok)
        self.assertIn("tower_bar_2", detail)

    def test_unknown_colour_reddens(self):
        glb = self._glb(("blue", "yellow", "red", "green"))
        glb["node_colour_factors"]["tower_bar_4"] = [[1.0, 1.0, 1.0]]
        ok, detail = V.tower_bar_colour_signature(glb)
        self.assertFalse(ok)
        self.assertIn("not a crossbar colour", detail)

    def test_missing_bar_reddens(self):
        glb = self._glb(("blue", "yellow", "red", "green"))
        del glb["node_bounds"]["tower_bar_4"]
        ok, detail = V.tower_bar_colour_signature(glb)
        self.assertFalse(ok)
        self.assertIn("tower_bar_4", detail)

    def test_missing_colours_reddens(self):
        """A GLB without per-node colour factors is not silently acceptable."""
        glb = self._glb(("blue", "yellow", "red", "green"))
        del glb["node_colour_factors"]
        ok, detail = V.tower_bar_colour_signature(glb)
        self.assertFalse(ok)
        self.assertIn("no material colour", detail)


class SloganEastWingTest(unittest.TestCase):
    """Real-photo ticket 03: entrance complex east wing + orange slogan.

    Photo 06 settles the slogan as the entrance complex's east wing rather than a
    standalone block, so the guard joins the wing to the crescent's east arm and
    seats the slogan banner on the wing's south roof overhang.  The guard reads
    the named GLB nodes, so an in-memory GLB proves the red/green transition
    without touching the committed scene.
    """

    def _glb(self):
        bounds = {
            # crescent east arm: model x[77.48, 96.46] y[178.07, 196.93]
            "zong_seg_9": box(77.48, 0.5, -196.93, 96.46, 24.5, -178.07),
            # central glass lobby: model x[93, 105] y[197, 209]
            "zong_glass": box(93, 0.5, -209, 105, 24.5, -197),
            # east wing: model x[93, 117.5] y[167, 193.5] z[0.5, 25.3]
            "zong_east_wing": box(93, 0.5, -193.5, 117.5, 25.3, -167),
            # roof overhang: model x[93, 117.5] y[162.5, 167] z[24.75, 25.3]
            "zong_east_wing_overhang": box(93, 24.75, -167, 117.5, 25.3, -162.5),
            # slogan banner: model x[94, 116.5] y[162.5, 162.8] z[25.3, 26.9]
            "zong_slogan_banner": box(94, 25.3, -162.8, 116.5, 26.9, -162.5),
        }
        return {
            "names": list(bounds),
            "node_bounds": bounds,
            "node_materials": {"zong_slogan_banner": {"sign_zong_slogan_cn"}},
        }

    def test_east_wing_passes(self):
        ok, detail = V.slogan_east_wing_signature(self._glb())
        self.assertTrue(ok, detail)

    def test_missing_wing_reddens(self):
        """Deleting the wing node must turn the guard red, not just lose detail."""
        glb = self._glb()
        del glb["node_bounds"]["zong_east_wing"]
        ok, detail = V.slogan_east_wing_signature(glb)
        self.assertFalse(ok)
        self.assertIn("zong_east_wing", detail)

    def test_standalone_block_reddens(self):
        """A wing clear of the crescent reads as the standalone block photo 06 rejects."""
        glb = self._glb()
        glb["node_bounds"]["zong_east_wing"] = box(113, 0.5, -196, 137.5, 25.3, -166)
        ok, detail = V.slogan_east_wing_signature(glb)
        self.assertFalse(ok)
        self.assertIn("not joined to crescent", detail)

    def test_wrong_slogan_material_reddens(self):
        glb = self._glb()
        glb["node_materials"]["zong_slogan_banner"] = {"wall_white"}
        ok, detail = V.slogan_east_wing_signature(glb)
        self.assertFalse(ok)
        self.assertIn("sign_zong_slogan_cn", detail)

    def test_missing_banner_reddens(self):
        glb = self._glb()
        del glb["node_bounds"]["zong_slogan_banner"]
        ok, detail = V.slogan_east_wing_signature(glb)
        self.assertFalse(ok)
        self.assertIn("zong_slogan_banner", detail)


class MusicianStatueTest(unittest.TestCase):
    """Ticket real-photo-05: both musician statues are counted and grounded.

    The seated flute player already exists; the violin statue ships as a separate
    named component (standing figure, violin at the cheek).  Deleting either
    family reddens here in memory without touching the committed scenes.
    """

    def _glb(self):
        bounds = {
            "flute_base": box(-20.9, 0.5, -95.9, -19.1, 0.85, -94.1),
            "violin_statue_base": box(11.35, 0.5, -156.65, 12.65, 0.85, -155.35),
            "violin_statue_dress": box(11.55, 0.8, -156.375, 12.45, 1.7, -155.625),
            "violin_statue_waist": box(11.75, 1.6, -156.225, 12.25, 2.4, -155.775),
            "violin_statue_shoulders": box(11.74, 2.35, -156.2, 12.26, 2.7, -155.8),
            "violin_statue_head": box(11.84, 2.46, -156.16, 12.16, 2.78, -155.84),
            "violin_statue_arm_l": box(11.655, 2.29, -156.2, 11.785, 2.71, -156.04),
            "violin_statue_violin": box(11.47, 2.485, -156.21, 11.93, 2.635, -156.09),
            "violin_statue_arm_r": box(11.97, 2.33, -156.29, 12.33, 2.47, -156.15),
            "violin_statue_bow": box(11.65, 2.51, -156.31, 12.25, 2.53, -156.25),
        }
        return {"names": list(bounds), "node_bounds": bounds}

    def test_both_statues_pass(self):
        ok, detail = V.musician_statue_signature(self._glb())
        self.assertTrue(ok, detail)
        self.assertIn("musician statues=2", detail)

    def test_deleted_violin_statue_reddens(self):
        glb = self._glb()
        del glb["node_bounds"]["violin_statue_bow"]
        ok, detail = V.musician_statue_signature(glb)
        self.assertFalse(ok)
        self.assertIn("violin statue missing", detail)

    def test_deleted_flute_statue_reddens(self):
        """Removing the flute family must also redden (count drops to 1)."""
        glb = self._glb()
        del glb["node_bounds"]["flute_base"]
        ok, detail = V.musician_statue_signature(glb)
        self.assertFalse(ok)
        self.assertIn("musician statue count=1", detail)

    def test_off_lawn_reddens(self):
        glb = self._glb()
        glb["node_bounds"]["violin_statue_base"] = box(99.35, 0.5, -156.65, 100.65, 0.85, -155.35)
        ok, detail = V.musician_statue_signature(glb)
        self.assertFalse(ok)
        self.assertIn("off the plaza lawn", detail)

    def test_ungrounded_reddens(self):
        glb = self._glb()
        glb["node_bounds"]["violin_statue_base"] = box(11.35, 1.5, -156.65, 12.65, 1.85, -155.35)
        ok, detail = V.musician_statue_signature(glb)
        self.assertFalse(ok)
        self.assertIn("not grounded", detail)


class GlassInnovationTest(unittest.TestCase):
    """Ticket real-photo-04: the minimal glass innovation building is present,
    reuses the glass curtain-wall material and carries the banner.  Deleting the
    body or swapping the material reddens here in memory without touching the
    committed scenes.
    """

    def _glb(self):
        bounds = {
            "glass_innov_base": box(28, 0.5, -150, 48, 1.3, -136),
            "glass_innov_body": box(28, 0.6, -150, 48, 15.0, -136),
            "glass_innov_cornice": box(27.7, 15.0, -150.3, 48.3, 15.7, -135.7),
            "glass_innov_mullion": box(29.89, 1.5, -150.25, 30.11, 13.0, -149.75),
            "glass_innov_transom": box(28.2, 4.95, -150.25, 47.8, 5.17, -149.75),
            "glass_innov_banner": box(29, 10.0, -150.475, 47, 12.4, -150.125),
        }
        return {
            "names": list(bounds),
            "node_bounds": bounds,
            "node_materials": {
                "glass_innov_base": {"concrete"},
                "glass_innov_body": {"glass"},
                "glass_innov_cornice": {"white"},
                "glass_innov_mullion": {"white"},
                "glass_innov_transom": {"white"},
                "glass_innov_banner": {"sign_innov_cn"},
            },
        }

    def test_glass_innovation_passes(self):
        ok, detail = V.glass_innovation_signature(self._glb())
        self.assertTrue(ok, detail)
        self.assertIn("glass innovation building", detail)

    def test_deleted_body_reddens(self):
        glb = self._glb()
        del glb["node_bounds"]["glass_innov_body"]
        ok, detail = V.glass_innovation_signature(glb)
        self.assertFalse(ok)
        self.assertIn("glass innovation building missing", detail)

    def test_wrong_body_material_reddens(self):
        glb = self._glb()
        glb["node_materials"]["glass_innov_body"] = {"concrete"}
        ok, detail = V.glass_innovation_signature(glb)
        self.assertFalse(ok)
        self.assertIn("lacks the glass curtain-wall material", detail)

    def test_banner_material_reddens(self):
        glb = self._glb()
        glb["node_materials"]["glass_innov_banner"] = {"white"}
        ok, detail = V.glass_innovation_signature(glb)
        self.assertFalse(ok)
        self.assertIn("lacks the sign_innov_cn material", detail)

    def test_off_slot_reddens(self):
        glb = self._glb()
        glb["node_bounds"]["glass_innov_base"] = box(90, 0.5, -150, 110, 1.3, -136)
        ok, detail = V.glass_innovation_signature(glb)
        self.assertFalse(ok)
        self.assertIn("off the front-lawn slot", detail)



class DormBandCountTest(unittest.TestCase):
    """Real-photo ticket 06: two red-orange bands per floor on each dorm body.

    The other four real-photo guards each carry a red/green class; this one was
    the exception, proven end-to-end only.  The in-memory GLB proves the same
    transitions -- delete a family, collapse the pair gap, push a band past the
    body top -- without touching the committed scene.
    """

    def _glb(self):
        bounds, verts = {}, {}
        for i in range(8):
            bounds[f"dorm_body_{i}"] = box(0, 0.5, -50, 40, 23.5, -10)
            # band height = 5*pitch + band_h = 18.62 m spanning the 6 slabs
            bounds[f"dorm_bands_{i}"] = box(0, 3.6, -50, 40, 3.6 + 18.62, -10)
            # upper band +0.80 m = band_h 0.62 + 0.18 m clear gap
            bounds[f"dorm_bands_b_{i}"] = box(0, 4.40, -50, 40, 4.40 + 18.62, -10)
            verts[f"dorm_body_{i}"] = 24          # one sculta box
            verts[f"dorm_bands_{i}"] = 6 * 24     # 6 slabs
            verts[f"dorm_bands_b_{i}"] = 6 * 24
        return {"names": list(bounds), "node_bounds": bounds, "node_vertices": verts}

    def test_both_band_families_pass(self):
        ok, detail = V.dorm_band_signature(self._glb())
        self.assertTrue(ok, detail)
        self.assertIn("8 bodies x 2 red-orange bands", detail)

    def test_deleted_upper_band_reddens(self):
        glb = self._glb()
        del glb["node_bounds"]["dorm_bands_b_0"]
        ok, detail = V.dorm_band_signature(glb)
        self.assertFalse(ok)
        self.assertIn("missing", detail)

    def test_pair_gap_collapse_reddens(self):
        glb = self._glb()
        glb["node_bounds"]["dorm_bands_b_0"] = box(0, 3.6, -50, 40, 3.6 + 18.62, -10)
        ok, detail = V.dorm_band_signature(glb)
        self.assertFalse(ok)
        self.assertIn("pair gap", detail)

    def test_band_outside_body_z_reddens(self):
        glb = self._glb()
        glb["node_bounds"]["dorm_bands_b_0"] = box(0, 24.0, -50, 40, 24.0 + 18.62, -10)
        ok, detail = V.dorm_band_signature(glb)
        self.assertFalse(ok)
        self.assertIn("outside body z-range", detail)


class AdminBuildingTest(unittest.TestCase):
    """P0-10: the admin office block south/south-west of teach_3.

    ADR 0007 removed the old wrong-position admin building on 2026-12-16; the
    plan correction P0-10 places it south/south-west of teach_3, E-W long axis,
    ~80x20 m.  The in-memory GLB proves the red/green transition -- missing
    body, wrong size, wrong side, wrong height -- without touching the
    committed scene.
    """

    def _glb(self, width=77.0, height=18.0, roof_top=18.8,
             mid_x=-30.0, mid_y=-10.0, depth=16.0):
        x0, x1 = mid_x - width / 2, mid_x + width / 2
        # box() = (x, height, -model_y): model y south of teach_3 is negative.
        i2_0, i2_1 = -mid_y - depth / 2, -mid_y + depth / 2
        # teach_3 measured centre (-16.068, 35.641), 60x15 m at 33 deg (approx).
        bounds = {
            "teach_3": box(-46.068, 0.5, -43.141, 13.932, 20.0, -28.141),
            "admin_body": box(x0, 0.0, i2_0, x1, height, i2_1),
            "admin_cornice": box(x0, 0.0, i2_0, x1, height + 0.4, i2_1),
            "admin_roof": box(x0, 0.0, i2_0, x1, roof_top, i2_1),
            # Photo revision: central white louver grille on the north face.
            "admin_louver": box(mid_x - 10.0, 11.85, i2_0 + 0.2,
                                mid_x + 10.0, 13.45, i2_1 - 0.2),
            # South glass entrance canopy + broad stone steps.
            "admin_canopy": box(mid_x - 8.0, 4.1, i2_1 - 0.2,
                                mid_x + 8.0, 5.9, i2_1 + 0.6),
            "admin_steps": box(mid_x - 12.0, 0.2, i2_1 - 0.6,
                               mid_x + 12.0, 0.9, i2_1 + 0.2),
        }
        return {"names": list(bounds), "node_bounds": bounds}

    def test_admin_building_passes(self):
        ok, detail = V.admin_building_signature(self._glb())
        self.assertTrue(ok, detail)
        self.assertIn("south of teach_3", detail)

    def test_missing_body_reddens(self):
        glb = self._glb()
        del glb["node_bounds"]["admin_body"]
        ok, detail = V.admin_building_signature(glb)
        self.assertFalse(ok)
        self.assertIn("missing: admin_body", detail)

    def test_too_narrow_reddens(self):
        ok, detail = V.admin_building_signature(self._glb(width=60.0))
        self.assertFalse(ok)

    def test_too_north_reddens(self):
        ok, detail = V.admin_building_signature(self._glb(mid_y=20.0))
        self.assertFalse(ok)

    def test_too_east_reddens(self):
        ok, detail = V.admin_building_signature(self._glb(mid_x=0.0))
        self.assertFalse(ok)

    def test_too_tall_reddens(self):
        ok, detail = V.admin_building_signature(self._glb(height=16.5))
        self.assertFalse(ok)

    def test_roof_too_low_reddens(self):
        ok, detail = V.admin_building_signature(self._glb(roof_top=12.0))
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
