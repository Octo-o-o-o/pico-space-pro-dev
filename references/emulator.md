# 在官方模拟器上跑通一个空间应用

已实测的组合为 Apple Silicon、PICO CLI 1.0.0、PICO Emulator 6.3.1、Android 16 / API 36、arm64-v8a、Spatial Runtime 6.3.0 和 Spatial SDK 6.3.4。核对日期为 2026-12-16。各自记录版本，换镜像时重新核对。其他平台按[官方安装页](https://developer.picoxr.com/zh/document/spatial-toolkit/install-pico-emulator/)和[模拟器指南](https://developer.picoxr.com/zh/document/pico-cli/emulator-guide/)操作。

已有模拟器和 APK 时直接到“选机与启动应用”。只需编译时看[原型起步](quickstart.md)。模拟器适合看布局、模型、状态和输入反馈。[感知与佩戴](capabilities.md)另用真机验证。

## 一次性准备 · macOS

安装页列出 macOS 14、M1 Pro、16 GB 内存、32 GB 磁盘空间，不支持 Intel。给镜像解压、AVD 和构建缓存留额外空间。检查虚拟化支持、Android SDK 和 Platform-Tools，确认安装、许可和写入范围。以下只在对应操作获准后按需执行。

1. 优先复用已有 [PICO CLI](https://developer.picoxr.com/zh/document/pico-cli/quickstart-common/)。需要 Node.js 20+。本次只为模拟器使用项目内安装，不做全局 setup、修改 shell 配置或导入插件。已有 CLI 时跳过以下两行。使用新目录并忽略 `.local/`。

```sh
npm install --prefix "$PWD/.local/pico-cli" --ignore-scripts --no-audit --no-fund --save-exact @picoxr/pico-cli@1.0.0
export PATH="$PWD/.local/pico-cli/node_modules/.bin:$PATH"
```

2. 在模拟器终端显式指定工具目录。已有自定义路径时沿用原值。本次 CLI 使用 JDK 21，示例构建在另一个 JDK 17 终端执行。首次准备前 `doctor` 可报 `COMMON_PICO_HOME` 或缺镜像，按具体缺项处理。

```sh
export PICO_HOME="${PICO_HOME:-$HOME/.pico}"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
export ANDROID_SDK_ROOT="$ANDROID_HOME"
export PATH="$ANDROID_HOME/platform-tools:$PATH"
pico-cli --version
pico-cli emulator doctor --format json
pico-cli emulator list --format json
```

3. 缺少对应系列才下载。`6.3` 是系列选择器，记录实际解析出的版本。下载进度停在 0% 时先查原进程及下载文件是否增长。若已解压却提示 `no managed bundle was discovered`，检查 `$PICO_HOME/6.3/emulator/source.properties` 和可执行文件，再显式设置 `PICO_HOME` 为包含 `6.3` 的目录，重查 `doctor` 与 `list` 的 `data.picoBundles`。不要直接重装或运行全局修复。

```sh
pico-cli emulator install --version 6.3 -y --format json
```

4. 用已有 AVD 时跳过 `create`，正在运行时跳过 `start`。命名后指定 `--location` 只查本地镜像。启动超时先读 `status` 和启动日志，不重复创建、启动或删除。命令回执和日志留在本地。

```sh
AVD=SpaceLab_63
pico-cli emulator create --location "$PICO_HOME" --version 6.3 --avd "$AVD" -y
pico-cli emulator start --location "$PICO_HOME" --version 6.3 --avd "$AVD" -y
pico-cli emulator status --format json
```

## 选机与启动应用

从目标项目根目录执行。下文 `AVD` 是经确认的准确名称。先按[设备验证](verification.md)只读核对连接，原始标识不外发。`adb devices -l` 中只选在线的本地模拟器，在本地将同一行的 transport_id 数字赋给 `PICO_TID`，第一列序列号赋给 `DEVICE`。目标变化后重新选择。先比对 AVD 名、模拟器标志、品牌、API、ABI 和空间运行时。`sys.boot_completed=1` 后仍需等空间桌面与控件出现。

```sh
adb devices -l
# Set PICO_TID and DEVICE from the same verified row before continuing.
adb -t "${PICO_TID:?select a transport}" emu avd name
adb -t "$PICO_TID" shell getprop ro.kernel.qemu
adb -t "$PICO_TID" shell getprop ro.product.brand
adb -t "$PICO_TID" shell getprop ro.build.version.sdk
adb -t "$PICO_TID" shell getprop ro.product.cpu.abilist
adb -t "$PICO_TID" shell getprop sys.spatial.runtime.versionname
```

[示例助手](../scripts/emulator_demo.py)只接受具名、已启动的本地 PICO AVD，要求 `adb` 和 PICO CLI 可用。多个在线模拟器时在子命令前加 `--transport-id "$PICO_TID"`。可用 `--adb` 和 `--pico-cli` 指向具体工具。`check` 只检查目标和 Android 启动状态。

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
DEMO="$SKILL/scripts/emulator_demo.py"
python3 -B "$DEMO" --avd "${AVD:?set the actual AVD name}" --transport-id "$PICO_TID" check
```

按[原型起步](quickstart.md)构建并检查 APK。下面用双窗版举例。模型版改用 `window-model`、`org.example.windowpair.model` 和 `launch model`。确认目标、签名及包状态，只有获准首次安装且确定同包不存在时才执行 `install`。不要默认覆盖、清数据或授予全部权限。

```sh
APK=window-pair/app/build/outputs/apk/os63/debug/app-os63-debug.apk
adb -t "$PICO_TID" shell pm list packages org.example.windowpair
```

```sh
adb -t "$PICO_TID" install "$APK"
```

助手用 `pm path` 和 SHA-256 比较已装的单个 base APK 与指定本地文件，匹配后才请求启动。多个分包、未知变体或摘要不符时停下核对。它不执行安装、替换、卸载或输入操作。

```sh
python3 -B "$DEMO" --avd "$AVD" --transport-id "$PICO_TID" launch pair "$APK"
```

两示例可并存。共享空间内第二个应用可能出现在上一个窗口前。单独验证时先从界面关闭上一示例的窗口。要同屏对照，先拖动主窗口下方的系统手柄把两个主窗口上下分开，再分别打开 A 和 B。已打开的详情窗不会自动跟着主窗口重排。按包名和焦点确认当前操作对象。

自有应用用 `pico-cli app launch "$PKG" --device "$DEVICE"`。这里的 `DEVICE` 必须是上面同一行的 ADB 序列号，不能填 transport_id。启动回执、进程存在或空白首帧都不能证明 UI 可用。

## 空间截图与交互

只截获准的虚拟场景，先排除其他应用、账号和个人数据。每步使用新文件名。默认 1760×1400，实测可容纳本例上下两排窗口。下方 1600×900 适合单排，发现边缘被截断时重新取景。助手调用 `capture screenshot --spatial --size`，检查 PNG 文件头、尺寸和结束标记并输出摘要。还要打开原图确认实际内容。普通截图可能全黑。若空间图也黑，先等空间桌面、复核首屏和目标，再用新文件名截图。指定 `--layer-id` 取单层受 ROM 限制，遇到 `-1010` 时可在授权范围内省略该参数截全视场。

```sh
python3 -B "$DEMO" --avd "$AVD" --transport-id "$PICO_TID" capture ./first-view.png --size 1600x900
```

- **双窗**　先开 A 加 1，再开 B 加 2。再开 A，确认只切回已有窗口且读数仍为 1。主窗口关 A 后，B 仍为 2，再加到 3。最后用 B 自己的关闭按钮退出。
- **模型**　先开 B。看见行星后点 `Turn 30°`，对照环面、条纹和卫星的遮挡变化。12 次回到 0°。再开 A 检查两窗互不遮挡。复用 B 保留角度，关闭再创建从 0° 开始。从近处和斜上方观察，检查模型是否压住按钮。若遮挡，核对[视图深度和裁切](performance-and-ecs.md)。
- **输入**　优先用实际界面或可用的语义操作。确需[模拟眼手或手柄](https://github.com/Pico-Developer/PICO-Intelligent-Plugins/blob/42add1c4c9848b4e433086de1bcbbb1451ad5c58/pico-general-agentic-tools/skills/pico-emulator-usage/references/eye-hand-input.md)时，先确认只有目标 PICO 模拟器在运行，`pico-cli emulator input status --format json` 显示可用且空闲。记录原模式。坐标取当前 Qt 客户区内的 Guest 视口，左上角为原点，归一化到 0–1，排除标题栏，无需再乘 Retina 倍率。空间 PNG 的视场、比例或临时相机位姿可能不同。不要直接套用截图比例或硬编码点位。
- **复核**　一次只发一个操作。例如已确认按钮中心 `X`、`Y` 后执行 `pico-cli emulator input tap --source controller --hand right --x "$X" --y "$Y" --hold-ms 200 --format json`。`completed` 只表示主机完成派发。实测切换目标时可能命中上一个控件。对照新截图、焦点与实际值，再决定下一步。移动相机后重新校准。若预计画面会变而原图摘要不变，先暂停输入，检查模式、按钮位置和对应进程收到的事件。超时先查原操作，不盲目重试。
- **收尾**　用 `pico-cli emulator input mode "$ORIGINAL_MODE"` 恢复实际原模式并回读。临时切换过拍摄视角时按[命令参考](https://developer.picoxr.com/zh/document/pico-cli/command-reference/)用 `pico-cli camera reset --device "$DEVICE"` 与 `camera get` 核实恢复，仅处理自己的相机会话。需要关闭时用 `pico-cli emulator stop --avd "$AVD"`，保留镜像和 AVD。
