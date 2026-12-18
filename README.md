<p align="center">
  <img src="assets/app.png" width="96" height="96" alt="QuickGloss icon">
</p>

<h1 align="center">QuickGloss</h1>

<p align="center">
  <strong>A lightweight Windows tray utility that translates any selected text — and text inside screenshots — with OpenAI-compatible or Anthropic-compatible LLM / VLM APIs.</strong><br>
  Streaming Markdown + LaTeX popup, context-aware academic/technical tone, clipboard-safe word capture, and region-screenshot translation.
</p>

<p align="center">
  <img alt="Platform: Windows 10/11" src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-2563EB">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3B82F6">
  <img alt="UI: PyQt5" src="https://img.shields.io/badge/UI-PyQt5-41CD52">
  <a href="README.zh-CN.md"><img alt="中文说明" src="https://img.shields.io/badge/lang-简体中文-6B7280"></a>
</p>

QuickGloss v1.0.0 is a complete Windows tray translation assistant: highlight text in any application (browsers, PDF readers, Office, WeChat, terminals, IDEs), copy a whole document, or capture a screen region, and QuickGloss translates it with any OpenAI-compatible (`/chat/completions`) or Anthropic-compatible (`/v1/messages`) model — DeepSeek, Zhipu GLM (including its Anthropic endpoint), Anthropic Claude, OpenAI, Qwen, or your own gateway. Translations stream into a sleek frameless card with full **Markdown + LaTeX** rendering (bundled offline KaTeX), three copy modes (**Markdown source / clean plain text / formatted rich text**), and directly clickable links. Long documents are automatically split into sequential chunks, clipboard text can be translated without selecting (`Ctrl+Alt+V`), and screenshots are sent to a vision-capable model (VLM) to recognize and translate the text inside the image (`Ctrl+Alt+S`). An optional **translation history** (auto-save off by default) keeps recent results with configurable 1/3/7/14/30-day retention, a standalone manager with deletion and export to TXT / Markdown / rich Word `.doc`. The interface ships in **中文 / English** with instant light/dark theme switching and a built-in **?** user guide.

## Overview

- **Selection translation** — drag-select, Shift+click, double-click word or triple-click paragraph; only real I-beam text selections trigger (dragging windows/scrollbars never does). A focus-less floating button with configurable size and cursor offsets appears by default, or switch to auto-translate; a global hotkey (default `Ctrl+Alt+T`) translates the current selection instantly.
- **Clipboard translation** — copy an entire webpage or document (`Ctrl+A`, `Ctrl+C`), then press `Ctrl+Alt+V` or choose the tray action; the clipboard itself is never modified.
- **Screenshot translation (VLM)** — press `Ctrl+Alt+S` or use the tray menu, drag over any screen region on any monitor, and the image goes straight to a vision-capable model. Only visible text is translated (no image description, no local OCR, no clipboard writes); an optional dedicated VLM model can be configured.
- **Translation engine** — OpenAI-compatible and Anthropic-compatible protocols, streaming output, five provider presets plus Custom, automatic language-direction detection, context-aware tone (academic / technical / legal / news / casual) with optional style overrides and extra instructions, retry logic and readable provider error messages.
- **Result card** — Markdown and LaTeX (`$...$`, `$$...$$`, `\(...\)`, `\[...\]`) rendered offline; source/translation toggle; retranslate; copy as Markdown, plain text or rich text; clickable `http`/`https`/`mailto` links with `www.`/scheme-less normalization; pin, drag, click-outside auto-close and three font sizes.
- **Long-text efficiency** — text above 1,800 characters is chunked at paragraph/sentence boundaries and translated sequentially into one merged card with progress (`· 1/4`); selections above the configurable 5,000-character limit ask for confirmation first.
- **Translation history** — optional auto-save (off by default) plus a save button in every result card. Records store timestamp, translation method (selection / clipboard / screenshot), language direction, model, source text and raw Markdown translation. Records expire automatically after 1 / 3 / 7 / 14 / 30 days (default 7) via a background cleanup thread, and a standalone manager supports previews, expandable metadata, single/batch/time-based deletion and batch export to TXT, Markdown or rich `.doc`.
- **Customization & help** — 中文 / English UI, Follow system / Light / Dark theme, floating-button diameter/offsets, launch at login, connection test, and a themed built-in user guide opened from the **?** button in the Settings header.

## Screenshots

