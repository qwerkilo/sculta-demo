# Pinned gallery font (development/build-time only)

`scripts/prepare-images.py` draws the Chinese captions in
`assets/gallery/teach.webp` with the tracked fixture
`DroidSansFallbackFull-subset.ttf` (14,596 bytes). The font is only read while
generating gallery images; the delivered single-file page embeds the resulting
WebP and never loads the font at runtime. Explicit `--font PATH` or
`SHOWCASE_FONT` overrides are still supported for local experiments, but the
canonical gallery bytes and drift check use the pinned fixture by default.

## Source and license

- Upstream: Droid Sans Fallback (`DroidSansFallbackFull.ttf`, Version 1.00c),
  Ascender Corporation / Steve Matteson, digitized data copyright Google
  Corporation 2006. Source: AOSP `frameworks/base/data/fonts/` and the Debian
  `fonts-droid-fallback` package version `1:6.0.1r16-1.1` (source package
  `fonts-android`).
- Full source font: 4,033,420 bytes, SHA-256
  `acb6440a713d880a13a21b468ba7cd43f5a2b2934972e51be791c880730777b8`.
- License: Apache License 2.0 (declared in the font name table IDs 13/14;
  copyright "Copyright © 2006, 2007, 2008, 2009, 2010 Google Corp."). The full
  license text is in `LICENSE-Apache-2.0.txt`.
- Subset: 75 glyphs covering the exact caption lines in `glyphs.txt`; subset
  SHA-256
  `d0e2f6b4c9bd27a4ee263f9655862ffc33a37f458125a3e154f23cbb2bf1586b`.
  The subset keeps the original outlines/metrics/hinting and renders
  byte-identically to the full Droid font (verified on Windows with Pillow
  12.2.0 and 12.3.0; CI pins Pillow 12.3.0).

## Regeneration

Dev-only tooling: requires `fonttools==4.63.0` and the full upstream
`DroidSansFallbackFull.ttf` (not tracked). From the repository root:

```sh
python -m fontTools.subset /path/to/DroidSansFallbackFull.ttf \
  --text-file=scripts/fonts/glyphs.txt \
  --output-file=scripts/fonts/DroidSansFallbackFull-subset.ttf \
  --name-IDs='*' --name-languages='*' --name-legacy \
  --layout-features='*' --recommended-glyphs --notdef-outline
```

The command is deterministic (same SHA-256 on rerun). If caption text in
`scripts/prepare-images.py` changes, update `glyphs.txt` to the exact caption
lines, regenerate the subset, then run `python3 scripts/rebuild.py` to refresh
`assets/gallery/*.webp`, `gzwpc-showcase.html` and `index.html`.
