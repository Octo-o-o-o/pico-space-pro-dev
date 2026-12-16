# 容器、交互与空间体验

适用于 Kotlin Spatial SDK 6.3 系列。先画出每个容器的入口、实例键、状态所有者、退出方式和需要释放的资源。Unity 和 Web 的运行模式另查[引擎与 Web](web-and-engines.md)。

## 选择空间与容器

| 需求 | 容器 | 设计和验证重点 |
|---|---|---|
| 多应用共存，2D 和浅景深 | Planar WindowContainer | 默认 1280×720×640 dp，深度固定 640 dp。检查前后裁切、缩放与返回 |
| 在有边界的体积内看立体物件 | Volumetric WindowContainer | 等比缩放。Manifest 表默认 960³ dp，DSL 表写 1280³ dp，显式给尺寸和单位。避免后方交互目标被挡住 |
| 应用独占 Full Space、需要原始追踪 | Stage | 全系统同时一个，可带窗口。提供易找到的出口，处理拒绝、切后台、重开与状态恢复 |

窗口默认位于 Shared Space。用 `context.getSelfSpaceState()` 区分 `UNKNOWN`、`SHARED_SPACE`、`FULL_SPACE`。`enforceSelfFullSpace()` 在条件不满足时会抛异常。别把打开请求成功当作[传感器已就绪](capabilities.md)。

## 启动、复用和关闭

