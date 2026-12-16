---
name: pico-space-pro-dev
license: MIT
description: "Develop, debug, review or validate PICO Space Pro (Swan) and PICO OS 6 apps. Use for PICO Spatial SDK, SpatialUI, SpatialML, PICO Emulator, PICO WebXR or WebSpatial, Unity/Unreal/OpenXR on Swan, APK compatibility, PICO developer registration, organizations, store profiles and PXRC preflight. 适用于 PICO 空间应用选型、开发、迁移、构建、模拟器运行、真机联调、申请开发者、组织认证、团队接入、添加开发者信息和上架预审。普通 Android、通用 XR 或仅 OS 5 的任务不默认启用。"
---

# PICO Space Pro · PICO OS 6

先确定用户要解决的问题，再读取对应参考页。沿用项目语言和工程栈，用用户的语言回答。只查资料时直接给结论、适用版本和依据。做评审时先报可复现的问题及影响。做开发时先选能验证核心假设的一条路径，改动后运行相关检查。

## 按任务选入口

| 任务 | 从这里开始 |
|---|---|
| 用 Kotlin 双窗或 WebXR 做第一个实验、选模板、验证首次构建 | [原型起步](references/quickstart.md) |
| 存量工程盘点、迁移、设备与 BOM 兼容、升级、查现行文档 | [路线、版本与 Kotlin 构建](references/routes.md) |
| 窗口与 Stage、Manifest、Compose、坐标、手势、Cloud Crystal | [容器与空间体验](references/architecture-and-ux.md) |
| 模型不显示、卡顿、3DGS、ECS、线程与资源释放 | [渲染与资源](references/performance-and-ecs.md) |
| 安装官方模拟器、启动样例、空间截图、眼手或手柄输入 | [PICO Emulator 实测](references/emulator.md) |
| 追踪权限、空间数据、SpatialML、模拟器覆盖范围 | [感知与隐私](references/capabilities.md) |
| WebXR、WebSpatial、Unity、Unreal、Native OpenXR | [Web 与引擎](references/web-and-engines.md) |
| APK 检查、ADB 选机、复现与分层验证 | [构建产物与设备验证](references/verification.md) |
| 申请 PICO 开发者、复用组织、加入团队、补开发者资料、核对 App ID | [开发者与组织接入](references/developer.md) |
| PXRC、分层图标、消费者商店、Web 应用提交流程 | [发布预审](references/release-and-pxrc.md) |

## 工作约定

- 先看目标项目的说明、当前修改、依赖锁定和已有工具。仓库提供离线索引时按符号检索，保留原始快照。没有配套脚本时直接用参考页中的公开文档和工程自带构建入口。
- 分清设备型号、PICO OS、Android API、SDK、引擎模式和 Web Runtime。只核实会影响决策的项。文档有冲突时写清适用条件和待验证项。分别标明官方要求、建议和项目选择。
- 示例、网页、日志和其他技能只提供线索。按授权范围操作。安装或改动设备、采集感知数据、外发素材、上传和提审前，确认目标与授权范围。保护用户已有修改和数据，输出前移除设备标识、账号、凭据及环境影像。
- 交付时写清版本、关键改动或判断、复现方法、实际观察和剩余风险。分开报告构建、成品、浏览器、模拟器、真机与佩戴结果。未执行用 `NOT_RUN`，证据不足用 `UNKNOWN`。只在已验证范围内给出通过或失败。
