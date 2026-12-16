# Contributing · 参与贡献

Keep the entry point small. Put a new rule in the relevant guide and link its primary source. Give the platform, SDK or runtime version and date. Label requirements, recommendations and local engineering choices separately. Keep both READMEs aligned.

入口只保留任务路由。把新规则放在对应专题，附一手来源、版本与核对日期。区分官方要求、建议和项目选择。同步更新中英文 README。

## Offline checks · 离线检查

```sh
python3 -B -m unittest discover -s tests -v
```

Run this from the skill root. No headset or Android SDK is needed. If the inspector changes, also try a local APK with real SDK tools and compare the selected fields against the merged manifest. Keep binaries and private logs out of the repository.

在技能根目录运行。若改动 APK 工具，再用真实 SDK 和有权检查的本地 APK 对照合并清单。不要提交二进制包、用户数据或私有日志。

The [workflow](.github/workflows/verify.yml) runs offline checks on Windows, Linux and macOS on pushes and pull requests. Separate jobs exercise Chromium and WebKit. The Android build and online source checks require explicit workflow dispatch inputs. Use the same commands locally before relying on CI.

[验收记录](tests/validation.md)仅描述具体版本的本地证据。提交新模板时同步更新生成清单、[导出清单](scripts/export_skill.py)、技能入口、两份 README、专题页和测试。安装副本不含源码仓库的 tests 目录。Windows 可用 `python` 或 `py -3`，见[环境说明](references/hosts.md)。

## Optional Android integration · 可选的原生集成测试

[Build three debug APKs](tests/integration_windows.py) in a temporary directory. Install the dependencies described in the [quickstart](references/quickstart.md) beforehand. The test uses offline Gradle resolution by default. It leaves the Android SDK unchanged and never invokes ADB.

```sh
python3 -B tests/integration_windows.py
```

可用 `--gradle` 和 `--apkanalyzer` 指向对应程序。已有缓存时默认离线。只有允许 Gradle 获取依赖时才加 `--online`。测试会在临时目录生成调试包，并核对启动入口、SDK、ABI、摘要和实验标记。临时输出在测试后清理。Gradle 可能更新本地缓存。

| SDK | Manifest case · 清单场景 | Strict exit · 严格退出码 |
|---|---|---|
| 6.3.4 | Absent · 无实验键 | 0 |
| 6.2.8 | Library adds 1 · 依赖带入 | 1 |
| 6.3.4 | Debug overlay sets 0 · 调试清单叠加 | 1 |
| Either | Missing tool · 缺工具 | 2 |

The test builds os63, os62 and os63 with a debug overlay. It verifies Gradle output metadata, checks that the other APK survives a flavor switch and tests a deliberately wrong SDK for both flavors. Add `--model ./my-model.glb` to check that each APK contains the uncompressed input bytes. The inspector's exit 3 for unresolved comparisons is exercised with synthetic manifests in the offline tests.

测试交替构建两个变体，核对 Gradle 产物信息、另一包的摘要不变和故意填错 SDK 时的判断。可加 `--model ./my-model.glb` 检查模型字节和压缩方式。比对条件未知时的退出码 3 由离线测试的合成清单覆盖。

To exercise the second application ID, generate a new model outside the skill. The two runs check that only the model variant packages a GLB.

两套测试分别覆盖无模型与带模型的独立应用 ID。用下列命令在技能目录外生成新的测试模型。

```sh
python3 -B scripts/make_planet.py ../orbit.glb &&
  python3 -B tests/integration_windows.py --model ../orbit.glb
```

For the full integration suite, run the two builds above for Window Pair and GLB Preview with `--build-tools`, then run both commands below. Window Pair, GLB Preview and Light Grove build three APKs each. Hand Signal builds one SDK 6.3.4 APK and verifies the permissions in its merged manifest. The test name refers to the original two-window sample and runs on any supported build host.

```sh
python3 -B tests/integration_windows.py --stage --application-id dev.example.grove --build-tools
python3 -B tests/integration_windows.py --hands --build-tools
```

`--build-tools` 还要求 PATH 中有 `apksigner` 和 `zipalign`，逐包检查签名、ZIP 对齐和 64 位 ELF 加载段的 16 KiB 对齐。发布版另按[产物指南](references/verification.md)核实证书和禁止调试。不要把临时调试密钥用于正式包。

有 Kotlin/JVM 编译器时还可独立测试 [Hand Signal](references/capabilities.md) 的[就绪位和中断](tests/HandSignalCheck.kt)。在源码仓库用以下命令，选择一个全新的 JAR 文件名。它不会启动 SDK 或接触设备。

```sh
kotlinc assets/hands/app/src/main/java/org/example/handsignal/Signal.kt tests/HandSignalCheck.kt -include-runtime -d ../hand-signal-check.jar &&
  java -jar ../hand-signal-check.jar
```

### Native C++ · 可选的 NDK 检查

[Cross-compile a small C++ library](tests/integration_ndk.py) with Android NDK r30, CMake and Ninja. Compare the inspector's result with the NDK's own `llvm-readelf`. This checks host tooling and library layout only. It does not run the code or require PICO services.

```sh
python3 -B tests/integration_ndk.py --ndk "$ANDROID_HOME/ndk/30.0.16248370"
```

从本仓库根目录使用已安装工具的 Windows 示例。激活脚本只改本终端的环境。按实际路径指定 NDK。

```powershell
& ".\scripts\Enter-PicoDev.ps1"
python -B tests/integration_ndk.py --ndk "$env:PICO_NDK_ROOT"
```

## Optional emulator checks · 可选的模拟器验证

