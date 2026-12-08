<img width="654" height="356" alt="_2026-12-08_171717_297" src="https://github.com/user-attachments/assets/7a31717e-3e1c-47c7-9dda-30219d48c197" />



<img width="426" height="293" alt="en" src="https://github.com/user-attachments/assets/b4588b5c-8330-4cc2-94e7-702cf85b9c41" /><img width="426" height="293" alt="cn" src="https://github.com/user-attachments/assets/0c23dcf1-15c9-424b-930c-9d6f44c5648e" />

# 油管跳过广告

一个 Windows 下使用的绿色小工具：定时截取屏幕，自动识别视频广告上的「跳过」按钮并点击，点击后立刻把鼠标放回原位，不打扰正常操作。

---

## 1. 功能特点

- **屏幕任意位置识别**：不固定坐标，使用模板匹配在全屏范围内寻找按钮。
- **不移动用户鼠标**：移动到按钮、点击、立即恢复原鼠标位置，全过程几乎无感。
- **完全绿色**：Python 3.9 运行环境和依赖已内置在 `runtime/` 中，不依赖本机 Python。
- **独立图形界面**：无命令行黑框，支持系统托盘。
- **中英文切换**：界面右上角切换，带中国和英国国旗，当前语言红色高亮。
- **长期稳定运行**：定时重启监控进程，配合内存看门狗和强制回收，避免长时间运行内存膨胀。
- **多显示器支持**：支持副屏和负坐标。

---

## 2. 快速开始

### 2.1 运行

1. 把整个项目文件夹完整复制到任意 Windows 电脑、任意目录。
2. 双击根目录的 `start.bat`。
3. 程序显示主界面，并在后台启动监控进程。
4. 当屏幕上出现与 `template.png` 匹配的按钮时，程序会自动点击。

> 请直接从 `start.bat` 启动。目录里的 `油管跳过广告.lnk` 是历史快捷方式，内部记录绝对路径，复制到其他电脑后可能失效。

### 2.2 最小化与退出

- 点击窗口右上角 **×**：程序最小化到系统托盘，并只提示一次。
- 双击托盘图标：显示 / 隐藏窗口。
- 右键托盘图标：可启动 / 暂停、显示 / 隐藏窗口、退出。
- 在窗口里点击 **退出** 按钮：彻底退出程序。

### 2.3 内置图标

`start.bat` 已内嵌 `app.ico` 的字节数据。运行时如果发现 `app.ico` 不存在，会自动生成它，供窗口和托盘使用。生成过程使用 Windows 自带的 `certutil`，不需要联网，也不需要额外安装软件。

---

## 3. 目录结构

```text
油管跳过广告/
├─ start.bat              程序入口，内嵌图标数据，调用内置 Python 启动 GUI
├─ tray_app.py            图形界面、系统托盘、语言切换、监控子进程管理
├─ skip_ad.py             截图、模板匹配、自动点击、内存保护
├─ template.png           按钮识别模板（当前为中文「跳过」按钮）
├─ app.ico                窗口与托盘图标（可由 start.bat 自动重建）
├─ make_portable.py       内置运行时完整性校验脚本
├─ runtime/               绿色 Python 3.9 运行时及依赖（约 114.7 MB）
│  ├─ python.exe
│  ├─ pythonw.exe
│  ├─ python39.dll
│  ├─ DLLs/ Lib/ libs/
│  └─ Lib/site-packages/  PIL、numpy、psutil
├─ config.json            可选配置文件，不存在时使用内置默认配置
├─ debug_screen.png       按 F10 生成的调试截图
├─ 油管跳过广告.lnk        历史快捷方式，可不使用
├─ menu.py                早期命令行菜单，当前运行链不涉及
├─ screen_capture.png     界面调试截图，可自行删除
└─ __pycache__/           Python 缓存，可自行删除
```

### 运行链路

```text
start.bat
  → runtime/pythonw.exe
      → tray_app.py
          → 启动 / 重启 runtime/pythonw.exe 运行 skip_ad.py
```

`tray_app.py` 会接住 `skip_ad.py` 的退出码 `75`，把它当作定时重启并自动拉起新进程，从而清理内存碎片。

