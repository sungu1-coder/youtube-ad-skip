# -*- coding: utf-8 -*-
"""
屏幕监控 · 自动点击「跳过」按钮 / Screen monitor - auto-click the "Skip" button
------------------------------------------------------------
原理：定时截屏 -> 归一化互相关(NCC)模板匹配 -> 找到按钮 -> / How it works: periodic screenshot -> NCC template matching -> find button ->
      用 Windows SendInput 瞬间移动鼠标到按钮中心并点击 -> / Move mouse to button center with Win32 SendInput and click ->
      立刻把鼠标移回原位（你感觉不到鼠标动过）。 / Move mouse back immediately (you will not notice).

依赖：Python 3.9 + numpy + Pillow（已随项目内置） / Dependencies: Python 3.9 + numpy + Pillow (bundled in runtime/)

运行 / Usage:
    python skip_ad.py              启动监控 / start monitoring
    python skip_ad.py --selftest   用内置合成截图自测识别算法 / self-test with built-in synthetic screenshot
    python skip_ad.py --calibrate  重新框选按钮模板 / re-select button template

热键 / Hotkeys:
    F8  暂停 / 继续 / pause / resume
    F9  退出 / quit
    F10 把当前屏幕存为 debug_screen.png（排查识别问题用） / save screen to debug_screen.png for debugging
"""

from __future__ import annotations

import argparse
import ctypes
import gc
import json
import os
import sys
import time
from ctypes import wintypes
from pathlib import Path

import numpy as np
from PIL import Image, ImageGrab

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(__file__).resolve().parent
TEMPLATE_FILE = BASE / "template.png"
CONFIG_FILE = BASE / "config.json"
DEBUG_FILE = BASE / "debug_screen.png"

DEFAULT_CONFIG = {
    "interval": 0.55,          # 两次检测间隔（秒）：单次检测约 0.4s，留出喘息避免满 CPU / Interval between checks (s); one check ~0.4s, leave headroom to avoid 100% CPU
    "threshold": 0.80,         # 最终匹配阈值 0~1，越高越严格 / Final match threshold 0-1; higher = stricter
    "coarse_threshold": 0.50,  # 粗筛阈值（降采样图） / Coarse-screen threshold (downscaled image)
    "cooldown": 2.5,           # 点击后冷却秒数，防止重复点 / Cooldown seconds after click to prevent duplicate clicks
    "scales": [0.90, 1.00, 1.10],  # 按钮可能的缩放比例 / Possible button scale ratios
    "hover_delay": 0.06,       # 移到按钮后停留多久再点（秒） / Hover delay before clicking (s)
    "press_delay": 0.02,       # 按下与抬起之间的间隔（模拟真实点击） / Delay between down and up (simulate a real click)
    "click_dx": 0,             # 点击位置相对模板中心的偏移（像素） / Click offset from template center (px)
    "click_dy": 0,
    "verbose": False,          # 关掉每帧刷屏日志（cmd 缓冲区会一直吃内存） / Disable per-frame spam logging (cmd buffer eats memory)
    "log_every": 30,           # 每 N 帧打印一次心跳，便于确认还活着 / Heartbeat every N frames to confirm it is alive
    "gc_every": 10,            # 每 N 帧强制回收一次，压住 numpy 内存碎片 / Force GC every N frames to keep numpy fragmentation down
    "max_rss_mb": 0,           # 内存自保护：超过就主动退出，0=关闭（建议 800） / Memory guard: exit voluntarily when exceeded; 0=off (800 recommended)
        "max_runtime": 60,         # 运行满 N 秒自动退出，由 tray_app.py 接住退出码 75 重启清内存 / Exit after N seconds; tray_app.py catches code 75 and restarts to clear memory
    "max_frames": 120,         # 帧数兜底（时间判断失效时用） / Frame-count fallback (used if time check fails)
}


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_FILE.exists():
        try:
            cfg.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
        except Exception as exc:
            log(f"配置读取失败，使用默认值：{exc}")
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_FILE.write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8"
    )


# ---------------------------------------------------------------- 图像 / 匹配 (Image / Matching)