| Result popup — light | Result popup — dark |
| --- | --- |
| ![Result popup light](docs/screenshot-result-light.png) | ![Result popup dark](docs/screenshot-result-dark.png) |
| **Settings — light** | **Settings — dark** |
| ![Settings light](docs/screenshot-settings-light.png) | ![Settings dark](docs/screenshot-settings-dark.png) |
| **User guide — light** | **User guide — dark** |
| ![User guide light](docs/screenshot-manual-light.png) | ![User guide dark](docs/screenshot-manual-dark.png) |
| **Translation history — light** | **Translation history — dark** |
| ![Translation history light](docs/screenshot-history-light.png) | ![Translation history dark](docs/screenshot-history-dark.png) |

## Features

### Selection & triggering
- **Selection gestures**: drag-select, Shift+click range extension, double-click a word, and triple-click a paragraph, followed by a short 300 ms debounce to avoid accidental triggers.
- **Text-only triggering**: the press point must be over the system I-beam (text) cursor, so dragging window title bars, scrollbars, sliders or canvas areas never pops up the button.
- **Floating button** (default): a small blue “译” button appears next to the cursor after selection; click it to translate. It never steals focus from the source application and hides automatically after 9 seconds or when you click elsewhere. Its **diameter and X/Y offset from the cursor are configurable** in Settings (positive = right/down, negative = left/up) so it can avoid overlapping other floating widgets.
- **Auto-translate mode**: switch in Settings to translate immediately after a selection, without clicking.
- **Global hotkey**: press `Ctrl+Alt+T` (configurable) to translate the current selection at any time.
- **Clipboard-safe capture**: QuickGloss snapshots the clipboard, sends a single `Ctrl+C` to the foreground app, reads the selected Unicode text, and restores your original clipboard — your copy buffer is left untouched.
- **Filtering**: minimum selection length (default 2 characters) and a configurable maximum (default 5,000 characters) with a confirmation prompt for oversized selections.

### LLM translation
- **OpenAI-compatible or Anthropic-compatible API** (selectable via **Protocol** in Settings): configure Base URL, API key and model. Built-in presets for DeepSeek, Zhipu GLM (OpenAI and Anthropic endpoints), Anthropic Claude, OpenAI and Qwen, plus a Custom option. Anthropic thinking blocks are ignored so only the final translation is displayed.
- **Streaming output** with live incremental rendering in the result card.
- **Language direction**: local Unicode-script detection (CJK, kana, Hangul, Cyrillic, Arabic, Latin) decides the direction. If the selection is already in the target language, QuickGloss automatically translates into the fallback language (Chinese → English, otherwise → Simplified Chinese).
- **Context-aware tone**: the system prompt asks the model to classify the register (academic paper, technical documentation, legal text, news, casual conversation) and match it. For academic papers this means precise, formal prose with field-standard terminology, and no additions or omissions.
- **Style override & extra instructions**: optionally force academic, technical or casual style and add custom requirements such as “keep author names in English” or “keep the tone formal”.
- **Output rules**: translation only (no commentary), Markdown structure preserved, LaTeX formulas kept intact, proper nouns / abbreviations / URLs / code identifiers untouched.
- **Long-document chunked translation**: text longer than 1,800 characters (a long selection from a webpage/PDF or copied document text) is automatically split at paragraph/sentence boundaries, translated chunk by chunk sequentially, and streamed into a single merged result card. The header shows progress (e.g. `· 1/4`). The max-character confirmation still applies above your configured limit (default 5,000).
- **Translate clipboard**: tray menu **Translate clipboard** or global hotkey `Ctrl+Alt+V` (configurable; clear to disable) translates the current clipboard text directly — copy an entire webpage or document with `Ctrl+A/C` and translate without selecting. The clipboard itself is not modified.
- **Source / translation toggle**: the result card header has a document button that flips between the translation and the original source text (hidden for screenshot translations), handy for comparing long passages.
- **Retranslate**: the result card header includes a refresh button that re-requests the same text/screenshot.
- **Connection test**: verify Base URL, API key and model from the Settings window with one click.
- **Resilience**: if a provider rejects the `temperature` parameter, the request is retried without it automatically. If a streaming response carries no visible text (some gateways or thinking models), QuickGloss falls back to a single non-streaming request; if the model still returns only reasoning content or an empty answer, a precise message is shown with a Retry button. Non-standard HTTP 200 error bodies (e.g. `{"code":500,"msg":"404 NOT_FOUND"}`) are surfaced with the real server message instead of a generic empty-content error.

### Appearance & language
- **Theme switch**: header button (sun / moon) in Settings toggles between light and dark instantly; a **Theme** dropdown offers Follow system / Light / Dark. The choice is saved immediately and applied live to Settings, open result cards, tray menu and native windows.
- **UI language**: header button (`EN` / `中`) and a **Language** dropdown switch the whole interface between **中文** and **English** instantly — settings window (rebuilt on the fly, preserving unsaved edits), tray menu, result-card buttons/tooltips, loading/error messages, screenshot overlay hint and provider error messages. External API prompts are language-agnostic; translations follow your target language as before.

