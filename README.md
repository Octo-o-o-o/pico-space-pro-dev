# PICO Space Pro Dev

**English** · [简体中文](README.zh-CN.md) · [MIT](LICENSE)

An independent [Agent Skill](https://agentskills.io/specification) for building and reviewing apps on **PICO Space Pro (Swan) and PICO OS 6**. It helps a coding agent choose a runtime, check which SDK a headset can run, diagnose spatial scenes and separate APK evidence from results that require a wearer.

The [entry point](SKILL.md) routes each task to a short guide. The guides are written in Simplified Chinese. You can ask in English or Chinese. The agent is instructed to respond in your language.

Use the skill when explicitly requested or when the task needs PICO expertise. Apply it only to relevant parts of mixed tasks. After each use the agent checks for reusable lessons. With supporting evidence and permission to edit, it updates the relevant guidance and verifies the change. Otherwise it leaves files alone. Read-only reviews can recommend fixes. Commits and pushes require authorization.

## Install in one project

From the root of the project you want to work on, with Git installed, run the following once in a POSIX shell.

```sh
mkdir -p .agents/skills
git clone https://github.com/Octo-o-o-o/pico-space-pro-dev.git .agents/skills/pico-space-pro-dev
```

On Windows, you can use PowerShell from the project root.

```powershell
New-Item -ItemType Directory -Force -Path ".\.agents\skills" | Out-Null
git clone https://github.com/Octo-o-o-o/pico-space-pro-dev.git ".\.agents\skills\pico-space-pro-dev"
```

The repository root is the skill directory. Keep `SKILL.md` directly inside `.agents/skills/pico-space-pro-dev/`. If the directory already exists, check its origin and local changes before updating. To share it through a parent repository, use a submodule or vendor a reviewed snapshot with its license and without the inner `.git` directory. Avoid duplicate installations.

Open the project in [Codex](https://developers.openai.com/codex/skills/). Check the skills menu or type `$pico-space-pro-dev`. Restart the session if discovery has not refreshed. Other compatible clients may use a different skills directory. No PICO account, global CLI installation, Android SDK or headset is required to read the guides.

## Register or connect an existing developer account

The PICO Store accepts individual and enterprise developers. Publishing requires an account, an approved organization and appropriate app access. Open the local [bilingual developer assistant](assets/developer.html) for initial registration, an existing account or a team invitation. Double-click the downloaded HTML file or run the macOS or Windows command below from your project root. No installation is required for the editor.

```sh
open ".agents/skills/pico-space-pro-dev/assets/developer.html"
```

```powershell
Start-Process -FilePath (Resolve-Path -LiteralPath ".\.agents\skills\pico-space-pro-dev\assets\developer.html").Path
```

Save the plain-text JSON outside Git. After qualification, import the draft, choose **Existing developer** and record the status shown in the console. **Switch organization** clears the old profile. **Reuse organization for another app** keeps the organization and contact details but clears app identifiers, scoped roles and policy links. The editor works offline. Complete sign-in, identity checks, agreements, email verification and submission on PICO. See the [developer guide](references/developer.md).

> $pico-space-pro-dev I have an individual PICO organization. Compare an existing Spatial APK with my local draft on Windows. Keep the IDs and email private and leave the console unchanged.

## Try it

> $pico-space-pro-dev My headset runs OS 6.2. The project uses Spatial SDK 6.3.4. Can I run this build? Check compatibility only. Leave the device unchanged.

The SDK is too new for that runtime. An agent should check the resolved dependencies and packaged SDK version before suggesting a separate 6.2 build. Before store submission, check for experimental APIs separately.

> $pico-space-pro-dev A GLB loads successfully but the window looks empty. Help me isolate the cause. I only have an emulator.

Expect a sequence covering the packaged asset, entity lifetime, parent transform, bounds, lighting and visibility. The model being in memory does not establish that it is visible.

> $pico-space-pro-dev Review my WebXR demo. Separate the desktop fallback, headset session, per-eye drawing, selection and wearer feedback.

## Start with an existing project

Run the optional [inventory](scripts/inspect_project.py) from your project root with Python 3.9+. It reads source hints without invoking build tools or contacting a device. Check active modules and resolved versions separately. See [migration notes](references/routes.md) for exclusions.

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/inspect_project.py" .
```

## Build the two-window example

From your project root, use the installed skill to create a **new** directory. This uses Python 3.9+, JDK 17, Gradle 8.10.2 on PATH, Android SDK Platform 35 and Build Tools, cached dependencies and `apkanalyzer`. Set `ANDROID_HOME` to your SDK. No PICO CLI, Editor or headset is needed for the build.

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" windows ./window-pair &&
  (cd window-pair && gradle --offline :app:assembleOs63Debug) &&
  python3 -B "$SKILL/scripts/inspect_apk.py" --fail-on-experimental \
    --expect-sdk 6.3.4 --expect-package org.example.windowpair --pico-os 6.3 \
    window-pair/app/build/outputs/apk/os63/debug/app-os63-debug.apk
```

With an empty cache, allow dependency resolution explicitly before omitting `--offline`. This builds the OS 6.3 flavor. Use `:app:assembleOs62Debug` for OS 6.2. The two flavors have distinct IDs and output directories. The older design library adds an experimental key, so expect strict inspection to exit 1 for OS 6.2. Add `--model ./my-model.glb` to the creation command to preview your own self-contained GLB 2 in B.

Once device testing is authorized, open A, increment its counter once, then open B and increment twice. Reopen A, close A from the main window and check that B still reads 2. See the [quickstart](references/quickstart.md) for the alternative official template and troubleshooting.

## Preview a GLB

Generate a ringed planet and two moons with [Python](scripts/make_planet.py). The model build has its own application ID so both demos can stay installed. Open B and press **Turn 30°**. Watch the rings and moons move around the planet. The twelfth step returns to 0°. To use your own GLB, skip generation and change the `--model` path.

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/make_planet.py" ./orbit.glb &&
  python3 -B "$SKILL/scripts/create_example.py" windows ./window-model --model ./orbit.glb &&
  (cd window-model && gradle --offline :app:assembleOs63Debug) &&
  python3 -B "$SKILL/scripts/inspect_apk.py" --fail-on-experimental \
    --expect-package org.example.windowpair.model --expect-sdk 6.3.4 --pico-os 6.3 \
    window-model/app/build/outputs/apk/os63/debug/app-os63-debug.apk
```

## Run on PICO Emulator

Follow the [emulator guide](references/emulator.md) to set up a named AVD, check its runtime and install a verified APK. From the project root, set the actual AVD name below. The [helper](scripts/emulator_demo.py) uses ADB and PICO CLI. It checks the installed base APK against the local SHA-256 before requesting launch. It never installs or replaces an app. With multiple online emulators, add `--transport-id "$PICO_TID"` before each subcommand.

```sh
DEMO="$PWD/.agents/skills/pico-space-pro-dev/scripts/emulator_demo.py"
AVD=SpaceLab_63
python3 -B "$DEMO" --avd "$AVD" check &&
  python3 -B "$DEMO" --avd "$AVD" launch model \
    window-model/app/build/outputs/apk/os63/debug/app-os63-debug.apk
```

For Window Pair use `launch pair` and the APK under `window-pair/`. Once the intended scene is visible, open B and capture a new PNG. Check the image and the result of each action. The helper cannot judge the visual result.

```sh
python3 -B "$DEMO" --avd "$AVD" capture ./planet.png
```

On macOS with PICO CLI 1.0.0, Emulator 6.3.1 and Spatial SDK 6.3.4, we verified independent counters, window reuse and closing, a full turn of the generated planet and spatial screenshots. The 6.2 flavor was build-tested only. Stereo comfort, tracking accuracy and headset performance still need hardware.

## Try WebXR with just Python

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" webxr ./xr-probe &&
  python3 -m http.server 18765 --bind 127.0.0.1 --directory ./xr-probe
```

Open `http://127.0.0.1:18765/` in a browser on this computer. Press Ctrl+C in the terminal to stop serving. A desktop fallback is useful even without a headset. See [Web and engines](references/web-and-engines.md) for the separate session, rendering and input checks.

## Guides

| Task | Guide |
|---|---|
| Select a stack, migrate an Android app, verify versions | [Routes and Kotlin build](references/routes.md) |
| Windows, Stage, lifecycle, coordinates, gestures | [Architecture and UX](references/architecture-and-ux.md) |
| GLB, 3DGS, ECS ownership, frame time | [Performance and resources](references/performance-and-ecs.md) |
| Tracking, permissions, anchors, SpatialML | [Capabilities and privacy](references/capabilities.md) |
| WebXR, WebSpatial, Unity, Unreal, OpenXR | [Web and engines](references/web-and-engines.md) |
| Install an emulator, check input and capture spatial screenshots | [PICO Emulator](references/emulator.md) |
| APK facts, target selection, device evidence | [Verification](references/verification.md) |
| Account registration, qualification, access, developer profiles and App ID | [Developer onboarding](references/developer.md) |
| Layered icons, Web distribution, store criteria | [PXRC preflight](references/release-and-pxrc.md) |

## Optional local APK inspection

Run from the skill directory with Python 3.9+, [Android SDK apkanalyzer](https://developer.android.com/tools/apkanalyzer) on PATH and a compatible JDK. Use `--apkanalyzer /path/to/apkanalyzer` to specify its location.

```sh
python3 -B scripts/inspect_apk.py --fail-on-experimental /path/to/app.apk
```

The [script](scripts/inspect_apk.py) reads one local APK. Its JSON includes a SHA-256 digest, version and SDK fields, launcher declarations, permission names, native library directories and selected PICO metadata. It does not install the app, contact a headset or upload the file.

Add `--developer-profile FILE` to compare the package and optional `pvr.app.id` without printing the ID. For a release candidate, `--check-release-basics` checks debug mode, this skill’s sample package names and experimental metadata. For an update, add `--current-version-code 42` with the actual live code for that channel. The new code must be higher. Verify signing and [store requirements](references/release-and-pxrc.md) separately.

| Exit | Meaning |
|---|---|
| 0 | Read successfully with no mismatch or unknown. Optional keys may be absent |
| 1 | A comparison failed, including presence of `pico.spatial.use_experimental_api` in strict mode even if set to zero |
| 2 | Check the input, command-line tools, JDK or manifest. No conclusion is available |
| 3 | No mismatch was established, but at least one requested check is unknown |

Use `--expect-package`, `--expect-sha256` and `--expect-sdk` for exact comparisons. `--pico-os 6.3` checks only the major and minor version floor of the packaged Kotlin Spatial SDK 6. Inspect each result in `checks`.

Review the actual API calls and the final signed variant. Missing metadata cannot establish store eligibility. Empty library directories do not imply a 32-bit app. Inspect split APKs as a set. Signature, ZIP alignment, runtime behavior and comfort need separate checks.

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

From the skill directory run `python3 -B -m unittest discover -s tests -v`. The offline tests need only Python. They cover installation layout, source inventory, example creation, GLB geometry, emulator targeting and simulated APK inspection. See [contribution and review cases](CONTRIBUTING.md) for manual checks. When reporting a problem, give the target versions, a minimal reproduction, expected and actual results. Redact identifiers, credentials, private builds and sensor data.

[MIT](LICENSE) covers this repository’s original content. External SDKs, samples, assets and documentation retain their own terms. This project is independent of PICO and does not include vendor binaries, a documentation mirror or a store certification.
