# 从空目录到第一个原型

先查目标目录的说明和现有工程，排除技能自带的 `assets/`、缓存与第三方样例。找到现有工程时复用其入口和测试。创建示例仅适用于明确需要新工程或独立对照的任务。不要在技能安装目录内编译。

## Kotlin 双窗口实验

验证一个具体假设。同一个窗口 id 能否同时保留两个独立实例，按 tag 复用和关闭其中一个？[示例源码](../assets/windows/app/src/main/java/org/example/windowpair/WindowPair.kt)使用 SpatialUI 默认窗口和两个带独立计数器的详情窗口。无需模型、Editor 或追踪权限。

从目标项目根目录执行。按实际安装位置修改 `SKILL`。需要 Python 3.9+、JDK 17、Gradle 8.10.2、Android SDK Platform 35 与匹配的 Build Tools，`ANDROID_HOME` 指向 SDK。示例固定 AGP 8.8.2、Kotlin 2.0.0，未附带 Gradle Wrapper、依赖或签名。CLI 与 Android Studio 均可打开已复制的项目。

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" windows ./window-pair &&
  (cd window-pair && gradle --offline :app:assembleDebug)
```

[复制脚本](../scripts/create_example.py)仅在已有父目录中新建目标，已存在就停止。再次编译只运行括号内的命令。没有缓存时先核实缺少的依赖与联网授权，获准后移除 `--offline`。不要把仓库解析失败当成 Kotlin 编译失败。

```sh
APK="$PWD/window-pair/app/build/outputs/apk/debug/app-debug.apk"
python3 -B "$SKILL/scripts/inspect_apk.py" --fail-on-experimental "$APK"
```

| 目标 | 在复制出的工程目录构建 | 本示例预期 |
|---|---|---|
| OS 6.3 | `gradle --offline :app:assembleDebug` | BOM 6.3.4，包 `org.example.windowpair`，严格模式 0 |
| OS 6.2 | `gradle --offline -PwindowPairSdk=6.2.8 :app:assembleDebug` | 独立应用 ID 后缀 `.os62`，design 依赖引入实验键，严格模式 1，仅用于调试 |

两种构建共用同一输出路径。切换前按版本保存需要保留的 APK 和 SHA-256，切换后重新检查。检查工具的退出 2 表示读取失败。以上只针对这个示例的固定依赖，参阅[兼容性与实验接口](routes.md)。正式开发先选择自己的应用 ID、资源和签名。

**可观察的验收步骤**　构建后先核对 SDK、包名和启动入口。获准在[核实的设备](verification.md)上运行时，打开 A，点一次 Add one。打开 B，点两次。再次打开 A，应看到原来的 1。回主窗口选择 Close A，确认 B 仍显示 2 且能继续操作。最后从 B 关闭自身。只完成构建时，窗口行为写 `NOT_RUN`。

若计数重置，先查 tag、Activity 重建和状态作用域。若两窗同时关闭，查是否误用只传 id 的重载。若只有空白窗口，核对 `<application>`、默认容器 metadata、非默认 DSL id 和内容入口。详见[容器与生命周期](architecture-and-ux.md)。

## 何时用官方模板

需要 Editor 场景、Volumetric 或 Stage 工程时优先查看 [PICO CLI 命令参考](https://developer.picoxr.com/zh/document/pico-cli/command-reference/)和已安装版本的 `pico-cli project create --help`。选择与目标系统匹配的 SDK。以下命令仅供已具备相应工具和创建授权的环境使用，指定新目录。

```sh
pico-cli project create --sdk-type spatial --template stage --sdk 6.3.4 \
  --name StageLab --package org.example.stagelab --dir ./stage-lab
```

检查实际生成目录、BOM 与 Wrapper 后再构建。CLI 的 `doctor` 可能刷新缓存，`--fix`、`--force`、全局 setup 和模拟器下载分别会改变环境或已有内容。只查文档、评审或编译已有工程时无需运行这些操作。