def to_gray(arr: np.ndarray) -> np.ndarray:
    """RGB uint8 -> uint8 灰度。用 PIL 的 C 实现，比 numpy 逐通道快一个数量级 / RGB uint8 -> uint8 grayscale; PIL C implementation is an order of magnitude faster than numpy per-channel."""
    if arr.ndim == 2:
        return arr
    return np.asarray(Image.fromarray(arr).convert("L"))


def ncc_map(img: np.ndarray, templ: np.ndarray) -> np.ndarray | None:
    """整图归一化互相关热力图（FFT 加速）。返回与合法左上角对应的分数矩阵 / Full-image NCC heatmap (FFT accelerated); returns score matrix aligned to valid top-left positions."""
    H, W = img.shape
    h, w = templ.shape
    if h > H or w > W:
        return None

    t = templ - templ.mean()
    tnorm2 = float((t * t).sum())
    if tnorm2 < 1e-9:
        return None

    shape = (H + h - 1, W + w - 1)
    fi = np.fft.rfft2(img, s=shape)
    ft = np.fft.rfft2(t, s=shape)
    corr = np.fft.irfft2(fi * np.conj(ft), s=shape)[: H - h + 1, : W - w + 1]

    ii = np.zeros((H + 1, W + 1), dtype=np.float64)
    ii[1:, 1:] = img.cumsum(axis=0).cumsum(axis=1)
    i2 = np.zeros((H + 1, W + 1), dtype=np.float64)
    i2[1:, 1:] = (img * img).cumsum(axis=0).cumsum(axis=1)

    left = ii[h:, w:] - ii[:-h, w:] - ii[h:, :-w] + ii[:-h, :-w]
    left2 = i2[h:, w:] - i2[:-h, w:] - i2[h:, :-w] + i2[:-h, :-w]
    var = left2 - (left * left) / float(h * w)
    np.maximum(var, 1e-9, out=var)

    return corr / (np.sqrt(var) * np.sqrt(tnorm2))


def _next_pow2(n: int) -> int:
    return 1 << max(0, n - 1).bit_length()


class FastNCC:
    """
    粗筛引擎：全局归一化互相关（无积分图）。 / Coarse engine: global NCC (no integral image).
    截图的归一化 FFT 只算一次，每个尺度只做小模板 FFT + 逆变换。 / Normalized FFT of the screenshot is computed once; each scale only does a small template FFT + inverse.
    FFT 尺寸强制取 2 的幂，避免 numpy 走低效的 Bluestein 路径。 / Force FFT size to a power of two to avoid numpy slow Bluestein path.
    精匹配仍在原分辨率上用严格 NCC 完成，粗筛只负责找候选。 / Fine matching still uses strict NCC at full resolution; coarse screening only finds candidates.
    """

    def __init__(self, img: np.ndarray, max_h: int, max_w: int):
        self.H, self.W = img.shape
        self.fshape = (
            _next_pow2(self.H + max_h - 1),
            _next_pow2(self.W + max_w - 1),
        )
        g = img.astype(np.float32)
        g -= g.mean()
        g /= float(g.std()) + 1e-6
        self.FI = np.fft.rfft2(g, s=self.fshape)

    def map(self, templ: np.ndarray) -> np.ndarray:
        h, w = templ.shape
        t = templ.astype(np.float32)
        t -= t.mean()
        t /= float(t.std()) + 1e-6
        ft = np.fft.rfft2(t, s=self.fshape)
        corr = np.fft.irfft2(self.FI * np.conj(ft), s=self.fshape)[
            : self.H - h + 1, : self.W - w + 1
        ]
        corr /= float(h * w)
        return corr


def ncc_at(img: np.ndarray, templ: np.ndarray, x: int, y: int) -> float:
    """单个位置的精确 NCC / Exact NCC at a single position"""
    h, w = templ.shape
    if x < 0 or y < 0 or y + h > img.shape[0] or x + w > img.shape[1]:
        return -1.0
    # 这里只取 65x28 左右的小块，局部转 float32，不必把整张 5280x2560 图转成浮点 / Only take a ~65x28 patch and convert locally to float32; no need to float the whole 5280x2560 image
    patch = img[y : y + h, x : x + w].astype(np.float32, copy=False)
    a = patch - patch.mean()
    b = templ - templ.mean()
    denom = np.sqrt(float((a * a).sum()) * float((b * b).sum()))
    if denom < 1e-9:
        return -1.0
    return float((a * b).sum() / denom)


