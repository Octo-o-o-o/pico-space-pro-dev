# Windows、macOS 与 Linux 开发环境

从目标项目根目录运行。下文假设技能放在 `.agents/skills/pico-space-pro-dev`。如果正打开本仓库，把 `$Skill` 设为 `$PWD.Path`，示例输出路径改到父目录的新目录。不要在技能自带的 `assets` 中构建。

## 先确定要跑哪一步

用 Python 3.9+ 执行[只读环境检查](../scripts/doctor.py)。它不启动外部命令、不连接 ADB、不安装软件、不回显本机路径。无参数列出发现情况。加一个目标时，所需工具均找到返回 0，缺少或路径不满足返回 1，参数或环境异常返回 2。`OFF_PATH` 表示在 SDK 内找到，但默认命令无法直接调用。`FOUND` 只代表文件可见，实际版本、许可证、依赖和设备状态另验。

| 目标 | 检查参数 | 还要确认 |
|---|---|---|
| 本地浏览器游戏、WebXR 探针 | `web` | 普通浏览器启用 WebGL。头显会话另需支持 WebXR 的安全上下文 |
| React WebSpatial、浏览器集成测试 | `browser-tests` | 计时器构建使用 Node.js 22.14+ 和 npm，推荐 Node 24。维护者测试另装 Playwright |
| 生成的双窗口、Stage 游戏和手部诊断工程 | `android` | JDK 17、Gradle 8.10.2、Android SDK Platform 35、Build Tools 35.0.0、依赖缓存 |
| 读取清单，或附加检查签名和对齐 | `apk`、`release` | JDK 与实际安装的 Command-Line Tools 和 Build Tools 匹配 |
| 操作已有 PICO AVD | `emulator` | PICO CLI、Node、Platform-Tools。启动环境、镜像、ABI 和授权另核 |

## Windows PowerShell 5.1 / 7

以下检查都在当前终端运行。用 `python` 或可用的 `py -3`。POSIX 的 `export`、反斜线续行与 `&&` 不能原样复制到 Windows PowerShell 5.1。命令返回非零时先查看原因，别把旧包当成本次构建。

```powershell
$Skill = Join-Path $PWD.Path '.agents\skills\pico-space-pro-dev'
$Scripts = Join-Path $Skill 'scripts'
python -B "$Scripts\doctor.py"
python -B "$Scripts\inspect_project.py" .
```

### 本地浏览器

新建目录只需执行一次。重复预览时直接打开上次生成的 HTML。开发头显网页时按[WebXR 分步验收](web-and-engines.md)启动本机服务或配置可信 HTTPS，`file:` 预览不验证头显能力。

```powershell
python -B "$Scripts\create_example.py" game .\tidekeeper
if ($LASTEXITCODE -ne 0) { throw 'Game creation failed' }
Start-Process -FilePath (Resolve-Path '.\tidekeeper\index.html').Path
```

### Android

#### 切换本次终端的工具链

[Enter-PicoDev.ps1](../scripts/Enter-PicoDev.ps1) 只选择已安装的工具，不下载、不访问账号、不改用户或系统环境变量。在允许执行本地脚本的 PowerShell 中运行。先确认所选安装目录和 Gradle 缓存可信。关闭本终端就会撤销环境切换。若策略限制脚本，请用下方手动方法。

```powershell
& "$Scripts\Enter-PicoDev.ps1"
python -B "$Scripts\doctor.py" android
if ($LASTEXITCODE -ne 0) { throw 'Check Android tools' }
python -B "$Scripts\doctor.py" release
if ($LASTEXITCODE -ne 0) { throw 'Check Build Tools' }
gradle.bat --version
```

