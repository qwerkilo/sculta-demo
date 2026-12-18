<#
.SYNOPSIS
Prepare a local checkout of ericflo/webgpu-virtual-mesh for the campus PoC.

.DESCRIPTION
The PoC never vendors upstream source into this repo. This script clones the
upstream engine into a gitignored `vendor/` directory, drops our campus scene
definition in, and applies two anchored edits so the upstream demo builds a
static pack that contains exactly one world: `campus`.

Every edit asserts its anchor first and fails loudly, so an upstream change
cannot silently produce a pack that is missing the campus.

Run from anywhere:

    powershell -NoProfile -ExecutionPolicy Bypass -File poc/webgpu-virtual-mesh/scripts/prepare-vendor.ps1

Then follow README.md: npm ci, npm run pack:static, npm run serve.
#>
[CmdletBinding()]
param(
    [string]$RepoRoot,
    [string]$VendorPath,
    [string]$Ref = 'main',
    [switch]$SkipClone
)

$ErrorActionPreference = 'Stop'
# $PSScriptRoot is not populated while param defaults are bound on PowerShell 5.1.
if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path }
$poc = Join-Path $RepoRoot 'poc\webgpu-virtual-mesh'
if (-not $VendorPath) { $VendorPath = Join-Path $poc 'vendor' }

if (-not (Test-Path (Join-Path $poc 'viewer\campus-scene.ts'))) {
    throw "PoC sources not found under $poc"
}

function Set-Anchored {
    param([string]$Path, [string]$Anchor, [string]$Insertion, [string]$Label, [string]$Marker)
    $text = Get-Content -Path $Path -Raw -Encoding UTF8
    $marker = if ($Marker) { $Marker } else { $Insertion }
    if ($text.Contains($marker)) {
        Write-Output "  [skip] $Label already applied"
        return
    }
    if (-not $text.Contains($Anchor)) {
        throw "Anchor for '$Label' not found in $Path - upstream layout changed, review the patch"
    }
    # Insert with the file's own newline convention (upstream checkouts are LF).
    $eol = if ($text.Contains("`r`n")) { "`r`n" } else { "`n" }
    $text = $text.Replace($Anchor, $Anchor + $eol + $Insertion)
    Set-Content -Path $Path -Value $text -Encoding UTF8 -NoNewline
    Write-Output "  [edit] $Label"
}

function Set-Replaced {
    param([string]$Path, [string]$Anchor, [string]$Replacement, [string]$Label, [string]$Marker)
    $text = Get-Content -Path $Path -Raw -Encoding UTF8
    $marker = if ($Marker) { $Marker } else { $Replacement }
    if ($text.Contains($marker)) {
        Write-Output "  [skip] $Label already applied"
        return
    }
    if (-not $text.Contains($Anchor)) {
        throw "Anchor for '$Label' not found in $Path - upstream layout changed, review the patch"
    }
    $text = $text.Replace($Anchor, $Replacement)
    Set-Content -Path $Path -Value $text -Encoding UTF8 -NoNewline
    Write-Output "  [edit] $Label"
}

if (-not (Test-Path (Join-Path $VendorPath '.git')) -and -not (Test-Path (Join-Path $VendorPath 'package.json'))) {
    if ($SkipClone) { throw "$VendorPath is empty and -SkipClone was passed" }
    Write-Output "Cloning https://github.com/ericflo/webgpu-virtual-mesh.git ($Ref) -> $VendorPath"
    git clone --depth 1 --branch $Ref https://github.com/ericflo/webgpu-virtual-mesh.git $VendorPath
    if ($LASTEXITCODE -ne 0) { throw "git clone failed with exit $LASTEXITCODE" }
} else {
    Write-Output "Using existing checkout at $VendorPath"
}

$upstream = git -C $VendorPath rev-parse HEAD
Write-Output "Upstream HEAD: $upstream"

# 1. Our scene definition becomes the PoC's only world.
$sceneDst = Join-Path $VendorPath 'src\world\campus-scene.ts'
Copy-Item (Join-Path $poc 'viewer\campus-scene.ts') $sceneDst -Force
Write-Output "  [copy] src/world/campus-scene.ts"