---

## 4. 界面与热键

### 4.1 主界面

- 顶部状态文字：显示运行状态、自动重启次数和进程号。
- 三个按钮：**启动 / 暂停**、**隐藏到托盘**、**退出**。
- 右上角语言切换：**中文** 与 **EN**，分别带中国和英国国旗，当前语言以红色渐变高亮。

### 4.2 热键

监控进程运行期间，全局热键仍然有效：

| 热键 | 作用 |
|---|---|
| `F8` | 暂停 / 继续监控 |
| `F9` | 退出监控进程（GUI 仍保留） |
| `F10` | 把当前屏幕保存为 `debug_screen.png`，用于排查识别问题 |

---

## 5. 配置说明

程序默认读取内置配置。如需修改，在项目根目录新建 `config.json`（UTF-8 编码）。不存在时自动使用默认值。

```json
{
  "interval": 0.55,
  "threshold": 0.80,
  "coarse_threshold": 0.50,
  "cooldown": 2.5,
  "scales": [0.90, 1.00, 1.10],
  "hover_delay": 0.06,
  "press_delay": 0.02,
  "click_dx": 0,
  "click_dy": 0,
  "verbose": false,
  "log_every": 30,
  "gc_every": 10,
  "max_rss_mb": 0,
  "max_runtime": 60,
  "max_frames": 120
}
```

| 参数 | 默认值 | 说明 |
|---|---:|---|
| `interval` | 0.55 | 两次检测间隔（秒）。检测本身约 0.4 秒，留出间隔避免 CPU 满载 |
| `threshold` | 0.80 | 最终匹配阈值，0 到 1，越高越严格 |
| `coarse_threshold` | 0.50 | 降采样粗筛阶段的阈值 |
| `cooldown` | 2.5 | 点击后的冷却时间（秒），防止重复点击 |
| `scales` | 0.90 / 1.00 / 1.10 | 按钮可能的缩放比例 |
| `hover_delay` | 0.06 | 移到按钮后停留多久再点击（秒） |
| `press_delay` | 0.02 | 鼠标按下与抬起之间的间隔（秒） |
| `click_dx` / `click_dy` | 0 | 点击位置相对模板中心的像素偏移 |
| `verbose` | false | 是否输出每次检出日志 |
| `log_every` | 30 | 每多少帧打印一次心跳日志 |
| `gc_every` | 10 | 每多少帧强制垃圾回收 |
| `max_rss_mb` | 0 | 内存上限（MB），超过则重启；0 表示关闭 |
| `max_runtime` | 60 | 运行多少秒后自动重启进程 |
| `max_frames` | 120 | 帧数兜底上限 |

---

## 6. 替换 `template.png`：适配英文版按钮

当前 `template.png` 是中文「跳过」按钮的截图，尺寸为 **65 × 28 像素**。如果视频网站显示的是英文 **Skip** 按钮，就必须替换模板，否则识别不到。

### 方法一：用程序框选生成（推荐）

1. 打开命令提示符，进入项目目录。
2. 执行：

   ```bat
   runtime\python.exe skip_ad.py --calibrate
   ```

   注意这里要用 `python.exe`，不要用 `pythonw.exe`，因为校准过程需要在控制台里按回车。

3. 把鼠标移到英文 **Skip** 按钮的**左上角**，按回车，不要点击。
4. 把鼠标移到按钮的**右下角**，按回车。
5. 程序会把框选区域保存为项目根目录的 `template.png`。
6. 重新启动 `start.bat`，让监控进程加载新模板。

### 方法二：手动替换图片

1. 用截图工具截取英文 **Skip** 按钮。
2. 裁剪范围要紧凑：尽量只包含按钮本身和圆角背景，不要把周围视频画面、进度条或其它文字截进去。
3. 保存为 PNG 格式，文件名必须是 `template.png`，放到项目根目录，覆盖原文件。
4. 建议尺寸接近 **65 × 28 像素**，并尽量保持与按钮实际宽高比一致。
5. 重新启动程序。

### 识别不成功时

