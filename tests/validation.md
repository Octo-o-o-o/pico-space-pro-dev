# 验收记录 · 2026-12-16

这是一次开发样例回归。下面的摘要绑定到具体输入和观察，不能转用作用户项目的验收结论。系统设置、商店账号、签名凭据、设备标识、原始日志、截图和二进制产物不随仓库分发。

## Android · macOS

在 Apple Silicon 的 macOS 上使用 JDK 17、Gradle 8.10.2、AGP 8.8.2、Kotlin 2.0.0、Android SDK Platform 35、Build Tools 35.0.0 和已有只读依赖缓存。使用独立临时目录、临时调试密钥。没有提交或上传安装包。

- [集成测试](integration_windows.py)的普通双窗口、带 GLB 双窗口、Stage 自定义应用 ID 三条路径各构建三次，Hand Signal 单独构建一次。10 个 debug APK 均使用 `--build-tools` 验证签名、ABI、16 KiB ZIP 对齐与 64 位 ELF 加载段对齐，结果符合预期。6.3.4 无实验键时严格检查返回 0，6.2.8 依赖带入值 1 和 6.3.4 调试清单叠加值 0 时均返回 1。错误的 SDK 比对返回 1，缺失分析器返回 2。三份模型包均包含未压缩且字节一致的 GLB。
- 双窗口、模型和 Stage 另构建三组默认应用 ID。各自的 `os63Debug`、`os62Debug` 都通过签名和 16 KiB ZIP 对齐检查。三次 `lintOs63Debug` 各为 0 错误、1 条 `OldTargetApi` 警告，模板固定 API 35。三份 `os63Release` 均未启用调试，ZIP 对齐通过，**未签名**，签名检查按预期返回 1。未验证正式发布身份或商店资格。
- Hand Signal 的 6.3.4 debug 清单只申请手部追踪和应用自身的 `DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`，无网络权限。`lintDebug` 为 0 错误、1 条 `OldTargetApi`。另构建的 release 不可调试、未签名，签名检查按预期失败。用 NDK 的 `llvm-readelf -Wl` 交叉核对这两包的 `libandroidx.graphics.path.so`，三个 LOAD 的对齐值均为 `0x4000`，RELRO 的尾页剩余区域没有可写数据，与 `--check-elf-16k` 输出一致。未验证 16 KiB 页系统的运行表现。
- 用 JDK 17 和 Gradle 附带的 Kotlin 1.9.24 编译并运行 [HandSignalCheck.kt](HandSignalCheck.kt)，验证等待状态、左右手分离、到期、丢失和恢复。输入为合成布尔值。
- Stage 的 `os63Debug` 另生成 AAB。使用项目已解析的 bundletool 1.17.2、Build Tools 的 aapt2、离线设备规格（API 36、arm64-v8a、320 dpi、zh-CN）。AAB 生成选择集和已签名 APKS 解包各得到 base、ABI、密度、语言 4 个 APK。成套检查返回 0，签名及同签名仅在已有 APKS 上验证。单独给 base 做全套比对返回 3，显式集合缺少必需 ABI 分包时返回 2。

## Android · Windows

在 Windows x64 上用 Temurin 17.0.21.1、Gradle 8.10.2、Command-line Tools 24、Platform 35 和 Build Tools 35.0.0 复测。使用独立的 Gradle 缓存和临时 Android 用户目录。首次获取 Maven 依赖曾遇到连接中断，重试预热后使用 `--offline`，未改模板的仓库地址。Hand Signal 的 tracking 依赖需要独立缓存。

- [终端入口](../scripts/Enter-PicoDev.ps1)在 PowerShell 7 下可重复加载。故意提供错误路径时未留下部分环境改动。独立终端能定位 JDK 17、Gradle、SDK、Platform-Tools 37.0.3 与 PICO CLI 1.0.0，原终端仍使用 JDK 25。未安装模拟器镜像或操作设备。
- 合并开发者资料检查后，在 Windows 和 macOS 各从临时目录离线重建 10 个调试 APK，检查结果全部符合预期。三个实验值为 0 的合成变体能读到匹配的 App ID，其他变体为 `NOT_DECLARED`，报告未显示测试 ID。调试标记和未递增的版本号均被拦截，默认示例包名与自定义包名单独判定。Windows 的 Stage 和 Hand Signal 调试版 lint 均为 0 问题，和 macOS 的提示不同，仍需按分发目标核对 API 35。
- 默认包名的 Stage 另产出 `os63Debug`（`cb0457dbcde23793`）、`os62Debug`（`bd4df51ea7fc5110`）、`os63Release`（`81726078473dafb7`）及 `os63Debug` AAB（`77773a742de09c86`）。6.2.8 的实验标记单项不符。Release 关闭调试但**未签名**。
- 用 bundletool 1.18.3 和前述设备规格复核 AAB、未签名和临时调试签名的 APKS。每组选出主包、ARM64、密度、中文资源 4 个 APK。未签名组未通过签名检查，同签名未知。调试签名组通过签名、同签名、ZIP 和 ELF 检查。比对使用虚构开发者草稿，无账号或线上应用交互。
- 使用 [NDK 集成测试](integration_ndk.py)、NDK r30、CMake 3.31.6 和 Ninja 1.12.1 构建独立 C++ 动态库。ARM64 和 x86_64 都有 3 个 LOAD，最小对齐为 16,384 字节，与 `llvm-readelf` 一致。原生应用模板仍只打包 ARM64。

