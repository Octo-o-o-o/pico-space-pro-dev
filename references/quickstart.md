# 从空目录到第一个原型

先查目标目录的说明和现有工程，排除技能自带的 `assets/`、缓存与第三方样例。找到现有工程时复用其入口和测试。创建示例仅适用于明确需要新工程或独立对照的任务。不要在技能安装目录内编译。

## 选一个最小示例

在目标项目根目录运行 `python3 -B "$SKILL/scripts/create_example.py" 类型 ./新目录`。下文的 `SKILL` 指向本技能。Windows PowerShell 用 `python -B "$Scripts\create_example.py" game .\tidekeeper`，变量定义和环境自查见[开发环境](hosts.md)。

| 类型 | 目标 | 首个可观察结果 |
|---|---|---|
| `game` | [潮汐灯塔](games.md)，无依赖 WebGL / WebXR 游戏 | 打开 `index.html`，点空白不加分，收集六颗星后重玩 |
| `stage` | [Light Grove](games.md)，Mixed Stage + SpatialView | 进入 Full Space，误选不加分，完成并退出 |
| `windows` | 下文的 Android 双窗口，可带 GLB | 同一个窗口 id 的 A、B 独立计数或旋转模型 |
| `hands` | [Hand Signal](capabilities.md)，可选手部追踪诊断 | 未授权也能计数，主动开启才进行限时状态检查 |
| `webxr` | [VR / AR 探针](web-and-engines.md) | 分别检查支持、请求、首帧和选择事件 |
| `webspatial` | [Tide Desk](web-and-engines.md)，React 空间计时器 | 锁定依赖构建，核对平面回退，再测独立空间窗口 |

三个 Android 示例可附加 `--application-id org.example.myapp` 设置独立应用 ID。双窗与 Stage 游戏的 `os62` 仍追加 `.os62`。`hands` 只用 6.3.4，执行 `:app:assembleDebug`。该选项保留源码包与 namespace。只有 `windows` 接受 `--model`。示例包含源码和许可，自备素材的使用权另核。准备上架时另看[图标与发布检查](release-and-pxrc.md)。

## Kotlin 双窗口实验

验证一个具体假设。同一个窗口 id 能否同时保留两个独立实例，按 tag 复用和关闭其中一个？[示例源码](../assets/windows/app/src/main/java/org/example/windowpair/WindowPair.kt)使用 SpatialUI 默认窗口和两个带独立计数器的详情窗口。无需模型、Editor 或追踪权限。主窗口居中，首个详情窗放左边，第二个放右边。没有头显时可按[官方模拟器实测流程](emulator.md)运行。

从目标项目根目录执行。按实际安装位置修改 `SKILL`。需要 Python 3.9+、JDK 17、Gradle 8.10.2、Android SDK Platform 35 与匹配的 Build Tools，`ANDROID_HOME` 指向 SDK。示例固定 AGP 8.8.2、Kotlin 2.0.0，未附带 Gradle Wrapper、依赖或签名。CLI 与 Android Studio 均可打开已复制的项目。

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" windows ./window-pair &&
  (cd window-pair && gradle --offline :app:assembleOs63Debug)
```

[复制脚本](../scripts/create_example.py)仅在已有父目录中新建目标，已存在就停止。再次编译只运行括号内的命令。没有缓存时先核实缺少的依赖与联网授权，获准后移除 `--offline`。不要把仓库解析失败当成 Kotlin 编译失败。

### 复核已建工程

首次构建后可直接检查 APK。再次接手时按以下顺序核对同一个变体。盘点会列出两个 BOM 声明。`dependencyInsight` 应解析到 6.3.4，随后构建并读取这个变体的产物。确认工程可信后再运行 Gradle。若外部工具只匹配 `variantName=debug`，请直接核对所选目录里 `output-metadata.json` 的 `variantName`、`applicationId` 与 `elements[].outputFile`，不要挑最新的 APK 猜测变体。

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
APK="$PWD/window-pair/app/build/outputs/apk/os63/debug/app-os63-debug.apk"
python3 -B "$SKILL/scripts/inspect_project.py" ./window-pair &&
  (cd window-pair && gradle --offline :app:dependencyInsight \
    --configuration os63DebugRuntimeClasspath --dependency com.pico.spatial:bom \
    :app:assembleOs63Debug) &&
  python3 -B "$SKILL/scripts/inspect_apk.py" --fail-on-experimental \
    --expect-sdk 6.3.4 --expect-package org.example.windowpair --pico-os 6.3 "$APK"
```

| 目标 | 在复制出的工程目录构建 | 本示例预期 |
|---|---|---|
| OS 6.3 | `gradle --offline :app:assembleOs63Debug` | BOM 6.3.4，包 `org.example.windowpair`，严格模式 0 |
| OS 6.2 | `gradle --offline :app:assembleOs62Debug` | 独立应用 ID 后缀 `.os62`，design 依赖引入实验键，严格模式 1，仅用于调试 |