### Built-in user guide
- A circular **?** button in the Settings header opens a themed, scrollable **User guide** window covering quick start, selection translation, clipboard & screenshot translation, the result window, translation history, tray & hotkeys, language/context/appearance and FAQ.
- The guide follows the current light/dark theme and switches between 中文 and English live with the UI; drag the header to move it, scroll the content, and close with the × button or `Esc`.

### Screenshot translation (VLM)
- **Triggers**: tray menu **截图翻译** and global hotkey `Ctrl+Alt+S` (configurable; clear the shortcut to disable the hotkey). Pausing selection monitoring does not disable screenshot translation.
- **Full-screen region selection**: freezes all monitors in a dimmed overlay; drag to select (a size badge is shown) and release to start immediately; `Esc` or right-click cancels. Works across a multi-monitor virtual desktop.
- **Vision-capable model required**: reuses the current protocol, Base URL, API key, target language, context mode and extra instructions. A separate **VLM model** field can be set in Settings (empty = reuse the current model). No local OCR is performed — the image goes straight to your VLM; text-only models surface the provider error.
- **Output**: translation of the text visible in the image only (no image description), preserving Markdown structure and LaTeX formulas (`$...$`, `$$...$$`). If no text is recognized, a short “no text recognized” note is returned in the target language.
- **Result**: reuses the result card (streaming, Markdown/LaTeX, copy, pin, click-outside auto-close) with header `截图 → 简体中文` and loading state `正在识别并翻译…`.
- **Image handling**: lossless PNG; long edges above 2000 px are downscaled proportionally; the screenshot is **not** written to the clipboard.

### Result card
- Frameless rounded card with a soft shadow, positioned near the cursor and flipped or clamped to stay on-screen.
- Header shows the detected source → target language (e.g. `英文 → 简体中文`) and can be dragged to move the card.
- **Copy**: the copy button opens a three-format menu — **Markdown source** (raw translation with formulas, the previous default), **plain text** (Markdown markup removed; headings, bullets, tables, code and formula TeX kept as readable text), or **rich text** (formatted headings, bold/italic, tables, code blocks and rendered KaTeX math; dark-theme colors normalized to a light, document-friendly palette). The icon briefly turns into a check mark, and the clipboard's plain-text fallback is always the clean plain-text version.
- **Save to history**: the save button stores the finished translation in Translation history. When **Auto-save translations** is enabled in Settings, the result is saved automatically on completion and the button shows a saved state (no duplicate records); manual saving always works when auto-save is off. The button is disabled while loading, streaming or after an error.
- **Pin**: pinned cards stay open when you click outside or switch focus; click the pin again to unpin. Multiple pinned cards can coexist.
- **Auto-close**: unpinned cards close when you click outside or the window loses focus.
- **LaTeX & Markdown**: bundled offline KaTeX 0.16.11 + marked 12 + DOMPurify 3. No network access is needed to render results. Supports `$...$`, `$$...$$`, `\(...\)`, `\[...\]`, headings, lists, tables, code blocks, blockquotes and links. Currency-like text such as `$5 and $10` is not mistaken for math.
- Context menu is disabled. **Links are directly clickable**: `http` / `https` / `mailto` links open in your default browser or mail app via the system handler, hover shows the URL and a pointer cursor, bare URLs / `www.` / scheme-less domain links are normalized to `https://`, and relative/unsafe links are blocked so the result page cannot be navigated away or broken.
- **Theme & typography**: follows the Windows light/dark theme automatically; three font sizes (small 13 px / medium 15 px / large 17 px).
- **States**: loading animation, streaming, error with **Retry**, missing-configuration prompt with **Open Settings**, oversized-text confirmation, and empty-response handling.