## 具名临时 PICO Emulator

macOS、PICO CLI 1.0.0、PICO Emulator 6.3.1、Android API 36、arm64-v8a、Spatial Runtime 6.3.0。只在获准的新建 AVD 上安装样例。多台模拟器在线，启动前核对 AVD、transport、包名及已装 base APK 的 SHA-256。下表为这次运行的 SHA-256 前 16 位，供辨识记录用。重新构建时应独立比对完整的 64 位摘要。

| 样例 | os63 · SDK 6.3.4 | os62 · SDK 6.2.8 | 键盘操作与空间画面 |
|---|---|---|---|
| Window Pair | `5e4977e3eed4f176` | `165699deb574764a` | 打开 A、加一、关 A、再打开 B 并加一。两版均看到 B 显示 1 |
| GLB Preview | `46a4b80f6e66e57c` | `c8b0d17017cbd2fc` | B 显示带环行星和两颗卫星。两版的 0°、30°、60° 三组对应截图摘要一致 |
| Light Grove | `2531ca88d961e8de` | `55c2ef784fb11be2` | 进入、命中、误选、完成 6 次、重开、退出。含启动图的 7 组对应截图摘要一致 |
| Hand Signal | `bd0febea7a370624`（无 flavor） | 不提供 | 未授权状态下按 `T`，计数 0 → 1 |

Light Grove 的回放序列为进入后按 `2` 命中，`3` 误选仍为 1/6，再按 `1 3 1 2 3` 完成，`R` 重开，`X` 退出。另在 os63 测了 `H` 切换高度。模拟器默认视点下，切换到坐姿高度可能使光球被面板遮挡，面板提供目标方向提示。实际坐姿视点和佩戴舒适度另测。

Hand Signal 在第二个新建的 6.3.1 AVD 中独立复测。按键前后 `dumpsys package` 都显示手部权限 `granted=false`。没有请求权限或读取传感器。系统授权弹窗、拒绝回调、真实 DataProvider 数据和追踪恢复均未实测。

两次测试后分别停止并删除此次创建的 AVD，核对其目录、配置和专属日志已清除，原有模拟器仍在列表中。

**两个 flavor 都运行在 6.3.1 模拟器上。** PICO OS 6.2 系统运行、PICO Space Pro 实机、眼手/手柄点中 ECS 碰撞体、真实环境感知、长时间帧率与温控均为 `NOT_RUN`。

## 浏览器与游戏

桌面 Chromium 和 WebKit 使用真实 WebGL 上下文与合成 XR 会话。探针覆盖 VR/AR 分别探测、拒绝、透明清屏、双视口像素、选择变色、重复进入、退出异常与迟到事件。游戏覆盖鼠标、键盘、模拟触摸、错过目标、暂停、重开、双视口、射线和姿态中断。WebSpatial 2.0.0 的计时器验证本地构建、图标、标准浏览器显示、暂停和隐藏后时间校准。PICO 浏览器真实 XR 会话、独立 Web App 空间效果、佩戴反馈及商店审核为 `NOT_RUN`。

Windows 使用 Chromium 153.0.8010.12、160.0.8195.19 和 WebKit 27.2，WSL2 Ubuntu 使用 Chromium 160.0.8195.19 和 WebKit 27.2，macOS 使用 WebKit 27.2。三端都验证了两层和三层图标导出，解压实际下载的 PNG，验证背景为无透明通道的 RGB、渐变端点正确，并独立检查内切圆。另测快速切换模板和缺少压缩功能的错误提示。开发者助手另外在 Windows 的 Edge 160.0.4443.13 验证，覆盖中英文、虚构资料导入导出、同组织更名、切换主体、新应用重核权限和窄屏布局。没有访问控制台。优化游戏绘制前后，16 帧固定输入下的 302,232 个几何浮点分量一致。[浏览器测试](game.cjs)另检查连续帧复用动态绘制缓冲区。软件绘制结果不能用于推断头显帧率。