两个版本的 APK 分目录保存。OS 6.2 用 `os62DebugRuntimeClasspath` 解析依赖，预期 BOM 6.2.8。构建 6.2 版后，在目标项目根目录核对以下条件。预期只有实验键不符，另三项都应为 `MATCH`。工具返回 2 表示读取失败，3 表示存在未知项且无明确不符。保留需要追溯的 APK 和摘要，每次重建同版本会覆盖旧包。

```sh
python3 -B "$SKILL/scripts/inspect_apk.py" --fail-on-experimental \
  --expect-sdk 6.2.8 --expect-package org.example.windowpair.os62 --pico-os 6.2 \
  window-pair/app/build/outputs/apk/os62/debug/app-os62-debug.apk
```

若复查的是已交付的文件，另加 `--expect-sha256` 和之前独立留存的摘要。上述预期只针对示例的固定依赖，参阅[兼容性与实验接口](routes.md)。示例固定 `targetSdk = 35`，较新工具可能提示 `OldTargetApi`。发布时按实际目标平台核对 API、应用 ID、分层图标和签名。

**可观察的验收步骤**　构建后先核对 SDK、包名和启动入口。获准在[核实的设备](verification.md)上运行时，打开 A，点一次 Add one。打开 B，点两次。再次打开 A，应看到原来的 1。回主窗口选择 Close A，确认 B 仍显示 2 且能继续操作。最后从 B 关闭自身。只完成构建时，窗口行为写 `NOT_RUN`。

若计数重置，先查 tag、Activity 重建和状态作用域。若两窗同时关闭，查是否误用只传 id 的重载。若只有空白窗口，核对 `<application>`、默认容器 metadata、非默认 DSL id 和内容入口。详见[容器与生命周期](architecture-and-ux.md)。

### 可选的模型对照

用[标准库脚本](../scripts/make_planet.py)生成带环行星与两颗卫星。已有模型时跳过生成，替换 `--model` 参数。模型版与双窗版可以并存。6.3 模型版包名为 `org.example.windowpair.model`，6.2 模型版包名为 `org.example.windowpair.model.os62`。同一变体换模型仍是同一包，已有安装时先确认目标与覆盖范围。

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/make_planet.py" ./orbit.glb &&
  python3 -B "$SKILL/scripts/create_example.py" windows ./window-model --model ./orbit.glb &&
  (cd window-model && gradle --offline :app:assembleOs63Debug) &&
  python3 -B "$SKILL/scripts/inspect_apk.py" --fail-on-experimental \
    --expect-package org.example.windowpair.model --expect-sdk 6.3.4 --pico-os 6.3 \
    window-model/app/build/outputs/apk/os63/debug/app-os63-debug.apk
```

使用有权使用的自包含 GLB 2 文件。`create_example.py` 检查头、总长度、分块对齐、首个 JSON 块（至多 16 MiB）、内置二进制长度、`bufferView` 范围和图片引用。拒绝重复的 JSON 键、`NaN` / `Infinity` 常量及标准 `buffers` 或 `images` 中的外部 URI。压缩扩展、数据内容、完整 glTF 语义及运行时渲染另验。模型复制到 `app/src/main/assets/models/card.glb`。检查 APK 中原样未压缩的 `assets/models/card.glb`。自备模型的许可单独确认。

先开 B，加载成功后点 `Turn 30°`，对照环面和卫星的变化。每次绕 Y 轴转动 30°，12 次回到 0°。另开 A 做计数对照。再次打开尚存在的 B 应保留角度，关闭后重开应回到 0°。快速成功时加载提示可能来不及显示。若成功但仍空白，检查[模型变换、视野、光照与裁切](performance-and-ecs.md)。打包一致只能确认文件传递。

## WebXR 浏览器实验

无需 Android 工具链。用[浏览器探针](web-and-engines.md)分别检查 VR 和 AR、用户激活、每帧视图数与选择事件。

## 何时用官方模板

要对照官方工程结构、使用 Editor 场景或 Volumetric 时，先查看 [PICO CLI 命令参考](https://developer.picoxr.com/zh/document/pico-cli/command-reference/)和已安装版本的 `pico-cli project create --help`。选择与目标系统匹配的 SDK。以下命令仅供已具备相应工具和创建授权的环境使用，指定新目录。

```sh
pico-cli project create --sdk-type spatial --template stage --sdk 6.3.4 \
  --name StageLab --package org.example.stagelab --dir ./stage-lab
```

检查实际生成目录、BOM 与 Wrapper 后再构建。CLI 的 `doctor` 可能刷新缓存，`--fix`、`--force`、全局 setup 和模拟器下载分别会改变环境或已有内容。只查文档、评审或编译已有工程时无需运行这些操作。