# 2. Register the world with the demo (import + world id set + scene factory).
$mainTs = Join-Path $VendorPath 'src\demo\main.ts'
Set-Anchored -Path $mainTs -Label 'demo import' `
    -Anchor "import { buildRimefrostFjordScene } from '../world/fjord-scene.ts';" `
    -Insertion "import { buildCampusScene } from '../world/campus-scene.ts';" `
    -Marker "from '../world/campus-scene.ts'"
Set-Anchored -Path $mainTs -Label 'demo world id' `
    -Anchor "  'amberwood_forest'," `
    -Insertion "  'campus'," `
    -Marker "  'campus',"
Set-Anchored -Path $mainTs -Label 'demo scene factory' `
    -Anchor "renderer.registerSceneFactory('amberwood_forest', buildAmberwoodScene);" `
    -Insertion "renderer.registerSceneFactory('campus', buildCampusScene);" `
    -Marker "registerSceneFactory('campus'"

# 3. Pack only the campus world (the upstream worlds need fetched photogrammetry
#    assets that are not part of this PoC, and their .vgm files do not exist).
$packJs = Join-Path $VendorPath 'tools\pack-static.mjs'
$packText = Get-Content -Path $packJs -Raw -Encoding UTF8
$worldDefsPattern = "(?s)const worldDefs = \[\r?\n.*?\r?\n  \];"
$worldDefsReplacement = "const worldDefs = [`n    ['campus', 'campus-scene.ts'],`n  ];"
if ($packText -notmatch $worldDefsPattern) {
    throw "worldDefs block not found in $packJs - upstream layout changed, review the patch"
}
if ($packText -notmatch "\['campus', 'campus-scene\.ts'\]") {
    $packText = [regex]::Replace($packText, $worldDefsPattern, $worldDefsReplacement)
    Write-Output "  [edit] pack-static worldDefs -> campus only"
} else {
    Write-Output "  [skip] pack-static worldDefs already campus only"
}
$packText = $packText.Replace("const studioIds = new Set(['basalt_citadel', 'obsidian_reliquary']);", "const studioIds = new Set();")
Set-Content -Path $packJs -Value $packText -Encoding UTF8 -NoNewline
Write-Output "  [edit] pack-static studio assets disabled"

# 4. Stage the build inputs: the converted .vgm and the flat PBR maps.
$assetsDir = Join-Path $VendorPath 'assets'
New-Item -ItemType Directory -Force -Path $assetsDir | Out-Null
$vgm = Join-Path $poc 'assets\campus.vgm'
if (Test-Path $vgm) {
    Copy-Item $vgm (Join-Path $assetsDir 'campus.vgm') -Force
    Write-Output "  [copy] assets/campus.vgm"
} else {
    Write-Warning "assets/campus.vgm is missing - run scripts/build-vgm-builder.ps1 and the vgm-builder first"
}
python (Join-Path $poc 'scripts\make-textures.py') --out $assetsDir
if ($LASTEXITCODE -ne 0) { throw "make-textures.py failed with exit $LASTEXITCODE" }

# 5. Upstream's texture packer shells out to the libavif CLI (`avifenc`), which
#    this toolchain does not ship (and Windows cannot exec a .cmd from Python's
#    CreateProcess). Ship the pillow-avif shim next to the packer and point the
#    packer at it, so `npm run pack:static` needs no libavif install.
$shimSrc = Join-Path $poc 'scripts\avifenc-shim.py'
$shimDst = Join-Path $VendorPath 'tools\avifenc_shim.py'
Copy-Item $shimSrc $shimDst -Force
Write-Output "  [copy] tools/avifenc_shim.py"

$compressPy = Join-Path $VendorPath 'tools\compress-textures.py'
Set-Anchored -Path $compressPy -Label 'compress-textures import sys' `
    -Anchor 'import subprocess' `
    -Insertion 'import sys' `
    -Marker 'import sys'
Set-Replaced -Path $compressPy -Label 'compress-textures avifenc -> shim' `
    -Anchor "                `"avifenc`"," `
    -Replacement ("                sys.executable,`n" + "                os.path.join(os.path.dirname(os.path.abspath(__file__)), `"avifenc_shim.py`"),") `
    -Marker 'avifenc_shim.py'

Write-Output ''
Write-Output "Vendor ready: $VendorPath"
Write-Output 'Next (from the vendor directory):'
Write-Output '  npm ci ; npm run pack:static ; npm run serve   (see poc/webgpu-virtual-mesh/README.md)'