def resize_gray(g: np.ndarray, scale: float) -> np.ndarray:
    h, w = g.shape
    nw, nh = max(6, int(round(w * scale))), max(6, int(round(h * scale)))
    # 避免 uint8 输入再做一次全尺寸 np.clip+astype 拷贝（大屏上每帧 13MB） / Avoid another full-size np.clip+astype copy of uint8 input (13MB per frame on large screens)
    src = g if g.dtype == np.uint8 else np.clip(g, 0, 255).astype(np.uint8)
    return np.asarray(
        Image.fromarray(src).resize((nw, nh), Image.BILINEAR),
        dtype=np.float32,
    )


def build_templates(base_rgb: np.ndarray, scales: list[float]):
    """base_rgb: 模板 RGB 图。返回 [(scale, 灰度模板), ...] / base_rgb: template RGB image; returns [(scale, grayscale template), ...]"""
    base_g = to_gray(base_rgb)
    out = []
    for s in scales:
        out.append((s, base_g if abs(s - 1.0) < 1e-6 else resize_gray(base_g, s)))
    return out


def detect(
    screen_rgb: np.ndarray,
    templates,
    threshold: float,
    coarse_threshold: float,
):
    """
    两级检测：先在 1/4 降采样图上用 FFT 粗筛，再在原图上精确核对。 / Two-stage detection: FFT coarse screen on 1/4 downscaled image, then exact check on full-resolution image.
    返回 (score, x, y, w, h, scale) 或 None。 / Returns (score, x, y, w, h, scale) or None.
    """
    # 保持 uint8：整屏转 float32 每帧要多吃约 54MB，全部开销都白扔在临时对象上 / Keep uint8: converting the full screen to float32 costs ~54MB per frame, all wasted on temporaries
    g = to_gray(screen_rgb)
    H, W = g.shape
    max_h = max(t.shape[0] for _, t in templates)
    max_w = max(t.shape[1] for _, t in templates)
    small = resize_gray(g, 0.25)
    sh, sw = small.shape
    engine = FastNCC(
        small, max(6, int(max_h * 0.25) + 1), max(6, int(max_w * 0.25) + 1)
    )
    best = None
    for scale, templ in templates:
        heat = engine.map(resize_gray(templ, 0.25))
        ys, xs = np.where(heat >= coarse_threshold)
        if xs.size == 0:
            continue
        scores = heat[ys, xs]
        h, w = templ.shape
        # 非极大值抑制：相邻的高分点其实是同一个对象，跳过它们把名额让给别处 / Non-max suppression: adjacent high scores are the same object; skip them to free slots elsewhere
        picked: list[tuple[int, int]] = []
        for i in np.argsort(-scores):
            px0, py0 = int(xs[i]), int(ys[i])
            if any(abs(px0 - a) < 20 and abs(py0 - b) < 20 for a, b in picked):
                continue
            picked.append((px0, py0))
            if len(picked) >= 6:
                break

        # 1/4 降采样 + 尺度差异，精查范围放宽到 ±6 / 1/4 downscale + scale variance; widen fine-search range to +/-6
        for sx0, sy0 in picked:
            cx, cy = sx0 * 4, sy0 * 4
            for oy in range(-6, 7):
                for ox in range(-6, 7):
                    px, py = cx + ox, cy + oy
                    if px < 0 or py < 0 or px + w > W or py + h > H:
                        continue
                    score = ncc_at(g, templ, px, py)
                    if best is None or score > best[0]:
                        best = (score, px, py, w, h, scale)

    if best is not None and best[0] >= threshold:
        return best
    return None


# ---------------------------------------------------------------- Windows 输入 / Windows input

try:
    ctypes.windll.user32.SetProcessDPIAware()  # 统一坐标到物理像素 / Unify coordinates to physical pixels
except Exception:
    pass

U = ctypes.windll.user32


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_ulonglong),
    ]


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT)]

    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


