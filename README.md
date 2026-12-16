# PICO Space Pro Dev

**English** · [简体中文](README.zh-CN.md) · [MIT](LICENSE)

An independent [Agent Skill](https://agentskills.io/specification) for building apps and games on **PICO Space Pro (Swan) and PICO OS 6**. It helps a coding agent pick a runtime, run a playable prototype, investigate spatial interactions, and check an exact build against device and store requirements. The [entry point](SKILL.md) routes tasks to 12 guides in Simplified Chinese. Ask in your preferred language.

**Want to see it first?** Open [Tidekeeper](assets/game/index.html) locally in a WebGL browser. Try missing a star, collecting six, pausing and playing again. For a native game, start with [Light Grove](assets/stage/app/src/main/java/org/example/lightgrove/Grove.kt).

Use the skill when explicitly requested or when the task needs PICO expertise. Apply it only to relevant parts of mixed tasks. After each use the agent checks for reusable lessons. With supporting evidence and permission to edit, it updates the relevant guidance and verifies the change. Otherwise it leaves files alone. Read-only reviews can recommend fixes. Commits and pushes require authorization.

## Use it in your project

From the **root of this checkout**, use one of the commands below with the path to an existing project. Only Python 3.9+ and its standard library are required.

```powershell
python -B scripts\export_skill.py --project ..\my-pico-project
```

```sh
python3 -B scripts/export_skill.py --project ../my-pico-project
```

[Local export](scripts/export_skill.py) copies the current entry point, configuration, license, guides, templates and scripts into `.agents/skills/pico-space-pro-dev/`. It stops if the destination exists. To package a snapshot, use `--zip ../pico-space-pro-dev.zip` instead of `--project`. Extract it under the skills directory used by your client, with a single `pico-space-pro-dev/SKILL.md` level.

For the remote branch, run the following from the **target project root**. It only includes pushed changes. Choose one installation method and check for local edits before updating.

```sh
git clone https://github.com/Octo-o-o-o/pico-space-pro-dev.git .agents/skills/pico-space-pro-dev
```

On Windows, you can use PowerShell from the project root.

```powershell
New-Item -ItemType Directory -Force -Path ".\.agents\skills" | Out-Null
git clone https://github.com/Octo-o-o-o/pico-space-pro-dev.git ".\.agents\skills\pico-space-pro-dev"
```

Open the target project in [Codex](https://learn.chatgpt.com/docs/build-skills) and check the skills menu. Start a new session if discovery needs to refresh. Try one of these prompts.

> $pico-space-pro-dev I want a dashboard with two windows and a rotating GLB in the second one. Inspect my project first and check that the model is visible.

> $pico-space-pro-dev Build one stationary collection game. Check hits and replay with the keyboard, then list the controller tests that require a headset.

> $pico-space-pro-dev I have OS 6.2 and my project declares SDK 6.3.4. Check the active variant, final package and experimental flag. Leave the device unchanged.

## Play your first round

Run the next commands from the **target project root**. The [environment check](scripts/doctor.py) and [source inventory](scripts/inspect_project.py) never run project code or connect to a device. The [generator](scripts/create_example.py) needs a new directory. To play again, open the existing HTML file.

```powershell
$Skill = Join-Path $PWD.Path '.agents\skills\pico-space-pro-dev'
$Scripts = Join-Path $Skill 'scripts'
python -B "$Scripts\doctor.py" web
python -B "$Scripts\inspect_project.py" .
python -B "$Scripts\create_example.py" game .\tidekeeper
if ($LASTEXITCODE -ne 0) { throw 'Game creation failed' }
Invoke-Item -LiteralPath '.\tidekeeper\index.html'
```

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/doctor.py" web &&
  python3 -B "$SKILL/scripts/inspect_project.py" . &&
  python3 -B "$SKILL/scripts/create_example.py" game ./tidekeeper
```

Open `tidekeeper/index.html`. Click, tap or use the arrow keys and Enter. Press `P` to pause. An empty click or a repeat hit on a collected star should leave the score unchanged. Immersive mode requires a secure context, a compatible WebXR device and a user action.

## Choose a starting point

| Generator argument | Example | First check |
|---|---|---|
| `windows` | [Window Pair](assets/windows/app/src/main/java/org/example/windowpair/WindowPair.kt) · two Android windows | Close A and check B keeps its counter. Add `--model ./orbit.glb` to rotate a model in B |
| `stage` | Light Grove · Kotlin Mixed Stage + SpatialView | Hit with `2` and miss with `3`. Check the score stays at 1/6. Finish, replay and exit |
| `hands` | [Hand Signal](assets/hands/app/src/main/java/org/example/handsignal/HandSignal.kt) · optional hand diagnostics | Count taps without tracking permission. Build with `:app:assembleDebug` for SDK 6.3.4 |
| `game` | Tidekeeper · WebGL and immersive VR | Compare pointer hits with controller rays |
| `webxr` | [WebXR probe](assets/webxr/index.html) | Test VR and AR separately, per-eye rendering, selection and re-entry |
| `webspatial` | [Tide Desk](assets/webspatial/app.jsx) · WebSpatial 2.0.0 | Build a focus timer. Compare browser fallback with standalone Web App behavior |

The [model generator](scripts/make_planet.py) builds a ringed planet with two moons offline. Use the [icon tool](assets/icons/index.html) to export two or three PNG layers for each native sample and [check their dimensions and alpha](scripts/inspect_icons.py).

### Build the native game

Use JDK 17, Gradle 8.10.2, Android SDK Platform 35, Build Tools 35.0.0 and [apkanalyzer](https://developer.android.com/tools/apkanalyzer). Set `ANDROID_HOME` and add the tools to PATH. If the cache is empty, allow dependency resolution before omitting `--offline`. The [Windows helper](scripts/Enter-PicoDev.ps1) selects installed tools for the current PowerShell session. See [host setup](references/hosts.md) for custom paths or manual configuration. Run one of the following examples from the project that has the skill installed.

```powershell
$Scripts = Join-Path $PWD.Path '.agents\skills\pico-space-pro-dev\scripts'
& "$Scripts\Enter-PicoDev.ps1"
python -B "$Scripts\create_example.py" stage .\light-grove
if ($LASTEXITCODE -ne 0) { throw 'Stage creation failed' }
gradle.bat -p .\light-grove --offline :app:assembleOs63Debug
if ($LASTEXITCODE -ne 0) { throw 'Stage build failed' }
$Apk = '.\light-grove\app\build\outputs\apk\os63\debug\app-os63-debug.apk'
python -B "$Scripts\inspect_apk.py" "$Apk" --expect-package org.example.lightgrove --expect-sdk 6.3.4 --pico-os 6.3 --expect-abi arm64-v8a --require-launcher --check-signature --check-alignment --check-elf-16k --fail-on-experimental
```

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" stage ./light-grove &&
  (cd light-grove && gradle --offline :app:assembleOs63Debug) &&
  python3 -B "$SKILL/scripts/inspect_apk.py" --fail-on-experimental \
    --expect-sdk 6.3.4 --expect-package org.example.lightgrove --pico-os 6.3 \
    --require-launcher --expect-abi arm64-v8a --check-signature --check-alignment --check-elf-16k \
    light-grove/app/build/outputs/apk/os63/debug/app-os63-debug.apk
```

All three native templates accept `--application-id`. In Window Pair and Light Grove the `os63` flavor uses BOM 6.3.4. The `os62` flavor uses 6.2.8 and appends `.os62`. A dependency in the latter adds the experimental key, so strict inspection returns 1. Keep this build out of store submissions. The [inspector](scripts/inspect_apk.py) supports APKs, explicit splits and device-specific AAB / APKS selections. Exit codes are 0 for success, 1 for mismatch, 2 for input or tool error, 3 for unknown. Verify signing, ABI, alignment and runtime behavior separately.

Add `--developer-profile FILE` to compare the package and optional `pvr.app.id` without printing the ID. For a release candidate, `--check-release-basics` checks debug and test-only flags, this skill’s sample package names and experimental metadata. For an update, add `--current-version-code 42` with the actual live code for that channel. The new code must be higher. Verify signing and [store requirements](references/release-and-pxrc.md) separately.

### Isolate WebXR support

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" webxr ./xr-probe &&
  python3 -m http.server 18765 --bind 127.0.0.1 --directory ./xr-probe
```

Open `http://127.0.0.1:18765/` on this computer. Stop the server with Ctrl+C. Serve only the example directory. Localhost on a headset refers to the headset itself.

## Register or connect an existing developer account

The PICO Store accepts individual and enterprise developers. Publishing requires an account, an approved organization and appropriate app access. Open the local [bilingual developer assistant](assets/developer.html) for initial registration, an existing account or a team invitation. Double-click the downloaded HTML file or run the macOS or Windows command below from your project root. No installation is required for the editor.

```sh
open ".agents/skills/pico-space-pro-dev/assets/developer.html"
```

```powershell
Start-Process -FilePath (Resolve-Path -LiteralPath ".\.agents\skills\pico-space-pro-dev\assets\developer.html").Path
```

Save the plain-text JSON outside Git. After qualification, import the draft, choose **Existing developer** and record the status shown in the console. If you select several drafts in quick succession, only the last one can load. Reset cancels any pending import.

**Switch organization** clears the old profile. **Reuse organization for another app** keeps the organization and contact details but clears app identifiers, scoped roles and policy links. The editor works offline. Complete sign-in, identity checks, agreements, email verification and submission on PICO. See the [developer guide](references/developer.md).

> $pico-space-pro-dev I have an individual PICO organization. Compare an existing Spatial APK with my local draft on Windows. Keep the IDs and email private and leave the console unchanged.

## Guides

| Task | Guide |
|---|---|
| New projects, windows, models, OS variants | [Quickstart](references/quickstart.md) |
| Windows, PowerShell, macOS, Linux, Gradle Wrapper | [Host setup](references/hosts.md) |
| Game loops, ray hits, misses, interruptions and comfort | [Games](references/games.md) |
| Migration, SDK and OS versions, dependency resolution | [Routes and Kotlin](references/routes.md) |
| Windows, Stage, lifecycle, coordinates and gestures | [Architecture and UX](references/architecture-and-ux.md) |
| GLB, 3DGS, ECS, resource ownership and frame time | [Performance](references/performance-and-ecs.md) |
| Tracking, permissions, anchors, SpatialML | [Capabilities and privacy](references/capabilities.md) |
| WebXR, WebSpatial, Unity, Unreal, OpenXR | [Web and engines](references/web-and-engines.md) |
| Selecting an AVD, installing, input and screenshots | [PICO Emulator](references/emulator.md) |
| APKs, signatures, splits, ADB and headset evidence | [Verification](references/verification.md) |
| Account registration, qualification, access, developer profiles and App ID | [Developer onboarding](references/developer.md) |
| Layered icons, store criteria and Web distribution | [PXRC preflight](references/release-and-pxrc.md) |

## What has been tested

The [validation record](tests/validation.md) covers versions, artifact digests, interactions and limits. Both flavors of Window Pair, GLB Preview and Light Grove ran on PICO Emulator 6.3.1 on macOS. Hand Signal also counted taps without tracking permission. The [emulator helper](scripts/emulator_demo.py) verifies the named target and installed single APK against the local SHA-256 before launch. It never installs or replaces an app. Browser tests exercise desktop WebGL and synthetic XR sessions. **OS 6.2 as a runtime, Space Pro hardware, the headset browser, tracked input, comfort and sustained performance still require validation.**

## Sources and related projects

The guides point to primary documentation and note conflicts. The December 2026 baseline includes Kotlin SDKs 6.2.8 and 6.3.4. Recheck current package versions and the target OS before upgrading. These projects informed specific decisions.

| Project | How it informed this skill |
|---|---|
| [PICO Intelligent Plugins](https://github.com/Pico-Developer/PICO-Intelligent-Plugins) · official | Select the platform and version before querying a specialized workflow |
| [PICO Unity SDK Skills](https://github.com/Pico-Developer/PICO-Unity-SDK-Skills) · official | Match guidance to the installed SDK and verify the requested branch exists |
| [PICO Spatial SDK Samples](https://github.com/Pico-Developer/PICO-Spatial-SDK-Samples) · official | Compare minimal examples and check their hardware requirements |
| [WebSpatial Agent Tools](https://github.com/webspatial/webspatial-agent-tools) · upstream | Distinguish a browser tab from the standalone Web App Runtime |
| [pico-spatial-skills](https://github.com/lazygunner/pico-spatial-skills) · community | Verify launch, model loading and actual visibility separately |
| [Primer Tour Skills](https://github.com/dailystudio/primer-tour-skills) · community | Check scene capabilities against the runtime and record offline and device results separately |

## Contributing and license

Run `python3 -B -m unittest discover -s tests -v` in the source checkout. The [contribution guide](CONTRIBUTING.md) covers browser tests, builds, link checks and 25 skill evaluation cases. When reporting a problem, include versions, a minimal reproduction and the first failing step. Redact accounts, device identifiers, keys, private builds and room imagery.

[MIT](LICENSE) covers original content. External SDKs, assets, documentation and samples retain their own terms. This independent project includes no vendor binaries or store certification.