- 重新框选，确保模板没有多余背景。
- 在 `config.json` 中把 `threshold` 从 `0.80` 适当降低到 `0.70` 左右。
- 如果按钮明显更大或更小，在 `scales` 中增加对应比例，例如 `0.80` 或 `1.20`。
- 可用下面的命令做自测，确认模板能被识别：

  ```bat
  runtime\python.exe skip_ad.py --selftest
  ```

  自测会用模板本身合成一张测试图，不依赖任何外部截图。

---

## 7. 开发说明

### 7.1 技术路线

- **截图**：`PIL.ImageGrab.grab(all_screens=True)`，支持全屏和多屏。
- **识别**：灰度化 → 降采样 FFT 归一化互相关粗筛 → 原分辨率严格 NCC 精匹配。
- **点击**：`SetCursorPos` 定位 + `SendInput` 发送鼠标按下 / 抬起事件 → 立即恢复原鼠标位置。
- **内存保护**：`psutil` 读取内存、定期 `gc.collect()`、定时退出并由 GUI 重启子进程。
- **界面**：纯 `ctypes` 调用 Win32 GDI 自绘，没有第三方 GUI 依赖。

### 7.2 主要模块

| 文件 | 职责 |
|---|---|
| `tray_app.py` | Win32 窗口、自绘按钮、系统托盘、语言切换、子进程重启 |
| `skip_ad.py` | 图像采集、模板匹配、点击注入、热键、内存保护 |
| `runtime/` | 内置 Python 3.9.13、标准库、numpy、Pillow、psutil |
| `start.bat` | 启动入口，内嵌图标字节，自动恢复 `app.ico` |
| `make_portable.py` | 检查内置运行时是否完整 |

### 7.3 修改界面文字

界面文案集中在 `tray_app.py` 的 `I18N` 字典中，分 `zh` 和 `en` 两套。新增或改文案时，两边都要同步修改。

### 7.4 内置运行时

`runtime/` 中已经包含 Python 3.9.13 及全部运行依赖。程序运行时不检测、不调用本机 Python。

`make_portable.py` 现在只做完整性校验：

```bat
runtime\python.exe make_portable.py
```

输出 `[OK]` 表示内置运行时完整。

---

## 8. 已知限制

- **仅支持 Windows**：代码直接依赖 Win32 API，macOS / Linux 不能运行。
- **依赖按钮外观**：只识别与模板视觉上匹配的目标；按钮样式、颜色、文字变化较大时需要重新制作模板。
- **快捷方式**：`油管跳过广告.lnk` 内部是绝对路径，复制到新电脑后可能失效，请直接使用 `start.bat`。
- **合规使用**：请仅用于个人合法场景，并遵守对应平台的条款。

---

## 9. 许可

本项目采用 GNU General Public License v3.0（GPL-3.0）开源。

详见项目根目录的 `LICENSE` 文件。



# YouTube Skip Ads

A portable Windows utility that periodically captures the screen, detects the **Skip** button on video ads, clicks it, and immediately restores the mouse to its original position.

---

## 1. Features

- **Anywhere on screen**: template matching scans the whole screen; no fixed coordinates.
- **Mouse stays put**: the cursor moves to the button, clicks, and returns immediately.
- **Fully portable**: Python 3.9 and all dependencies are bundled in `runtime/`; no local Python needed.
- **Standalone GUI**: no console window; system tray support.
- **Chinese / English UI toggle**: top-right switch with China and UK flags; the active language is highlighted in red.
- **Stable for long runs**: the monitor process restarts on a timer, with a memory watchdog and forced garbage collection.
- **Multi-monitor support**: secondary monitors and negative coordinates are supported.

---

## 2. Quick Start

### 2.1 Run

1. Copy the entire project folder to any Windows computer and any directory.
2. Double-click `start.bat` in the project root.
3. The main window appears and the monitor process starts in the background.
4. When a button matching `template.png` appears, it is clicked automatically.

> Always launch from `start.bat`. The legacy `.lnk` shortcut in the root stores an absolute path and may stop working after the folder is moved.

### 2.2 Minimize and Exit