U.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
U.SendInput.restype = wintypes.UINT
U.GetCursorPos.argtypes = (ctypes.POINTER(wintypes.POINT),)
U.GetCursorPos.restype = wintypes.BOOL

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_ABSOLUTE = 0x8000


def get_cursor() -> tuple[int, int]:
    pt = wintypes.POINT()
    U.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def _mi(dx: int, dy: int, flags: int) -> MOUSEINPUT:
    return MOUSEINPUT(dx, dy, 0, flags, 0, 0)


def _inp(dx: int, dy: int, flags: int) -> INPUT:
    return INPUT(0, INPUT._U(_mi(dx, dy, flags)))


def click_at(
    x: int, y: int, shot_w: int = 0, shot_h: int = 0,
    hover_delay: float = 0.06, press_delay: float = 0.02,
) -> tuple[int, int]:
    """
    瞬间移动 -> 点击 -> 立刻返回原位置。返回原始鼠标坐标。 / Move instantly -> click -> return to original position immediately; returns original cursor coordinates.

    x/y 是截图坐标（ImageGrab 全屏图）。屏幕绝对坐标 = 虚拟屏原点 / Virtual screen origin + 截图坐标。 / x/y are screenshot coords (ImageGrab full-screen image); absolute screen coords = virtual screen origin + screenshot coords.
    移动用 SetCursorPos（直接接受屏幕绝对坐标，支持副屏负坐标）； / Movement uses SetCursorPos (accepts absolute screen coords, supports negative coords on secondary monitors);
    注意 SendInput 的 ABSOLUTE 坐标在本机实测映射到主屏 3840x2160， / Note: SendInput ABSOLUTE coords were measured here to map to the primary screen 3840x2160,
    拿它去点副屏会飞掉，所以绝不用它做定位。 / Using it to click a secondary monitor flies off target, so never use it for positioning.
    """
    U.SetCursorPos.argtypes = (ctypes.c_int, ctypes.c_int)
    U.SetCursorPos.restype = ctypes.c_int

    ox, oy = get_cursor()
    vx, vy = U.GetSystemMetrics(76), U.GetSystemMetrics(77)  # 虚拟屏原点 / Virtual screen origin
    tx, ty = vx + x, vy + y

    # 1) 移到目标（屏幕绝对坐标） / Move to target (absolute screen coords)
    U.SetCursorPos(tx, ty)

    if hover_delay > 0:
        time.sleep(hover_delay)

    # 2) 按下 -> 短暂停留 -> 抬起（模拟真实点击，浏览器需要 down/up 间隔） / Down -> short pause -> up (simulate a real click; browsers need a down/up interval)
    U.SendInput(1, (INPUT * 1)(_inp(0, 0, MOUSEEVENTF_LEFTDOWN)), ctypes.sizeof(INPUT))
    if press_delay > 0:
        time.sleep(press_delay)
    U.SendInput(1, (INPUT * 1)(_inp(0, 0, MOUSEEVENTF_LEFTUP)), ctypes.sizeof(INPUT))

    # 3) 立刻移回原位 / Move back immediately
    U.SetCursorPos(ox, oy)

    if os.environ.get("SKIP_AD_DEBUG"):
        log(
            f"CLICK img=({x},{y}) -> screen=({tx},{ty}) "
            f"virtual origin=({vx},{vy}) restore=({ox},{oy})"
        )
    return ox, oy


def key_down(vk: int) -> bool:
    return bool(U.GetAsyncKeyState(vk) & 0x8000)


class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def rss_mb() -> float:
    """当前进程工作集（MB）。零依赖，直接调 psapi。 / Current process working set (MB); zero deps, calls psapi directly."""
    try:
        pmc = PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(pmc)
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.windll.kernel32.GetCurrentProcess(),
            ctypes.byref(pmc), pmc.cb,
        )
        return pmc.WorkingSetSize / 1048576.0 if ok else 0.0
    except Exception:
        return 0.0


# ---------------------------------------------------------------- 截图 / Screenshot

def grab_screen() -> np.ndarray:
    return np.asarray(ImageGrab.grab(all_screens=True).convert("RGB"))


