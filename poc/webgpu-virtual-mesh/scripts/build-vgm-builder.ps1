<#
.SYNOPSIS
Build upstream tools/vgm-builder (the .obj -> .vgm compiler) with MSVC.

.DESCRIPTION
Upstream's documented build is `g++ -O3 -std=c++20 -fopenmp` and this machine
has no g++/clang, so the PoC builds with the Visual Studio 2022 Build Tools
compiler instead. `-fopenmp` is replaced by nothing plus the forced-include
shim in `scripts/msvc-compat.hpp` (see the comments there for why).

Requires a local upstream checkout: run scripts/prepare-vendor.ps1 first.

    powershell -NoProfile -ExecutionPolicy Bypass -File poc/webgpu-virtual-mesh/scripts/build-vgm-builder.ps1
#>
[CmdletBinding()]
param(
    [string]$RepoRoot,
    [string]$VendorPath
)

$ErrorActionPreference = 'Stop'
# $PSScriptRoot is not populated while param defaults are bound on PowerShell 5.1.
if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path }
$poc = Join-Path $RepoRoot 'poc\webgpu-virtual-mesh'
if (-not $VendorPath) { $VendorPath = Join-Path $poc 'vendor' }

$source = Join-Path $VendorPath 'tools\vgm-builder\main.cpp'
if (-not (Test-Path $source)) { throw "Missing $source - run prepare-vendor.ps1 first" }
$shim = Join-Path $PSScriptRoot 'msvc-compat.hpp'
$exe = Join-Path $VendorPath 'tools\vgm-builder\vgm-builder.exe'

$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
if (-not (Test-Path $vswhere)) { throw 'vswhere.exe not found - install Visual Studio 2022 Build Tools with the C++ workload' }
$install = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $install) { throw 'No MSVC C++ toolset found' }
$vcvars = Join-Path $install 'VC\Auxiliary\Build\vcvars64.bat'
if (-not (Test-Path $vcvars)) { throw "Missing $vcvars" }

Write-Output "MSVC: $install"
$command = '"' + $vcvars + '" >nul && cl /nologo /O2 /std:c++20 /EHsc /utf-8 /W0 /FI"' + $shim + '" /Fe:"' + $exe + '" "' + $source + '" /link /STACK:33554432'
cmd /c $command
if ($LASTEXITCODE -ne 0) { throw "cl failed with exit $LASTEXITCODE" }
if (-not (Test-Path $exe)) { throw "Compiler reported success but $exe is missing" }
$info = Get-Item $exe
Write-Output ("Built {0} ({1:N0} bytes)" -f $exe, $info.Length)