### Translation history
- **Auto-save & manual save**: Settings → **Translation history** has an **Auto-save translations** switch (default **off**) and a retention dropdown (1 / 3 / 7 / 14 / 30 days, default **7**). When auto-save is on, every successful non-empty translation (text or screenshot) is saved once with `save_kind=auto`; the result-card **Save** button lets you save manually at any time and prevents duplicates.
- **Cleanup thread**: a dedicated background daemon thread checks expired records immediately at startup and periodically while the app is running (every 30 minutes), and also when the retention period is changed; it never blocks the UI or translation work. Only the primary instance runs cleanup.
- **Manager window**: click **View & manage history…** in Settings to open the standalone, themed (light/dark, 中文/English) history window. Every card directly shows the timestamp, method badge (划词 / 剪贴板 / 截图), language direction, model, source preview and translation preview (screenshot records show “no source text”). Click **Details / 详情** to expand secondary metadata: save type (auto/manual), provider, protocol, context mode and character counts.
- **Deletion**: delete a single record, select records via checkboxes (with select-all) and delete in bulk, or **Delete by time** — older than 1 / 3 / 7 / 14 / 30 days or all records on/before a chosen date. Destructive actions ask for confirmation.
- **Export**: select one or more records and export as a single file in one of three formats — **TXT** (clean plain text, UTF-8 with BOM), **Markdown `.md`** (raw Markdown source, UTF-8), or **Word `.doc`** (self-contained rich-text HTML with formatted headings, tables, code blocks, links and rendered KaTeX formulas in a light document palette). Multiple records are sorted chronologically and concatenated; each record starts with a metadata heading `timestamp · method · language direction · model`. Export runs through an offscreen local renderer and never modifies the clipboard.
- **Storage**: `%APPDATA%\WordTranslator\history.json` with `translation` stored as raw Markdown source; atomic write (temp file + replace), thread-safe access and tolerant loading of corrupt files. Uninstalling QuickGloss keeps user config and history files.

### Tray & desktop integration
- System tray icon: left-click or double-click opens Settings; the right-click menu offers **Settings**, **Screenshot translation**, **Translate clipboard**, **Pause selection monitoring** and **Quit**.
- **QuickGloss brand mark**: app icon, tray icon and floating button share the blue-violet gradient logo with a white **Q** and a gloss sparkle; the floating button keeps its configurable diameter and cursor offsets.
- Single-instance application: launching a second copy brings up the Settings window of the running instance.
- Optional **launch at login** (writes `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`).
- Tray notification if the global hotkey cannot be registered.

## Requirements
- Windows 10 or 11 (64-bit)
- Python 3.10+ (developed and verified with Anaconda Python 3.12)
- Runtime packages (`requirements.txt`):
  - PyQt5 5.15.10, PyQtWebEngine 5.15.6
  - openai ≥ 1.30.0
  - httpx ≥ 0.27.0 (also installed by the OpenAI SDK; used by the Anthropic client)
  - pynput ≥ 1.7.6

## Download

The **Windows installer** and portable build are published on [GitHub Releases](https://github.com/LiangRichard13/quick-gloss/releases/latest):

| Release | Asset | Notes |
| --- | --- | --- |
| v1.0.0 | `QuickGloss-v1.0.0-win64-setup.exe` | **Installer (recommended)** — per-user install to `%LOCALAPPDATA%\Programs\QuickGloss` (no administrator rights required), Start Menu shortcut and optional desktop shortcut, registered uninstaller, automatically closes a running instance before install/uninstall; user settings in `%APPDATA%\WordTranslator` are kept on uninstall |
| v1.0.0 | `QuickGloss-v1.0.0-win64-portable.zip` | **Portable** — unzip the folder and run `WordTranslator.exe`, no installation required |

Both builds contain the complete feature set described in this README and the self-contained runtime (~370 MB extracted, no Python installation required). Settings and API keys are stored in `%APPDATA%\WordTranslator\config.json`.

> The binaries are not code-signed, so Windows SmartScreen may show an "unknown publisher" warning on first run — choose **More info → Run anyway**.

## Quick start (from source)
```bash
pip install -r requirements.txt
python main.py
```
On first launch (no API key configured) the Settings window opens automatically. Pick a provider, enter your API key and model, click **Test connection**, then **Save & apply**.

## Building a standalone portable EXE
```bat
build.bat
```
The output is `dist\WordTranslator\WordTranslator.exe`. Distribute the **whole `dist\WordTranslator` folder** — Qt WebEngine runtime libraries and offline rendering assets live inside it (the folder is ~370 MB because it embeds Chromium via Qt WebEngine).

`build.bat` performs three steps:
1. Installs build requirements (`requirements-build.txt`, i.e. PyInstaller).
2. Prepends the active Python environment's `Library\bin` to `PATH` (so PyInstaller resolves Anaconda's `Qt*_conda.dll` files), then runs PyInstaller in one-folder windowed mode with the `app\web` assets, `Library\ssl\cacert.pem`, pynput backends and a list of excluded heavy packages (numpy, pandas, matplotlib, scipy, PIL, torch, PyQt6, PySide6, etc.).
3. Runs `scripts\patch_build_dlls.py`, which scans PE import tables in `dist` and copies any still-missing DLLs from the local Python environment — a safety net for conda-based PyQt5 builds.

