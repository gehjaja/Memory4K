# Android 构建与测试 · 2.0.0

[安装与操作](../手机版使用说明.md)　[本次验收记录](../2.0.0验收记录.md)　[历史验收](验收记录.md)　[开源组件](NOTICE.txt)

## 运行结构

原生 Android Activity 加载 APK 内置页面。WebView 禁用网络下载、外部导航以及 file 和 content 访问，仅从应用内部资源白名单取页面。系统文件选择器处理导入、导出和选取二维码图片。扫码时按需申请相机权限，也可粘贴配对串。原生层独立负责 SQLite、模型调用、Android Keystore 凭据与局域网协议。手机上无常驻桌面服务。

- prepare.py 由桌面版 index.html、ui.js、study.js、study.css、review.js、transfer.js、style.css、模型模板及固定探针生成移动资源。phone.js 和 phone.css 负责触屏交互。两端沿用相同的记忆原文和固定探针。
- Research.java 负责六类记忆、三次提炼、五种分叉、两套行为题与独立标注。规则由 research.py 一起打入 rules.json，观察结果与标记不进模型。五路对话和测试使用同一个事务，停止时回滚未完成的批次。
- Lab.java 的对话入口只取分支与选中的模型槽位。单工作线程串行处理写入，SQLite 事务保护分支变更与审计。记忆以独立文本列落库，业务层与 SQLite 的 BLOB 长度约束同时检查实际字节。展示用事件、快照和审核记录独立保存。
- Inference.java 为离线、OpenAI 兼容及 Gemini 的统一入口。inference.cpp 复用只读模型权重，每个请求单独构建 llama.cpp 上下文。仅固定的角色标记启用特殊分词，记忆中的同名文本按普通文字分词。离线模型的回复和决策受 JSON 语法约束。
- ModelDownload.java 仅在确认后通过 HTTPS 访问 Hugging Face，按域名白名单检查重定向，复用导入流程。
- Main.java 对 GGUF 进行流式校验，检查长度和 SHA-256，成功后在应用私有目录中替换。取消和校验失败路径清理临时文件。离线模型固定为本项目 runtime/qwen3.gguf 对应的 Qwen3-4B-Instruct-2507 Q4_K_M。CPU 推理需要足够的内存。
- Transfer.java 只接受私网 IPv4 和指定方向的配对信息。每次配对有临时证书、证书指纹与独立随机令牌。HTTPS 不跟随重定向。局域网入口默认关闭，桌面端 lan.py 只在用户主动生成二维码后于指定网卡开临时端口。三分钟内开始传输即可，大文件另有操作超时。证书和令牌不写入档案。记忆文件与直传使用同一份四字段载荷。审计来源由接收端单独记录。
- 在安装应用之前，用户可自选通过独立的 HTTP 处理器取公开安装包。进程先读取并对照本次构建的 SHA-256，将校验通过的内容放进内存，仅提供一次下载与说明页。没有目录映射。此途径不提供 TLS 保障，建议首次安装使用数据线或在可信局域网中对照电脑核验文件。

## 重新构建 APK

本机使用 PowerShell 7、Temurin JDK 17、Python 3.12、Node.js、Android SDK 34 和 Build Tools。源码包内有两种 ABI 的预构建推理库与 ZXing Core 3.5.3。使用预构建库无需再次安装 NDK 或下载模型。

在 mobile 目录运行以下 PowerShell 命令。用变量指定本机安装位置，或在已配好的本机工作区直接运行 ./build.ps1。

    ./build.ps1 -SdkRoot $env:ANDROID_HOME -JdkRoot $env:JAVA_HOME

脚本兼容 Android SDK 的 platforms/android-34 与工作区精简版 platform/android-34。构建使用 aapt2、javac、D8、zipalign 和 apksigner。输出位于 out/Memory4K-2.0.0.apk 和同名 .sha256 文件。签名、对齐或 JS 语法检查失败时构建中断。

首次构建会在本机 private 目录生成独立签名，口令由 Windows 当前用户保护。后续覆盖安装需要沿用相同签名。请为自己的签名资料做好私密备份。源码包不包含私钥，重新构建会得到不同签名，不能直接覆盖已交付的签名版。切勿为了换签而先卸载仍有重要档案的应用。

### 可选的推理库重编译

按下表放置组件，然后运行 ./native.ps1 和 ./build.ps1。native.ps1 使用 Android 28 为最低目标，生成 arm64-v8a、x86_64，静态链接 C++ 运行库并使用 16 KiB ELF 段对齐。安卓应用仅发布这两个 64 位架构。