## 脚本与技能包

| 本地环境 | 每个解释器的 Python 测试 | 跳过原因 |
|---|---|---|
| Windows · Python 3.11.9 / 3.14.9 | 113 项，112 通过，1 跳过 | 无目录符号链接权限。目录联接测试已执行 |
| WSL2 Ubuntu · Python 3.14.4 | 113 项，110 通过，3 跳过 | 三项 Windows 专用测试。符号链接测试已执行 |
| macOS · Python 3.9.6 / 3.14.7 | 113 项，110 通过，3 跳过 | 同上 |

- 三端导出的 68 文件技能包 SHA-256 均为 `bfb636015a725bab1c1b29c67d2e27fb4e4bd73efbc1a26ab56164445edbbdd8`。Windows 解压后逐文件与源码核对，在新目录按 README 的 PowerShell 命令离线构建并检查 Stage，再生成其余 5 种模板与额外的 GLB 变体。另测过含中文和空格的安装路径，并在 Windows 用 8.3 短路径复核开发终端的目录选择。源码与安装包均通过 Skill Creator 的 `quick_validate.py`。PowerShell 5.1 和 7.7 解析了 19 段示例和终端入口，Bash 解析了 54 段，语法通过不代表执行过每条命令。
- [来源巡检](check_sources.py)逐项复核并重试后，107 个公开链接均可达，BOM 6.3.4、PICO CLI 1.0.0 和 WebSpatial React SDK 2.0.0 与记录相同。链接可达不证明页面内容未变。[工作流](../.github/workflows/verify.yml)通过本地 actionlint。托管检查结果以 GitHub 上对应提交的运行为准。
- 一次独立的显式技能试用在隔离项目中创建《潮汐灯塔》，以 Chromium 159.0.8154.59 测试 1000 × 700 和 390 × 844 两种尺寸。首次命中后为 1，误选、重复和暂停均不加分，完成为 6，重玩归零。该次试用早于首帧与缓冲区优化，后续通过浏览器回归。[25 条技能评测场景](skill-cases.json)还未在真实客户端逐条验证自动触发率。

## 合并后复测 · 2026-12-16

本轮以 `c887f12` 为起点，保留上面各次验收的原始结果。以下为 macOS 上修复后的增量证据。

- Python 3.9.6、3.12.14、3.13.15 和 3.14.7 各跑 116 项，113 通过，3 项 Windows 专用测试跳过。新增用例覆盖 npm 锁文件的嵌套版本、工作区与别名，以及评测输入中的重复字段。评测脚本使用受控数据，未测真实客户端的自动触发率。
- Chromium 156.0.8078.4 和 WebKit 27.2 各跑 WebXR 探针、游戏、图标与开发者助手。旧文件延迟读完不会覆盖新草稿或撤销清空。变更旧包名会重新核实应用级角色。窄屏通关后重玩和 VR 按钮互不遮挡，旧会话的延迟失败不会恢复新会话请求期间的桌面输入。XR 会话为合成输入。
- 两个浏览器另用受控时钟运行计时函数。5 分钟倒计时经过 2.3 秒，系统时间回拨 62 秒，再经过 1 秒，剩余时间依次为 297.7、297.7、296.7 秒。完整 WebSpatial 构建和交互结果以对应提交的 GitHub Actions 为准。
- 重新构建并检查 10 个 debug APK，严格检查的通过和拒绝情况与上文一致。Stage 的 `lintOs63Debug` 为 0 错误、1 条 `OldTargetApi`。NDK r30 的 ARM64 和 x86_64 样例最小加载段对齐都是 16,384 字节。未启动模拟器或连接设备。
- 技能包 SHA-256 为 `5e51fecde3ab2f8a371f2e8a6534bc40bf065dee9a8e29bf566ecad8157adb01`。68 个文件解压后与源码逐一一致，源码和副本均通过 `quick_validate.py`。从副本生成 6 种模板和 GLB 变体，盘点识别全部 7 个目录。用副本检查 Stage 的 AAB、隔离调试签名的 APKS 和显式分包，三组匹配。缺包、未签名和可调试反例均按预期处理。
- 108 个公开链接中，首轮 107 个可达，手部追踪文档单独重试返回 HTTP 200。三个版本源与上文基线一致。

复测步骤见[贡献指南](../CONTRIBUTING.md)。