- Click the window **X**: the app hides to the system tray and shows a one-time hint.
- Double-click the tray icon: show / hide the window.
- Right-click the tray icon: start / pause, show / hide window, or exit.
- Click the **Exit** button in the window: quit the app completely.

### 2.3 Embedded Icon

`start.bat` contains the bytes of `app.ico` embedded as base64. If `app.ico` is missing at launch, it is regenerated automatically for the window and tray icon. The process uses Windows built-in `certutil`; no internet connection or extra software is required.

---

## 3. Directory Layout

```text
Skip Ads/
├─ start.bat              Entry point; embeds icon data and launches the GUI with bundled Python
├─ tray_app.py            GUI, system tray, language switch, monitor subprocess management
├─ skip_ad.py             Screenshot capture, template matching, auto-click, memory guard
├─ template.png           Button template (currently the Chinese "Skip" button)
├─ app.ico                Window and tray icon (can be rebuilt by start.bat)
├─ make_portable.py       Bundled runtime integrity checker
├─ runtime/               Portable Python 3.9 runtime and dependencies (about 114.7 MB)
│  ├─ python.exe
│  ├─ pythonw.exe
│  ├─ python39.dll
│  ├─ DLLs/ Lib/ libs/
│  └─ Lib/site-packages/  PIL, numpy, psutil
├─ config.json            Optional config file; defaults are used when absent
├─ debug_screen.png       Debug screenshot saved by F10
├─ *.lnk                  Legacy shortcut, not required
├─ menu.py                Old command-line menu, not used by the current runtime chain
├─ screen_capture.png     Temporary UI debug screenshot, safe to remove
└─ __pycache__/           Python bytecode cache, safe to remove
```

### Runtime Chain

```text
start.bat
  → runtime/pythonw.exe
      → tray_app.py
          → starts / restarts runtime/pythonw.exe running skip_ad.py
```

`tray_app.py` catches exit code `75` from `skip_ad.py`, treats it as a scheduled restart, and launches a fresh process to clear memory fragmentation.

---

## 4. UI and Hotkeys

### 4.1 Main Window

- Status text at the top: running state, auto-restart count, and process ID.
- Three buttons: **Start / Pause**, **Hide to Tray**, and **Exit**.
- Top-right language switch: **Chinese** and **English**, with China and UK flags; the active language is highlighted with a red gradient.

### 4.2 Hotkeys

The following global hotkeys remain active while the monitor process is running:

| Hotkey | Action |
|---|---|
| `F8` | Pause / resume monitoring |
| `F9` | Exit the monitor process (the GUI stays open) |
| `F10` | Save the current screen as `debug_screen.png` for troubleshooting |

---

## 5. Configuration

The app uses built-in defaults. To override them, create `config.json` in the project root with UTF-8 encoding. If the file is absent, defaults apply.

```json
{
  "interval": 0.55,
  "threshold": 0.80,
  "coarse_threshold": 0.50,
  "cooldown": 2.5,
  "scales": [0.90, 1.00, 1.10],
  "hover_delay": 0.06,
  "press_delay": 0.02,
  "click_dx": 0,
  "click_dy": 0,
  "verbose": false,
  "log_every": 30,
  "gc_every": 10,
  "max_rss_mb": 0,
  "max_runtime": 60,
  "max_frames": 120
}
```

| Key | Default | Description |
|---|---:|---|
| `interval` | 0.55 | Seconds between checks. One check takes about 0.4s; the gap avoids 100% CPU |
| `threshold` | 0.80 | Final match threshold, 0 to 1; higher is stricter |
| `coarse_threshold` | 0.50 | Threshold for the downscaled coarse-screening stage |
| `cooldown` | 2.5 | Seconds after a click before another click is allowed |
| `scales` | 0.90 / 1.00 / 1.10 | Possible button scale ratios |
| `hover_delay` | 0.06 | Seconds to hover before clicking (s) |
| `press_delay` | 0.02 | Seconds between mouse down and mouse up |
| `click_dx` / `click_dy` | 0 | Click offset from the template center, in pixels |
| `verbose` | false | Whether to log every detection |
| `log_every` | 30 | Print a heartbeat every N frames |
| `gc_every` | 10 | Force garbage collection every N frames |
| `max_rss_mb` | 0 | Memory limit in MB; restart when exceeded; 0 disables it |
| `max_runtime` | 60 | Seconds before the monitor process restarts |
| `max_frames` | 120 | Frame-count fallback limit |

