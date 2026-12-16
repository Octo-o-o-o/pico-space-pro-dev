# Web 与引擎路线

## 先确定运行在哪里

[OS 6 Web 平台](https://developer.picoxr.com/zh/document/web/web-platform/)区分 PICO 浏览器标签页、独立 Web App Runtime 与嵌入式 WebView。记录实际浏览器/内核、启动方式和功能探测结果。内核可独立更新。`PicoBrowser`、`PicoWebApp`、`WebSpatial` 和 `wv` 只能辅助识别，兼容 UA 片段不能确认硬件。

- 需要浏览器内沉浸，用 WebXR。需要 React 的空间窗口与 DOM 增强，核对 WebSpatial Runtime。两项可分别探测。
- [原生网页交互](https://developer.picoxr.com/zh/document/web/interaction/)优先使用语义按钮与链接，提供焦点和键盘路径。系统悬停不保证网页获得连续注视位置或 CSS hover。眼手捏合时可先出现 `pointerdown`，释放后可能产生兼容事件和 `click`。让一次动作只提交一次，处理取消和拖动。
- 窗口受系统管理。失去焦点或移出视野可能降帧、节流甚至冻结。检查 `visibilitychange`、状态恢复和时间差，避免恢复时动画突跳。

## 可复制的浏览器探针

在目标项目根目录使用已有 Python 3.9+，选择空闲端口。只服务[这个例子](../assets/webxr/index.html)，不要把项目根目录或私有文件暴露给 HTTP 服务。

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" webxr ./xr-probe &&
  python3 -m http.server 18765 --bind 127.0.0.1 --directory ./xr-probe
```

在本机访问 `http://127.0.0.1:18765/`。终端按 Ctrl+C 停止。头显可按授权使用[设备回环](verification.md)或受信任的 HTTPS 环境。刷新页面会清空计数。再次启动服务器只执行第二条命令中的 `python3 -m http.server …`。

[脚本](../assets/webxr/app.js)只有在点击受支持的模式后才请求会话。[每帧](https://developer.mozilla.org/en-US/docs/Web/API/WebXR_Device_API/Rendering)按视图矩阵绘制菱形，位于初始局部原点前方 1.5 米。收到任意 `select` 事件时变色，未做射线命中检测。系统退出后读出具有姿态的帧数、最近一次视图数和选择次数。它们只说明代码运行到了哪些步骤。若没有可用会话，页面应明确提示，保留可读的平面说明。

需要命中判定和完整回合时，改用[潮汐灯塔](games.md)。探针复用图形上下文，处理初始化失败、退出被拒绝和缺失退出事件。回到桌面后检查能否重新进入，旧会话的延迟回调不得结束新会话。前端恢复只说明页面可操作，若系统仍显示旧会话，先从系统退出再测。

## WebXR 最小验收

按[平台能力说明](https://developer.picoxr.com/zh/document/web/webxr/)和 [requestSession 契约](https://developer.mozilla.org/en-US/docs/Web/API/XRSystem/requestSession)依次测，记录最先失败的一步。

1. 在**实际打开页面的设备**检查 `isSecureContext` 与 `navigator.xr`。使用可信 HTTPS 或设备自己的 localhost。普通局域网 HTTP 不能作为可靠的沉浸环境。内嵌页面还要检查 `xr-spatial-tracking` 的权限策略。
2. 分别查询 `isSessionSupported("immersive-vr")` 和 `isSessionSupported("immersive-ar")`。记录 false 与异常的差别。预先完成探测，在明确的用户点击处理器内直接发起 `requestSession`，避免异步等待消耗激活。只把不可缺的能力列为 required。
3. 使用兼容的 WebGL 上下文和 XR 图层。申请合适的 reference space，在 `session.requestAnimationFrame` 中取 `getViewerPose`。允许暂时无 pose。逐个遍历 `pose.views`，使用各自的 viewport、投影和视图矩阵。记录有效帧和每帧视图数量。
4. 分别验证输入源变化、`select` 和目标命中。`targetRayMode` 单独不能证明输入硬件。AR 另测透视、hit test、平面或锚点。退出、拒绝、切到后台与重新进入都应恢复可操作的平面界面，避免重复循环。
5. [性能建议](https://developer.picoxr.com/zh/document/web/webxr-performance/)优先 GLB/glTF、压缩纹理、按需加载和减少逐帧分配。2026-12 核对的 PICO 文档仍将会话内 WebGPU、OS 6 的 `transient-pointer` 和全身追踪列为受限或待支持。按实际版本检测，OTA 计划不能计为通过。

模拟器中的 `10.0.2.2` 是[访问宿主机的地址](https://developer.android.com/develop/ui/views/layout/webapps/access-local-server)。先查服务器监听、允许的 Host 和具体 Runtime。独立 Web App 本地预览的 HTTP 例外不能证明 WebXR 拥有安全上下文。真机调试可在获准后做[单设备回环映射](verification.md)。

## WebSpatial

1. 按[快速入门](https://webspatial.dev/docs/introduction/getting-started)核对已安装的 `@webspatial/react-sdk`、锁文件、JSX runtime 和构建配置。2.x 示例中的 `SpatialBoot` 要先查安装版本的导出，例如 Playground 的 1.7.0 版本未导出该组件。不要臆造运行时检测 API。
2. [最小 PWA](https://webspatial.dev/docs/how-to/minimal-pwa) 正式部署使用 HTTPS，在每个 HTML 入口链接 Manifest 并以 JSON MIME 提供。检查 `name` 或 `short_name`、`start_url`，`display` 取 `standalone` 或 `minimal-ui`。提供 `any` 和不透明、无圆角、至少 1024² 的 `maskable` 图标。隐藏系统导航时提供应用内返回。
3. 用本地 SDK 联调时先记录依赖、锁文件、环境配置和已有 override。优先在独立副本上切换，逐包核对实际解析路径。中途失败只恢复本次改动。
4. 在支持的 PICO 版本上用“以独立应用运行”验证 URL，分别观察普通标签页回退和独立运行的实际空间效果。用实际页面的标题、最终 URL 和窗口形态回读，点击“打开”或服务器返回 200 都不足以确认目标页已进入独立窗口。React 使用引用访问空间元素，空间属性更新遵循运行时限制。验证多窗口、前后台和重开。商店网页能否提交另看[Web 首发](release-and-pxrc.md)。

### 计时器 Tide Desk

从目标工程根目录创建。需要 Node.js 22.14+ 和 npm，推荐 Node 24。确认允许获取锁文件里的公开依赖后，缺少缓存时才去掉 `--offline`。PowerShell 可用 `npm.cmd` 分行执行，每步检查 `$LASTEXITCODE`，`python3` 改用 `python`。

```sh
SKILL="$PWD/.agents/skills/pico-space-pro-dev"
python3 -B "$SKILL/scripts/create_example.py" webspatial ./tide-desk &&
  npm ci --prefix ./tide-desk --ignore-scripts --offline &&
  npm run build --prefix ./tide-desk &&
  python3 -m http.server 18765 --bind 127.0.0.1 --directory ./tide-desk/dist
```

[React 入口](../assets/webspatial/app.jsx)锁定 [WebSpatial React SDK](https://registry.npmjs.org/@webspatial%2freact-sdk/latest) 与 Core 2.0.0。JSX 使用 SDK runtime。对照 `SpatialBoot`、`enable-xr` 和 [`--xr-back`](https://webspatial.dev/docs/api/react-sdk/css-api/back)。[构建脚本](../assets/webspatial/build.cjs)生成 PWA 图标和静态包。只服务 `dist`，访问 `http://127.0.0.1:18765/` 和 `/?flat`。确认选时长、开始、暂停、继续、重置、后台恢复和到时状态。计时同时核对系统时间和单调时钟，后台恢复时按截止时间校准，时钟回拨和暂停都不应增加剩余时间。刷新页面会重置。独立 Web App 另查层次、交互和窗口恢复。

## Unity、Unreal、Native OpenXR

Unity 项目先核对 `ProjectSettings/ProjectVersion.txt`、`Packages/manifest.json` 和 `Packages/packages-lock.json`。`com.bytedance.pico.xr`、`com.bytedance.pico.spatialadapter` 和 `com.unity.xr.openxr` 可以同时存在。Git 依赖记录解析后的提交号，再从实际包查版本。空设置目录、包名、分支名或单个配置文件不足以确定启用模式。核实 Android 目标的 Provider、Loader、项目设置和实际场景。参考 [PICO Unity SDK Skills](https://github.com/Pico-Developer/PICO-Unity-SDK-Skills)。

| 路线 | 选择条件和首要检查 |
|---|---|
| Unity PICO Spatial | 由 Spatial Engine 统一渲染，适合 Shared Space 和轻量 3D。先核对相机、显示模式、运行时实例化、材质、光影、音频与组件支持。不要默认复用 VR Template |
| Unity PICO XR | 沉浸式自渲染、需要 PICO 专属扩展。核对插件、Android Build Support、设备与输入模式 |
| Unity OpenXR | 优先标准 OpenXR 接口。逐项核对所需扩展和交互配置 |
| Unreal | 先区分 PICO Spatial 与 XR 插件，核实 UE 版本、构建目标、渲染和部署。参见[插件快速入门](https://developer.picoxr.com/zh/document/pico-unreal-pico-spatial-guide/get-started-with-unreal-pico-spatial/) |
| C/C++ Native OpenXR | 明确使用的 Loader、目标设备与运行系统，初始化后枚举扩展、验证实例/会话与输入。扩展缺失时降级或报告阻塞 |

按[环境要求](https://developer.picoxr.com/zh/document/pico-unity-quickstart/software-and-hardware-requirements/)，Unity PICO Spatial 对应 6000.0 或 6000.3，PICO XR 和 Unity OpenXR 从 2022.3.15f1 起。UE Spatial 指南对应 UE 5.7 或 5.8、Windows 或 macOS，勾选 Android 目标平台，示例项目名和路径避免中文。

[Unity 专题索引](https://developer.picoxr.com/llmstxt/document/unity/zh/llms.txt)的 PICO Spatial 模式列出了几处运行风险。Main Camera、Volume Camera 各限一个。Prefab 先导出和注册，实例化放在 `Start()`，在 `Awake()` 创建对象可能崩溃。更改场景层级后重新导出。不要在运行时切换显示模式或 Collider 类型。

查 [Unity 模式说明](https://developer.picoxr.com/zh/document/pico-unity-quickstart/about-the-pico-unity-sdk/)和[能力矩阵](https://developer.picoxr.com/zh/document/pico-unity-quickstart/functionalities-supported-by-each-development-mode/)。若手柄等专题与概览不一致，记录包版本、模式与实测结果。[Unity SpatialML](https://developer.picoxr.com/zh/document/pico-unity-spatialml/reference-core-api/) 的 PICO XR 与 Spatial 模式共用高层接口，后端和容器配置随模式变化。旧 SecureMR 教程、Unity OpenXR 与 Kotlin API 需分开核对。

旧 [Native Loader 说明](https://developer.picoxr.com/zh/document/native/openxr-loader/)区分 Khronos 与 PICO Loader 的扩展可见性，不能直接推定 Swan 支持同一组扩展。[Metadata 页](https://developer.picoxr.com/zh/document/native/metadata-setting/)正文写 `pvr.sdk.version_code`，XML 例子写 `pxr.sdk.version_code`。以目标平台的当前模板、合并产物和控制台核验，冲突未解时列为待确认，避免照抄旧机型版本号。