- 自备目录可传 `-JavaHome`、`-GradleHome`、`-AndroidHome` 和 `-GradleUserHome`，使用已有目录的完整路径。工具目录不含末尾的 `bin`。Android SDK 需包含 Platform 35、Build Tools 35.0.0、Command-line Tools 的 `latest` 目录及 Platform-Tools。
- 默认先查 `%LOCALAPPDATA%\Programs\PicoDev` 下的单个 `jdk-17*`、`gradle-8.10.2` 和可选的 `gradle-home`，再查当前 `JAVA_HOME` 和 `GRADLE_HOME`。SDK 用 `ANDROID_HOME`，未设置时查 `%LOCALAPPDATA%\Android\Sdk`。缺项时先修路径，避免误用其他全局版本。
- 可选项包括同一 PicoDev 目录下的 `pico-cli\node_modules\.bin` 和 `bundletool-all-1.18.3.jar`，以及 SDK 中的 CMake 3.31.6 和 NDK 30.0.16248370。检测到时可用 `pico-cli.cmd`、`cmake.exe`、`$env:PICO_BUNDLETOOL_JAR` 和 `$env:PICO_NDK_ROOT`。引擎或项目指定的 NDK 版本优先，不覆盖工程设置。纯 Kotlin 模板无需额外安装 NDK 或 CMake。
- 安装 SDK 时使用 [Android 官方工具](https://developer.android.com/tools/sdkmanager)，按当前版本核对许可证、命令和实际 SDK 目录。Command-line Tools 24 的 Windows 启动器可能转交 Android CLI。先查看本机 `android.exe --no-metrics sdk install --help`。不要把工具安装、登录或修改全局配置放进构建脚本。

#### 手动配置

先核对当前 `JAVA_HOME`、`ANDROID_HOME` 和工具路径。只在 SDK 确实位于默认位置时使用下面的回退。若 JDK 17 或 Gradle 已安装在其他位置，本地把 `$env:JAVA_HOME` 指向实际 JDK 根目录，把 Gradle 8.10.2 的 `bin` 加入本终端的 `$env:Path`。不要在文档或回执中贴出含用户名的原始路径。

```powershell
if (-not $env:ANDROID_HOME) { $env:ANDROID_HOME = Join-Path $env:LOCALAPPDATA 'Android\Sdk' }
if (-not (Test-Path -LiteralPath "$env:ANDROID_HOME\platforms\android-35\android.jar")) { throw 'Check Android SDK Platform 35' }
if (-not $env:JAVA_HOME) { throw 'Set JAVA_HOME to the selected JDK 17' }
$env:Path = "$env:JAVA_HOME\bin;$env:ANDROID_HOME\cmdline-tools\latest\bin;$env:ANDROID_HOME\platform-tools;$env:ANDROID_HOME\build-tools\35.0.0;$env:Path"
python -B "$Scripts\doctor.py" android
if ($LASTEXITCODE -ne 0) { throw 'Review tool discovery' }
gradle.bat --version
```

确认 Gradle 实际运行在目标 JDK 上。若使用 Android Studio，另查其 Gradle JDK。下面的 `-p` 指定独立工程，无需切换当前目录。在新目录生成 Light Grove，使用固定的默认包名。第一次缺少依赖缓存时，允许获取依赖再去掉 `--offline`。Google Maven、Maven Central 和 PICO 的 Maven 仓库分别验证。若连接中断，检查第一个失败的依赖与仓库，重试后用新目录离线构建。手部诊断还需要单独解析 `tracking`，已能构建双窗口并不证明缓存完整。

```powershell
python -B "$Scripts\create_example.py" stage .\light-grove
if ($LASTEXITCODE -ne 0) { throw 'Stage creation failed' }
gradle.bat -p .\light-grove --offline :app:assembleOs63Debug
if ($LASTEXITCODE -ne 0) { throw 'Stage build failed' }
$Apk = '.\light-grove\app\build\outputs\apk\os63\debug\app-os63-debug.apk'
python -B "$Scripts\inspect_apk.py" "$Apk" --expect-package org.example.lightgrove --expect-sdk 6.3.4 --pico-os 6.3 --expect-abi arm64-v8a --require-launcher --check-signature --check-alignment --check-elf-16k --fail-on-experimental
if ($LASTEXITCODE -ne 0) { throw 'Review the APK checks' }
```

选择 `hands` 创建[独立手部诊断](capabilities.md)时，构建任务为 `:app:assembleDebug`，产物路径为 `app\build\outputs\apk\debug\app-debug.apk`，默认包名为 `org.example.handsignal`。选择 `windows` 生成的是双窗口 Android 工程。`--model` 只适用于它。生成脚本只写新的叶目录，模型建议先放在路径简单的工作目录。命令含路径空格时用引号。脚本按 PATH 与 PATHEXT 查找 `apkanalyzer.bat`、`apksigner.bat`、`pico-cli.cmd`，不借用当前目录同名工具。批处理路径含命令元字符或变量展开符时可能被拒绝，改用普通本地路径。可显式传 `--apkanalyzer "$env:ANDROID_HOME\cmdline-tools\latest\bin\apkanalyzer.bat"`。

### PICO Emulator

[安装页](https://developer.picoxr.com/zh/document/spatial-toolkit/install-pico-emulator/)列出 Windows 10/11 64 位、16 GB RAM、32 GB 可用磁盘、Intel Core i5、GTX 1060 与至少 8 GB 显存。以所选版本的最新要求为准，单独检查虚拟化、图形驱动和当前镜像。Windows 主机型号不能决定模拟器用户空间 ABI。本仓库只在 macOS 的 arm64 镜像完成运行验证。

使用已有安装。npm 生成的 `pico-cli.cmd` 可以直接由 PowerShell 调用，无需更改执行策略。`emulator doctor` 可能更新 CLI 缓存。选机、安装和截图要在各自获准后进行，以下只核对已启动的具名 AVD，前两行输入真实本地值。

```powershell
$Avd = Read-Host 'Verified running PICO AVD name'
$Tid = Read-Host 'transport_id from adb devices -l'
if ([string]::IsNullOrWhiteSpace($Avd) -or $Tid -notmatch '^[0-9]+$') { throw 'Check target' }
$Demo = Join-Path $Scripts 'emulator_demo.py'
python -B "$Demo" --avd "$Avd" --transport-id "$Tid" --verbose check
if ($LASTEXITCODE -ne 0) { throw 'Stop and recheck target' }
adb.exe -t "$Tid" shell getprop ro.product.cpu.abilist
adb.exe -t "$Tid" shell getprop ro.build.version.sdk
```

核对 API、空间运行时、模拟器桌面和包状态。样例只打包 `arm64-v8a`，仅支持 x86_64 且无匹配运行路径的镜像不能证明兼容。已有同一安装包且获准启动时执行 `python -B "$Demo" --avd "$Avd" --transport-id "$Tid" launch stage "$Apk"`。如需安装或截图，按[模拟器指南](emulator.md)每步核实，区分设备序列号和 transport ID。脚本不会代装。

## macOS / Linux / WSL2

在 POSIX 终端用 `python3`、`gradle` 或现有可信工程的 `./gradlew`。设置 `ANDROID_HOME` 为当前系统实际 SDK 目录，按需在当前 shell 使用 `export PATH="$JAVA_HOME/bin:$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/platform-tools:$ANDROID_HOME/build-tools/35.0.0:$PATH"`。工具与依赖不能跨宿主混用。Linux 与 WSL2 适合跑离线检查、Web 构建、无需 Editor 的 Gradle 实验。模拟器和 Editor 支持范围另查官方主机要求。不要把 Windows 上可见的 ADB 列表当作 Linux 已连接的设备。

### 模板的版本与可选 Wrapper

[AGP 8.8](https://developer.android.com/build/releases/past-releases/agp-8-8-0-release-notes) 配套 Gradle 8.10.2。按 [Gradle 运行兼容表](https://docs.gradle.org/current/userguide/compatibility.html)，这版 Gradle 不支持用 JDK 24/25 运行。示例以 JDK 17 为基线，CLI 和构建可以分别使用不同终端。无须更改系统默认 JDK。

示例源文件不内置二进制 Wrapper。确认允许写入自己的新工程且本机已有可信的 Gradle 8.10.2 后，在该工程目录执行下面的命令。PowerShell 用 `gradle.bat` 代替 `gradle`。已有 Wrapper 时先审查来源和锁定版本，勿直接重建。

```sh
gradle wrapper --gradle-version 8.10.2 --distribution-type bin --gradle-distribution-sha256-sum 31c55713e40233a8303827ceb42ca48a47267a0ad4bab9177123121e71524c26
```

按 [Wrapper 文档](https://docs.gradle.org/current/userguide/gradle_wrapper.html)和[公开校验值](https://gradle.org/release-checksums/)核对脚本、`distributionSha256Sum`、下载源和 JAR。8.10.2 Wrapper JAR 的 SHA-256 为 `2db75c40782f5e8ba1fc278a5574bab070adccb2d21ca5a6e5ed840888448046`。首次执行 Wrapper 可能下载分发包。核对日期为 2026-12-16。
