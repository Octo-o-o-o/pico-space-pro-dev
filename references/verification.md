# 从 Android 构建产物到佩戴体验

只查文档或本机构建时无需连接设备。先用现有工程的构建与测试流程，保存实际使用的版本、variant、退出状态和产物摘要。失败时保留原始错误供本地排障，对外只给脱敏片段。

读取测试报告时，分别统计执行、失败和跳过的用例。Gradle 任务成功但 `NO-SOURCE`、零条用例、全部跳过或只有缓存结果时，如实标明本次没有实际执行相应测试。构建成功不能替代行为验证。

## 一、检查单个 APK

本节在**技能目录**运行，PowerShell 路径和工具发现见[开发环境](hosts.md)。要求 Python 3.9+、Android SDK Command-Line Tools 的 [apkanalyzer](https://developer.android.com/tools/apkanalyzer) 和其兼容 JDK。可传 `--apkanalyzer /path/to/apkanalyzer`。只检查自己有权分析的本地 APK。

```sh
APK="/path/to/app.apk"
python3 -B scripts/inspect_apk.py --fail-on-experimental "$APK"
```

[脚本](../scripts/inspect_apk.py)输出 JSON，包含 SHA-256、字节数、包名、清单中的版本与 API、debuggable、testOnly、extractNativeLibs、启动与 IMMERSIVE_HMD 声明、权限、uses-feature、原生库目录、选定的 PICO 元数据及作用域。`pico_metadata` 还包括 `pvr.app.id`、两种 SDK code 键和窗口 / Stage 配置。共享前清理应用 ID、标识和内部组件名。默认只报告事实。按本次目标选用下列参数，检查 JSON 的 `checks`。每项通常给出 `expected`、`observed` 和 `status`。开发者比对只给状态。所有模式均隐藏 `pvr.app.id` 的值，保留作用域与 `redacted: true`。

| 参数 | 能回答什么 |
|---|---|
| `--expect-package ID`、`--expect-sha256 HEX` | 当前文件的包名和摘要是否与事先记录的一致 |
| `--developer-profile FILE` | 对照[开发者草稿](developer.md)核对包名和包内声明的 `pvr.app.id`。整包无此键时 `NOT_DECLARED`，不计为匹配或失败。对要求声明该键的集成加 `--require-app-id` |
| `--expect-sdk 6.3.4` | Application 的 `pico.spatial.sdk_version_string` 是否精确匹配。可精确比较四段版本和预发布后缀。缺失、冲突或引用资源为未知 |
| `--pico-os 6.3` | 给定 OS 6 主次版本是否覆盖 Kotlin Spatial SDK 6 的最低主次版本。该项的 `expected` 为给定系统，`observed` 为 SDK 下限。预发布或其他大版本为未知。不会核实设备、其他引擎或实际运行 |
| `--fail-on-experimental` | 是否未发现实验键。含键即不符，即使值为零或键出现于非应用作用域。分包有线索但本包无键时为未知 |
| `--expect-abi arm64-v8a` | 提供的 APK 是否有这个原生库目录。完全没有原生库时为未知 |
| `--require-launcher` | 同一个 intent filter 是否包含 MAIN 与 LAUNCHER，不判断 enabled、exported 或可用性 |
| `--require-non-debuggable` | 所给各包是否关闭 debuggable，未声明按默认 false。部分清单的否定证据不足 |
| `--check-signature` | 逐包执行 apksigner verify，分包另比对签名证书集合 |
| `--expect-cert-sha256 HEX` | 还要求唯一签名证书的 SHA-256 与本地留存的 64 位十六进制摘要一致，不接受冒号 |
| `--check-alignment` | 逐包执行 zipalign 的 16 KiB ZIP 对齐检查 |
| `--check-elf-16k` | 只读取库的 ELF 头与程序头表，检查 64 位加载段能否按 16 KiB 对齐 |
| `--check-release-basics` | 检查实验键是否存在、[调试模式](https://developer.android.com/guide/topics/manifest/application-element)或 `testOnly` 是否开启、包名是否仍为双窗口、GLB、Light Grove 或 Hand Signal 的默认值（含 `.os62` 变体）。命中任一项即不符。该选项不校验签名、包名归属或渠道资质 |
| `--current-version-code 42` | 更新时比较包内 [versionCode](https://developer.android.com/studio/publish/versioning) 是否严格大于给定的同渠道在架值。仅支持正的 32 位十进制版本号。分包不全、未解析字段或非零 `versionCodeMajor` 标未知。首发或原版本驳回重提时不默认启用 |

- `0` 表示读取成功且没有不符或未知，可能含未声明的可选键。`1` 表示至少一项不符，优先于未知。`3` 表示没有明确不符但至少一项未知。非应用作用域的 `pico.spatial.use_experimental_api` 不能当作有效 opt-in。
- `2` 表示输入、工具或读取异常。先核实路径、JDK、工具版本和包体类型。错误或没有输出时结论为未知。
- `null` 通常表示清单未取到该字段。`redacted: true` 的值主动隐藏，其他资源引用按原样显示。空 `native_lib_dirs` 只表示未见 `lib/<abi>/*.so`。默认不检查 ELF 内容。启动声明不等于 Activity 可成功启动。`split_hint` 检查分包名、类型、依赖和必需标记等线索。布尔资源未解析时保守处理。即使没有线索，也要根据分发方式确认是否拿齐同一安装集。不能据此判定调用了哪些 API、签名可信、可上架或已在设备运行。

脚本可用 `--apksigner` 和 `--zipalign` 指定工具路径。需要展开细节时在本地使用 Android Build Tools 另查[签名](https://developer.android.com/tools/apksigner)及 [ZIP 对齐](https://developer.android.com/tools/zipalign)。ZIP 对齐与原生库内部的对齐需要分别检查。

`--check-elf-16k` 只查看 `lib/arm64-v8a/*.so` 和 `lib/x86_64/*.so`，不落盘或加载库。逐包查看 `elf_libraries`，核对架构、`PT_LOAD` 的对齐与地址偏移，以及 `GNU_RELRO` 尾页剩余空间是否含可写数据。仅读取小端 ELF64 的常规程序头表（最多 512 项，表尾在前 1 MiB 内）。没有支持的库、表无法解析或只有部分 APK 时，`elf_aligned_16k` 返回 `UNKNOWN`，已知不符优先。按 [Android 页大小指南](https://developer.android.com/guide/practices/page-sizes)复核其他目录的动态库、内存映射与实际运行。静态结果不能证明运行时兼容或满足某一商店的全部要求。

```sh
apksigner verify --verbose "$APK"
zipalign -c -P 16 -v 4 "$APK"
```

核对预期签名身份时仅在本地比较指纹。检查[实验 API](routes.md)与[渠道要求](release-and-pxrc.md)，对比同一个 SHA-256 的产物。

### 手头有一组 APK

第一个文件必须是 base。同一安装集的其他 APK 各加一次 `--split`。核对输出里的 `splits`、`checks` 与 `scope`。下面的文件名仅作示例，按实际清单列全。

```sh
python3 -B scripts/inspect_apk.py base.apk --split config.arm64.apk \
  --split config.zh.apk --split config.xhdpi.apk --expect-sdk 6.3.4 --pico-os 6.3 \
  --expect-abi arm64-v8a --require-launcher --check-signature --check-alignment --check-elf-16k --fail-on-experimental
```

- 脚本核对包名、versionCode 及高位、分包名唯一性、`uses-split`、`configForSplit`、必需类型和循环依赖。集合不合法时返回 2。显式集合的 `--expect-sha256` 只比对 base，另外留存各成员的摘要。仅凭这些检查无法排除遗漏的可选功能。
- 只有一个带分包线索的 base 时，若已读出 SDK 6.3.4 而要求 `--pico-os 6.2`，确定不符仍返回 1。正向的 SDK 结论、缺失的入口或实验键可能要等分包到齐，先给 `UNKNOWN`。单个配置分包不能推断完整应用的 Spatial SDK。

### 从 AAB 或 APKS 按设备选择

使用本地可信的 [bundletool](https://developer.android.com/tools/bundletool) 全量 JAR 与 JSON 规格。不连接 ADB，不下载工具。以下 `device.json` 是一组测试输入，请按实际目标核对 ABI、API、密度和语言。

```json
{"supportedAbis":["arm64-v8a"],"supportedLocales":["zh-CN"],"screenDensity":320,"sdkVersion":36}
```

```sh
python3 -B scripts/inspect_apk.py app.aab --bundletool ./bundletool-all.jar \
  --device-spec ./device.json --expect-abi arm64-v8a --expect-sdk 6.3.4 --check-alignment
python3 -B scripts/inspect_apk.py app.apks --bundletool ./bundletool-all.jar \
  --device-spec ./device.json --require-launcher --check-signature --check-alignment
```

- `--java` 指定 Java 程序。AAB 可加 `--aapt2` 指向匹配的本地工具。检查脚本在临时目录中生成设备选择集，并隔离用户目录。生成的 APK 可能未签名或使用临时调试签名，因此此模式拒绝签名比对。正式身份应核对分发的 APK 或已签名 APKS 选出的成员。
- 手动运行 `bundletool build-apks` 时，省略签名参数仍可能用到本机默认调试密钥。用临时密钥做实验时，同时隔离进程的用户主目录、Android 用户目录和 JVM 的 `user.home`。在本地核对所选密钥及成品证书。macOS 上使用 bundletool 1.17.2 实测，保留原进程的 `HOME` 时，即使传入 `-Duser.home` 仍选到了默认调试密钥。
- `source.sha256` 和 `--expect-sha256` 指向输入归档，顶层 `sha256` 指向选出的 base。保留 `source.device_spec_sha256` 与 `source.bundletool_sha256` 便于复测。每份报告只覆盖一组设备条件，其他 ABI、语言、可选模块和渠道需单独判断。

## 二、指定设备并只读核实

设备调试获准后再枚举。[ADB](https://developer.android.com/tools/adb) 可能启动本机服务。原始列表含设备标识，留在本地。只选择状态为 `device`、经确认的目标。遇到 `unauthorized` 由设备持有人确认，离线则检查连接。重连、重启服务或目标变化后重新选取，避免干扰其他设备。

```sh
adb devices -l
# Read the verified transport_id from the list above.
read -r PICO_TID
adb -t "${PICO_TID:?select a transport first}" shell getprop ro.product.model
adb -t "$PICO_TID" shell getprop ro.build.version.sdk
adb -t "$PICO_TID" shell getprop ro.product.cpu.abilist
adb -t "$PICO_TID" shell getprop sys.spatial.runtime.versionname
```

最后一项是空间运行时线索，可能为空。设备设置中的实际型号、PICO OS、Android API、运行时、浏览器版本分别记录。与[版本矩阵](routes.md)冲突或无法确认时，先排查再决定安装。未经授权不要改设置、升级系统、卸载或覆盖应用、清数据、录屏或采集房间信息。

使用 [PICO Emulator](emulator.md) 时单独核对 AVD。模拟器控制台、Android 启动、空间桌面、应用首屏与输入结果分别确认。

## 三、按目标做最小验证

- **Web**　电脑先验证回退页面。若需要 USB 回环，先查 `adb -t "$PICO_TID" reverse --list`，选空闲端口。获准后可用 `adb -t "$PICO_TID" reverse --no-rebind tcp:18765 tcp:18765` 映射到同端口的主机服务。在设备访问 `http://localhost:18765/`，执行 [WebXR 分步检查](web-and-engines.md)。只移除本次成功新增且仍属于该设备的映射，使用 `adb -t "$PICO_TID" reverse --remove tcp:18765`。如改端口，所有步骤同步改。保留已有映射。
- **原生**　确认获准使用的包、目标、签名、现有安装及数据保留方式。将 `PICO_PKG` 设为已核实的目标包名，可用 `adb -t "$PICO_TID" shell pm path "$PICO_PKG"` 检查已安装路径。查询异常、目标断开或发现同包时先核实，空输出不能单独证明没有安装。确认是全新安装后可用 `adb -t "$PICO_TID" install "$APK"`。已有版本需另核覆盖风险，签名不符先停。启动回执或 PID 只能作为线索。启动超时、无首屏证据或无法确认前台窗口时不能判通过。用设备界面启动时也要验证实际内容，依次确认窗口、首屏、预期模型、输入反馈、取消、返回、休眠与重开。排障时按本次启动、包名、进程、时间窗和目标资源过滤必要日志。排除重启前记录、其他模型和同 tag 的失败项。避免采集全设备历史。
- **佩戴**　让佩戴者在安全静止环境验证清晰度、左右眼、深度、舒适度与退出路径。出现不适立即停止。若获准更改调试属性，预先记录原值与可恢复方式，测试后恢复并回读。未经正常授权环境复测的权限判断标为未知。

## 四、最小回执

只列本次相关层次，给出下一步最能区分原因的操作。例如仅完成离线包检查时可以写成以下形式。

| 层次 | 状态 | 依据或缺口 |
|---|---|---|
| APK 静态检查 | PASS | 指定摘要的包已读出预期 SDK 和入口，未发现实验键 |
| 是否调用实验接口 | UNKNOWN | 尚未核对源码与解析后的 API 注解 |
| 真机启动与佩戴 | NOT_RUN | 未连接目标头显 |

出现失败时注明复现输入、预期、实际、最早失败步骤及恢复情况。模拟结果单列，不能推断设备精度或商店审核结论。
