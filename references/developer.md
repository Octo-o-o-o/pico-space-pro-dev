# 开发者账号、组织与商店资料

PICO 商店上架需要开发者账号、符合目标渠道要求的已认证组织和应用权限。个人或企业均可申请。单纯编译和运行这里的示例无需先申请。头显开发者模式、CLI 授权、组织资质和应用审核分别核对。[分发流程](https://developer.picoxr.com/zh/document/distribute/app-distribution-overview/)与下列官方资料核对于 2026-12-16。控制台可能随地区、版本、角色变化。

## 先确认目标

先核实账号地区、主体类型、是否已有组织与应用。按本次请求区分准备资料、注册、创建组织、邀请、提交资质、创建应用和上架。遇到登录、协议或身份验证，交给持有人在官网完成。提交结果未知时先查原回执和控制台，避免重复操作。不要让用户在聊天里提供密码、短信码、身份证件、银行卡、App Secret 或令牌。

| 现状 | 下一步 |
|---|---|
| 第一次申请 | 按[账号注册指南](https://developer.picoxr.com/zh/document/distribute/create-a-developer-account/)打开[大陆控制台](https://developer-cn.picoxr.com/newconsole/)或[通用入口](https://developer.picoxr.com/newconsole/)。检查账号所在区域。大陆用户按[现行协议](https://developer.picoxr.com/zh/document/distribute/pico-developer-service-agreement/)与页面使用豆包账号或所示手机号流程。港澳台及其他地区按“其他地区”走对应登录流程。登录后先查组织列表 |
| 有账号，无合适组织 | 核实新组织名称、简介和主体类型，再按下表准备。组织名默认用作商店发行商。只有在确需新主体时创建 |
| 已有组织或资质 | 核对登录地区、组织选择、角色、授权应用。按[管理组织](https://developer.picoxr.com/zh/document/distribute/create-organization/)在设置里的组织基础信息编辑简介和联系方式，在组织详细信息查看审核。审核中保留原回执。驳回按原申请修正。已认证主体变更先查平台要求 |
| 希望加入团队或添加成员 | [团队账号（旧版“成员”）](https://developer.picoxr.com/zh/document/distribute/manage-member/)由组织所有者或组织管理员邀请已注册的同区开发者。核对接收人、角色、授权应用范围。空组织可能默认授权全部应用。邀请会发通知并直接授予权限。仅准备申请时不发送 |
| 已有应用 | 先在正确组织的应用列表找到原应用。核对管理名称、类型、App ID、包名、签名和历史版本。不要因缺权限、找不到团队或更新版本而重建应用 |

组织所有者和组织管理员可维护组织，应用管理员可编辑获授权应用的提交信息。财务、数据角色不能编辑提审信息。开发者 ID、平台分配的 App ID 和 Android 包名是不同的字段。无权查看 API 信息时，先请管理员核对应用授权。

**首次登录只看到“暂无组织”**　先核对账号地区、组织下拉列表和已有邀请。确需新建且新版没有创建入口时，若页面提供“返回旧版”，可从那里进入组织管理，查找“创建组织”。2026-12-16 实测中国大陆个人流程可从此进入。选择个人后表单才显示国籍、姓、名，主邮箱也必填。组织主邮箱与商店公开联系邮箱分别核对，不自动复用。

**提交后查进度**　选中目标组织后，点新版“开发者信息”，可能会在新标签页打开旧版“组织详细信息”。以“主体资质”卡片最新状态为准。若提交后页面仍停在“审核中”，答复前可重新进入一次核对，勿重复提交。“已认证”只说明主体资质通过，应用创建、版本审核和上架另查“我的应用”。团队成员表中用本人对应的行核对角色和授权应用。无法确认本人时，草稿角色保留“待确认”。

## 申请时在官网填写

按[组织资质指南](https://developer.picoxr.com/zh/document/distribute/create-organization/)准备组织名称、介绍、联系邮箱、电话和网站等，必填项看当前页面。核实证件所属主体及公开展示信息。创建后主体类型、个人国籍与姓名、企业注册地与全称等字段受限。

| 注册地区 | 个人 | 企业 |
|---|---|---|
| 中国大陆 | 在个人组织内完成主体资质认证 | 完成主体资质及对公验证。民办非企业单位按官方企业流程处理 |
| 其他地区 | 按所在地要求核对姓名及身份证明 | 准备对应注册地的公司证明和编号，提交前复核不可改字段 |

[分发概览](https://developer.picoxr.com/zh/document/distribute/app-distribution-overview/)给出的组织审核参考时间约一个工作日。实际结果看平台。待审核时可以继续准备应用。付费内容另查收款和分发协议，免费原型无需预填财务信息。

## 在 Windows 和 macOS 准备资料

在本地双击[开发者助手](../assets/developer.html)，或在**宿主项目根目录**执行以下任一命令。使用当前版本的浏览器，无需服务器、插件或 Python。在 GitHub 上浏览源码时，先下载完整 HTML 再本地打开。

```sh
open ".agents/skills/pico-space-pro-dev/assets/developer.html"
```

```powershell
Start-Process -FilePath (Resolve-Path -LiteralPath ".\.agents\skills\pico-space-pro-dev\assets\developer.html").Path
```

新申请可只选地区、类型并填组织名。已有开发者可导入原 JSON，或选择“已有开发者账号”手工录入。一个草稿对应一个组织，最多关联一款应用。改动前先保存原件。

| 当前操作 | 在助手里怎么做 |
|---|---|
| 认证刚通过 | 选“已有开发者账号”，在“组织”页把资质记为“已通过”，另存一份。没有应用时留空包名和 App ID |
| 同一组织更名或纠正 ID | 直接编辑原字段，确认仍为同一组织或应用。原资质和应用资料保留 |
| 换组织 | 在“组织”页点“切换组织”。仅保留地区和主体类型，重新核对资质、角色、应用、邮箱和展示资料。切换地区或主体类型也会要求确认清空 |
| 同一组织开发另一款应用 | 在“应用”页点“沿用组织，另起应用草稿”。核实保留的组织、展示名称、网站和邮箱。原应用标识、政策网址和按应用授权的角色要重新填写 |
| 更正已关联应用的管理名称、类型或包名 | 确认后清除关联的 App ID、应用级角色记录和政策网址。重新比对官网。选择 Web 会移除原包名 |

自查仅统计本机已录内容，无法证明登录、认证、权限或邮箱绑定。双窗口、GLB、Light Grove 和 Hand Signal 的默认示例包名、含大写字母或受限前缀的包名标“待核”，已有包名保留原值。正式创建前在控制台确认可用性。已关联的旧包名即使显示“待核”，更改后也要重新确认应用级角色。

连续导入多个文件时，以最后一次选择为准。“清空”会取消尚未完成的导入。

保存会下载明文 UTF-8 文件 `pico-developer.private.json`。工具不自动保存、同步或提交。下载后将文件移入仓库外的私人目录，按应用分开保存，注意浏览器可能追加序号。仅在明确需要时提供本机文件路径，跳过未授权的目录和资料。不要把原文件贴进对话、工单或仓库。

草稿格式为 `pico-developer/v1`，最多 32 KiB，所有值均为字符串。导入拒绝重复键、未知字段和数值型 ID，保留前导零。ID 仅收字母、数字、短横线与下划线。只收公开 HTTP(S) 网址，无登录信息、查询参数或片段。这些是工具的本地限制，特殊格式直接在官网核对。换电脑只迁移获准的草稿，不转移登录会话或签名材料。

## 开发者信息与应用关联

- **选择应用**　按[新版创建应用](https://developer.picoxr.com/zh/document/distribute/create-app/)确认空间、OpenXR、安卓兼容或 Web。管理用名称最多 50 字符，非 Web 包名最多 100 字符，创建后管理用名称、类型和包名不可直接更改。确认包名归属、可用性和限制前缀，别使用上手示例包名。已有包名不自动改写大小写。
- **商店展示**　按[非 Web 首发指南](https://developer.picoxr.com/zh/document/distribute/app-publish-first-version/)核对开发者和发行商名称，默认取组织名，各最多 50 字符。绑定一个可公开的联系邮箱，验证码只在官网输入。另查开发者网站、用户协议、隐私政策、备案与适用的专项资质。账号注册地区和分发地区分开核实。
- **Web**　组织需具备相应发布权限，按[Web 首发指南](https://developer.picoxr.com/zh/document/distribute/app-publish-first-version-web/)完成站点验证，无需包名或 APK。[准备页](https://developer.picoxr.com/zh/document/distribute/app-publish-prepare/)对 Web 发行商名称列选填，首发页列必填，先备好并以表单为准。后续见[发布预审](release-and-pxrc.md)。
- **绑定核对**　在目标应用的 API 信息或旧版 API 测试页核实 App ID。按[平台服务接入指南](https://developer.picoxr.com/zh/document/platform_service/integrate-the-pico-platform-service-sdk/)接入时核对 `application` 下的 `pvr.app.id`。在本地记录 App ID 不会改写工程或注册应用。不要把 App Secret 写入客户端。

以下是可选的[APK 检查](verification.md)。从宿主项目根目录执行，使用 Python 3.9+、JDK 和 Android SDK 命令行工具。把示例里的文件位置换成本机的真实路径。只解析已指定的草稿和一个 APK。

```sh
python3 -B ".agents/skills/pico-space-pro-dev/scripts/inspect_apk.py" \
  --apkanalyzer "$ANDROID_HOME/cmdline-tools/latest/bin/apkanalyzer" \
  --developer-profile "$HOME/Private/pico-developer.private.json" "./app.apk"
```

```powershell
py -3 -B ".\.agents\skills\pico-space-pro-dev\scripts\inspect_apk.py" --apkanalyzer "$env:ANDROID_HOME\cmdline-tools\latest\bin\apkanalyzer.bat" --developer-profile "$HOME\Private\pico-developer.private.json" ".\app.apk"
```

对比 `profile_package` 与 `pvr.app.id`，不输出草稿中的 ID 和联系信息。原 APK 报告仍含包名、权限及构建信息。完整 APK 未声明可选键时标 `NOT_DECLARED`。若使用要求该键的平台服务，加 `--require-app-id`，此时草稿需要填写 App ID，完整 APK 缺键会失败。键存在但缺少预期值、作用域不明、引用资源、重复、缺少分包或键出现在非 base 包时保守标 `UNKNOWN`。显式给齐同一安装集的分包，或用设备规格选择 AAB / APKS 后，仅对该组的 base 应用声明进行比对。对得上只说明本地比对一致，需另核官网归属与签名。

仅记录组织时跳过 APK 比对。准备提审时，以上两种命令都可加 `--check-release-basics` 检查调试模式、`testOnly`、内置示例包名和实验标记。更新已上架的应用时再加 `--current-version-code 42`，把 `42` 换成同渠道当前在架的版本号。CLI 只核对草稿结构与 APK 关联字段，展示资料在助手和控制台核对。

## 可选的 PICO CLI 登录

浏览器注册和本地工具可独立使用。已安装并完成[初始化](https://developer.picoxr.com/zh/document/pico-cli/quickstart-common/)的用户，按[官方登录指南](https://developer.picoxr.com/zh/document/pico-cli/auth-cli-login/)用同一系统用户在 PowerShell 或终端本地查看 `pico-cli tool list` 与 `pico-cli auth status`。结果可能含个人信息。托管工具不可用时将登录状态记为未知，仍可用官网办理。

CLI 地区分 `cn`、`us`、`row`。只在确需 CLI 且用户要求授权时执行 `pico-cli auth login`，由本人完成网页授权。已有有效登录沿用。分阶段登录未完成时复查状态并延续原申请，中国大陆可使用 `--resume-pending`，其他地区按版本查看 `pico-cli auth login --help`。不转发授权句柄，不强制刷新、登出或替换已有会话。