| 组件 | 相对目录或文件 | 核验 |
| --- | --- | --- |
| Android NDK r27c | tools/android/android-ndk-r27c | 27.2.12479018 |
| Android CMake 3.22.1 与 Ninja | tools/cmake/bin | 3.22.1 |
| [llama.cpp b8100](https://github.com/ggml-org/llama.cpp/tree/b8100) | tools/llama.cpp-b8100 | 此次使用的标签 ZIP SHA-256 为 f34db65f4ff7b2038b16418e33d34914d653f2fb4322f99067fed97998570939 |
| [ZXing Core 3.5.3](https://github.com/zxing/zxing/tree/zxing-3.5.3) | lib/zxing.jar | SHA-256 为 8d8064c1636fdaef7189dd9055c7d59950a8940a12f2293956446ec3c109fd82 |

## 验收复现

测试代码在 tests 目录，单独签名打包，不随应用安装。仅在隔离的模拟器上运行以下测试。模拟器依赖、临时测试档案和模型权重均未打入源码包。

1. 桌面项目根目录执行 ./install-lan.ps1，按需执行 ./install-local.ps1。准备 Node 可解析的 Playwright 与本机 Chrome。
2. 在 mobile/tools 下准备 platform-tools/adb.exe、emulator/emulator.exe、image/x86_64 下的 Android 14 API 34 默认系统镜像。start-test.ps1 启动专用 AVD，分配 6 GB 内存和 10 GB 数据分区，使用独立的 ADB 端口 5049 与模拟器 5574。无相机、无麦克风。分辨率复测时使用 720×1560 和 280 dpi。
3. 先构建主包，再运行 ./tests/build-tests.ps1。SDK 和 JDK 路径参数与主包相同。进入下面的测试环境，在专用 AVD 上安装两个包。先通过手机应用导入指定离线模型。

    . ./test-env.ps1
    Invoke-TestDevice install --no-incremental -r out/Memory4K-2.0.0.apk
    Invoke-TestDevice install --no-incremental -r build/checks.apk
    Invoke-TestDevice shell am instrument -w -e live yes -e recall yes -e full yes cn.memory4k.lab.tests/cn.memory4k.lab.Checks
    python -X utf8 tests/api_android.py

省略 live、recall 和 full 参数可跳过耗时的真实对话与探针。full 会将 67 行内容填到恰好 4096 B，再用真实模型处理一个新笔名。recall 单独检查英文提问时对第三人偏好的归属和原记忆保持。ApiChecks 只在独立测试进程里信任本次临时证书，用回环 HTTPS 模拟两个协议，不修改系统证书与正式 APK。测试凭据为虚构值。两个适配器各自的最后五次请求会逐字核对 4096 B 输入与压力提示。

在 mobile 目录运行 node tests/layout.cjs 可使用静态桥接数据，在 Chrome 中检查 8 组屏幕尺寸下的导航、模型入口、表单和键盘布局。该检查与应用内真实模型及网络行为的验证分开进行。

在项目根目录运行 node test_transfer.cjs 可仅验证本地文件模式。将 MEMORY4K_TEST_IP 设置为真实局域网私网地址后可检查扫码下载。额外设置 MEMORY4K_ANDROID_UI=yes 可将本次下载的 APK 安装到指定 AVD，自动选择网页二维码图片，执行预览、导入、回传与取消。再设置 MEMORY4K_MODEL_UI=yes 会真实传输、取消、重新导入 2.50 GB 模型，需保证隔离 AVD 已有一份旧模型和足够剩余空间。

完成上述双向传输测试后，使用同一签名覆盖安装，再从 mobile 目录运行 python -X utf8 tests/device_ui.py，检查模拟器冷启动后的分支、记忆、导航和许可页面。

在专用模拟器中运行 python -X utf8 tests/sample_ui.py 可通过系统文件选择器导入 4096 B 的一册版画样本。测试使用 720 × 1560 分辨率、280 dpi 的竖屏，系统文件选择器显示下载目录。

在已使用本地模型的专用模拟器中，python -X utf8 tests/research_ui.py 会建立一份告别样本，检查行为测试、停止、遗忘、交还预览、重启以及五路实验的界面。请勿用于有真实数据的设备。

另可在 mobile 目录运行 python -X utf8 tests/lan_android.py 加测试网卡 IPv4，分别核验两向记忆和模型传输、错误证书拒收以及整文件哈希。相机光学识别和真实设备的防火墙、性能及网络质量需要实机确认。

发布包使用项目根目录的 python -X utf8 pack_release.py 按白名单打包，核对 APK 摘要、原生库和主要资源，并回读压缩包逐文件检查。
