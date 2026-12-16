# PICO Space Pro Dev

[English](README.md) · **简体中文** · [MIT 许可证](LICENSE)

面向 **PICO Space Pro（Swan）和 PICO OS 6** 的独立开发技能，遵循 [Agent Skills 规范](https://agentskills.io/specification)。它帮助编程助手选技术路线、核对 SDK 与头显兼容性、定位空间场景问题，并说明哪些结论来自 APK，哪些需要佩戴验证。

[技能入口](SKILL.md)按任务选择专题。参考页使用简体中文，支持中英文提问，助手按提问语言回答。

仅在明确调用或任务需要 PICO 专项知识时启用，混合任务只在相关部分使用本技能。每次用完自动判断是否有值得复用的经验。有证据且允许写入时，就地修正相关规则并复核。无需改动时保持原样，只读任务仅给建议。提交和推送另按授权执行。

## 安装到一个项目

在目标项目根目录，用已安装 Git 的 POSIX 终端执行一次。

```sh
mkdir -p .agents/skills
git clone https://github.com/Octo-o-o-o/pico-space-pro-dev.git .agents/skills/pico-space-pro-dev
```

Windows 用户也可以在项目根目录使用 PowerShell 安装。

```powershell
New-Item -ItemType Directory -Force -Path ".\.agents\skills" | Out-Null
git clone https://github.com/Octo-o-o-o/pico-space-pro-dev.git ".\.agents\skills\pico-space-pro-dev"
```

仓库根目录就是技能目录，安装后应直接看到 `.agents/skills/pico-space-pro-dev/SKILL.md`。目录已存在时先核对来源和未提交修改。若要纳入父仓库，可选 Git 子模块，或复制带许可证的已审查版本，复制时去掉内层 `.git`。同一项目避免重复安装。

在 [Codex](https://developers.openai.com/codex/skills/) 中打开项目，查看技能菜单或输入 `$pico-space-pro-dev`。未刷新时重开会话。其他兼容客户端按各自的技能目录放置。查阅指南无需 PICO 账号、全局 CLI、Android SDK 或头显。

## 申请开发者或接入已有组织

PICO 商店支持个人和企业。上架要有开发者账号、通过资质认证的组织及对应应用权限。打开本地[中英文开发者助手](assets/developer.html)，选择首次申请、已有账号或加入团队。可直接双击下载的完整 HTML，也可在项目根目录执行下方 macOS 或 Windows 命令。无需安装依赖。

```sh
open ".agents/skills/pico-space-pro-dev/assets/developer.html"
```

```powershell
Start-Process -FilePath (Resolve-Path -LiteralPath ".\.agents\skills\pico-space-pro-dev\assets\developer.html").Path
```

将明文 JSON 保存在仓库外。认证通过后导入草稿，选“已有开发者账号”，按控制台记录状态。“切换组织”会清空原组织资料。“沿用组织，另起应用草稿”会保留组织和联系方式，清空原应用标识、应用级角色记录和政策网址。助手可离线使用。登录、实名、协议确认、邮箱绑定和提交由本人在官网完成。详见[开发者与组织接入](references/developer.md)。

> $pico-space-pro-dev 我已有 PICO 个人组织，要在 Windows 上接手现有空间应用。帮我检查本机开发者草稿和 APK 的关联，不输出 ID 或邮箱，不新建应用。

## 试着问三个问题

> $pico-space-pro-dev 头显是 OS 6.2，项目依赖 Spatial SDK 6.3.4。这个包能跑吗？只做兼容性检查，不改设备。

该组合不兼容。助手应先核实实际依赖和 APK 中的 SDK 版本，再评估独立的 6.2 兼容构建。即使版本兼容，实验接口和上架条件仍需单独检查。

> $pico-space-pro-dev GLB 加载成功，但窗口里什么也看不到。我只有模拟器，怎么定位？

检查应覆盖包内资源、实体生命周期、父节点变换、容器裁切、光照与可见性。资源已进入内存，还需要验证实际画面。

> $pico-space-pro-dev 帮我审查 WebXR 示例。桌面回退、头显会话、分眼绘制、选择事件和佩戴反馈分别给结论。

## 接手已有项目

在目标项目根目录使用 Python 3.9+ 运行可选的[只读盘点](scripts/inspect_project.py)。它读取源码线索，不执行构建或连接设备。实际启用的模块、解析后的版本还需单独确认。扫描范围见[迁移说明](references/routes.md)。

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/inspect_project.py" .
```

## 构建双窗口示例

在项目根目录运行，示例只会写入**新目录**。需要 Python 3.9+、JDK 17、PATH 中的 Gradle 8.10.2、Android SDK Platform 35 与 Build Tools、依赖缓存和 `apkanalyzer`。设置 `ANDROID_HOME` 指向 SDK。编译不需要 PICO CLI、Editor 或头显。

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" windows ./window-pair &&
  (cd window-pair && gradle --offline :app:assembleOs63Debug) &&
  python3 -B "$SKILL/scripts/inspect_apk.py" --fail-on-experimental \
    --expect-sdk 6.3.4 --expect-package org.example.windowpair --pico-os 6.3 \
    window-pair/app/build/outputs/apk/os63/debug/app-os63-debug.apk
```

首次使用没有缓存时，确认允许下载依赖后可移除 `--offline`。上述命令构建 OS 6.3 变体。OS 6.2 使用 `:app:assembleOs62Debug`。两个变体的包名和输出路径独立。旧版 design 依赖会引入实验键，因此 OS 6.2 变体预期严格检查返回 1。创建命令可加 `--model ./my-model.glb`，在 B 窗口预览自有的独立 GLB 2 模型。

获准在设备上验证后，打开 A 点一次计数，打开 B 点两次。再开 A，回主窗口只关 A，确认 B 仍显示 2。官方模板与排障步骤见[原型起步](references/quickstart.md)。

## 预览 GLB 模型

用 [Python](scripts/make_planet.py) 生成带环行星与两颗卫星。模型版和双窗版包名独立，可以同时安装。打开 B，点击 **Turn 30°**，观察行星环和卫星的遮挡变化。第 12 次回到 0°。自备 GLB 时跳过生成步骤，替换 `--model` 后的路径。

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/make_planet.py" ./orbit.glb &&
  python3 -B "$SKILL/scripts/create_example.py" windows ./window-model --model ./orbit.glb &&
  (cd window-model && gradle --offline :app:assembleOs63Debug) &&
  python3 -B "$SKILL/scripts/inspect_apk.py" --fail-on-experimental \
    --expect-package org.example.windowpair.model --expect-sdk 6.3.4 --pico-os 6.3 \
    window-model/app/build/outputs/apk/os63/debug/app-os63-debug.apk
```

## 用 PICO 官方模拟器运行

按[模拟器指南](references/emulator.md)准备具名 AVD、核对运行时并安装已检查的 APK。在项目根目录把下方 AVD 换成实际名称。[示例助手](scripts/emulator_demo.py)使用 ADB 和 PICO CLI，确认已安装的单个 base APK 和本地文件的 SHA-256 一致后才请求启动。它不安装或覆盖应用。多台模拟器在线时在每个子命令前加 `--transport-id "$PICO_TID"`。

```sh
DEMO="$PWD/.agents/skills/pico-space-pro-dev/scripts/emulator_demo.py"
AVD=SpaceLab_63
python3 -B "$DEMO" --avd "$AVD" check &&
  python3 -B "$DEMO" --avd "$AVD" launch model \
    window-model/app/build/outputs/apk/os63/debug/app-os63-debug.apk
```

双窗口版用 `launch pair` 和 `window-pair/` 下的 APK。等目标画面出现后打开 B，用新文件名截图。助手只核对截图文件，还要看原图和每次操作的实际效果。

```sh
python3 -B "$DEMO" --avd "$AVD" capture ./planet.png
```

在 macOS、PICO CLI 1.0.0、Emulator 6.3.1、Spatial SDK 6.3.4 上已验证独立计数、窗口复用与关闭、生成的行星转满一圈和空间截图。6.2 变体只做了构建检查。双目舒适度、追踪精度和头显性能仍需真机验证。

## 只用 Python 体验 WebXR

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" webxr ./xr-probe &&
  python3 -m http.server 18765 --bind 127.0.0.1 --directory ./xr-probe
```

在本机浏览器访问 `http://127.0.0.1:18765/`，在终端按 Ctrl+C 停止服务。无头显时可观察桌面回退。会话、分眼和输入的独立验收见 [Web 与引擎](references/web-and-engines.md)。

## 专题导航

| 要解决的问题 | 参考页 |
|---|---|
| 路线选择、Android 迁移、版本兼容 | [路线与 Kotlin 构建](references/routes.md) |
| 窗口、Stage、生命周期、坐标、手势 | [架构与空间体验](references/architecture-and-ux.md) |
| GLB、3DGS、ECS 资源释放与帧耗时 | [性能与资源](references/performance-and-ecs.md) |
| 追踪、权限、锚点、SpatialML | [感知与隐私](references/capabilities.md) |
| WebXR、WebSpatial、Unity、Unreal、OpenXR | [Web 与引擎](references/web-and-engines.md) |
| 安装模拟器、验证输入、截取空间画面 | [PICO Emulator](references/emulator.md) |
| APK 回读、ADB 选机、验证证据 | [产物与设备验证](references/verification.md) |
| 账号申请、主体认证、团队成员、开发者资料和 App ID | [开发者与组织接入](references/developer.md) |
| 分层图标、Web 发布、商店检查项 | [PXRC 预审](references/release-and-pxrc.md) |

## 可选的本地 APK 检查

在技能目录中运行，需要 Python 3.9+、可在 PATH 中找到的 [Android SDK apkanalyzer](https://developer.android.com/tools/apkanalyzer) 与兼容 JDK。也可传 `--apkanalyzer /path/to/apkanalyzer` 指定位置。

```sh
python3 -B scripts/inspect_apk.py --fail-on-experimental /path/to/app.apk
```

[脚本](scripts/inspect_apk.py)只读一个本地 APK，输出 JSON，包含 SHA-256、版本和 SDK 信息、启动声明、申请权限、原生库目录及选定的 PICO 元数据。不会安装应用、连接头显或上传文件。

加 `--developer-profile FILE` 比对包名和可选的 `pvr.app.id`，不打印 ID。送审前可加 `--check-release-basics` 检查调试模式、本技能的示例包名和实验标记。更新时再加 `--current-version-code 42`，把 `42` 换成同渠道当前在架版本号，新版本号须更大。签名和[商店要求](references/release-and-pxrc.md)另行核对。

| 退出码 | 含义 |
|---|---|
| 0 | 读取成功，无不符或未知。可选键可能未声明 |
| 1 | 存在明确不符，包括严格模式发现 `pico.spatial.use_experimental_api` 键，值为零也计入 |
| 2 | 输入、命令行工具、JDK 或清单读取异常，无法下结论 |
| 3 | 没有明确不符，但至少一项证据不足 |

用 `--expect-package`、`--expect-sha256` 和 `--expect-sdk` 精确比对。`--pico-os 6.3` 只比较包内 Kotlin Spatial SDK 6 所需的系统主次版本。逐项查看 `checks`。

须结合实际 API 调用和最终签名包判断。未检出标记不能证明符合上架条件。原生库目录为空不能推定应用为 32 位。分包需核对同一安装集。签名、ZIP 对齐、运行行为和佩戴舒适度另行验证。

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

在技能目录运行 `python3 -B -m unittest discover -s tests -v`。离线测试只需 Python，覆盖目录结构、工程盘点、示例生成、GLB 几何、模拟器选机和模拟 APK 检查。人工复核场景见[贡献指南](CONTRIBUTING.md)。反馈问题时附目标版本、最小复现、预期与实际结果，移除个人标识、凭据、私有安装包及感知数据。

本仓库原创内容采用 [MIT 许可证](LICENSE)。外部 SDK、样例、素材和文档保留各自的授权条款。本项目独立维护，与 PICO 官方无隶属关系，不包含厂商二进制文件、文档镜像或商店认证。
