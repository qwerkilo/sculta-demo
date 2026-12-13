#!/usr/bin/env python3
"""Assemble the single-file, offline campus showcase page."""
from pathlib import Path
import base64
import datetime

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "scripts" / "showcase-template.html"
OUT = ROOT / "gzwpc-showcase.html"
VIEWER = ROOT / "assets" / "campus-viewer.bundle.js"
GLB = ROOT / "gzwpc.glb"
GALLERY = ROOT / "assets" / "gallery"


def data_uri(path: Path, mime: str) -> str:
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{payload}"


html = TEMPLATE.read_text(encoding="utf-8")
viewer_js = VIEWER.read_text(encoding="utf-8").replace("</script", "<\\/script")

html = html.replace("__VIEWER_BUNDLE__", viewer_js)
html = html.replace("__GLB_BASE64__", base64.b64encode(GLB.read_bytes()).decode("ascii"))
html = html.replace("__IMG_OVERVIEW__", data_uri(GALLERY / "overview.webp", "image/webp"))
html = html.replace("__IMG_TOP__", data_uri(GALLERY / "top.webp", "image/webp"))
html = html.replace("__IMG_GATE__", data_uri(GALLERY / "gate.webp", "image/webp"))
html = html.replace("__IMG_LIBRARY__", data_uri(GALLERY / "library.webp", "image/webp"))
html = html.replace("__PART_COUNT__", "128")
html = html.replace("__INST_COUNT__", "180")
html = html.replace("__GLB_KB__", str(round(GLB.stat().st_size / 1024)))
html = html.replace("__DATE__", datetime.date.today().isoformat())

OUT.write_text(html, encoding="utf-8")
print(f"{OUT.name}: {OUT.stat().st_size / 1024 / 1024:.2f} MB")
