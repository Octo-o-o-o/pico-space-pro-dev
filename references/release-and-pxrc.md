# 发布预审与 PXRC

默认产出本地预审结果。先确定应用类型、消费者或企业渠道、目标机型、地区、版本类型和功能清单。以下摘录于 2026-12-16 核对，覆盖高频项目。送审前对照[完整 PXRC](https://developer.picoxr.com/zh/document/distribute/functional-requirement-checklist-for-official-apps/)逐条确认适用性，区分标准项与建议项。资格与资料要求以当前官方页面和目标组织控制台为准。

每项记录 `条款 | 适用理由 | 版本与条件 | 实测/证据 | 结果 | 下一步`。结果可用 `PASS`、`FAIL`、`NOT_RUN`、`UNKNOWN`、`N/A`。不适用要说明原因。代码检查、真机测试和平台审核各自记录。

先核对[账号、组织资质、团队角色与开发者信息](developer.md)，再选应用和版本。新版[创建应用](https://developer.picoxr.com/zh/document/distribute/create-app/)指南将管理用名称、类型及非 Web 包名列为创建后不可改。存量应用优先沿用已有记录和签名，版本展示名称另核。正式提交可能按已选配置直接上架。

## Android、Spatial 与 OpenXR 产物

对照[发布准备](https://developer.picoxr.com/zh/document/distribute/app-publish-prepare/)和[非 Web 首发指南](https://developer.picoxr.com/zh/document/distribute/app-publish-first-version/)，检查**计划送审的那个包**。

- [成品清单和签名](verification.md)　确认应用身份、包名、版本、渠道、签名连续性、入口和目标设备。首次上传前确定包名，避开保留前缀。官方对首发前更名有不同说明，勿依赖上传后修改。包内若声明 `pvr.app.id`，应与目标应用一致。
- **本地筛查**　用[检查脚本](verification.md)的 `--check-release-basics` 排查调试模式、`testOnly`、内置示例包名和实验标记。包名与草稿匹配时也要单独检查。另核正式签名与实际渠道。
- **更新**　首发指南对同渠道更新写“大于等于”，[新版控制台更新日志](https://developer.picoxr.com/zh/document/distribute/new-console-release-notes/)自 0.5.12 起写“大于”。按后一条预审，用 `--current-version-code` 传同渠道在架 `versionCode`，勿用展示用的 `versionName`。首发无在架值。原版本驳回后修改重提按页面提示处理。
- **设备与 ABI**　R1002 要求 64 位。核对原生库和目标设备 ABI，不能仅据此推出 arm64 是唯一合法 ABI。无原生库时不能因空列表判失败。按当前消费者商店上传页，包含 PICO 4 / Neo3 系列时 `minSdk` ≤29，仅 PICO 4 Ultra 时 ≤34。Kotlin Spatial 的 ≥35 基线应单独规划 Swan 版本。
- **包体**　R1003 和上传页写 APK ≤4 GB，准备页写 ≤3 GB。可先按 3 GB 做工程预算，再核实际渠道限制。资源包另查数量、大小与加载路径。
- **空间与 XR**　按[实验接口规则](routes.md)核验调用与标记。若包含 `IMMERSIVE_HMD`，核对 `pvr.sdk.version` 或 `pxr.sdk.version_code`。按真实 SDK 产物核对，不手改数字冒充版本。
- **全球商店 SDK**　2026-12-16 在[大陆控制台](https://developer-cn.picoxr.com/newconsole/)的“我的应用”看到公告，自 2026-10-08 起 Space Pro 全球商店要求 SDK 0.13.2 或 V6.0.0 及以上。首发指南在 Swan 含美国地区的场景仍列 Unity 0.13.1、Unreal 0.13.2 或相应 version code ≥6000。仅凭 Unity 0.13.1 暂不判通过。对照当前公告、目标引擎、商店地区与上传页复核。此处不替代 Kotlin Spatial SDK 与 PICO OS 的兼容性检查。
- **权限与服务**　R5001/2 要求最小、受支持的权限，检查首次启动、拒绝、撤销与恢复。`targetSdkVersion` ≥23 是该条款的下限，Kotlin 构建要求另查。R9002 核对 Firebase、Cloud Messaging、OneSignal 等依赖及设备缺少 GMS 时的关键路径，逐项查具体服务。

### 先做一遍本地产物预审

原生模板使用 AGP 默认的 release 构建类型。双窗口和 Stage 有两个 flavor。Hand Signal 使用 `:app:assembleRelease`，没有 `os63` 前缀。以 Stage 为例，运行 `gradle --offline :app:assembleOs63Release` 后从对应的 `output-metadata.json` 确认实际文件。原始模板未配置正式签名或启用 R8。未签名的 release 会在签名检查失败，debug 会在禁止调试检查失败。启用混淆前按所用 SDK 核实保留规则，检查 release 首屏、资源加载、反射路径和回归结果，单独保留对应 mapping。不要把签名凭据提交到仓库。

对最终签名的 Kotlin Spatial 包，在技能目录按实际版本和目标 OS 执行下列检查。`APK` 是已确认路径，`APP_ID` 是正式包名，`CERT_SHA256` 是独立取得的签名证书摘要。签名更新或多签名应用另核连续性。引擎项目不要套用 Kotlin 的 SDK 字段。

```sh
python3 -B scripts/inspect_apk.py "$APK" --expect-package "$APP_ID" \
  --require-launcher --check-release-basics --expect-cert-sha256 "$CERT_SHA256" \
  --expect-sdk 6.3.4 --pico-os 6.3 --check-alignment --check-elf-16k
```

示例假设含有 `arm64-v8a` 或 `x86_64` 原生库。无对应库时省略 `--check-elf-16k`。两项对齐检查用于[工程诊断](verification.md)，商店条款单独核对。还要复核安装来源、权限、商店元数据、真实设备行为与提交范围。`os62` 例子引入的实验键会触发失败，不能直接发布。不要用值 0 屏蔽预审。

## Web 应用

[新版 Web 首发指南](https://developer.picoxr.com/zh/document/distribute/app-publish-first-version-web/)列出组织白名单。未开通时可通过工单申请。该流程针对 Swan 消费者商店（中国大陆或全球），默认免费、正式版本，不能选付费或早期测试。提交 URL，无需 APK。

1. 核对 `start_url`、`scope`、域名与重定向。按平台要求将生成的 `pico_authentication.json` 放在站点根目录进行站点验证。商务豁免账号按控制台提示处理。部署文件须有站点操作授权，不能把验证文件收入通用代码仓库。
2. PWA 从 Manifest 解析范围。非 PWA 可手填，一级域名要与入口一致。表格列 1 条，FAQ 写 1–5 条。先按 1 条准备，再以控制台为准。修改入口后复查解析与校验。
3. 手工勾选实际支持的功能，默认全部不支持。IARC 在 Web 首发页列为必填，准备页对 Web 列为选填，按目标地区与控制台复核。
4. 核验审核用 URL 可达、导航边界、回退和隐私说明。另测 [WebSpatial Runtime 要求](web-and-engines.md)，普通网页允许提交不代表具备空间效果。

## 图标与商店素材

- R1001 核对名称、图标和资源库入口的一致性。Swan 要求分层图标。每层 PNG、1024×1024、≤4 MB，共 2–3 层。`icon_bg.png` 内切圆内全部不透明，`icon_fg2.png` 不能全透明，`icon_fg3.png` 可选。检查缩放、悬停和裁切。另备平台展示图标，PWA icons 单独处理。
- [应用内分层配置](https://developer.picoxr.com/zh/document/spatial-toolkit/manage-app-icon/)与平台素材分开验证。`pico-cli project icon create` 面向 Android Gradle。Unity Spatial 不支持 Unity Icon Configurator。应用配置会写工程，AI 分层会上传素材，分别确认授权。
- 页面规格冲突时可按名称 ≤30 字、一句话简介 ≤60 字、宽海报 2560×1440 且 ≤4 MB 准备。记录这是保守预算。按类型与地区核对隐私政策、主体、授权、评级、备案、软著、内购与审核说明，避免将平台清单当成通用法律结论。

### 制作两层或三层图标对照

用支持 `CompressionStream` 的本机浏览器打开[图标工具](../assets/icons/index.html)。背景直接编码成不带透明通道的 RGB PNG，预览与下载使用同一份数据。选择 Light Grove、Window Pair 或 Hand Signal，预览图层错位。把每一层分别保存到同一新目录，保留下载文件名。做两层对照时先勾选“将两个前景合为一层”，再导出两张图。原生样例自带 Android 矢量图标，导出文件不会自动改写工程或提交素材。

```sh
python3 -B scripts/inspect_icons.py ./layers
```

[图层检查](../scripts/inspect_icons.py)在技能目录运行，支持 8 位非交错 PNG，检查尺寸、分块、CRC、解压、按像素中心计算的内切圆不透明度和前景可见像素。0 为所查条件通过，1 为发现问题，2 为参数或读取错误。额外 PNG、不支持的编码、大小超过 4,000,000 字节且不超过 4 MiB 时需人工确认，返回 3。应再检查实际应用配置、头显裁切和商店预览。

## 真机验收摘录

| 条款 | 条件与判据 |
|---|---|
| R3001 帧率 | 运行 45 分钟或体验完全部核心功能，取较短时段的平均帧率。游戏和交互类稳定 ≥72 FPS，媒体类 ≥60 FPS。早期测试应用 ≥60 FPS。使用 AppSW 时按该条目标帧率的一半核对 |
| R3002 温控与电量 | Space Pro 满电连续运行 60 分钟，无低电或过热警告 |
| R3003 稳定性 | 连续运行 45 分钟，无崩溃、卡死、花屏或无响应等中断 |
| R3004 冷启动 | 5 秒内出画面或加载提示，10 秒内进入主界面。记录起点和两次可见时间 |

按实际功能追加音量与蓝牙切换、摘戴和休眠恢复、输入与重置、追踪器、空间锚点、混合现实、局域网与账号、购买、语言和辅助功能等检查。虚拟手柄条款 R7003、多人联机暂停例外、R9007 的游戏默认语言段、R10002 的中国商店游戏数据要求均有适用范围，查原条文后判定。

适用 P2001 时，订阅、道具、付费内容和完整版解锁应走应用内购买。不要使用自建许可证密钥、外部链接、二维码或短信等机制解锁。

## 从预审到发布

只有相应授权覆盖目标组织、应用、工件、渠道、地区、受众与时间时，才创建应用、上传、邀请测试者、提审或上线。测试渠道按需选择。首发审核通过后可能默认立即上架，提交前复核生效设置。操作后回读版本与状态，区分上传成功、审核中、审核通过和用户可见。
