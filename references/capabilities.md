# 追踪、环境感知与 SpatialML

以下以 Kotlin Spatial SDK 为准。另查 [Web 与 Unity 的接口](web-and-engines.md)。先确定功能需要的是交互事件、原始传感器数据、受保护显示，还是应用中的计算结果。只取最少数据。单独说明采集、读入应用、持久化与传输的用途和权限。

## 先判断数据为何不可用

普通点击、系统悬停和捏合反馈优先使用 UI 事件、`spatialHoverEffect` 或 `HoverEffectComponent`。仅为高亮无需申请原始视线权限。系统能完成选择也不能证明应用已获得眼动或手部数据。

对 [DataProvider](https://developer.picoxr.com/zh/document/spatial-sdk/instructions-on-data-provider/) 依次检查空间状态、授权、硬件和有效样本。

- `start()` 返回 `PENDING` 或 `state == PENDING` 时，Provider 已启动但数据未就绪。此时读取 `supportState`，避免循环重启。条件满足后观察是否进入 `STARTED`。
- `NOT_IN_FULL_SPACE` 提示进入 Stage，`WITHOUT_PERMISSION` 提供说明与降级，`DEVICE_NOT_SUPPORTED` 查配对、模式和设备支持。`SUPPORTED` 后仍要检查新样本、时间戳和有效性。
- 使用 `latestData`、监听或 `dataFlow` 其中合适的一条。追踪位姿在 Stage 空间，应用到局部实体前先转换。离开、撤权或丢跟踪时停用陈旧数据并解除订阅。最后一个使用者退出时由所有者调用 `stop()`。重新进入后验证不会重复订阅。

## 手部诊断示例 · Hand Signal

仅为眼手选择、高亮或手柄按钮时先用 UI 事件。需要查看追踪状态时，另建 `hands` 工程。使用 JDK 17、Gradle 8.10.2、Platform 35 和 BOM 6.3.4，只有一条 SDK 路径。工具准备见[宿主环境](hosts.md)。从目标项目根目录执行。

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" hands ./hand-signal &&
  (cd hand-signal && gradle --offline :app:assembleDebug) &&
  python3 -B "$SKILL/scripts/inspect_apk.py" hand-signal/app/build/outputs/apk/debug/app-debug.apk \
    --expect-package org.example.handsignal --expect-sdk 6.3.4 --pico-os 6.3 --require-launcher \
    --check-signature --check-alignment --check-elf-16k --fail-on-experimental
```

[完整入口](../assets/hands/app/src/main/java/org/example/handsignal/HandSignal.kt)遵循[运行时权限流程](https://developer.android.com/training/permissions/requesting)。默认窗口只用普通事件。源码清单仅申请 `com.picovr.permission.HAND_TRACKING`，检查成品时还可能看到 AndroidX 生成的本包动态接收器权限。安装与传感器授权分别核对。

1. **不授权**　首屏不应主动弹权限框。点击 Tap test 或窗口有焦点时按 `T`，计数加一。此时无需追踪数据。获准测试拒权时再点 Allow hand access 并拒绝，确认还能操作普通按钮，且没有重复请求。
2. **明确授权后**　允许访问、进入 Full Space、点击 Check for 10s 是分开的动作。进入空间本身不会启动 Provider。一次检查只调用一次 `start()`，显示 `state`、`supportState` 和剩余时间。`PENDING` 时先读原因。收不到数据、拒权和不支持分开判断。
3. **观察**　[状态逻辑](../assets/hands/app/src/main/java/org/example/handsignal/Signal.kt)只暂存左右手 aim / pinch 的就绪位和本地收样时间。`ready` 表示数据可用，不等同于发生捏合。超过 500 毫秒未收到新样本时不再显示上次结果。这是示例的 UI 阈值，不能代表传感器测量时刻、设备时延或 SDK 保证。
4. **停止**　测试 Stop、Exit、切后台、到时、撤权及重新进入。停止订阅并调用 `stop()`，回到普通按钮。示例不落盘、不打印、不上传姿态。真实追踪精度、左右手遮挡和恢复仍需获得授权的真机。模拟器的主机摄像头联动是另一项采集行为。

只有调试包已安装且获准启动时，才能按[模拟器指南](emulator.md)用 `launch hands`。应用默认 ID 为 `org.example.handsignal`，可在创建时用 `--application-id` 更改。此模板未提供 `os62`。

## 能力与条件

下表中的追踪指原始数据。权限简称均以前缀 `com.picovr.permission.` 展开。依据 [SDK 更新说明](https://developer.picoxr.com/zh/document/spatial-sdk/release-notes/)，6.2.8 起手部与 MR 空间数据需在清单声明之外获得运行时授权。视线按其专题处理。

| 目标 | 前置条件 | 最小验证 |
|---|---|---|
| 头显、[手柄](https://developer.picoxr.com/zh/document/spatial-sdk/controller-tracking/) 位姿与按键回调 | Full Space | 区分位姿、按键和系统返回。`onControllerAction` 在高频非主线程运行，更新 UI/ECS 前切回主线程 |
| [手部](https://developer.picoxr.com/zh/document/spatial-sdk/hand-tracking/) | Full Space + `HAND_TRACKING` | 分别检查左右手、关节、捏合与指向。pinch 和 aim 各查 `isReady`，复测遮挡与恢复 |
| [视线](https://developer.picoxr.com/zh/document/spatial-sdk/eye-tracking/) | Full Space + `EYE_TRACKING` 声明和动态授权 | 依据 `EyePose` 位置、旋转、时间戳和坐标转换判断，排除初始占位数据 |
| 全身动捕或独立追踪 | Full Space、对应追踪模式与配对的追踪器 | 校准、掉线、重连与模式切换 |
| [平面](https://developer.picoxr.com/zh/document/spatial-sdk/plane-detection/)与[网格](https://developer.picoxr.com/zh/document/spatial-sdk/spatial-mesh/) | Full Space + `SPATIAL_DATA` | 区分拒权、未检测、丢失跟踪。由系统发现平面与网格，按需开启遮挡或碰撞 |
| [空间锚点](https://developer.picoxr.com/zh/document/spatial-sdk/spatial-anchor/) | Full Space，`WorldTrackingManager`，按实际调用单独核实权限 | 只加载本应用创建的锚点。创建会持久化，`loadAnchor` 传空数组会加载全部。测试用指定 UUID 验重定位，通过 `subscribeAnchorUpdate` 跟随更新并同步实体变换，离开时取消订阅。只清理获准删除的测试对象 |
| [键盘追踪](https://developer.picoxr.com/zh/document/spatial-sdk/pico-keyboard-tracking/) | `SPATIAL_DATA`、受支持的 PICO 键盘或触摸板 | 保持在视野内，测试遮挡后恢复。蓝牙输入和空间追踪分别验证 |

## SpatialML 的数据边界

SpatialML 在设备的系统服务中执行图。先按[隐私声明](https://developer.picoxr.com/zh/document/spatial-sdk/spatialml-privacy-statement/)列出输入来源、算子、最终消费者。空间模式与输出隐私模式分开决定。

- **只要画面**　优先用受保护的场景输出。针对文档中的直显路径，不需要为回读申请相机权限，应用取不到原图或推理值。按[容器说明](https://developer.picoxr.com/zh/document/spatial-sdk/spatialml-concepts/)，受保护容器与应用场景隔离，应用处于 Full Space 时该容器隐藏。`ContainerType.DISABLED` 不授予回读权限。
- **应用要读取结果**　只在需要时引入 `readback`。双目 VST 派生数据回读先获 `android.permission.CAMERA`，深度或空间定位数据检查 `SPATIAL_DATA`，麦克风等输入另外核实。分数、关键点和位姿也可能来自相机。拒绝或撤销后停止相应读取，提供受保护路径或无感知降级。测试权限时确认设备处于正常授权环境。设备级调试例外下的回读成功不能证明正式权限流程有效。
- **需要落盘或外发**　另核对用户同意、最小字段、去向、保留期和删除方式。示例默认用合成数据。日志仅留状态、计数、错误类别和延迟，不记录真实坐标、图像、网格或校准数据。

[独立指南](https://developer.picoxr.com/llmstxt/document/spatial/zh/llms.txt)的部分示例按 6.2.8 编写。核对实际 BOM、方法签名、[实验接口与最终清单](routes.md)。旧 QNN 示例先对照更新说明，新版按 LiteRT 的模型契约和可用后端检查，不能从模拟器推定 NPU 性能。

1. 在一个 Session 内固定相机分辨率。检查张量形状、dtype、通道、生命周期和图依赖。跨进程读取放在异步路径，限制作业积压。
2. `submit` 表示入队，`Deferred<RunTask>.await()` 只得到句柄。另查图执行、数据发布和呈现是否完成。读取同一批次的序号、有效位和时间戳，排除过期或混批数据。
3. 按 6.2.8 回读契约从 `GlobalTensor` 读取，在 `TensorContent.use` 作用域内复制需要的值，关闭后不保留映射缓冲区。先停止新提交，再取消采集并释放快照。不要猜测 SDK 存在的释放或等待方法。

## 模拟器能回答什么

安装、选机与输入验证见[模拟器实测](emulator.md)。[模拟器差异页](https://developer.picoxr.com/zh/document/spatial-toolkit/understand-difference-between-emulator-device/)列出 SpatialML 不支持，独立前置指南允许部分镜像做模拟输入实验。记录镜像、运行时、输入来源和实际跑到的步骤。可验证窗口、状态迁移、降级以及实际支持的模拟逻辑。双目深度、眼手精度、真实重定位、加速器性能、温控和舒适度须由[真机验证](verification.md)。
