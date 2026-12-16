#Requires -Version 5.1
<#
.SYNOPSIS
Select the PICO examples' Windows tools for this PowerShell session only.
.DESCRIPTION
This script never downloads or executes a tool. Review the directories first.
Explicit parameters take precedence over the local PicoDev layout and existing
JAVA_HOME, GRADLE_HOME and ANDROID_HOME. Close this shell to discard the changes.
#>
[CmdletBinding()]
param(
    [string]$JavaHome,
    [string]$GradleHome,
    [string]$AndroidHome,
    [string]$GradleUserHome
)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Use a Windows PowerShell terminal.' }
$root = Join-Path $env:LOCALAPPDATA 'Programs\PicoDev'
if (-not $JavaHome) {
    $JavaHome = $env:JAVA_HOME
    if (Test-Path -LiteralPath $root -PathType Container) {
        $candidates = @(Get-ChildItem -LiteralPath $root -Directory -Filter 'jdk-17*')
        if ($candidates.Count -gt 1) { throw 'Multiple PicoDev JDKs found. Pass -JavaHome.' }
        if ($candidates.Count -eq 1) { $JavaHome = $candidates[0].FullName }
    }
}
if (-not $GradleHome) {
    $GradleHome = Join-Path $root 'gradle-8.10.2'
    if (-not (Test-Path -LiteralPath $GradleHome -PathType Container)) { $GradleHome = $env:GRADLE_HOME }
}
if (-not $AndroidHome) {
    $AndroidHome = $env:ANDROID_HOME
    if (-not $AndroidHome) { $AndroidHome = Join-Path $env:LOCALAPPDATA 'Android\Sdk' }
}
if (-not $GradleUserHome -and (Test-Path -LiteralPath "$root\gradle-home" -PathType Container)) {
    $GradleUserHome = Join-Path $root 'gradle-home'
}

function Resolve-PicoToolDirectory([string]$Directory, [string]$Parameter, [string[]]$Files) {
    if (-not $Directory -or $Directory.Contains(';') -or
        -not (Test-Path -LiteralPath $Directory -PathType Container)) {
        throw "Missing or invalid directory. Pass -$Parameter."
    }
    $folder = (Get-Item -LiteralPath $Directory).FullName
    if (-not $folder -or $folder.Contains(';')) { throw "Invalid -$Parameter." }
    foreach ($file in $Files) {
        if (-not (Test-Path -LiteralPath (Join-Path $folder $file) -PathType Leaf)) {
            throw "Missing $file. Check -$Parameter."
        }
    }
    return $folder
}

# Validate every directory before modifying the inherited environment.
$JavaHome = Resolve-PicoToolDirectory $JavaHome JavaHome @('bin\java.exe', 'bin\javac.exe', 'release')
if (-not (Select-String -LiteralPath "$JavaHome\release" -Pattern '^JAVA_VERSION="17[."]' -Quiet)) {
    throw 'The examples use JDK 17. Pass -JavaHome.'
}
$GradleHome = Resolve-PicoToolDirectory $GradleHome GradleHome @('bin\gradle.bat', 'lib\gradle-launcher-8.10.2.jar')
$AndroidHome = Resolve-PicoToolDirectory $AndroidHome AndroidHome @(
    'platforms\android-35\android.jar', 'build-tools\35.0.0\aapt2.exe', 'build-tools\35.0.0\apksigner.bat',
    'build-tools\35.0.0\zipalign.exe', 'cmdline-tools\latest\bin\apkanalyzer.bat', 'platform-tools\adb.exe'
)
if ($GradleUserHome) {
    $GradleUserHome = Resolve-PicoToolDirectory $GradleUserHome GradleUserHome @()
}
$paths = @("$JavaHome\bin", "$GradleHome\bin", "$AndroidHome\cmdline-tools\latest\bin",
           "$AndroidHome\build-tools\35.0.0", "$AndroidHome\platform-tools")
# Optional tools in the same installation. Do not change an Android project's ndkVersion.
$cli = Join-Path $root 'pico-cli\node_modules\.bin'
$cmake = Join-Path $AndroidHome 'cmake\3.31.6\bin'
$ndk = Join-Path $AndroidHome 'ndk\30.0.16248370'
$bundle = Join-Path $root 'bundletool-all-1.18.3.jar'
if (Test-Path -LiteralPath "$cli\pico-cli.cmd" -PathType Leaf) { $paths += $cli }
if (Test-Path -LiteralPath "$cmake\cmake.exe" -PathType Leaf) { $paths += $cmake }
$rest = @($env:Path -split ';' | Where-Object { $paths -notcontains $_ })
if (Test-Path -LiteralPath "$ndk\build\cmake\android.toolchain.cmake" -PathType Leaf) { $env:PICO_NDK_ROOT = $ndk }
if (Test-Path -LiteralPath $bundle -PathType Leaf) { $env:PICO_BUNDLETOOL_JAR = $bundle }
$env:JAVA_HOME = $JavaHome
$env:GRADLE_HOME = $GradleHome
$env:ANDROID_HOME = $AndroidHome
if ($env:ANDROID_SDK_ROOT) { $env:ANDROID_SDK_ROOT = $AndroidHome }
if ($GradleUserHome) { $env:GRADLE_USER_HOME = $GradleUserHome }
$env:Path = ($paths + $rest) -join ';'
Write-Host 'PICO tools selected for this terminal. Verify with gradle.bat --version and doctor.py android.'
