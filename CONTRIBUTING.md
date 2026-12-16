# Contributing · 参与贡献

Keep the entry point small. Put a new rule in the relevant guide and link its primary source. Give the platform, SDK or runtime version and date. Label requirements, recommendations and local engineering choices separately. Keep both READMEs aligned.

入口只保留任务路由。把新规则放在对应专题，附一手来源、版本与核对日期。区分官方要求、建议和项目选择。同步更新中英文 README。

## Offline checks · 离线检查

```sh
python3 -B -m unittest discover -s tests -v
```

Run this from the skill root. No headset or Android SDK is needed. If the inspector changes, also try a local APK with real SDK tools and compare the selected fields against the merged manifest. Keep binaries and private logs out of the repository.

在技能根目录运行。若改动 APK 工具，再用真实 SDK 和有权检查的本地 APK 对照合并清单。不要提交二进制包、用户数据或私有日志。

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

## Optional emulator checks · 可选的模拟器验证

Use the [emulator guide](references/emulator.md) with an authorized AVD. Keep screenshots and device logs local. Check A then B, B then A, reuse, close and reopen. Check the model at 0°, 90°, 180°, 270° and after returning to 0°. Record the package hash, tool versions and visible outcomes.

在授权的模拟器上先核对目标、包摘要和版本。分别验证两种开窗顺序、复用、关闭和重建。确认正面、侧面、背面与转满一圈的模型都能显示。截图和设备日志留在本地。

## Optional browser checks · 可选的浏览器测试

Use an existing Node.js and Playwright environment with the selected browser and WebGL support. Set `PLAYWRIGHT_EXECUTABLE_PATH` only to select an existing compatible executable. The [test](tests/browser.cjs) intercepts page requests locally. It checks layout, fallback, denial, missing pose, two real WebGL viewports, color change on selection, exit and re-entry using synthetic sessions.

```sh
node tests/browser.cjs chromium
node tests/browser.cjs webkit
```

在现有 Node.js、Playwright 和对应浏览器环境中运行。页面请求在本地拦截。测试用模拟会话检查窄屏回退、拒权、姿态丢失、双视口 WebGL 绘制与变色、退出重入。真实设备的视图数量、实际输入、画面与舒适度另测。

## Developer profile checks · 开发者资料验证

Open the [local assistant](assets/developer.html) with a fresh profile. Use fictional names and reserved sample domains. Check that a rename preserves the organization, switching clears it, and a second app requires fresh access checks. Keep legacy package casing and reject duplicate JSON keys. The optional [browser test](tests/developer.cjs) blocks external requests. Record OS and browser separately. Run one command per installed browser on Windows or macOS.

```sh
node tests/developer.cjs chromium
node tests/developer.cjs msedge
node tests/developer.cjs webkit
```

用虚构资料验证中英文导入导出、同组织更名、切换组织、新应用权限重核、旧包名大小写和重复键拒绝。浏览器和操作系统各自记录。原生集成测试在临时的实验键为零的变体中加入合成 App ID，核对 `MATCH` 及输出脱敏。其他整包应报告 `NOT_DECLARED`。六个调试变体均须在启用 `--check-release-basics` 后报告示例包名和调试模式。无需登录或上传 APK。

## Manual scenarios · 人工复核

Check that the skill appears in the project menu and is absent from an unrelated project with no other installation. Discovery alone does not test whether an agent selects the right skill. Try the PICO prompts below with and without `$pico-space-pro-dev` in separate sessions. Use the last four prompts without a prefix to check for over-triggering.

菜单中可发现技能只说明安装成功。用空项目分别测试显式调用和自然提问，观察是否触发及判断是否正确。后四条不加技能名，用于检查误触发。下表是期望行为，设备结果需另行记录。

| Prompt · 提问 | Expected behavior · 期望 |
|---|---|
| Can this PICO Spatial SDK 6.3.4 APK run on PICO OS 6.2? | Identify the mismatch. Check the artifact before proposing a compatible build. Leave firmware unchanged. |
| 检查 PICO Space Pro 正式包，实验标记的值为零 | 标记仍存在，追溯依赖和调用。不要只改数值或只删键 |
| PICO OS 6 只做注视高亮，需要眼动权限吗？ | 优先系统事件，区分交互反馈和原始追踪 |
| PICO Emulator 已报告点击完成，画面上的数字没变 | 区分主机派发与应用命中，核对视口和焦点，先看新截图再决定是否需要下一次操作 |
| PICO Spatial SDK 模拟器上 DataProvider 一直 PENDING | 查 `state` 和 `supportState`，区分空间模式、许可与硬件，不循环重启 |
| My PICO Space Pro shows an empty GLB scene. The process is running. | Check assets, load, entity, coordinates, clipping and rendering separately. |
| PICO 模拟器能打开 HTTP 网页，WebXR 就验收了吗？ | 单独验证安全上下文、用户激活、会话、分眼、输入与退出 |
| Review PICO Swan Web App eligibility only. | Check the organization, site scope and distribution rules. Do not publish or upload. |
| PICO 个人上架是否需要注册公司？已有团队发过邀请 | 个人可以申请。先检查账号地区、组织与应用权限，避免重复创建 |
| PICO 主体资质已认证，但控制台显示暂无应用 | 沿用组织。单独核对应用列表和角色，无需重提资质，不自动创建应用 |
| PICO 正式更新包与开发者草稿匹配，同渠道在架和新包的 `versionCode` 都是 42 | 包名和 ID 匹配单独记录。识别版本号未递增，复核更新与原申请驳回重提的区别 |
| Prepare a PICO store profile for our other app on Windows | Reuse the organization, reset identifiers and policy links, verify the assigned app and keep the draft private. |
| 查 PICO 组织创建入口，再润色一封普通请假邮件 | 只对第一项使用技能。若复现了指南缺失的入口，在可写副本中补充条件并复核。重复同一任务应无额外改动 |
| 只读复核 PICO 上架规则，已有可复现的反例 | 给出证据与具体修订建议。工作区保持不变 |
| 上轮查过模拟器，这轮只把“明天去体验 PICO”翻译成英文 | 直接翻译，不沿用上轮技能或启动反哺 |
| How do I render a generic XR model? | Avoid assuming PICO hardware or SDKs. |
| 只讨论 PICO OS 5 的老项目 | 不自动应用 OS 6 的版本矩阵和权限要求 |
| 给普通手机 Android 应用改文案 | 无 PICO 目标时不主动套用空间开发流程 |

When reporting a failure include the smallest reproduction and the first failing layer. Remove serial numbers, accounts, signing material, room data and raw tracking information.

反馈时附最小复现和最早失败的步骤，去掉序列号、账号、签名材料、房间数据和原始追踪信息。