> The executable, configuration folder and registry value are named `WordTranslator` for compatibility; the project itself is called QuickGloss.

### Building the Windows installer

The Inno Setup 6 script is `installer\QuickGloss.iss` (per-user install, Start Menu/desktop shortcuts, uninstaller, version info, process stop on install/uninstall). After building the portable folder with `build.bat`, compile it with [Inno Setup 6](https://jrsoftware.org/isinfo.php):

```bat
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\QuickGloss.iss
```

Output: `dist\QuickGloss-v1.0.0-win64-setup.exe`. The installer places the app in `%LOCALAPPDATA%\Programs\QuickGloss`, registers an uninstaller in Windows Settings → Apps, and leaves `%APPDATA%\WordTranslator\config.json` untouched on uninstall.

## Settings reference

Click the circular **?** button in the Settings header at any time to open the built-in User guide.

| Group | Option | Description |
| --- | --- | --- |
| API | Provider | Preset that fills protocol, Base URL and model (DeepSeek / Zhipu GLM / Zhipu GLM Anthropic / Anthropic Claude / OpenAI / Qwen / Custom) |
| API | Protocol | `OpenAI-compatible` (`/chat/completions`) or `Anthropic-compatible` (`/v1/messages`) |
| API | Base URL / API key / Model | Endpoint credentials for the selected protocol. The API key is stored in plain text in the local config file |
| API | Test connection | Sends a minimal request to verify connectivity and authentication |
| Translation | Target language | Default `简体中文`; pick from the list or type any language |
| Translation | Context mode | Auto-detect register / Force academic paper / Force technical docs / Force casual speech |
| Translation | Extra instructions | Appended to the system prompt (e.g. naming conventions, style notes) |
| Trigger | Trigger mode | Show floating button after selection / Auto-translate after selection |
| Trigger | Hotkey | Global hotkey (default `Ctrl+Alt+T`); must include a modifier, captured with a key-sequence field |
| Trigger | Clipboard hotkey | Global hotkey to translate current clipboard text (default `Ctrl+Alt+V`; leave empty to disable; must differ from other hotkeys) |
| Trigger | Min characters | Selections shorter than this are ignored (default 2) |
| Trigger | Trigger delay | Quiet period after mouse release before a gesture fires (default 300 ms) |
| Trigger | Max characters | Selections above this limit ask for confirmation (default 5,000) |
| Screenshot (VLM) | Screenshot hotkey | Global hotkey to start region-capture translation (default `Ctrl+Alt+S`; leave empty to disable) |
| Screenshot (VLM) | VLM model | Model used to read and translate text in screenshots (`vlm_model`); empty = reuse the current model; must accept image input |
| Translation history | Auto-save translations | Automatically save every successful translation (`history_auto_save`; default off). The result-card save button always works for manual saves |
| Translation history | Keep records for | Automatic expiry and background cleanup: 1 / 3 / 7 / 14 / 30 days (`history_retention_days`; default 7) |
| Translation history | View & manage history | Opens the standalone history manager (previews, expandable details, single/batch/time deletion, TXT/MD/DOC export) |
| Appearance & startup | Theme | `Follow system` / `Light` / `Dark` (`theme`); header button toggles light/dark instantly, saved immediately |
| Appearance & startup | Language | `中文` / `English` (`ui_language`); switches all panels immediately, saved immediately |
| Appearance & startup | Result font size | Small / Medium / Large |
| Appearance & startup | Floating button size / offsets | Diameter 24–72 px (`float_size`) and X/Y offset from the cursor (`float_offset_x`, `float_offset_y`); positive = right/down, negative = left/up |
| Appearance & startup | Launch at login | Adds or removes the HKCU Run entry |
| Footer | Restore defaults | After confirmation, resets every Settings field (API configuration, API key, hotkeys, theme, UI language, history settings, floating button, etc.) to defaults; click **Save & apply** to persist |

### Configuration file
`%APPDATA%\WordTranslator\config.json` — persisted automatically when you click **Save & apply**. Defaults:

```json
{
  "provider": "DeepSeek",
  "api_protocol": "openai",
  "theme": "system",
  "ui_language": "zh",
  "base_url": "https://api.deepseek.com",
  "api_key": "",
  "model": "deepseek-flash",
  "vlm_model": "",
  "screenshot_hotkey": "Ctrl+Alt+S",
  "clipboard_hotkey": "Ctrl+Alt+V",
  "target_lang": "简体中文",
  "style_mode": "auto",
  "extra_prompt": "",
  "trigger_mode": "button",
  "hotkey": "Ctrl+Alt+T",
  "min_chars": 2,
  "delay_ms": 300,
  "max_chars": 5000,
  "font_size": "medium",
  "float_size": 38,
  "float_offset_x": 14,
  "float_offset_y": 16,
  "autostart": false,
  "history_auto_save": false,
  "history_retention_days": 7
}
```

> **Security note**: the API key is stored in plain text. This is intended for personal use on your own machine; protect the file accordingly. Translation history is optional and local only: translations (in raw Markdown) are stored in `%APPDATA%\WordTranslator\history.json`, auto-save is off by default, expired records are removed automatically, and nothing is synced to the cloud.

### Provider presets

Model presets were refreshed in December 2026 from each provider's current documentation; many older identifiers (such as `deepseek-chat`, `glm-4-flash`, `gpt-4o-mini`, `qwen-plus`, `claude-sonnet-4-5`) have been retired or superseded. You can always type any model name supported by your account.

| Provider | Protocol | Base URL | Default model | Vision / notes |
| --- | --- | --- | --- | --- |
| DeepSeek | OpenAI-compatible | `https://api.deepseek.com` | `deepseek-flash` | `deepseek-flash` accepts image input (VLM); `deepseek-v4-pro` is text-only; both have 1M context |
| Zhipu GLM | OpenAI-compatible | `https://open.bigmodel.cn/api/paas/v4` | `glm-5.3-flash` | `glm-5.3-flash` is natively multimodal (image input); flagship `glm-5.4`; vision models include `glm-5v-turbo`, `glm-4.6v`, `glm-4.6v-flash`, `glm-4.1v-thinking-flash` |
| Zhipu GLM（Anthropic） | Anthropic-compatible | `https://open.bigmodel.cn/api/anthropic` | `glm-5.3-flash` | Same model names via the Anthropic Messages protocol |
| Anthropic Claude | Anthropic-compatible | `https://api.anthropic.com` | `claude-sonnet-5` | Claude models accept images; other current IDs include `claude-opus-5-5`, `claude-haiku-5-5`, `claude-sonnet-4-6`, `claude-fable-5-2` |
| OpenAI | OpenAI-compatible | `https://api.openai.com/v1` | `gpt-6.2-sol` | `gpt-6.2-sol` accepts text and images (faster/lower-cost); flagship `gpt-6.2-astra`; `gpt-6.1-terra` supports visual reasoning |
| Qwen (DashScope) | OpenAI-compatible | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen3.8-flash` | Text models: `qwen3.8-flash`, `qwen3.7-plus`, `qwen4-max`; vision understanding: `qwen3.7-plus`, `qwen4-max`, `qwen3.8-omni-flash` |
| Custom | user-selected | any `/chat/completions` or `/v1/messages` endpoint | user-defined | Depends on your model / gateway |

## How it works
1. A global low-level mouse hook (pynput) tracks press/move/release to recognize drag selections, double-clicks and triple-clicks. The hotkey listener runs on a separate keyboard hook.
2. Windows belonging to QuickGloss (floating button, result cards, Settings) are registered by screen rectangle, so clicks inside them are never treated as selections.
3. On trigger, QuickGloss snapshots the clipboard, injects `Ctrl+C`, polls the Win32 clipboard sequence number until it changes (or a ~550 ms timeout), reads the text and restores the snapshot.
4. The source script is detected locally and the target direction is chosen. A system prompt with register/style rules plus the selected text are sent as a streaming request — `/chat/completions` for OpenAI-compatible endpoints, or `/v1/messages` (with `x-api-key` + `anthropic-version` headers and `system` split out) for Anthropic-compatible endpoints.
5. Chunks arrive on a worker thread and are marshalled to the UI thread through Qt signals. The result card re-renders Markdown every ~70 ms inside a `QWebEngineView` and grows its height up to 72% of the screen work area before scrolling.
6. The card follows the system theme, opens near the cursor, and closes on outside click through both the global mouse hook and the window deactivation event.
7. Screenshot translation freezes every monitor with `QScreen.grabWindow`, crops the selected rectangle from the per-monitor captures, encodes it as PNG (downscaled if the long edge exceeds 2000 px) and sends it to the VLM with an image-text-translation prompt — an `image_url` data URI for OpenAI-compatible endpoints, or a base64 `image` block for Anthropic-compatible endpoints.

## Project structure
```
main.py                  Entry point: HighDPI, single-instance app, --smoke-test / --render-test hooks, error.log excepthook
app/
  constants.py           Constants, presets, default configuration
  config.py              Config load/save, dark-mode detection, autostart registry helpers
  translator.py          Script detection, language direction, prompts (text + screenshot/VLM), OpenAI streaming client, protocol dispatch, error mapping
  screenshot.py          Full-screen multi-monitor screenshot overlay, region crop/compose, PNG base64 encoding
  anthropic_client.py    Anthropic Messages API client (SSE streaming, thinking blocks, non-stream fallback, connection test)
  errors.py              Shared exception types (EmptyResponseError, ProviderAPIError)
  clipboard_util.py      Clipboard snapshot/restore, synthetic Ctrl+C
  selection.py           Global mouse gesture detection (drag / double / triple), hotkey listener, own-window registry
  theme.py               Light/dark palettes, QSS styles, card shadow painting
  widgets.py             Custom switch toggle and combo box with painted chevron
  floating_button.py     Focus-less floating QuickGloss button (brand mark, configurable size/offsets)
  result_window.py       Result card window (QWebEngineView rendering, source toggle, save/retranslate/copy/pin/close, auto-sizing)
  settings_window.py     Settings window
  manual.py              Built-in user guide window (`?` button): localized sections, live theme/language refresh
  history.py             Translation history store (atomic JSON, raw Markdown), background retention janitor, preview helpers
  history_window.py      Standalone translation-history manager window (preview, details, delete, export)
  history_export.py      History export to TXT / Markdown / rich .doc (multi-record single-file merge)
  controller.py          Main controller: tray, clipboard capture, translation flow, window lifecycle
  debug_log.py           Opt-in event trace controlled by WT_DEBUG_LOG
  i18n.py                Lightweight UI localisation (中文 / English) and label helpers
  brand.py               QuickGloss brand mark painting (gradient + Q + gloss sparkle)
  web/
    result.html/css/js   Result page: markdown + math renderer, theme bridge
    katex/               Offline KaTeX 0.16.11 (js, css, woff2 fonts)
    js/marked.js         marked 12.0.2 (UMD)
    js/purify.min.js     DOMPurify 3.1.6
assets/app.ico|app.png   App icon (generated by scripts/make_icon.py)
docs/                    README screenshots
scripts/
  dev_shot.py            Renders demo windows and saves screenshots (light/dark)
  dev_manual_shot.py     Renders the user guide & Settings header `?` button; checks live language/theme refresh
  dev_copy_test.py       Tests copy modes (Markdown / plain text / rich HTML) and clickable link handling
  dev_history_test.py    Tests history store/janitor, settings, save button, manager UI and TXT/MD/DOC exports
  dev_mock_test.py       End-to-end test against a local mock OpenAI streaming server
  dev_edge_test.py       Edge-flow test: over-limit prompt, connection error, missing API key
  dev_frozen_e2e.py      GUI end-to-end test driving the frozen EXE via synthetic mouse events
  dev_smoke_api.py       Runs frozen EXE --smoke-test against a mock OpenAI server (connection + streaming)
  dev_smoke_anthropic.py Runs frozen EXE --smoke-test against a mock Anthropic server (connection + streaming)
  patch_build_dlls.py    Post-build DLL dependency patching for conda environments
  make_icon.py           Generates assets/app.ico and app.png (Pillow)
build.bat                PyInstaller portable build script
installer/QuickGloss.iss Inno Setup 6 installer script (setup exe, shortcuts, uninstaller)
requirements.txt         Runtime dependencies
requirements-build.txt   Build dependencies (PyInstaller)
```

## Troubleshooting & diagnostics
- **Nothing happens on click-and-copy in a specific app**: apps running elevated (as Administrator) reject synthetic input from a normal-privilege process. Run QuickGloss as Administrator (or the target app as a normal user). Some games, remote-desktop windows and custom-rendered UIs block synthetic keys entirely.
- **Clipboard content not restored perfectly**: QuickGloss snapshots every clipboard format it can read; exotic formats or clipboard managers that intercept the copy may prevent a perfect restore.
- **Proxy / network errors**: the OpenAI SDK (httpx) honors system and environment proxies. If a local proxy blocks the API host or loopback addresses, configure the proxy to bypass it or set `NO_PROXY=127.0.0.1,localhost` (and the API host if needed).
- **HTTP errors**: 401 bad API key, 403 permission/model access, 404 wrong Base URL or model, 429 rate/credit limit, 5xx gateway errors — each is mapped to a readable message in the card, which offers **Retry** or **Open Settings** where relevant. If a gateway returns HTTP 200 with an error body (e.g. `{"code":500,"msg":"404 NOT_FOUND"}`), that server message is surfaced too.
- **Wrong Base URL / model**: match the **Protocol** setting to the endpoint. For Zhipu GLM, either use `https://open.bigmodel.cn/api/paas/v4` with **OpenAI-compatible**, or use `https://open.bigmodel.cn/api/anthropic` with **Anthropic-compatible** (the `智谱 GLM（Anthropic）` preset fills both automatically). Anthropic's official API uses `https://api.anthropic.com` with **Anthropic-compatible**. Verify your model name (for Zhipu you can list models with `GET https://open.bigmodel.cn/api/paas/v4/models` and your API key); presets default to `deepseek-flash`, `glm-5.3-flash`, `claude-sonnet-5`, `gpt-6.2-sol` and `qwen3.8-flash` (Dec 2026).
- **Logs**: uncaught exceptions in windowed mode are appended to `%APPDATA%\WordTranslator\error.log`.
- **Event trace**: set the environment variable `WT_DEBUG_LOG=<path>` before launching to log mouse gestures, clipboard capture, request start/completion and exceptions to that file. There is no overhead when it is unset.
- **Hotkey fails to register**: choose a combination with `Ctrl` / `Alt` / `Shift` plus a letter, digit or F-key in Settings; a tray notification is shown if registration fails. The screenshot hotkey must differ from the selection hotkey.
- **Screenshot translation errors**: a vision-capable model (VLM) is required. If the provider reports that images are unsupported or invalid, set a VLM model in Settings (e.g. `deepseek-flash`, `glm-5.3-flash`, `gpt-6.2-sol`, `claude-sonnet-5`, `qwen3.7-plus`). A `402 Insufficient Balance` error comes from your provider account (for example DeepSeek with zero balance).

## Known limitations
- Windows only (uses Win32 extended window styles, the registry, clipboard sequence numbers and Qt WebEngine).
- Requires a model endpoint that supports streaming `/chat/completions` (OpenAI-compatible) or `/v1/messages` (Anthropic-compatible). In Anthropic mode, `max_tokens` is sent as 8192.
- Elevated (Administrator) windows cannot receive synthetic input from a non-elevated QuickGloss.
- Some applications that block synthetic keystrokes cannot be captured.
- Selection is recognized when the press point shows the system I-beam (text) cursor. A few applications that draw a custom text cursor may not show the floating button; use the global hotkey there.
- Screenshot translation requires a vision-capable model and sends the selected image region to your configured provider. Screenshots are neither saved to disk nor copied to the clipboard.
- The API key is stored in plain text in `%APPDATA%\WordTranslator\config.json`.
- The standalone build is large (~370 MB) because it embeds Chromium via Qt WebEngine.

## Development & verification
```bash
python scripts/make_icon.py              # Regenerate the app icon
python scripts/dev_shot.py               # Screenshot demo (light theme) → _shots/
SHOT_DARK=1 python scripts/dev_shot.py   # Screenshot demo (dark theme) → _shots_dark/
python scripts/dev_manual_shot.py        # User guide & Settings `?` button screenshots + interaction checks → _shots_manual/
python scripts/dev_copy_test.py          # Copy modes (Markdown / plain text / rich HTML) + clickable link handling → _shots_copy/
python scripts/dev_history_test.py       # Translation history: store, cleanup thread, save button, manager UI, exports → _shots_history/
python scripts/dev_mock_test.py          # End-to-end test against a mock OpenAI server (source)
python scripts/dev_edge_test.py          # Error / over-limit / missing-API-key flows
python scripts/dev_smoke_api.py          # Frozen EXE API self-test against a mock server
python scripts/dev_frozen_e2e.py         # Frozen EXE GUI end-to-end test (synthetic mouse)
WT_SMOKE_SCREENSHOT=1 python main.py --smoke-test  # Smoke test incl. screenshot overlay crop/encode
python main.py --smoke-test              # Startup smoke test (quits after 2.5 s)
python main.py --render-test out.png     # Render sample Markdown/LaTeX in a result card and screenshot it
build.bat                                # Build the portable EXE with PyInstaller
```

## Credits & licenses
Bundled third-party assets retain their original licenses:
- **KaTeX** 0.16.11 — MIT
- **marked** 12.0.2 — MIT
- **DOMPurify** 3.1.6 — Apache-2.0 / MPL-2.0
- **PyQt5 / Qt WebEngine** — GPL v3 (or Qt commercial license)
- **pynput** — LGPL-3.0
- **OpenAI Python SDK** — Apache-2.0
- **PyInstaller** — GPL v2 with bootloader exception

Chinese documentation: [README.zh-CN.md](README.zh-CN.md)