# ---------------------------------------------------------------- 各模式 / Modes

def selftest(cfg: dict) -> None:
    if not TEMPLATE_FILE.exists():
        log(f"找不到模板：{TEMPLATE_FILE}")
        return

    templ_img = Image.open(TEMPLATE_FILE).convert("RGB")
    templ = np.asarray(templ_img)
    templates = build_templates(templ, cfg["scales"])

    # 用模板本身合成测试截图：不依赖任何外部绝对路径，复制到任何电脑都能自测 / Build a synthetic screenshot from the template itself; no external absolute path, self-test works on any computer
    px, py = 100, 80
    canvas = Image.new("RGB", (640, 360), (240, 240, 240))
    canvas.paste(templ_img, (px, py))
    shot = np.asarray(canvas)

    t0 = time.perf_counter()
    result = detect(
        shot, templates, threshold=0.60, coarse_threshold=cfg["coarse_threshold"]
    )
    dt = time.perf_counter() - t0

    log(f"自测耗时 {dt*1000:.0f} ms，合成截图 {shot.shape[1]}x{shot.shape[0]}")
    if result is None:
        log("未识别到按钮 —— 请检查模板")
        return
    score, x, y, w, h, scale = result
    cx, cy = x + w / 2, y + h / 2
    log(f"识别成功：分数={score:.3f} 尺度={scale} 位置=({x},{y}) 中心=({cx:.0f},{cy:.0f})")
    log(f"预期中心约为 ({px + templ_img.width / 2:.0f}, {py + templ_img.height / 2:.0f})")


def calibrate() -> None:
    """用鼠标两点框选，生成新模板 / Select a new template by box-selecting two mouse points"""
    log("准备校准：请把鼠标移到「跳过」按钮的【左上角】，然后按回车（不要点击）")
    input()
    x1, y1 = get_cursor()
    log(f"左上角 = ({x1}, {y1})")
    log("再把鼠标移到按钮的【右下角】，然后按回车")
    input()
    x2, y2 = get_cursor()
    log(f"右下角 = ({x2}, {y2})")

    l, r = sorted((x1, x2))
    t, b = sorted((y1, y2))
    if r - l < 8 or b - t < 8:
        log("框选区域太小，已取消")
        return

    shot = grab_screen()
    crop = Image.fromarray(shot[t:b, l:r])
    crop.save(TEMPLATE_FILE)
    log(f"模板已保存：{TEMPLATE_FILE}  尺寸 {r-l}x{b-t}")


