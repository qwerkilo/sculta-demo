"""Single source for the delivery sculta engine pin.

``rebuild.py``, ``verify.py`` and ``build-showcase.py`` all report which sculta
version produced the delivery artifacts.  The literal used to be hand-synced in
five places (two ``sculta-3d@x.y.z`` pins plus three version callouts in the
showcase template), and the 0.5.0 upgrade left the page footer reading 0.4.6
until a manual pass caught it.  One module keeps every callout in agreement with
the CLI that actually built the artifacts, and ``verify.py`` turns the callout
into a guard (``page.engine-version``).

Delivery artifacts come only from the pinned CLI.  The ``sculta`` MCP in
``opencode.json`` is a separately installed package whose GLB bytes differ, so it
must never be cited as equivalent to this pin.
"""
import os

SCULTA_VERSION = "0.5.0"
SCULTA_CLI = f"sculta-3d@{SCULTA_VERSION}"

NPX = ["cmd", "/c", "npx"] if os.name == "nt" else ["npx"]
SCULTA = [*NPX, "-y", SCULTA_CLI]
