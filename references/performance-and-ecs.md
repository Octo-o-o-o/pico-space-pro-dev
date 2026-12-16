# 模型、渲染与资源生命周期

## 模型没显示时先定位在哪一步

单模型展示先评估 `SpatialModelView`。需要多个实体、复杂交互或自定义系统再用 `SpatialView` 与 ECS。为每个预期模型记录本次加载的结果，按进程和时间范围排除其他应用或上轮日志。日志标签出现次数不能证明加载成功。

1. **文件**　核对资源文件、大小、大小写和实际 APK 条目。排除 Git LFS 指针、下载错误页、未打包的外部贴图和不支持的扩展。用已知可显示的简单模型对照。`asset://` 路径与 `.bundle` 内场景名分别核对。
2. **加载**　记录开始、成功或原始异常、耗时和取消。API 返回、实体仍有效、资源已挂载、用户看见模型是四个检查点。
3. **场景**　确认实体已加入当前 `Scene`，用同位置简单几何体验证相机和容器。查父子层级、单位、缩放、朝向、包围盒、裁切、材质、光照和 Stage 沉浸值。检查 `ModelComponent.isVisible` 和 `entity.enabledInHierarchy`。6.3.4 迁移时旧 `enabled` getter 对应后者，读自身用 `selfEnabled`，写自身仍用 `enabled`。
4. **交互与恢复**　验证选中反馈、拖动方向、开关窗口、加载中离开、重建后重复操作。启动成功与场景验收分别记录。见[容器与手势](architecture-and-ux.md)。

**旋转时才消失**　检查[3D 内容文档](https://developer.picoxr.com/zh/document/spatial-sdk/add-3d-content/)中的裁剪节点顺序。示例用 `Modifier.rotate3D(degree = angle, axis = RotationAxis3D.Y).size(268.dp)` [旋转整个视图](https://developer.picoxr.com/zh/document/spatial-sdk/spatial-rotation/)，让裁剪体一起转动。需要单独操控实体时再用 `SpatialView`。用[带环行星](quickstart.md)检查正面、侧面、背面和回到起点时的遮挡。靠近后再检查模型是否盖住控件。

**正视正常，斜看挡住按钮**　[深度与布局](https://developer.picoxr.com/zh/document/spatial-sdk/depth-and-layout/)中，模型原点位于视图体积中心。仅改平面宽高时仍可能继承窗口深度。示例在 `size` 后加 `.requiredDepth(268.dp)`，把预览约束在与模型匹配的立方体内。在模拟器中将主窗口拖到视线下方，再打开 B 并转满一圈，检查控件与环面是否重叠。268 dp 是这个示例的取值，换模型须重新检查包围盒和裁切。

## 线程、取消与所有权

- Entity、Component 及场景变更回到主线程。`System.update` 和 `SpatialView` 的 `initial` / `update` 避免同步加载、阻塞等待、递归查找和逐帧分配。用 `Entity.loadSuspend` 或 `bundle.loadModelSuspend`，原始文件读取放到 I/O 线程。Compose 用稳定 key 管理副作用、监听和取消。
- [3D Gaussian Splatting](https://developer.picoxr.com/zh/document/spatial-sdk/3d-gaussian-splash/) 的 `GaussianSplattingComponent` 在主线程操作。耗时的资源加载放到 I/O 线程，`loadFromMemory` 使用有效且非空的 direct ByteBuffer，核对格式和读位置。回到主线程后先查 `entity.valid` 和任务是否过期。加载完成却无法交给实体的资源立即 `close()`，覆盖取消和异常路径。
- [资源引用](https://developer.picoxr.com/zh/document/spatial-sdk/resource-overview/)独立于 JVM 垃圾回收。`entity.destroy()` 释放该实体持有的引用，其他持有者可能仍在使用。仅在需要跨持有者生命周期保留时 `toGlobal()`，指定唯一所有者负责 `close()`。未挂载的资源也要释放。复用前检查 `valid`。注意 `MassProperties.generateByShapesAndMass` 等会消耗非全局 ShapeResource。
- [AssetBundle](https://developer.picoxr.com/zh/document/spatial-sdk/asset-bundle/) 可能在相同路径下共享缓存。停止接收新任务，等并行加载全部结束（取消也要等待结束），释放消费者后再关闭 bundle。不要在一个子任务的 `finally` 中关闭其他任务还在用的 bundle。
- 不可见时按需暂停视频、粒子、动画和物理。设置 ModelComponent 的 `isVisible = false` 只隐藏渲染，`entity.enabled = false` 会影响实体计算。自定义 `System.update` 的查询仍可返回禁用实体，需要时主动过滤 `enabledInHierarchy`。让停止和销毁路径都能安全清理，恢复时避免重复订阅。6.3.4 的 `AttachmentPanelStyle` 在挂载前配置。

## 先给资产定预算，再看实际帧

[空间文档索引](https://developer.picoxr.com/llmstxt/document/spatial/zh/llms.txt)中的《美术设计 / 性能建议》与 [SDK 性能优化](https://developer.picoxr.com/zh/document/spatial-sdk/app-performance-optimization/)用于估算。以下是设计建议，用真实场景实测调整。

| 统计对象 | Shared Space | Full Space |
|---|---:|---:|
| 每容器三角面 | 175,000 | 350,000 |
| 每容器 Draw Call / 活动 Entity | 15 / 30 | 30 / 60 |
| 单张贴图分辨率 | 2048² | 4096² |
| 单模型骨骼节点 | 72 | 120 |

通用 SDK 优化页建议每模型尽量 ≤72 根，单顶点权重骨骼 ≤4。场景内蒙皮网格数单独统计。重复几何优先实例化并共享不可变材质，静态照明优先烘焙或 IBL。减少大面积透明叠层、实时阴影、重复碰撞和不必要的 CCD。大资源可按格式配置 `noCompress`，比较包体、加载时延和内存峰值。

## 统一渲染性能排查

Kotlin Spatial 应用提交内容给 `com.pico.spatial.runtime`。以 90 FPS 为开发目标时每帧约 11.1 ms。[PXRC 验收](release-and-pxrc.md)按类别和测试时长单独判断。先固定设备、版本、焦点、场景、持续输入与预热时间。静止节能、非焦点降帧及其他应用会干扰归因。

| 现象 | 下一项检查 |
|---|---|
| 应用慢，引擎达标 | 主线程 `System_Update`、`LoadAsset`、Compose 重组、锁、Binder、冷启动初始化 |
| 两者接近且都慢 | 引擎 CPU 的提交、文字和材质切换，GPU 的透明覆盖、几何、纹理、光照与阴影 |
| 应用低于引擎，引擎也慢 | 先用最小场景或减少渲染负担复测，再定位应用侧耗时 |

用 Spatial Profiler 或本地 Perfetto 比较同一操作前后。引擎计数可能包含多个应用，不能直接和单容器资产预算相比。先隔离背景负载，再比较开关应用时的差值。记录帧时间分布、丢帧区间和内存趋势，保留异常段。ANR 按实际类型与日志排查。需要改变调试属性时遵循[设备验证](verification.md)。详见[常见瓶颈](https://developer.picoxr.com/zh/document/spatial-sdk/troubleshoot-common-bottlenecks/)。
