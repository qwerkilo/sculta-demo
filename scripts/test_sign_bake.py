"""Unit tests for the isolated sign bake (real-photo revision ticket 01).

``scripts/texture-glb.py --regen-signs`` used to re-bake every committed sign
PNG, so adding one sign redid all of them.  The real-photo revision needs new
signs (the 面向 slogan and the 创业/创新 banner) without perturbing unrelated
committed bytes (ADR 0006 byte-stability).  ``bake_signs(..., only=...)`` adds
per-sign selection: unselected sign PNGs are never opened for writing.  These
tests pin that contract, so a regression that silently re-writes every sign
reddens here first.
"""
import hashlib
import importlib.util
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
SIGN_ASSETS = ROOT / "assets" / "signs"
PINNED_FONT = SCRIPTS / "fonts" / "DroidSansFallbackFull-subset.ttf"


def _load_texture_glb():
    """texture-glb.py has a hyphenated name, so import it by path."""
    spec = importlib.util.spec_from_file_location("texture_glb", SCRIPTS / "texture-glb.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TG = _load_texture_glb()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class IsolatedBakeTest(unittest.TestCase):
    """A restricted bake leaves every unselected sign PNG byte-identical."""

    @classmethod
    def setUpClass(cls):
        if not PINNED_FONT.is_file():
            raise unittest.SkipTest("pinned sign/gallery font missing")
        if not SIGN_ASSETS.is_dir():
            raise unittest.SkipTest("committed assets/signs missing")

    def _copy_committed(self, tmp: Path) -> dict:
        shutil.copytree(SIGN_ASSETS, tmp / "signs")
        return {p.name: _sha(p) for p in sorted((tmp / "signs").glob("*.png"))}

    def test_only_writes_selected_signs(self):
        tmp = ROOT / ".verify" / "sign-bake-only"
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True, exist_ok=True)
        written = TG.bake_signs(str(PINNED_FONT), tmp, only={"sign_gate_cn"})
        self.assertEqual([p.name for p in written], ["tex_sign_gate_cn.png"])
        self.assertEqual(
            sorted(p.name for p in tmp.glob("*.png")), ["tex_sign_gate_cn.png"])

    def test_unselected_signs_byte_identical(self):
        tmp = ROOT / ".verify" / "sign-bake-unchanged"
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True, exist_ok=True)
        before = self._copy_committed(tmp)
        self.assertTrue(before, "committed sign PNGs present")
        try:
            selected = "tex_sign_gate_cn.png"
            TG.bake_signs(str(PINNED_FONT), tmp / "signs", only={"sign_gate_cn"})
            for name, digest in before.items():
                if name == selected:
                    continue
                after = _sha(tmp / "signs" / name)
                self.assertEqual(
                    after, digest,
                    f"unrelated sign {name} was rewritten by an isolated bake")
        finally:
            shutil.rmtree(tmp)

    def test_default_bakes_every_sign(self):
        tmp = ROOT / ".verify" / "sign-bake-all"
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True, exist_ok=True)
        try:
            written = TG.bake_signs(str(PINNED_FONT), tmp)
            self.assertEqual(
                sorted(p.name for p in written),
                sorted(f"tex_{name}.png" for name in TG.SIGNS))
        finally:
            shutil.rmtree(tmp)

    def test_unknown_only_name_rejected(self):
        tmp = ROOT / ".verify" / "sign-bake-bad"
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True, exist_ok=True)
        try:
            with self.assertRaises(SystemExit):
                TG.bake_signs(str(PINNED_FONT), tmp, only={"sign_does_not_exist"})
            self.assertEqual(list(tmp.glob("*.png")), [])
        finally:
            shutil.rmtree(tmp)

    def test_cli_only_flag_plumbed(self):
        """The CLI parses --only and forwards it to bake_signs as only=.

        Drives main() with bake_signs stubbed so no committed sign PNG is
        written: parse_args -> set(only) -> forward is the whole contract.
        """
        captured = {}

        def fake_bake_signs(font_path, out_dir, only=None):
            captured["font"] = font_path
            captured["out_dir"] = out_dir
            captured["only"] = only
            return []

        argv = sys.argv
        original = TG.bake_signs
        TG.bake_signs = fake_bake_signs
        sys.argv = ["texture-glb.py", "--regen-signs", "--only",
                    "sign_gate_cn", "--font", str(PINNED_FONT)]
        try:
            self.assertEqual(TG.main(), 0)
        finally:
            TG.bake_signs = original
            sys.argv = argv
        self.assertEqual(captured["only"], {"sign_gate_cn"})
        self.assertEqual(captured["out_dir"], TG.SIGN_ASSETS)


if __name__ == "__main__":
    unittest.main()
