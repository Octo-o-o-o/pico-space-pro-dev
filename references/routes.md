# 路线、版本与 Kotlin 构建

## 先选一个能验证关键假设的实验

| 用户目标 | 选择 | 首个能说明问题的观察 |
|---|---|---|
| 复用 Android 2D 工具 | 先试 Shared Space 兼容窗口，再决定是否迁移 | 返回导航、文本输入、尺寸变化和关键服务可用 |
| Kotlin 多窗口、浮动 UI、模型 | [SpatialUI 双窗实验](quickstart.md)，按需加入 ECS | 主窗口启动，第二个实例可单独关闭，模型能被选中 |
| 需要原始追踪、空间定位或无边界场景 | Stage 与相应 Provider | 进入和离开 Full Space，拒权后仍能返回 |
| 端侧视觉推理 | 按平台选 SpatialML，先画出[数据流](capabilities.md) | 区分受保护结果直显、应用回读和外发 |
| 快速体验沉浸或复用 React | [WebXR 或 WebSpatial](web-and-engines.md) | 前者验证真实会话与分眼绘制，后者验证独立运行和空间效果 |
| 先验证一局玩法、选择反馈与重玩 | [Stage 或 WebGL / WebXR 游戏](games.md) | 误选不加分，退出、重开和中断恢复可靠 |
| 重渲染、跨端、已有游戏工程 | [Unity、Unreal 或 OpenXR](web-and-engines.md) | 确认渲染模式、加载器、必需扩展与设备支持 |

保留原工程工作副本。兼容 Android 应用要处理设备无物理返回键、缺少 Google Play 服务等差异。双平台工程可查 `SpatialBuild.isSpatialPlatform()`，旧 View/XML 界面可用 `ComposeView` 承载 `SpatialView`。先验证核心路径，再拆多容器。

## 接手现有工程