1. 使用 SpatialUI 默认容器入口时，在 `<application android:name>` 注册 Application，在 `onCreate()` 调用 `launch`。模板扩展函数 `fun SpatialAppScope.mainApp()` 对应 `launch(SpatialAppScope::mainApp)`，普通函数 `fun mainApp(scope: SpatialAppScope)` 对应 `launch(::mainApp)`。在 DSL 注册容器。启动 Activity 继承 `SpatialLaunchActivity`，检查合并清单的 MAIN/LAUNCHER 和默认容器 metadata。只选一个 `DefaultWindowContainer` 或 `DefaultStage`。普通 2D 兼容入口可保留原 Activity，无需强加默认容器声明。不要占用系统 ID `PICO_SYSTEM_DEFAULT_WINDOWCONTAINER`。
2. Manifest 中的非默认容器须以相同 id 在 DSL 声明。一个容器实例关联一个 Activity 实例。只有将独立界面映射到多个容器时才拆分单 Activity 导航，多个实例可复用同一 Activity 类。自定义非默认容器可继承 `SpatialStubActivity` 或接入 `SpatialActivityDelegate`。让 SDK 管理内容与启动模式，避免额外 `setContentView`、`setContent` 和 `launchMode`。
3. [窗口声明](https://developer.picoxr.com/zh/document/spatial-sdk/register-window-containers/)中，`pico.spatial.windowcontainer.` 下核对 `id`、`style`（1 Planar，2 Volumetric）、`defaultsize`、`defaultsize.unit`、`resizetype` 和 `worldscaletype`。DSL 覆盖同名 Manifest 属性。最大尺寸约束需 `resizetype=2`，默认窗口不能指定打开位置。
4. [打开与关闭](https://developer.picoxr.com/zh/document/spatial-sdk/open-or-close-window-containers/)时，`openWindowContainer(id, tag, bundle)` 在 `tag == null` 时每次新建。`tag != null` 时按 id 和 tag 的组合复用已有实例。需要逐个关闭时从一开始就给稳定 tag，调用 `closeWindowContainer(id, tag)`。只给 id 会关闭该 id 的全部实例。在当前窗口可调用 `spatialNavigator.closeWindowContainer()` 只关自身。测试 A、B、再次 A，然后仅关 A，确认 B 的内容和焦点。
5. [Stage](https://developer.picoxr.com/zh/document/spatial-sdk/register-stages/) 的动态打开参数优先于 DSL，DSL 优先于 `pico.spatial.stage.` 的同名声明。在协程调用 `openStage()`、`closeStage()`，处理 `Allowed`、`NotAllowed` 和 `Error`，保留可返回的界面。样式打开后不可切换。Mixed 叠加现实，Progressive 的沉浸范围在声明时设定，0 时不渲染虚拟实体。Full 要准备虚拟环境和光照，排查纯黑画面先查这里。

**处理窗口重叠**　[双窗示例](../assets/windows/app/src/main/java/org/example/windowpair/WindowPair.kt)用 `placement` 找到主窗口，以 `Placement.left` 和 `Placement.right` 分配两个位置，锚点不存在时回退到 `Placement.none()`。`placement` 根据已有容器计算，`tag` 负责实例身份。先开 B 再开 A、关闭左侧再重开也要试一次，验证空位能复用且主窗口按钮仍可操作。32 dp 间距是示例选择，手动移动后还需复查。

参见[默认容器](https://developer.picoxr.com/zh/document/spatial-sdk/about-the-default-spatial-container-and-default-activity/)与[自定义 Activity](https://developer.picoxr.com/zh/document/spatial-sdk/customize-the-activity-for-spatial-containers/)。

[Light Grove](games.md) 演示默认窗口打开 Mixed Stage，在 SpatialView 添加和释放实体。先用面板或键盘核对回合，再独立验证碰撞体和空间手势。切换视高后检查原有窗口有无遮挡。

## 生命周期与恢复

- [窗口](https://developer.picoxr.com/zh/document/spatial-sdk/manage-the-lifecycle-and-state-of-window-containers/)最小化通常经过 `ON_PAUSE → ON_STOP`，关闭还会 `ON_DESTROY`。用 `isFocused`、`isOnstage`、`isSighted` 分清焦点、完整可见和部分可见。遮挡未必引发停止事件。
- [Stage](https://developer.picoxr.com/zh/document/spatial-sdk/manage-the-lifecycle-and-state-of-stages/) 关注 `isFocused`。显式关闭可能直接触发 `ON_DESTROY`。在停止时暂停仅可见时需要的任务，在销毁或取消时也做幂等清理，重入后只恢复一份监听、音频和追踪。
- [Recenter](https://developer.picoxr.com/zh/document/spatial-sdk/container-recenter-events/) 在容器内注册，主线程通知，不补发历史事件。由应用重排场景。测试后台再进入、重复复位与加载中关闭。

## 坐标与手势

| 参照空间 | 原点、单位与方向 |
|---|---|
| Window 的 View / Compose | 背面左上，虚拟 px，左手系，Y 向下。布局用 dp |
| Window 的实体空间、SpatialView 的 3D 空间 | 包围体中心，米，右手系，Y 向上，+Z 朝观察者。实体还受父级变换影响 |
| Stage | 打开时头显下方的地面，米，Y 向上。重新打开或复位后重新确认参照 |

跨空间优先用 [`convertPosition`、`convertTransformTo`](https://developer.picoxr.com/zh/document/spatial-sdk/convert-coordinate-space/)。拖动用转换后的终点减起点，位置和增量要分清。只有轴对齐且手动映射 `dragAmount` 时才按 `LocalDensity`、`LocalPhysicalLengthConverter` 完成 px → dp → 米和 Y 翻转。SDK 已转换后不要再翻转。用带旋转和缩放的父节点复测。

普通实体的命中检测先查 `CollisionComponent` 与 `InteractableComponent`，再查碰撞体大小、遮挡和目标过滤。`SpatialModelView` 会给模型及子实体自动补组件。用 `HoverEffectComponent` 给反馈，`AccessibilityComponent` 描述作用。多个阻塞式检测器建议分开写在独立 `pointerInput` 中，复合变换优先查 `detectSpatialTransformGesture`。验证近触、远捏、手柄与取消路径，保留系统手势和应用内返回。参见[空间手势](https://developer.picoxr.com/zh/document/spatial-sdk/spatial-gestures/)。

## 佩戴体验检查

- 按 [PICO Design / Cloud Crystal](https://developer.picoxr.com/zh/document/spatial-design/) 设计。避免突然遮挡全景、未预告的大范围位移、强制移动相机和暗场高饱和大色块。进入沉浸前预告，过渡用淡入淡出。核心内容建议放在 65°×40° 内，交互热区建议至少 56×56 dp。
- 建议正文字号至少 12 sp，小号 CJK（≤17 sp）优先 Medium。长段落每行尽量在 50 个汉字以内。透视背景上检查对比度，避免毛玻璃层层叠加。设计组件名要对照实际 SDK 符号。
- [Display P3](https://developer.picoxr.com/zh/document/spatial-sdk/display-p3-color-space/) 分别核对源素材、位图解码、矢量画笔与独立 Dialog/Sheet 的广色域窗口。近距锐度、浮起效果、颜色、疲劳与复位体验留给真机佩戴验证，记录渲染选项和背景条件。