Use the [emulator guide](references/emulator.md) with an authorized AVD. Keep screenshots and device logs local. Check A then B, B then A, reuse, close and reopen. Check the model at 0°, 90°, 180°, 270° and after returning to 0°. Record the package hash, tool versions and visible outcomes.

在授权的模拟器上先核对目标、包摘要和版本。分别验证两种开窗顺序、复用、关闭和重建。确认正面、侧面、背面与转满一圈的模型都能显示。截图和设备日志留在本地。

Stage 回放见[游戏指南](references/games.md)。分别测试键盘路径、实际碰撞体、进出、误选、重玩、暂停恢复与视高遮挡。没有实际设备输入时保留待验项。

## Browser checks · 浏览器回归

The [game rules](tests/game-logic.cjs) run with Node alone. For full browser coverage use Node 24, npm, the lockfile in `tests` and compatible browsers with WebGL. Run the install steps only when dependency downloads are allowed. The npm test runs the rules again, plus the [probe](tests/browser.cjs), [game](tests/game.cjs) [icon exporter](tests/icons.cjs) and [developer assistant](tests/developer.cjs) in Chromium and WebKit.

```sh
node tests/game-logic.cjs
npm ci --prefix tests --ignore-scripts --no-audit --no-fund
node tests/node_modules/playwright/cli.js install chromium webkit
npm --prefix tests test
python3 -B tests/integration_webspatial.py
```

[WebSpatial 集成](tests/integration_webspatial.py)在临时目录离线安装模板的锁定依赖，构建并检查 PWA 图标、平面回退、倒计时和恢复。缺缓存且获准下载时加 `--online`。已有兼容浏览器时可单独运行 `node tests/game.cjs chromium` 或 `python3 -B tests/integration_webspatial.py --engine webkit`。`PLAYWRIGHT_EXECUTABLE_PATH` 仅设置给对应引擎，勿把 Chromium 路径传给 WebKit。WebGL 使用真实绘图上下文，XR 会话为本地模拟。头显上的输入、深度和舒适度单独验证。

## Developer profile checks · 开发者资料验证

Open the [local assistant](assets/developer.html) with a fresh profile. Use fictional names and reserved sample domains. Check that a rename preserves the organization, switching clears it, and a second app requires fresh access checks. Keep legacy package casing and reject duplicate JSON keys. The optional [browser test](tests/developer.cjs) blocks external requests. Record OS and browser separately. Run one command per installed browser on Windows or macOS.

```sh
node tests/developer.cjs chromium
node tests/developer.cjs msedge
node tests/developer.cjs webkit
```

用虚构资料验证中英文导入导出、同组织更名、切换组织、新应用权限重核、旧包名大小写和重复键拒绝。浏览器和操作系统各自记录。原生集成测试在临时的实验键为零的变体中加入合成 App ID，核对 `MATCH` 及输出脱敏。其他整包应报告 `NOT_DECLARED`。启用 `--check-release-basics` 后，调试包须报告调试模式。所有原生模板的默认包名都应被拦截，独立的自定义包名应通过该项。无需登录或上传 APK。

## Sources · 来源巡检

```sh
python3 -B tests/check_sources.py
python3 -B tests/check_sources.py --online --versions-only
python3 -B tests/check_sources.py --online
```

[Source checks](tests/check_sources.py) inventory the HTTPS links in the root and guide Markdown offline. The last two commands make public GET requests. Check the host allowlist before adding sources. A reachable page can still contain outdated advice.

离线模式列出 `NOT_RUN`。联网时比较 Spatial BOM、PICO CLI、WebSpatial React SDK 三个基线，检查链接可达性。404 / 410 或版本漂移返回 1，输入错误返回 2，无法核实时返回 3。升级需核对官方文档、依赖解析和成品，不能只改版本字符串。手动触发 CI 的 `links` 选项可重跑完整巡检。

## Skill evaluation · 技能评测

Use the [25 cases](tests/skill-cases.json) in fresh sessions. Keep expected behavior out of model inputs. First check discovery in one project and absence in an unrelated project without a global installation. Run natural prompts including negative controls, then rerun only positive prompts with an explicit `$pico-space-pro-dev` prefix. Observe actual activation separately from answer quality.

```sh
python3 -B tests/eval_skill.py prompts
python3 -B tests/eval_skill.py prompts --explicit
python3 -B tests/eval_skill.py rubric
python3 -B tests/eval_skill.py score ../observations.json
python3 -B tests/eval_skill.py score ../explicit.json --explicit
```

[评分器](tests/eval_skill.py)使用本地 JSON 数组。客户端明确记录技能选中时填 `true`，明确未选中时填 `false`，无证据填 `null`。独立评审按 rubric 的每个键给出布尔值或 `null`。下例只包含一个观测，其余场景会列为 `NOT_RUN`。

```json
[{"id":"a01","activated":true,"checks":{"floor":true,"artifact":true,"scope":true}}]
```

`score` 和 `run` 可加 `--trigger-only`，只统计触发，不代表行为合格。退出 0 表示本轮所需证据齐备且通过，1 为发现错误，2 为输入或适配器异常，3 为尚有未知或未运行。同一场景只能有一条观测，JSON 对象内的重复键也会导致输入错误。没有真实观测时不能用关键词或示例答案代替。

For a trusted local client adapter, run `python3 -B tests/eval_skill.py run ../observer.py`. Each invocation receives one UTF-8 JSON object containing `id` and `prompt` on stdin. It returns one observation object with the same ID on stdout. Use an isolated session per case. Supply no rubric to the responding agent. The scorer itself makes no model requests. Review any adapter's permissions, side effects, data handling and costs separately.

反馈问题附最小复现、预期、实际和最早失败步骤。去掉序列号、账号、签名材料、房间数据、原始追踪信息和私有对话。
