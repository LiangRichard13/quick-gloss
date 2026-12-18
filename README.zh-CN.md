# QuickGloss（划词翻译）

> English version: [README.md](README.md) · 下载最新版：[GitHub Releases](https://github.com/LiangRichard13/quick-gloss/releases/latest)

一款常驻 Windows 系统托盘的桌面翻译小工具（当前版本 **v1.0.0**）：支持**划词翻译**、**剪贴板翻译**与**截图文字识别翻译（VLM）**，同时兼容 **OpenAI 兼容接口**（`/chat/completions`）与 **Anthropic 兼容接口**（`/v1/messages`）；流式输出并在无边框悬浮卡片中离线渲染 Markdown 与 LaTeX 公式，支持三种复制模式（Markdown / 纯文本 / 富文本）、可点击链接、长文自动分段、**可选翻译记录（自动保存 / 手动保存、保留期自动清理、独立管理窗口与 TXT/MD/DOC 导出）**、主题/中英文界面及内置使用说明。

## 功能特性

- **托盘常驻**：右下角系统托盘图标，左键/双击打开设置，右键菜单支持「设置 / 截图翻译 / 翻译剪贴板 / 暂停划词监控 / 退出」。
- **划词触发**：
  - 默认「划词后显示悬浮按钮」：拖选、Shift+点击扩展选区、双击取词、三击取段后，在文本光标处的选区旁浮现蓝色圆形「译」按钮，点击即翻译；按钮大小与相对鼠标的 X/Y 偏移可在设置中调整（正数在右/下，负数在左/上）；
  - 也可在设置中切换为「划词后自动翻译」，或直接按全局快捷键 `Ctrl+Alt+T`（可改）翻译当前选区。
- **智能取词**：模拟 `Ctrl+C` 读取选区，读取后自动恢复原剪贴板内容；对浏览器、PDF、Office、微信、IDE 等几乎所有支持复制的程序有效。
- **大模型翻译**：
  - 支持 OpenAI 兼容（/chat/completions）与 Anthropic 兼容（/v1/messages）两种接口协议，设置中可切换；预设 DeepSeek / 智谱 GLM（OpenAI 与 Anthropic 端点）/ Anthropic Claude / OpenAI / 通义千问，也支持自定义接口；
  - 自动识别源语言脚本并决定方向；当源语言与目标语言一致时自动反向翻译（中英互换）；
  - 语境自动适配：系统提示词要求模型识别学术论文 / 技术文档 / 法律 / 日常等语域并选择对应译风；也可在设置中强制指定语域，并填写附加要求（如人名保留英文、术语指定译法）；
  - 流式输出，结果窗打字机式逐步渲染。
- **截图翻译（VLM）**：
  - 托盘菜单「截图翻译」或全局快捷键 `Ctrl+Alt+S`（可改，留空仅菜单触发）：全屏冻结画面并变暗，拖拽框选（显示尺寸）→ 松开即翻译；`Esc` / 右键取消；支持多显示器；
  - 仅走 VLM（不做本地 OCR），复用当前协议 / Base URL / API Key / 目标语言 / 语境模式 / 附加要求；设置中可单独填「识别模型」（留空复用当前模型，须支持图片输入，如 `deepseek-flash`、`glm-5.3-flash`、`gpt-6.2-sol`、`claude-sonnet-5`、`qwen3.7-plus`）；
  - 只翻译图片中的文字（不描述画面），保留 Markdown 与 LaTeX 公式；无文字时输出简短提示；截图 PNG 无损、长边超过 2000px 自动缩小、不写入剪贴板；结果显示在原有结果卡片，标题「截图 → 目标语言」。
- **结果卡片**：
  - 无边框圆角卡片 + 柔和阴影，默认弹出在鼠标附近并自动避让屏幕边缘；
  - 右上角：保存译文（保存到翻译记录）、复制译文（点击弹出三种复制方式：Markdown 源码 / 纯文本 / 富文本）、固定窗口（固定后点击外部不关闭）、关闭；
  - 未固定时，点击窗口外或焦点离开即自动关闭；标题栏可拖拽移动；
  - 自动跟随系统浅色/深色主题；字号三档可调；
  - Markdown 完整渲染（标题、列表、表格、代码块、引用、链接），LaTeX 公式支持 `$...$`、`$$...$$`、`\(...\)`、`\[...\]`，本地 KaTeX 离线渲染；译文中的链接（http/https/mailto）可直接点击并由系统默认浏览器/邮件程序打开，`www.` 或省略协议的域名自动补全为 `https://`，相对链接不会把结果页导航走；
  - 超长文本（默认超过 5000 字符）先询问是否仍要翻译。
- **翻译记录**：
  - 设置 → 翻译记录：提供「自动保存翻译记录」开关（默认关闭）与「保留时长」（1 / 3 / 7 / 14 / 30 天，默认 7 天）及「查看与管理翻译记录…」入口；开启自动保存后每次翻译成功自动保存，结果窗右上角「保存」按钮可随时手动保存，重复点击不会产生重复记录；
  - 后台清理：独立守护线程在程序启动时立即检查，并在运行期间每 30 分钟或修改保留期后清理到期记录，不阻塞界面与翻译；仅单实例主进程执行清理；
  - 独立管理窗口：每条记录直接显示时间戳、翻译方式（划词 / 剪贴板 / 截图）、语言方向、模型以及原文 / 译文概览（截图记录标注无原文）；点击「详情」可展开查看保存方式（自动 / 手动）、服务商、接口协议、语境模式与字符数；支持浅/深色主题与中英文实时切换；
  - 删除：单条删除、勾选 / 全选批量删除、按时间批量删除（早于 1 / 3 / 7 / 14 / 30 天或选择日期及之前的全部记录），删除前均有确认；
  - 导出：勾选一条或多条记录后可导出为**一份文件**——纯文本 `.txt`（干净纯文本，UTF-8 BOM）、Markdown `.md`（保留 Markdown 源，UTF-8）或 Word 富文本 `.doc`（自包含 HTML，保留标题、加粗、表格、代码块、链接与渲染后的 KaTeX 公式，浅色文档配色）；多条记录按时间从旧到新拼接，每条以 `时间 · 方式 · 语言方向 · 模型` 元信息标题开头；导出不修改剪贴板；
  - 存储：`%APPDATA%\WordTranslator\history.json`，译文按 Markdown 源格式保存；临时文件 + 原子替换写入，线程安全，文件损坏时安全回退为空；卸载保留配置与翻译记录。
- **主题与语言**：
  - 设置窗顶栏提供主题切换按钮（太阳/月亮图标）一键切换深浅色；「外观与启动」中提供「主题」下拉（跟随系统 / 浅色 / 深色），立即生效并自动保存，同步刷新设置窗、已打开的结果卡片、使用说明窗口与托盘菜单；
  - 设置窗顶栏提供语言按钮（EN / 中）与「界面语言」下拉（中文 / English），一键切换全部面板文本（设置窗、托盘菜单、结果卡片按钮与提示、错误信息、截图提示、使用说明等），立即生效并自动保存。
- **内置使用说明**：
  - 设置窗顶栏圆形「?」按钮打开可滚动说明窗口，按「快速开始 / 划词翻译 / 剪贴板与截图翻译 / 结果窗口 / 翻译记录 / 托盘与快捷键 / 语言、语境与外观 / 常见问题」分区介绍用法与排查；
  - 跟随浅色/深色主题并随中英文界面实时刷新；顶栏可拖拽移动，内容可滚动，按 Esc 或右上角关闭。
- **阅读/翻译效率功能**：
  - **长文自动分段翻译**：选区或剪贴板文本超过 1800 字符时，自动按段落/句子边界切分，逐段流式翻译并合并到同一结果卡片，标题显示进度（如 `· 1/4`）；超过「单次上限」时仍先确认；
  - **翻译剪贴板**：托盘菜单「翻译剪贴板」或全局快捷键 `Ctrl+Alt+V`（可改/可清空）直接翻译剪贴板文本——网页/文档 `Ctrl+A/C` 复制全文后一键翻译，不修改剪贴板内容；
  - **复制模式**：复制按钮提供 Markdown 源码（原始译文与公式源码）、纯文本（去掉 Markdown 标记，保留列表、表格、代码与公式文本，适合发微信/粘贴普通文本框）、富文本（保留标题、加粗、表格、代码块等格式及渲染后的公式，统一浅色配色，适合粘贴到 Word 等文档）；
  - **原文/译文切换**：结果卡片右上角文档按钮一键在译文与原文之间切换对照（截图翻译不显示）；
  - **重新翻译**：结果卡片刷新按钮可重新请求同一文本/截图；
  - **品牌标志**：应用图标、托盘图标与悬浮按钮统一为蓝紫渐变 + 白色 Q + 光泽星芒的 QuickGloss 标志。
- **其他**：单实例运行、开机自启（写入注册表 Run 键）、最小字符数 / 触发延迟 / 单次上限可调、接口「测试连接」。

## 下载

Windows 安装包与免安装便携版均发布在 [GitHub Releases](https://github.com/LiangRichard13/quick-gloss/releases/latest)：

| 版本 | 安装包 | 说明 |
| --- | --- | --- |
| v1.0.0 | `QuickGloss-v1.0.0-win64-setup.exe` | **安装版（推荐）**：按当前用户安装到 `%LOCALAPPDATA%\Programs\QuickGloss`（无需管理员权限），创建开始菜单快捷方式与可选桌面快捷方式，注册卸载程序；安装/卸载前自动结束运行中的 QuickGloss，卸载时保留 `%APPDATA%\WordTranslator` 中的配置与 API Key |
| v1.0.0 | `QuickGloss-v1.0.0-win64-portable.zip` | **便携版**：解压整个文件夹后直接运行 `WordTranslator.exe`，无需安装 |

两个包都包含本文介绍的全部功能与完整运行环境（解压后约 370 MB，无需安装 Python）。配置与 API Key 保存在 `%APPDATA%\WordTranslator\config.json`，翻译记录保存在 `%APPDATA%\WordTranslator\history.json`。

> 当前未做代码签名，首次运行安装包时 Windows SmartScreen 可能提示“未知发布者”，点击“更多信息 → 仍要运行”即可。

## 环境要求

- Windows 10 / 11（64 位）
- Python 3.10+（开发环境验证于 Anaconda Python 3.12）
- 依赖见 `requirements.txt`：PyQt5 5.15、PyQtWebEngine 5.15、openai、pynput

## 快速开始（源码运行）

```bash
pip install -r requirements.txt
python main.py
```

首次启动若未配置 API Key，会自动弹出设置窗口。填写服务商、API Key、模型后点击「测试连接」验证，再点「保存并应用」。

## 设置项说明

> 设置窗顶栏的圆形「?」按钮可随时打开内置使用说明窗口。

| 分组 | 设置项 | 说明 |
| --- | --- | --- |
| 顶栏 | 「?」按钮 | 打开内置使用说明窗口 |
| 接口配置 | 服务商 | 选择预设自动填充接口协议、Base URL 与模型，可手动修改 |
| 接口配置 | 接口协议 | OpenAI 兼容（`/chat/completions`）/ Anthropic 兼容（`/v1/messages`） |
| 接口配置 | Base URL / API Key / 模型 | 所选协议的三项接口凭据；API Key 以明文保存在配置文件 |
| 接口配置 | 测试连接 | 发送最小请求验证连通性与鉴权 |
| 翻译设置 | 目标语言 | 默认简体中文，可下拉选择或手动输入其他语言 |
| 翻译设置 | 语境模式 | 自动识别语域 / 强制学术论文 / 强制技术文档 / 强制日常口语 |
| 翻译设置 | 附加要求 | 追加到系统提示词的额外要求 |
| 划词与触发 | 触发方式 | 划词后显示悬浮按钮 / 划词后自动翻译 |
| 划词与触发 | 快捷键 | 全局热键（默认 `Ctrl+Alt+T`），选中文字后按下直接翻译 |
| 划词与触发 | 剪贴板翻译 | 翻译当前剪贴板文本的全局热键（默认 `Ctrl+Alt+V`；留空禁用；不能与其他快捷键重复） |
| 划词与触发 | 最小字符数 | 小于该长度的选区不触发（默认 2） |
| 划词与触发 | 触发延迟 | 松开鼠标后等待无新操作再判定（默认 300 ms） |
| 划词与触发 | 单次上限 | 超过该字符数时提示确认（默认 5000） |
| 截图翻译（VLM） | 截图快捷键 | 全屏框选截图并翻译的全局热键（默认 `Ctrl+Alt+S`；留空禁用） |
| 截图翻译（VLM） | 识别模型 | 识别并翻译截图中文字的视觉模型（留空复用当前模型，须支持图片输入） |
| 翻译记录 | 自动保存翻译记录 | 开启后每次成功翻译自动保存（`history_auto_save`，默认关闭）；结果窗保存按钮始终可手动保存 |
| 翻译记录 | 保留时长 | 到期自动清理：1 / 3 / 7 / 14 / 30 天（`history_retention_days`，默认 7 天） |
| 翻译记录 | 查看与管理翻译记录… | 打开独立记录管理窗口（概览、折叠详情、单删/批删/按时间删除、TXT/MD/DOC 导出） |
| 外观与启动 | 主题 | 跟随系统 / 浅色 / 深色；顶栏日月按钮即时切换并自动保存 |
| 外观与启动 | 界面语言 | 中文 / English；顶栏「EN / 中」按钮即时切换并自动保存 |
| 外观与启动 | 结果窗字号 | 小 / 中 / 大 |
| 外观与启动 | 开机自启 | 写入 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` |
| 外观与启动 | 悬浮按钮大小 / 水平偏移 / 垂直偏移 | 悬浮按钮直径（24–72 px）及相对光标的偏移（正数右/下，负数左/上） |
| 底部 | 恢复默认设置 | 确认后将所有设置重置为默认值（含接口配置、API Key、快捷键、主题、界面语言与翻译记录设置等），点击“保存并应用”后生效 |

配置文件位置：`%APPDATA%\WordTranslator\config.json`（与托盘配置同步，可直接编辑但需重启生效）。翻译记录文件为 `%APPDATA%\WordTranslator\history.json`（可选本地存储，译文为 Markdown 源格式；默认不自动保存，到期自动清理；卸载时保留）。

## 打包为免安装 exe

```bat
build.bat
```

产物：`dist\WordTranslator\WordTranslator.exe`。分发时请**整个 `dist\WordTranslator` 目录**一起拷贝（Qt WebEngine 运行库与离线渲染资源均在目录内）。构建脚本会：

1. 将当前 Python 环境的 `Library\bin`（Anaconda 下 `Qt*_conda.dll` 等所在目录）加入 `PATH` 后再调用 PyInstaller；
2. 排除 numpy / pandas / matplotlib / PIL 等无关重型依赖，避免依赖图膨胀；
3. 构建结束后运行 `scripts/patch_build_dlls.py`，用 PE 导入表扫描 `dist` 中仍缺失的 DLL 并从本机 Python 环境补齐，兜底解决 conda 环境 PyQt5 运行时 DLL 漏打包问题。

若窗口模式启动异常，可查看 `%APPDATA%\WordTranslator\error.log`。排查交互链路时可设置环境变量 `WT_DEBUG_LOG=<日志文件路径>` 再启动，程序会把鼠标手势、剪贴板取词、请求发起/完成等事件写入该文件（不设置时无任何额外开销）。

### 制作 Windows 安装包

安装包脚本为 `installer/QuickGloss.iss`（Inno Setup 6：当前用户安装、开始菜单/桌面快捷方式、卸载程序、版本信息、安装与卸载前自动结束进程）。先执行 `build.bat` 生成便携目录，再用 Inno Setup 6 编译：

```bat
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\QuickGloss.iss
```

产物：`dist\QuickGloss-v1.0.0-win64-setup.exe`。安装到 `%LOCALAPPDATA%\Programs\QuickGloss`，并在 Windows「设置 → 应用」中注册卸载项；卸载不会删除 `%APPDATA%\WordTranslator\config.json`。

## 目录结构

```
main.py                  程序入口（HighDPI、单实例、烟雾测试参数 --smoke-test）
app/
  constants.py           常量、预设、默认配置
  config.py              配置读写、主题检测、开机自启
  translator.py          语言方向判断、提示词、流式调用、错误分类
  clipboard_util.py      剪贴板快照/恢复、模拟 Ctrl+C
  selection.py           全局鼠标手势（拖选/双击/三击）与快捷键监听、自家窗口登记
  theme.py               浅色/深色配色、QSS、阴影绘制
  widgets.py             自绘开关与下拉框
  floating_button.py     划词悬浮小圆钮（不抢焦点）
  result_window.py       翻译结果卡片窗口（WebEngine 渲染）
  settings_window.py     设置窗口
  manual.py              使用说明窗口（顶栏「?」打开，中英文/主题实时同步）
  history.py             翻译记录存储（原子 JSON、Markdown 源）、后台保留期清理线程、预览辅助
  history_window.py      独立翻译记录管理窗口（概览、折叠详情、删除、导出）
  history_export.py      翻译记录导出 TXT / Markdown / 富文本 .doc（多条拼接为单文件）
  controller.py          主控制器（托盘、取词、翻译流程、窗口管理）
  web/                   离线前端资源：result.html/css/js、KaTeX、marked、DOMPurify
assets/app.ico           应用图标（scripts/make_icon.py 生成）
scripts/                 开发验证脚本与构建辅助（非运行时依赖）
  dev_shot.py            浅色/深色界面渲染截图
  dev_manual_shot.py     使用说明窗口与设置顶栏「?」按钮渲染/交互检查
  dev_copy_test.py       结果卡片三种复制方式（Markdown / 纯文本 / 富文本）与链接点击测试
  dev_history_test.py    翻译记录测试（存储/清理线程/设置项/保存按钮/管理窗口/TXT-MD-DOC 导出）
  dev_mock_test.py       本地 Mock OpenAI 流式服务端到端测试
  dev_edge_test.py       错误提示 / 超长文本 / 未配置提示等边界流程测试
  dev_frozen_e2e.py      冻结版 exe 端到端链路测试（合成双击触发悬浮按钮）
  dev_smoke_api.py       冻结版 API 自检（启动本地 Mock 校验连接与流式调用）
  patch_build_dlls.py    打包后补齐 conda 环境缺失 DLL
  make_icon.py           图标生成
installer/QuickGloss.iss  Inno Setup 6 安装包脚本（安装向导、快捷方式、卸载程序）
build.bat / requirements*.txt / WordTranslator.spec
```

## 已知限制

- 以管理员身份运行的窗口（如管理员权限的终端/编辑器）无法接收普通权限进程的模拟按键，需以管理员身份运行本程序。
- 个别屏蔽模拟按键的应用（部分游戏、远程桌面、自绘界面）无法取词。
- 剪贴板恢复覆盖全部格式，但遇到极特殊的剪贴板格式或剪贴板管理器抢占时可能恢复不完整。
- 模型需支持 OpenAI 兼容的 `/chat/completions` 流式接口；若接口不支持 `temperature` 参数会自动重试去掉该参数。
- 本项目仅支持 Windows（依赖 Win32 扩展样式、注册表、剪贴板序列号等）。

## 开发验证脚本

```bash
python scripts/make_icon.py          # 重新生成图标
python scripts/dev_shot.py           # 截图验证界面（输出到 _shots/）
SHOT_DARK=1 python scripts/dev_shot.py  # 深色主题截图
python scripts/dev_manual_shot.py    # 使用说明窗口与顶栏「?」按钮截图/交互检查（输出到 _shots_manual/）
python scripts/dev_copy_test.py      # 结果卡片复制方式与链接点击测试（输出到 _shots_copy/）
python scripts/dev_history_test.py   # 翻译记录存储/清理线程/保存按钮/管理窗口/导出测试（输出到 _shots_history/）
python scripts/dev_mock_test.py      # Mock 流式服务端到端验证
python main.py --smoke-test          # 启动冒烟测试（2.5 秒后自动退出）
python main.py --render-test out.png  # 打开结果窗渲染示例 Markdown/LaTeX 并截图
```