---

## 6. Replacing `template.png` for the English Version

The current `template.png` is a crop of the Chinese ad-skip button and measures **65 x 28 pixels**. If a site shows the English **Skip** button, you must replace the template; otherwise detection will fail.

### Method 1: Generate the template with the built-in calibrator (recommended)

1. Open Command Prompt and change to the project directory.
2. Run:

   ```bat
   runtime\python.exe skip_ad.py --calibrate
   ```

   Use `python.exe`, not `pythonw.exe`, because the calibrator needs console input.

3. Move the mouse to the **top-left** corner of the English **Skip** button and press Enter. Do not click.
4. Move the mouse to the **bottom-right** corner of the button and press Enter.
5. The selected region is saved as `template.png` in the project root.
6. Restart `start.bat` so the monitor loads the new template.

### Method 2: Replace the image manually

1. Take a screenshot of the English **Skip** button.
2. Crop tightly: include the button itself and its rounded background, but exclude surrounding video, progress bars, and other text.
3. Save it as PNG with the exact filename `template.png` in the project root, overwriting the existing file.
4. A size close to **65 x 28 pixels** works best; keep the aspect ratio close to the real button.
5. Restart the app.

### If detection still fails

- Re-crop the template to remove extra background.
- In `config.json`, lower `threshold` from `0.80` to around `0.70`.
- If the button is much larger or smaller, add a matching ratio to `scales`, for example `0.80` or `1.20`.
- Run the built-in self-test:

  ```bat
  runtime\python.exe skip_ad.py --selftest
  ```

  The self-test builds a synthetic screenshot from the template itself and does not depend on any external image.

---

## 7. Development Notes

### 7.1 Technical Approach

- **Capture**: `PIL.ImageGrab.grab(all_screens=True)` for full-screen and multi-monitor capture.
- **Detection**: grayscale conversion → FFT normalized cross-correlation coarse screening on a downscaled image → strict NCC at full resolution.
- **Click**: `SetCursorPos` for positioning, `SendInput` for mouse down / up, then restore the original cursor position.
- **Memory guard**: `psutil` for memory usage, periodic `gc.collect()`, scheduled exit and GUI-driven restart.
- **GUI**: pure `ctypes` Win32 GDI custom painting; no third-party GUI toolkit.

### 7.2 Main Modules

| File | Responsibility |
|---|---|
| `tray_app.py` | Win32 window, custom-painted buttons, system tray, language switch, subprocess restart |
| `skip_ad.py` | Image capture, template matching, click injection, hotkeys, memory guard |
| `runtime/` | Bundled Python 3.9.13, standard library, numpy, Pillow, psutil |
| `start.bat` | Entry point; embeds icon bytes and restores `app.ico` when missing |
| `make_portable.py` | Checks that the bundled runtime is complete |

### 7.3 Changing UI Text

UI strings are centralized in the `I18N` dictionary in `tray_app.py`, with separate `zh` and `en` sections. When adding or editing text, update both sections.

### 7.4 Bundled Runtime

`runtime/` already contains Python 3.9.13 and all runtime dependencies. The app never detects or uses a locally installed Python.

`make_portable.py` now only verifies runtime integrity:

```bat
runtime\python.exe make_portable.py
```

An `[OK]` result means the bundled runtime is complete.

---

## 8. Known Limitations

- **Windows only**: the code depends directly on Win32 APIs and will not run on macOS or Linux.
- **Visual matching only**: the app detects buttons that visually match the template; a major change in style, color, or text requires a new template.
- **Shortcut**: the legacy `.lnk` shortcut stores an absolute path and may break after moving the folder. Use `start.bat` instead.
- **Compliance**: use only in lawful personal scenarios and respect the terms of the relevant platform.

---

## 9. License

This project is licensed under the GNU General Public License v3.0 (GPL-3.0).

See the `LICENSE` file in the project root for details.