从目标根目录执行可选的[只读盘点](../scripts/inspect_project.py)，或直接查看相关文件。只使用 Python 3.9+ 标准库，无需同步 Gradle、启动引擎或连接设备。

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/inspect_project.py" .
```

1. 先看 `candidates` 中的根目录，再按 `evidence` 回到对应文件。可见线索包括 Gradle Wrapper、`include`、Manifest 键、BOM 与版本目录、Unity 包锁、Unreal 引擎和插件状态、CMake OpenXR、嵌套 Web 源文件与 npm 依赖。只有 three.js 等渲染依赖时不推断 WebXR。脚本过滤常见注释，但不解析整门语言。字符串、旧源集、禁用插件或未生效的声明都可能出现。空结果不能排除其他工程。
2. 多项目先定位实际目标、模块、variant、启动入口和用户改动。检查 Wrapper、版本锁、签名来源、API、ABI、原始构建与关键行为。先审查陌生项目的构建逻辑。Unity 对照包锁和当前 Loader，Web 区分网页、WebXR 与 WebSpatial，详见[引擎路线](web-and-engines.md)。
3. 手机应用先测现有 2D 路径。需要空间功能再选择独立模块、flavor 或源集，保留手机入口和签名。将 SpatialUI 依赖和下文的排除规则限定到空间实现，避免影响共享库或手机构建。分别构建原版与空间版，核对安装 ID、清单合并和依赖图，回归输入、导航、外部服务、暂停恢复与关闭。未验证的分支单列。

遇到 [npm 锁文件](https://docs.npmjs.com/cli/v11/configuring-npm/package-lock-json/)，`web_lock` 汇总同一文件里的嵌套依赖和工作区安装记录，保留同一 SDK 的多个版本。先查目标应用的 `package.json` 和实际解析路径。根锁文件里出现 2.x 时，子应用仍可能使用 1.x。

盘点默认跳过技能的示例目录、隐藏目录、构建缓存、`samples` 和 `examples` 等。可直接传目标样例根目录。`omitted_files_or_directories` 与 `omission_reasons` 列出遍历时遇到的链接、不可读文件、无效 UTF-8、元数据解析失败或超限等，不逐项列出默认排除的目录。单文件上限 512 KiB，`package-lock.json` 上限 4 MiB。对缺失候选手动核对相应文件。共享报告前去掉内部路径。

## 版本判定

1. 确认设备设置中的型号、OS 主次版本、Android API 与 ABI。读取工程版本目录、Gradle Wrapper、解析后的依赖图和[成品清单](verification.md)。区分“配置声明”“实际解析”和“打进包里”。用目标 variant 的配置，例如 `./gradlew :app:dependencies --configuration debugRuntimeClasspath`。按工程替换模块与配置。带 flavor 的工程可参照[双窗示例](quickstart.md)从源码、变体解析跟到最终包。
2. 分三步核对[官方兼容矩阵](https://developer.picoxr.com/zh/document/spatial-sdk/create-your-first-spatial-app/)。用插件新建时，目标 OS 与 Spatial Plugin 的主次版本一致。插件管理的 Editor、Emulator 也须与插件主次版本对齐。编译用到 Spatial Editor 时，它和 SDK 的主次版本一致。运行时设备或模拟器的 OS 主次版本至少覆盖 SDK 的主次版本。不要直接比较补丁号。
3. 记录目标和结论。下表只表示这两个版本组合的运行兼容性。具体硬件、实验接口、权限与送审资格仍要分别验证。

| PICO OS | SDK 6.2.8 | SDK 6.3.4 |
|---|---|---|
| 6.2 | 兼容 | 不兼容 |
| 6.3 | 兼容 | 兼容 |

若设备可能停在 6.2，先查证再选择兼容变体，隔离依赖和包名，重新编译并验收。不要自行升级设备。版本不明时给出条件分支，避免猜测。

## Kotlin Spatial 工程

- [环境](https://developer.picoxr.com/zh/document/spatial-sdk/set-up-development-environment/)及[迁移指南](https://developer.picoxr.com/zh/document/spatial-sdk/port-android-apps/)的基线为 Android Studio 2025.1.x+、Kotlin 2.0+、`compileSdk` 和 `minSdk` 至少 35。建议 AGP 8.8.0+，按 AGP 选择匹配的 Gradle 与 JDK。`targetSdk` 另核工程和分发要求。本仓库的双窗口、Stage 和手部诊断模板只打包 `arm64-v8a`，先查[宿主与镜像 ABI](hosts.md)，商店的 64 位要求单独判定。
- 在工程现有仓库策略下配置 Volcengine Maven。按[模块与依赖](https://developer.picoxr.com/zh/document/spatial-sdk/project-structure-and-dependency-configuration/)用 `platform("com.pico.spatial:bom:6.3.4")` 等与目标匹配的 BOM 管理版本。基础模块 `com.pico.spatial.core:core`。根据功能选择 `com.pico.spatial.ui` 下的 `platform`、`foundation`、`design`，按需加入 `sense`、`tracking`、`ml` 对应模块。
- 使用 SpatialUI 时启用 `org.jetbrains.kotlin.plugin.compose` 和 `buildFeatures { compose = true }`。在涉及的模块按当前模板排除重复的 `androidx.compose.ui` 下的 `ui`、`ui-graphics`、`ui-text` 与 `androidx.compose.foundation:foundation`。排除后复查依赖树、编译和实际首屏，避免波及手机变体。
- 仅需代码 UI 时先看构建图是否依赖 Editor。若打包 `editor-asset`，对齐 `com.pico.spatial.tools`、Editor 和 SDK（如 SDK 6.3.4 升级指南指定插件 6.3.0 与 `spatialToolsVersion = 6.3`），确认 APK 的 assets 中有相应 `.bundle`。`bundleOptions` 可省略，显式配置 `files` 时至少包含一个 `.usda`。资源修改未生效时查 `forceBuild` 是否需要打开。无支持的主机（如 Linux）须使用已准备的资源和工程支持的跳过路径。不能仅为编译成功而丢掉必需资产。
- 在可信工程里优先使用已有构建脚本或 Wrapper，例如 `./gradlew :app:assembleDebug`。分开处理离线缓存缺失、仓库解析、编译和打包错误。改动安装环境或下载依赖前核对授权。

## 实验接口与商店

同时核对变体实际解析的依赖与源码。查[升级指南](https://developer.picoxr.com/zh/document/spatial-sdk/upgrade-sdk/)和[实验 API 规则](https://developer.picoxr.com/zh/document/spatial-sdk/notes-for-experimental-api/)。按实际 SDK 注解检查编译期 opt-in。覆盖目标变体的 `main`、flavor、build type、组合源集及相关模块。仅扫描 `src/main` 可能漏掉调试或正式版本的独有调用。开发变体调用 PICO 实验接口需在 `<application>` 声明 `pico.spatial.use_experimental_api=1`。从 6.3.4 起，调用受检查的实验接口而缺少声明可触发运行时崩溃。Compose 自身的实验注解分开处理。

正式版本应移除实验调用、引入它们的路径和标记，再复查最终 APK。带键会被拒审，置零仍然带键。仅删键可能引发崩溃。仅凭未发现键也无法证明没有调用。

**实物抽查（2026-12-16）**　[Volcengine 公共仓库](https://artifact.bytedance.com/repository/Volcengine/com/pico/spatial/bom/maven-metadata.xml) 中，`com.pico.spatial.ui:design` 的 6.2.8 AAR 自带该键，6.3.4 未见。`com.pico.spatial.ml:securemr`、`com.pico.spatial.ml:readback` 的这两个版本均未见。SpatialML 6.2.8 前置指南示例显式声明了该键。要追溯来源，查看本次构建的 Manifest merger 报告和依赖 AAR。不要按整个 SDK 版本或产品名一概判定。

## 查资料或升级

先按平台和符号查[空间文档索引](https://developer.picoxr.com/llmstxt/document/spatial/zh/llms.txt)、[Unity 索引](https://developer.picoxr.com/llmstxt/document/unity/zh/llms.txt)、[更新说明](https://developer.picoxr.com/zh/document/spatial-sdk/release-notes/)和[官方样例](https://github.com/Pico-Developer/PICO-Spatial-SDK-Samples)。索引只能定位页面，正文、版本和包内签名需要独立核实。保存核对日期、URL、版本或提交号。离线时明确哪些是快照结论。

官方样例按任务选一个。`SpatialUI` 看 Compose，`WelcomeSpace` 看 Stage/ECS，`Animation`、`Physics`、`SpatialAudio`、`SpatialVideo` 按特性查，`SpatialMesh` 的真实环境网格与 `SpatialML` 的设备能力按总表用真机验证。模拟器能否打开示例单独记录。React 可查 [WebSpatial Playground](https://github.com/webspatial/WebSpatialPlayground)。复用前核实代码及素材各自的许可。

上次核对（2026-12-16）时 Maven BOM 为 6.3.4，[PICO CLI](https://registry.npmjs.org/@picoxr%2fpico-cli/latest) 为 1.0.0，[WebSpatial React SDK](https://registry.npmjs.org/@webspatial%2freact-sdk/latest) 为 2.0.0。回答“最新”时重查相应源和变更记录。可选用已有的 [PICO Agent Skills](https://developer.picoxr.com/zh/document/pico-cli/skill-ref/)，先核对适用平台和实际安装的命令。`pico-cli setup` 会改用户级配置，项目配置与图标命令也可能写文件。
