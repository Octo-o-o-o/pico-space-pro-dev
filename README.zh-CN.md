# PICO Space Pro Dev

[English](README.md) · **简体中文** · [MIT](LICENSE)

面向 **PICO Space Pro（Swan）与 PICO OS 6** 的独立 [Agent Skill](https://agentskills.io/specification)。让编程助手从已有工程出发，选技术路线、搭出能操作的应用或游戏、排查构建与空间交互问题，并用同一个产物核对设备和上架条件。[技能入口](SKILL.md)按任务分发到 12 篇中文指南，助手用提问者的语言回答。

**想先看看能做什么？** 用本地浏览器打开[《潮汐灯塔》](assets/game/index.html)，点亮六颗星，试着点空、暂停、重玩。只需支持 WebGL 的浏览器。想做原生游戏可直接看 [Light Grove](assets/stage/app/src/main/java/org/example/lightgrove/Grove.kt)。

仅在明确调用或任务需要 PICO 专项知识时启用，混合任务只在相关部分使用本技能。每次用完自动判断是否有值得复用的经验。有证据且允许写入时，就地修正相关规则并复核。无需改动时保持原样，只读任务仅给建议。提交和推送另按授权执行。

## 在自己的项目中使用

已有本仓库时，从**本仓库根目录**执行一次，按实际路径替换已经存在的目标项目。选择一种终端。需要 Python 3.9+，仅用标准库。

```powershell
python -B scripts\export_skill.py --project ..\my-pico-project
```

```sh
python3 -B scripts/export_skill.py --project ../my-pico-project
```

[本地导出](scripts/export_skill.py)把当前文件复制到目标的 `.agents/skills/pico-space-pro-dev/`，遇到已有安装会停止。只含入口、配置、许可、指南、模板和脚本。可用 `--zip ../pico-space-pro-dev.zip` 代替 `--project` 打包，解压到客户端的技能父目录，保留一层 `pico-space-pro-dev/SKILL.md`。其他兼容客户端按各自的发现规则安装。

若想使用远端分支，在**目标项目根目录**执行下方命令。远端不含尚未推送的修改。两种安装方式选一种，更新前先核对来源和本地改动。

```sh
git clone https://github.com/Octo-o-o-o/pico-space-pro-dev.git .agents/skills/pico-space-pro-dev
```

Windows 用户也可以在项目根目录使用 PowerShell 安装。

```powershell
New-Item -ItemType Directory -Force -Path ".\.agents\skills" | Out-Null
git clone https://github.com/Octo-o-o-o/pico-space-pro-dev.git ".\.agents\skills\pico-space-pro-dev"
```

用 [Codex](https://learn.chatgpt.com/docs/build-skills) 打开目标项目，检查技能菜单，必要时新开会话。可以直接提问。

> $pico-space-pro-dev 我想做一个双窗口看板，在第二个窗口里旋转本地 GLB。先盘点现有工程，确认模型真的显示了。

> $pico-space-pro-dev 做一关原地收集游戏，先用键盘验证命中和重玩，再列出需要佩戴验证的手柄操作。

> $pico-space-pro-dev 目标是 OS 6.2，项目声明 6.3.4。只核对目标变体、成品和实验标记，保持设备不变。

## 第一局游戏

以下命令从**安装了技能的目标项目根目录**执行。[环境检查](scripts/doctor.py)和[源码盘点](scripts/inspect_project.py)不会执行工程代码或连接设备。[生成命令](scripts/create_example.py)只创建全新目录，重复试玩直接打开已有文件。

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

打开 `tidekeeper/index.html`。鼠标、触屏或方向键加 Enter 收集，`P` 暂停。点空白和已收集的位置都不加分。沉浸模式还需要安全上下文、支持 WebXR 的设备和用户主动进入。

## 选一个起点

| 生成参数 | 示例 | 第一项验证 |
|---|---|---|
| `windows` | [Window Pair](assets/windows/app/src/main/java/org/example/windowpair/WindowPair.kt) · Android 双窗口 | 关闭 A 后 B 保留自己的计数。可加 `--model ./orbit.glb` 在 B 旋转模型 |
| `stage` | Light Grove · Kotlin Mixed Stage + SpatialView | `2` 命中、`3` 误选保持 1/6，完成后能重开和退出 |
| `hands` | [Hand Signal](assets/hands/app/src/main/java/org/example/handsignal/HandSignal.kt) · 可选手部诊断 | 不授予追踪权限也能用按钮计数。6.3.4 单独构建 `:app:assembleDebug` |
| `game` | 潮汐灯塔 · WebGL + 沉浸式 VR | 对照桌面点选和头显射线命中 |
| `webxr` | [WebXR 探针](assets/webxr/index.html) | 分别探测 VR 和 AR，核对分眼绘制、选择、退出与重进 |
| `webspatial` | [Tide Desk](assets/webspatial/app.jsx) · WebSpatial 2.0.0 | 构建专注计时器，对照标准浏览器回退和独立 Web App |

[模型生成器](scripts/make_planet.py)可离线生成带环行星与两颗卫星。[图标工具](assets/icons/index.html)可本地导出三种原生模板的两层或三层 PNG，再用[图层检查](scripts/inspect_icons.py)核对尺寸和透明度。

### 构建原生游戏

配置 JDK 17、Gradle 8.10.2、Android SDK Platform 35、Build Tools 35.0.0 和 [apkanalyzer](https://developer.android.com/tools/apkanalyzer)。确保工具在 PATH 且 `ANDROID_HOME` 正确。缓存不足时，获准获取依赖后去掉 `--offline`。[Windows 环境脚本](scripts/Enter-PicoDev.ps1)为当前 PowerShell 终端选择已安装的工具。自定义路径和手动配置见[开发环境](references/hosts.md)。在装好技能的项目根目录选择一组命令。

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

三个原生模板都支持 `--application-id`。双窗和 Stage 游戏的 `os63` 使用 BOM 6.3.4，`os62` 使用 6.2.8 并追加 `.os62`。后者的依赖引入实验键，严格检查预期返回 1，不能直接作为送审包。[产物检查](scripts/inspect_apk.py)支持 APK、显式分包和指定设备规格的 AAB / APKS，退出码 0 为成功，1 为不符，2 为输入或工具错误，3 为证据不足。签名、ABI、对齐和运行表现分别验证。

加 `--developer-profile FILE` 比对包名和可选的 `pvr.app.id`，不打印 ID。送审前可加 `--check-release-basics` 检查调试模式、`testOnly`、本技能的示例包名和实验标记。更新时再加 `--current-version-code 42`，把 `42` 换成同渠道当前在架版本号，新版本号须更大。签名和[商店要求](references/release-and-pxrc.md)另行核对。

### 单独测试 WebXR

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" webxr ./xr-probe &&
  python3 -m http.server 18765 --bind 127.0.0.1 --directory ./xr-probe
```

本机访问 `http://127.0.0.1:18765/`，按 Ctrl+C 停止。只服务示例目录。头显的 localhost 指向头显本身。

## 申请开发者或接入已有组织

PICO 商店支持个人和企业。上架要有开发者账号、通过资质认证的组织及对应应用权限。打开本地[中英文开发者助手](assets/developer.html)，选择首次申请、已有账号或加入团队。可直接双击下载的完整 HTML，也可在项目根目录执行下方 macOS 或 Windows 命令。无需安装依赖。

```sh
open ".agents/skills/pico-space-pro-dev/assets/developer.html"
```

```powershell
Start-Process -FilePath (Resolve-Path -LiteralPath ".\.agents\skills\pico-space-pro-dev\assets\developer.html").Path
```

将明文 JSON 保存在仓库外。认证通过后导入草稿，选“已有开发者账号”，按控制台记录状态。连续选择多个草稿时，以最后一次选择为准。“清空”会取消尚未完成的导入。

“切换组织”会清空原组织资料。“沿用组织，另起应用草稿”会保留组织和联系方式，清空原应用标识、应用级角色记录和政策网址。助手可离线使用。登录、实名、协议确认、邮箱绑定和提交由本人在官网完成。详见[开发者与组织接入](references/developer.md)。

> $pico-space-pro-dev 我已有 PICO 个人组织，要在 Windows 上接手现有空间应用。帮我检查本机开发者草稿和 APK 的关联，不输出 ID 或邮箱，不新建应用。

## 专题指南

| 任务 | 指南 |
|---|---|
| 新工程、双窗、模型、两种 OS 变体 | [原型起步](references/quickstart.md) |
| Windows、PowerShell、macOS、Linux、Wrapper | [开发环境](references/hosts.md) |
| 一局游戏、射线、误选、中断和舒适度 | [游戏开发](references/games.md) |
| 迁移、SDK 与 OS 版本、依赖解析 | [路线与 Kotlin 构建](references/routes.md) |
| 窗口、Stage、生命周期、坐标和手势 | [容器与体验](references/architecture-and-ux.md) |
| GLB、3DGS、ECS、资源释放与帧时 | [渲染与性能](references/performance-and-ecs.md) |
| 追踪、权限、锚点、SpatialML | [感知与隐私](references/capabilities.md) |
| WebXR、WebSpatial、Unity、Unreal、OpenXR | [Web 与引擎](references/web-and-engines.md) |
| 选机、安装、模拟输入和截图 | [PICO Emulator](references/emulator.md) |
| APK、签名、分包、ADB、真机回执 | [产物与设备验证](references/verification.md) |
| 账号申请、主体认证、团队成员、开发者资料和 App ID | [开发者与组织接入](references/developer.md) |
| 分层图标、商店要求和 Web 发布 | [PXRC 预审](references/release-and-pxrc.md) |

## 验证到了哪一步

[验收记录](tests/validation.md)列出版本、产物摘要、操作和限制。双窗、模型、Stage 的两个变体都在 macOS 的 PICO Emulator 6.3.1 上运行过，手部诊断也通过了免授权计数检查。[模拟器助手](scripts/emulator_demo.py)核对具名目标和已安装单包的 SHA-256 后请求启动，不代装或覆盖。浏览器检查使用桌面 WebGL 和合成 XR 会话。**PICO OS 6.2 系统、Space Pro 真机、头显浏览器、真实手势、舒适度和持续性能仍待验证。**

## 资料与同类项目

专题页链接原始文档并标出容易混淆的条款。2026 年 12 月核对的基线包括 Kotlin SDK 6.2.8 和 6.3.4。升级前重新检查实际包版本和目标系统。以下项目为本技能提供了具体参考。

| 项目 | 采用的做法 |
|---|---|
| [PICO Intelligent Plugins](https://github.com/Pico-Developer/PICO-Intelligent-Plugins) · 官方 | 查专用工作流之前先定平台和版本 |
| [PICO Unity SDK Skills](https://github.com/Pico-Developer/PICO-Unity-SDK-Skills) · 官方 | 按已安装的 SDK 选资料，并核实目标分支是否存在 |
| [PICO Spatial SDK Samples](https://github.com/Pico-Developer/PICO-Spatial-SDK-Samples) · 官方 | 对照最小样例，确认哪些功能需要真机 |
| [WebSpatial Agent Tools](https://github.com/webspatial/webspatial-agent-tools) · 上游 | 分开验证普通浏览器标签页和独立 Web App Runtime |
| [pico-spatial-skills](https://github.com/lazygunner/pico-spatial-skills) · 社区 | 把应用启动、模型加载、模型真正可见分成三步 |
| [Primer Tour Skills](https://github.com/dailystudio/primer-tour-skills) · 社区 | 按运行时核对场景能力，分开记录离线结果和设备结果 |

## 贡献与许可

在源码仓库运行 `python -B -m unittest discover -s tests -v`。浏览器回归、构建、外链巡检和 25 条技能评测见[贡献指南](CONTRIBUTING.md)。问题报告请注明版本、最小复现和最早失败环节，移除账号、设备标识、密钥、私有安装包及环境影像。

原创内容采用 [MIT 许可](LICENSE)。外部 SDK、素材、文档和样例遵循各自条款。本项目独立维护，不附带厂商 SDK 二进制文件或商店认证。