def monitor(cfg: dict) -> None:
    if not TEMPLATE_FILE.exists():
        log(f"缺少模板 {TEMPLATE_FILE}，请先运行 / Usage:python skip_ad.py --calibrate")
        return

    templ = np.asarray(Image.open(TEMPLATE_FILE).convert("RGB"))
    templates = build_templates(templ, cfg["scales"])
    log(f"模板 {templ.shape[1]}x{templ.shape[0]}，尺度 {cfg['scales']}")
    log(f"检测间隔 {cfg['interval']}s / 阈值 {cfg['threshold']} / 冷却 {cfg['cooldown']}s")
    log("开始监控。F8 暂停/继续，F9 退出，F10 存调试截图。")

    paused = False
    last_click = 0.0
    first_click_logged = False
    prev_paused = False
    prev_f10 = False
    frames = 0
    started_at = time.monotonic()
    exit_reason = "quit"  # "quit"=用户主动退出；"restart"=定时重启清内存 / "quit"=user quit; "restart"=scheduled restart to clear memory

    while True:
        frames += 1

        # 内存看门狗：超上限就干净退出，绝不让系统被拖死 / Memory watchdog: exit cleanly when over the limit; never let the system be dragged down
        max_rss = cfg.get("max_rss_mb", 0)
        if max_rss and frames % 20 == 0 and rss_mb() > max_rss:
            log(f"内存超过 {max_rss}MB，主动退出以防死机")
            exit_reason = "restart"
            break

        # 定时退出：Windows 下 numpy 大块内存会碎片化，回收也未必归还系统。 / Scheduled exit: on Windows, large numpy blocks fragment and GC may not return memory to the OS.
        # 定期让进程干干净净重来一次，是最彻底的内存兜底。 / Restarting the process cleanly at intervals is the most thorough memory fallback.
        max_runtime = cfg.get("max_runtime", 0)
        max_frames = cfg.get("max_frames", 0)
        elapsed_total = time.monotonic() - started_at
        if (max_runtime and elapsed_total >= max_runtime) or (
            max_frames and frames >= max_frames
        ):
            log(
                f"运行 {elapsed_total:.0f} 秒 / {frames} 帧，自动重启以释放内存"
            )
            exit_reason = "restart"
            break

        # 定期强制回收，压住 numpy/PIL 的内存碎片 / Periodic forced GC to keepnumpy/PIL fragmentation down
        gc_every = cfg.get("gc_every", 10)
        if gc_every and frames % gc_every == 0:
            gc.collect()

        if key_down(0x7A):  # F9
            log("已退出")
            break
        if key_down(0x77):  # F8
            if not prev_paused:
                paused = not paused
                log("已暂停" if paused else "已继续")
            prev_paused = True
        else:
            prev_paused = False

        f10 = key_down(0x79)
        if f10 and not prev_f10:
            Image.fromarray(grab_screen()).save(DEBUG_FILE)
            log(f"调试截图已保存：{DEBUG_FILE}")
        prev_f10 = f10

        if paused:
            time.sleep(0.1)
            continue

        started = time.perf_counter()
        try:
            shot = grab_screen()
            result = detect(
                shot,
                templates,
                threshold=cfg["threshold"],
                coarse_threshold=cfg["coarse_threshold"],
            )
        except Exception as exc:
            log(f"检测异常：{exc}")
            time.sleep(0.5)
            continue

        if result is not None:
            score, x, y, w, h, scale = result
            now = time.monotonic()
            if now - last_click >= cfg["cooldown"]:
                cx = int(x + w / 2 + cfg["click_dx"])
                cy = int(y + h / 2 + cfg["click_dy"])
                click_at(
                    cx, cy, shot.shape[1], shot.shape[0],
                    cfg["hover_delay"], cfg.get("press_delay", 0.02),
                )
                last_click = now
                if not first_click_logged:
                    vx, vy = U.GetSystemMetrics(76), U.GetSystemMetrics(77)
                    vw, vh = U.GetSystemMetrics(78), U.GetSystemMetrics(79)
                    log(
                        f"坐标诊断：截图 {shot.shape[1]}x{shot.shape[0]}，"
                        f"虚拟屏原点 / Virtual screen origin ({vx},{vy}) 尺寸 {vw}x{vh}，"
                        f"点击截图 ({cx},{cy}) -> 屏幕 ({vx + cx},{vy + cy})"
                    )
                    first_click_logged = True
                log(f"命中并点击：分数={score:.3f} 位置=({cx},{cy}) 尺度={scale}")
            elif cfg["verbose"] and frames % 20 == 0:
                log(f"检出但冷却中：分数={score:.3f}")

        # 低频心跳：确认程序还活着，又不刷爆 cmd 缓冲区 / Low-frequency heartbeat: confirm the app is alive without flooding the cmd buffer
        if cfg.get("log_every") and frames % cfg["log_every"] == 0:
            log(f"运行中：{frames} 帧，内存 {rss_mb():.0f} MB")

        elapsed = time.perf_counter() - started
        time.sleep(max(0.0, cfg["interval"] - elapsed))

    return exit_reason


def main() -> None:
    parser = argparse.ArgumentParser(description="屏幕监控自动点击跳过按钮")
    parser.add_argument("--selftest", action="store_true", help="用示例截图自测识别")
    parser.add_argument("--calibrate", action="store_true", help="重新框选按钮模板")
    args = parser.parse_args()

    cfg = load_config()
    if args.selftest:
        selftest(cfg)
    elif args.calibrate:
        calibrate()
    else:
        reason = monitor(cfg)
        if reason == "restart":
            sys.exit(75)  # 专用退出码：告诉 tray_app.py 这是定时重启，不是用户退出 / Dedicated exit code: tell tray_app.py this is a scheduled restart, not a user quit


if __name__ == "__main__":
    main()
