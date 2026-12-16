# 先做一局能结束、能重玩的空间游戏

先确认玩家会在哪里玩、能用哪种输入、哪些能力不可替代。约定一局的目标、失败反馈、重开和退出。固定视点、不要求走动的原型能尽早区分玩法、空间布局和输入问题。先用自己创作或获许可的资产。

| 已知条件 | 最小实验 | 下一步看什么 |
|---|---|---|
| 没有头显或 Android 环境，想先试玩法 | `game` 的桌面 WebGL 版本，键鼠或触屏 | 点空白会不会加分，目标是否挡住，能否重来 |
| PICO 浏览器，想验证 VR 或透视能力 | `webxr` 分开探测 VR / AR，再用 `game` 验 VR 命中 | [会话和输入诊断](web-and-engines.md) |
| Kotlin 空间应用，要在 Full Space 放可交互实体 | `stage` 用 Mixed Stage + SpatialView，保留平面入口 | [容器和生命周期](architecture-and-ux.md) |
| 已有 Unity、Unreal、OpenXR 工程，或玩法依赖复杂物理、关卡编辑器 | 保留原工程，用同一交互做一关空场景对照 | [锁定引擎、插件和运行模式](web-and-engines.md) |

以下都从目标项目根目录开始，Windows 命令见[开发环境](hosts.md)。输出到不存在的新目录。若项目已有循环、输入系统或测试，直接复用。

## 潮汐灯塔 · Tidekeeper

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" game ./tidekeeper
```

用支持 WebGL 的浏览器直接打开 [index.html](../assets/game/index.html) 的副本。无 npm、外部素材或网络请求。离线打开只测普通页面。需要沉浸时用可信 HTTPS 或[头显本机回环](verification.md)，先检查 `immersive-vr` 支持，再由玩家主动进入。

1. 鼠标或触屏点空白海面，进度应保持 0。点中金星，进度加一，原位置再点一次不加分。键盘用方向键选择、Enter 或空格收集。键盘辅助选中不验证射线精度。
2. 桌面按 `P` 暂停，确认输入冻结，继续后集齐六颗星。重开应回到 0，剩余目标恢复。在显示“进入 VR”的窄屏上通关，确认它与“再玩一次”都可点击。再测键盘、关声音、降低动态效果和切后台。
3. 头显中分别点空、命中、丢失追踪、恢复、切换输入源。验证左右眼、选中反馈、重玩和退出。让一只手指向目标，用另一只手点空，不能把悬停错当成提交。记录实际输入源和用户看到的结果。

**改玩法时先读[规则](../assets/game/logic.js)，再看[输入和会话](../assets/game/game.js)。** 桌面从画布包围盒换算坐标，XR 在 `select` 回调内用该事件的 `frame`、`inputSource.targetRaySpace` 和同一参考空间取姿态。变换矩阵提供射线原点和局部负 Z 方向。只接受前方最近的有效交点，已收集、暂停、无姿态或会话不可见时拒绝提交。[WebXR 规范](https://www.w3.org/TR/webxr/)与 [targetRaySpace](https://developer.mozilla.org/en-US/docs/Web/API/XRInputSource/targetRaySpace) 可核对生命周期和方向。

姿态矩阵缺项、分量非有限数或射线方向为零时跳过本次输入。快速退出再进入时，旧会话的参考空间请求可能延迟失败。确认新请求结束前桌面按键仍被禁用。

这里的射线只与候选球体相交。若加墙、道具或敌对目标，先比较遮挡几何的最近深度，测试透明物、前后重叠和射线起点在碰撞体内的情况。交互判定的半径可以与视觉半径不同，需验证小目标和近邻不会互相抢输入。

## Light Grove · 原生 Stage

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" stage ./light-grove &&
  (cd light-grove && gradle --offline :app:assembleOs63Debug)
```

[完整 Kotlin 入口](../assets/stage/app/src/main/java/org/example/lightgrove/Grove.kt)使用默认窗口、`Stage(id = "Grove")` 和 `StageStyle.Mixed`。包名为 `org.example.lightgrove`，另有 `os62` 变体。依赖和产物检查见[首次构建](quickstart.md)。Stage 需要独立验证 Full Space，桌面预览不覆盖这一步。

- **进出**　点击 Enter grove 前保留窗口。阻止重复打开，分别处理 Allowed、NotAllowed、Error 和协程取消，进入实际组合后初始化回合。系统关闭与主动退出都要让窗口可继续操作。区分每次进场重置、应用恢复和玩家存档。
- **实体**　在 SpatialView 的 `initial` 添加三个带交互和球形碰撞体的实体。`update` 只更新姿态、尺寸和指示环。点击实体和面板选项都交给 `Round.choose`。离场销毁仍有效的实体。若面板能玩、球体点不中，先对照目标实体、碰撞体、命中层级和窗口遮挡，再查游戏状态。
- **回放**　获准后在[具名模拟器](emulator.md)验证。按 `2` 命中、`3` 误选，进度应仍为 1/6 并显示提示。再按 `1 3 1 2 3` 完成，`R` 重玩、`H` 切换高度、`X` 退出。需有输入焦点。按键和面板用于隔离问题，另测真实手势与手柄。模拟器默认视点下切换坐姿可能使面板挡住球体，先移开面板，真机另核视高、距离和舒适度。

## 从样例走向一关完整游戏

- 拆分输入事件、回合状态和显示。记录随机种子、关卡版本和规范化动作，能重放命中、误选、取消、重复提交、最后一个目标和重开。失败时记录首次分歧，不采集原始眼动或环境影像。
- 连续运动按时间差更新。物理可用固定步长和有限追帧次数。追踪丢失、系统覆盖、摘戴和切后台时冻结交互，恢复首帧重置时间基准。倒计时是按有效游戏时长还是自然时间推进，要先决定并写入测试。
- 玩家视点跟随头部，避免强制平移、转向、抖动或遮住退出入口。提供坐姿路径、非颜色提示、音量控制和舒适退出。涉及真实环境时验证[权限和降级](capabilities.md)。
- 在目标设备记录刷新率、CPU/GPU 帧时、长帧、温控和丢帧。帧间隔约为 `1000 / Hz` 毫秒，应用还需给系统留余量。采样热区、复用临时向量和材质，避免每眼重复模拟。先测再调整特效、过绘和动态分辨率，详见[性能与 ECS](performance-and-ecs.md)。
- 验收至少覆盖首次进入、一局、重试、中断恢复和连续进出。分别写明规则测试、桌面浏览器、合成 XR、模拟器和实机结果。真实手势、立体深度、舒适度和持续性能需要佩戴验证。
