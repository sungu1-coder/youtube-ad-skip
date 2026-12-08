# -*- coding: utf-8 -*-
"""
跳过广告 - 托盘版独立界面（纯 ctypes，零第三方依赖，全窗口自绘）
Skip Ads - standalone tray UI (pure ctypes, zero third-party deps, fully custom-painted)

界面完全由 WM_PAINT 绘制（不用子控件），确保字体/渐变/圆角/无边框 100% 生效：
Fully drawn in WM_PAINT (no child controls), so font/gradient/rounded corners/borderless all take effect:
  * 状态文字：微软雅黑 12px / Status text: Microsoft YaHei 12px
  * 三个按钮：微软雅黑 15px 白字、#FF0000 红色渐变、8px 圆角、无边框
    Three buttons: Microsoft YaHei 15px white text, #FF0000 red gradient, 8px radius, no border
  * 右上角语言切换：微软雅黑 13px，中国/英国国旗，点击切换中英文
    Top-right language switch: Microsoft YaHei 13px, CN/UK flags, click to toggle Chinese/English

行为 / Behavior:
  * 启动显示窗口，监控进程后台运行（无控制台） / Show window on launch; monitor runs in background (no console)
  * 点 X：弹一次提示后隐藏到托盘 / Click X: show one hint, then hide to tray
  * 双击托盘图标：显示/隐藏；右键：菜单（启动/暂停、显示/隐藏、退出）
    Double-click tray icon: show/hide; right-click: menu (start/pause, show/hide, exit)
  * 监控进程按 max_runtime 自动重启，本程序接住退出码 75 续跑
    Monitor auto-restarts after max_runtime; this program catches exit code 75 and resumes
"""

from __future__ import annotations

import ctypes
import math
import os
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

BASE = Path(__file__).resolve().parent
PY = sys.executable
SCRIPT = BASE / "skip_ad.py"
ICON = BASE / "app.ico"

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
shell32 = ctypes.windll.shell32
kernel32 = ctypes.windll.kernel32
msimg32 = ctypes.windll.msimg32

try:
    kernel32.SetProcessDPIAware()
except Exception:
    pass

# ---------------------------------------------------------------- Constants / 常量
WM_CREATE, WM_DESTROY, WM_CLOSE = 0x0001, 0x0002, 0x0010
WM_PAINT, WM_TIMER, WM_SETICON = 0x000F, 0x0113, 0x0080
WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0201, 0x0202
WM_LBUTTONDBLCLK, WM_RBUTTONUP = 0x0203, 0x0205
WM_COMMAND, WM_MOUSEMOVE = 0x0111, 0x0200
WM_USER = 0x0400
WM_TRAYICON = WM_USER + 1

WS_OVERLAPPEDWINDOW = 0x00CF0000
CW_USEDEFAULT = -2147483648

NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
MF_STRING, MF_SEPARATOR = 0x0000, 0x0800
TPM_RIGHTBUTTON = 0x0002
IDI_ARROW = 32512
IMAGE_ICON, LR_LOADFROMFILE = 1, 0x10
ICON_SMALL, ICON_BIG = 0, 1
CREATE_NO_WINDOW = 0x08000000
MB_OK, MB_ICONINFORMATION = 0x0000, 0x0040

FW_NORMAL = 400
PS_SOLID, NULL_PEN = 0, 8
DEFAULT_CHARSET = 1
DEFAULT_QUALITY, DEFAULT_PITCH = 0, 8
DT_CENTER, DT_VCENTER, DT_SINGLELINE = 0x0001, 0x0004, 0x0020
DT_LEFT, DT_WORDBREAK = 0x0000, 0x0008
TRANSPARENT = 1
GRADIENT_FILL_RECT_V = 0x0001

ID_TRAY_TOGGLE = 2001
ID_TRAY_SHOW = 2002
ID_TRAY_EXIT = 2003

WIN_W, WIN_H = 440, 300
BTN_W, BTN_H, BTN_GAP, BTN_TOP = 116, 42, 16, 165
BTN_X0 = 24
BTN_IDS = ["toggle", "hide", "exit"]

LANG_X, LANG_Y = WIN_W - 156, 12
LANG_W, LANG_H, LANG_SEG_W = 132, 30, 66
LANG_FLAG_W, LANG_FLAG_H = 18, 12
LANG = "zh"

I18N = {
    "zh": {
        "title_base": "跳过广告",
        "title_running": "跳过广告 - 监控中",
        "title_paused": "跳过广告 - 已暂停",
        "title_stopped": "跳过广告 - 未运行",
        "status_running": "监控正在后台运行\n检测到「跳过」按钮会自动点击",
        "status_paused": "监控已暂停\n点击下方「启动 / 暂停」继续",
        "status_stopped": "监控未运行\n点击下方「启动 / 暂停」开始",
        "restarts": "自动重启次数：{n}",
        "pid": "进程 PID：{pid}",
        "btn_toggle": "启动 / 暂停",
        "btn_hide": "隐藏到托盘",
        "btn_exit": "退出",
        "tray_tip": "跳过广告 - 双击显示",
        "balloon_info": "监控已在后台运行。双击此图标显示窗口，右键可退出。",
        "balloon_title": "跳过广告",
        "menu_toggle": "启动 / 暂停",
        "menu_show": "显示 / 隐藏窗口",
        "menu_exit": "退出",
        "close_msg": (
            "程序已最小化到系统托盘，仍在后台监控。\n\n"
            "如需退出：双击托盘图标打开窗口，再点「退出」按钮；"
            "或右键托盘图标选择「退出」。"
        ),
        "close_title": "提示",
        "lang_zh": "中文",
        "lang_en": "EN",
    },
    "en": {
        "title_base": "Skip Ads",
        "title_running": "Skip Ads - Monitoring",
        "title_paused": "Skip Ads - Paused",
        "title_stopped": "Skip Ads - Not Running",
        "status_running": 'Monitoring is running\nThe "Skip" button will be clicked automatically',
        "status_paused": 'Monitoring is paused\nClick "Start / Pause" below to resume',
        "status_stopped": 'Monitoring is not running\nClick "Start / Pause" below to start',
        "restarts": "Auto restarts: {n}",
        "pid": "Process PID: {pid}",
        "btn_toggle": "Start / Pause",
        "btn_hide": "Hide to Tray",
        "btn_exit": "Exit",
        "tray_tip": "Skip Ads - Double-click to show",
        "balloon_info": (
            "Monitoring is running in the background. "
            "Double-click this icon to show the window, or right-click to exit."
        ),
        "balloon_title": "Skip Ads",
        "menu_toggle": "Start / Pause",
        "menu_show": "Show / Hide Window",
        "menu_exit": "Exit",
        "close_msg": (
            "The app has been minimized to the system tray and is still monitoring.\n\n"
            'To exit: double-click the tray icon to open the window and click "Exit", '
            'or right-click the tray icon and choose "Exit".'
        ),
        "close_title": "Notice",
        "lang_zh": "中文",
        "lang_en": "EN",
    },
}

# ---------------------------------------------------------------- Structures / 结构
WNDPROC = ctypes.WINFUNCTYPE(
    ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT,
    wintypes.WPARAM, wintypes.LPARAM
)


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT), ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HANDLE), ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HANDLE), ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR), ("hIconSm", wintypes.HANDLE),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("uTimeout", wintypes.UINT), ("uVersion", wintypes.UINT)]

    _fields_ = [
        ("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT), ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HANDLE),
        ("szTip", wintypes.WCHAR * 128), ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD), ("szInfo", wintypes.WCHAR * 256),
        ("_u", _U), ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD), ("guidItem", ctypes.c_byte * 16),
        ("hBalloonIcon", wintypes.HANDLE),
    ]


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG), ("top", wintypes.LONG),
        ("right", wintypes.LONG), ("bottom", wintypes.LONG),
    ]


class TRIVERTEX(ctypes.Structure):
    _fields_ = [
        ("x", wintypes.LONG), ("y", wintypes.LONG),
        ("Red", ctypes.c_ushort), ("Green", ctypes.c_ushort),
        ("Blue", ctypes.c_ushort), ("Alpha", ctypes.c_ushort),
    ]


class GRADIENTRECT(ctypes.Structure):
    _fields_ = [("ll", wintypes.ULONG), ("ur", wintypes.ULONG)]


class PAINTSTRUCT(ctypes.Structure):
    _fields_ = [
        ("hdc", wintypes.HDC), ("fErase", wintypes.BOOL),
        ("rcPaint", RECT), ("fRestore", wintypes.BOOL),
        ("fIncUpdate", wintypes.BOOL), ("rgbReserved", ctypes.c_byte * 32),
    ]


# ---------------------------------------------------------------- API signatures / 签名
user32.DefWindowProcW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user32.DefWindowProcW.restype = ctypes.c_ssize_t
user32.CreateWindowExW.argtypes = (
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
)
user32.CreateWindowExW.restype = wintypes.HWND
user32.IsWindowVisible.argtypes = (wintypes.HWND,)
user32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
user32.SetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPCWSTR)
user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
user32.SetTimer.argtypes = (wintypes.HWND, ctypes.c_uint, ctypes.c_uint, wintypes.LPVOID)
user32.KillTimer.argtypes = (wintypes.HWND, ctypes.c_uint)
user32.DestroyWindow.argtypes = (wintypes.HWND,)
user32.PostQuitMessage.argtypes = (ctypes.c_int,)
user32.SendMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user32.SendMessageW.restype = ctypes.c_ssize_t
user32.LoadIconW.argtypes = (wintypes.HINSTANCE, ctypes.c_void_p)
user32.LoadIconW.restype = wintypes.HANDLE
user32.LoadCursorW.argtypes = (wintypes.HINSTANCE, ctypes.c_void_p)
user32.LoadCursorW.restype = wintypes.HANDLE
user32.LoadImageW.argtypes = (wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT)
user32.LoadImageW.restype = wintypes.HANDLE
user32.RegisterClassExW.argtypes = (ctypes.c_void_p,)
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.AppendMenuW.argtypes = (wintypes.HMENU, wintypes.UINT, ctypes.c_uint, wintypes.LPCWSTR)
user32.TrackPopupMenu.argtypes = (wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, ctypes.c_void_p)
user32.DestroyMenu.argtypes = (wintypes.HMENU,)
user32.GetCursorPos.argtypes = (ctypes.c_void_p,)
user32.GetMessageW.argtypes = (ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.UINT)
user32.TranslateMessage.argtypes = (ctypes.c_void_p,)
user32.DispatchMessageW.argtypes = (ctypes.c_void_p,)
user32.BeginPaint.argtypes = (wintypes.HWND, ctypes.c_void_p)
user32.BeginPaint.restype = wintypes.HDC
user32.EndPaint.argtypes = (wintypes.HWND, ctypes.c_void_p)
user32.DrawTextW.argtypes = (wintypes.HDC, wintypes.LPCWSTR, ctypes.c_int, ctypes.c_void_p, wintypes.UINT)
user32.DrawTextW.restype = ctypes.c_int
user32.MessageBoxW.argtypes = (wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT)
user32.MessageBoxW.restype = ctypes.c_int
user32.InvalidateRect.argtypes = (wintypes.HWND, ctypes.c_void_p, wintypes.BOOL)
user32.GetDC.argtypes = (wintypes.HWND,)
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = (wintypes.HWND, wintypes.HDC)
kernel32.GetModuleHandleW.argtypes = (wintypes.LPCWSTR,)
kernel32.GetModuleHandleW.restype = wintypes.HINSTANCE
shell32.Shell_NotifyIconW.argtypes = (wintypes.UINT, ctypes.c_void_p)
gdi32.CreateFontW.argtypes = (
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.BOOL, wintypes.BOOL, wintypes.BOOL, wintypes.BYTE,
    wintypes.BYTE, wintypes.BYTE, wintypes.BYTE, wintypes.BYTE, wintypes.LPCWSTR,
)
gdi32.CreateFontW.restype = wintypes.HANDLE
gdi32.CreateRoundRectRgn.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int)
gdi32.CreateRoundRectRgn.restype = wintypes.HANDLE
gdi32.CreateRectRgn.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int)
gdi32.CreateRectRgn.restype = wintypes.HANDLE
gdi32.GetClipRgn.argtypes = (wintypes.HDC, wintypes.HANDLE)
gdi32.SelectClipRgn.argtypes = (wintypes.HDC, wintypes.HANDLE)
gdi32.SelectObject.argtypes = (wintypes.HDC, wintypes.HANDLE)
gdi32.SelectObject.restype = wintypes.HANDLE
gdi32.SetTextColor.argtypes = (wintypes.HDC, wintypes.COLORREF)
gdi32.SetTextColor.restype = wintypes.COLORREF
gdi32.SetBkMode.argtypes = (wintypes.HDC, ctypes.c_int)
gdi32.SetBkMode.restype = ctypes.c_int
gdi32.DeleteObject.argtypes = (wintypes.HANDLE,)
gdi32.CreateSolidBrush.argtypes = (wintypes.COLORREF,)
gdi32.CreateSolidBrush.restype = wintypes.HANDLE
user32.FillRect.argtypes = (wintypes.HDC, ctypes.c_void_p, wintypes.HANDLE)
gdi32.GetDeviceCaps.argtypes = (wintypes.HDC, ctypes.c_int)
gdi32.GetDeviceCaps.restype = ctypes.c_int
msimg32.GradientFill.argtypes = (wintypes.HDC, ctypes.c_void_p, wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG, wintypes.DWORD)
msimg32.GradientFill.restype = wintypes.BOOL
user32.GetClientRect.argtypes = (wintypes.HWND, ctypes.c_void_p)
user32.ScreenToClient.argtypes = (wintypes.HWND, ctypes.c_void_p)
gdi32.CreatePen.argtypes = (ctypes.c_int, ctypes.c_int, wintypes.COLORREF)
gdi32.CreatePen.restype = wintypes.HANDLE
gdi32.MoveToEx.argtypes = (wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)
gdi32.MoveToEx.restype = wintypes.BOOL
gdi32.LineTo.argtypes = (wintypes.HDC, ctypes.c_int, ctypes.c_int)
gdi32.LineTo.restype = wintypes.BOOL
gdi32.Polygon.argtypes = (wintypes.HDC, ctypes.c_void_p, ctypes.c_int)
gdi32.Polygon.restype = wintypes.BOOL
gdi32.GetStockObject.argtypes = (ctypes.c_int,)
gdi32.GetStockObject.restype = wintypes.HANDLE

# ---------------------------------------------------------------- State / 状态
_hicon = None
_hwnd = None
_font_status = None
_font_button = None
_font_lang = None
_proc: subprocess.Popen | None = None
_state = "stopped"
_restarts = 0
_close_hinted = False
_wndproc_ref = None
_hover_btn = -1
_hover_lang = -1


def make_font(pixel_size: int, weight: int = FW_NORMAL):
    """CreateFontW 的 lfHeight 本身就是像素，负值=精确字符高度，无需 DPI 换算 / CreateFontW lfHeight is in pixels; negative = exact character height, no DPI conversion."""
    return gdi32.CreateFontW(
        -pixel_size, 0, 0, 0, weight, 0, 0, 0,
        DEFAULT_CHARSET, 0, 0, DEFAULT_QUALITY, DEFAULT_PITCH, "Microsoft YaHei",
    )


def draw_star(hdc, cx: int, cy: int, r: float, color: int) -> None:
    """画一颗五角星，用于中国国旗 / Draw a five-pointed star for the China flag."""
    pts = []
    for i in range(10):
        angle = math.pi / 2 + i * math.pi / 5
        radius = r if i % 2 == 0 else r * 0.42
        pts.append(POINT(
            int(round(cx + radius * math.cos(angle))),
            int(round(cy - radius * math.sin(angle))),
        ))
    arr = (POINT * 10)(*pts)
    brush = gdi32.CreateSolidBrush(color)
    old_brush = gdi32.SelectObject(hdc, brush)
    old_pen = gdi32.SelectObject(hdc, gdi32.GetStockObject(NULL_PEN))
    gdi32.Polygon(hdc, ctypes.byref(arr), 10)
    gdi32.SelectObject(hdc, old_pen)
    gdi32.SelectObject(hdc, old_brush)
    gdi32.DeleteObject(brush)


def draw_line(hdc, x1: int, y1: int, x2: int, y2: int, color: int, width: int) -> None:
    """画一条实线，用于英国国旗 / Draw a solid line for the UK flag."""
    pen = gdi32.CreatePen(PS_SOLID, width, color)
    old_pen = gdi32.SelectObject(hdc, pen)
    gdi32.MoveToEx(hdc, x1, y1, None)
    gdi32.LineTo(hdc, x2, y2)
    gdi32.SelectObject(hdc, old_pen)
    gdi32.DeleteObject(pen)


def draw_flag(hdc, kind: str, x: int, y: int,
              w: int = LANG_FLAG_W, h: int = LANG_FLAG_H) -> None:
    """自绘 18x12 小国旗：cn=中国，gb=英国。自带白色底衬，红底上也能看清 / Custom-draw 18x12 flags: cn=China, gb=UK; white backing keeps them visible on red."""
    white = gdi32.CreateSolidBrush(0xFFFFFF)
    back = RECT(x - 1, y - 1, x + w + 1, y + h + 1)
    user32.FillRect(hdc, ctypes.byref(back), white)
    gdi32.DeleteObject(white)

    region = gdi32.CreateRectRgn(x, y, x + w, y + h)
    gdi32.SelectClipRgn(hdc, region)
    rect = RECT(x, y, x + w, y + h)

    if kind == "cn":
        brush = gdi32.CreateSolidBrush(0x0000FF)  # COLORREF: 红 / Red
        user32.FillRect(hdc, ctypes.byref(rect), brush)
        gdi32.DeleteObject(brush)
        yellow = 0x0000FFFF  # COLORREF: 黄（R=255,G=255,B=0） / Yellow (R=255,G=255,B=0)
        draw_star(hdc, x + 3, y + 3, 3, yellow)
        for sx, sy in ((x + 8, y + 2), (x + 10, y + 4), (x + 10, y + 7), (x + 8, y + 9)):
            draw_star(hdc, sx, sy, 1.2, yellow)
    else:
        brush = gdi32.CreateSolidBrush(0x00FF0000)  # COLORREF: 蓝 / Blue
        user32.FillRect(hdc, ctypes.byref(rect), brush)
        gdi32.DeleteObject(brush)
        # 米字旗：白斜十字 -> 红斜十字 -> 白正十字 -> 红正十字 / Union Jack: white diagonals -> red diagonals -> white cross -> red cross
        draw_line(hdc, x, y, x + w, y + h, 0xFFFFFF, 3)
        draw_line(hdc, x + w, y, x, y + h, 0xFFFFFF, 3)
        draw_line(hdc, x, y, x + w, y + h, 0x0000FF, 1)
        draw_line(hdc, x + w, y, x, y + h, 0x0000FF, 1)
        draw_line(hdc, x + w // 2, y, x + w // 2, y + h, 0xFFFFFF, 4)
        draw_line(hdc, x, y + h // 2, x + w, y + h // 2, 0xFFFFFF, 4)
        draw_line(hdc, x + w // 2, y, x + w // 2, y + h, 0x0000FF, 2)
        draw_line(hdc, x, y + h // 2, x + w, y + h // 2, 0x0000FF, 2)

    gdi32.SelectClipRgn(hdc, None)
    gdi32.DeleteObject(region)


def lang_toggle_rect(i: int) -> RECT:
    x = LANG_X + i * LANG_SEG_W
    return RECT(x, LANG_Y, x + LANG_SEG_W, LANG_Y + LANG_H)


def hit_language(x: int, y: int) -> int:
    if LANG_X <= x < LANG_X + LANG_W and LANG_Y <= y < LANG_Y + LANG_H:
        return 0 if x < LANG_X + LANG_SEG_W else 1
    return -1


def draw_lang_toggle(hdc) -> None:
    """右上角中英文切换：13px 文字 + 中国/英国国旗，当前语言红色高亮 / Top-right language switch: 13px text + CN/UK flags, current language highlighted in red."""
    active = 0 if LANG == "zh" else 1
    for i in range(2):
        r = lang_toggle_rect(i)
        is_active = i == active
        if is_active:
            verts = (TRIVERTEX * 2)(
                TRIVERTEX(r.left, r.top, 0xFF00, 0x6600, 0x6600, 0),
                TRIVERTEX(r.right, r.bottom, 0xC000, 0x0000, 0x0000, 0),
            )
            grect = GRADIENTRECT(0, 1)
            ok = msimg32.GradientFill(
                hdc, verts, 2, ctypes.byref(grect), 1, GRADIENT_FILL_RECT_V
            )
            if not ok:
                brush = gdi32.CreateSolidBrush(0x0000FF)
                user32.FillRect(hdc, ctypes.byref(r), brush)
                gdi32.DeleteObject(brush)
        else:
            color = 0xE8E8E8 if _hover_lang == i else 0xF2F2F2
            brush = gdi32.CreateSolidBrush(color)
            user32.FillRect(hdc, ctypes.byref(r), brush)
            gdi32.DeleteObject(brush)

        flag_x = r.left + 6
        flag_y = r.top + (LANG_H - LANG_FLAG_H) // 2
        draw_flag(hdc, "cn" if i == 0 else "gb", flag_x, flag_y)

        tr = RECT(r.left + 28, r.top, r.right - 4, r.bottom)
        old_font = gdi32.SelectObject(hdc, _font_lang)
        old_color = gdi32.SetTextColor(hdc, 0xFFFFFF if is_active else 0x222222)
        old_bk = gdi32.SetBkMode(hdc, TRANSPARENT)
        label = t("lang_zh" if i == 0 else "lang_en")
        user32.DrawTextW(hdc, label, len(label), ctypes.byref(tr),
                         DT_CENTER | DT_VCENTER | DT_SINGLELINE)
        gdi32.SetBkMode(hdc, old_bk)
        gdi32.SetTextColor(hdc, old_color)
        gdi32.SelectObject(hdc, old_font)


def t(key: str, **kwargs) -> str:
    """取当前语言的文案 / Get the UI text for the current language."""
    return I18N[LANG][key].format(**kwargs)


def status_text() -> str:
    key = {
        "running": "status_running",
        "paused": "status_paused",
        "stopped": "status_stopped",
    }.get(_state, "status_stopped")
    lines = t(key)
    lines += "\n\n" + t("restarts", n=_restarts)
    if _proc and _proc.poll() is None:
        lines += "\n" + t("pid", pid=_proc.pid)
    return lines


def refresh() -> None:
    titles = {
        "running": "title_running",
        "paused": "title_paused",
        "stopped": "title_stopped",
    }
    if _hwnd:
        user32.SetWindowTextW(_hwnd, t(titles.get(_state, "title_base")))
        user32.InvalidateRect(_hwnd, None, True)


def set_language(lang: str) -> None:
    """切换界面语言，并同步标题、托盘提示与重绘 / Switch UI language and sync title, tray tip and repaint."""
    global LANG
    if lang not in I18N or lang == LANG:
        return
    LANG = lang
    refresh()
    if _hwnd:
        notify_icon(NIM_MODIFY)


def start_monitor() -> None:
    global _proc, _state
    if _proc and _proc.poll() is None:
        return
    _proc = subprocess.Popen(
        [PY, str(SCRIPT)], cwd=str(BASE), creationflags=CREATE_NO_WINDOW,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    _state = "running"
    refresh()


def stop_monitor() -> None:
    global _proc, _state
    if _proc and _proc.poll() is None:
        _proc.terminate()
        try:
            _proc.wait(timeout=3)
        except Exception:
            _proc.kill()
    _state = "paused"
    refresh()


def toggle_monitor() -> None:
    stop_monitor() if _state == "running" else start_monitor()


def show_window(show: bool = True) -> None:
    if _hwnd:
        user32.ShowWindow(_hwnd, 5 if show else 0)
        if show:
            user32.SetForegroundWindow(_hwnd)


def notify_icon(action: int, balloon: bool = False) -> None:
    nid = NOTIFYICONDATAW()
    nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
    nid.hWnd = _hwnd
    nid.uID = 1
    nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
    nid.uCallbackMessage = WM_TRAYICON
    nid.hIcon = _hicon
    nid.szTip = t("tray_tip")
    if balloon:
        nid.uFlags |= NIF_INFO
        nid.szInfo = t("balloon_info")
        nid.szInfoTitle = t("balloon_title")
        nid.uTimeout = 5000
    shell32.Shell_NotifyIconW(action, ctypes.byref(nid))


def show_tray_menu() -> None:
    hmenu = user32.CreatePopupMenu()
    user32.AppendMenuW(hmenu, MF_STRING, ID_TRAY_TOGGLE, t("menu_toggle"))
    user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
    user32.AppendMenuW(hmenu, MF_STRING, ID_TRAY_SHOW, t("menu_show"))
    user32.AppendMenuW(hmenu, MF_STRING, ID_TRAY_EXIT, t("menu_exit"))
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    user32.SetForegroundWindow(_hwnd)
    user32.TrackPopupMenu(hmenu, TPM_RIGHTBUTTON, pt.x, pt.y, 0, _hwnd, None)
    user32.DestroyMenu(hmenu)


def button_rect(i: int) -> RECT:
    x = BTN_X0 + i * (BTN_W + BTN_GAP)
    return RECT(x, BTN_TOP, x + BTN_W, BTN_TOP + BTN_H)


def draw_button(hdc, i: int) -> None:
    r = button_rect(i)
    # 8px 圆角裁剪区：只在圆角内画渐变，四个角自然透明露出白底 / 8px rounded clip region; gradient only inside corners, white shows through outside
    region = gdi32.CreateRoundRectRgn(r.left, r.top, r.right + 1, r.bottom + 1, 16, 16)
    gdi32.SelectClipRgn(hdc, region)

    # #FF0000 红色系垂直渐变：亮红 -> 深红 / #FF0000 red vertical gradient: bright red -> dark red
    # 顶点必须是连续数组，不能传两个独立变量的 byref / Vertices must be a contiguous array; do not pass byref of two separate vars
    verts = (TRIVERTEX * 2)(
        TRIVERTEX(r.left, r.top, 0xFF00, 0x6600, 0x6600, 0),
        TRIVERTEX(r.right, r.bottom, 0xC000, 0x0000, 0x0000, 0),
    )
    grect = GRADIENTRECT(0, 1)
    ok = msimg32.GradientFill(hdc, verts, 2, ctypes.byref(grect), 1, GRADIENT_FILL_RECT_V)
    if not ok:
        brush = gdi32.CreateSolidBrush(0x0000FF)
        user32.FillRect(hdc, ctypes.byref(r), brush)
        gdi32.DeleteObject(brush)

    gdi32.SelectClipRgn(hdc, None)
    gdi32.DeleteObject(region)

    old_font = gdi32.SelectObject(hdc, _font_button)
    old_color = gdi32.SetTextColor(hdc, 0xFFFFFF)
    old_bk = gdi32.SetBkMode(hdc, TRANSPARENT)
    label = t("btn_" + BTN_IDS[i])
    user32.DrawTextW(hdc, label, len(label), ctypes.byref(r), DT_CENTER | DT_VCENTER | DT_SINGLELINE)
    gdi32.SetBkMode(hdc, old_bk)
    gdi32.SetTextColor(hdc, old_color)
    gdi32.SelectObject(hdc, old_font)


def paint(hwnd) -> None:
    ps = PAINTSTRUCT()
    hdc = user32.BeginPaint(hwnd, ctypes.byref(ps))
    rc = RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rc))

    brush = gdi32.CreateSolidBrush(0xFFFFFF)
    user32.FillRect(hdc, ctypes.byref(rc), brush)
    gdi32.DeleteObject(brush)

    draw_lang_toggle(hdc)

    text = status_text()
    tr = RECT(22, 48, rc.right - 22, 155)
    old_font = gdi32.SelectObject(hdc, _font_status)
    old_color = gdi32.SetTextColor(hdc, 0x222222)
    old_bk = gdi32.SetBkMode(hdc, TRANSPARENT)
    user32.DrawTextW(hdc, text, len(text), ctypes.byref(tr), DT_LEFT | DT_WORDBREAK)
    gdi32.SetBkMode(hdc, old_bk)
    gdi32.SetTextColor(hdc, old_color)
    gdi32.SelectObject(hdc, old_font)

    for i in range(3):
        draw_button(hdc, i)

    user32.EndPaint(hwnd, ctypes.byref(ps))


def hit_button(x: int, y: int) -> int:
    for i in range(3):
        r = button_rect(i)
        if r.left <= x <= r.right and r.top <= y <= r.bottom:
            return i
    return -1


def activate_button(i: int) -> None:
    action = BTN_IDS[i]
    if action == "toggle":
        toggle_monitor()
    elif action == "hide":
        show_window(False)
    elif action == "exit":
        user32.DestroyWindow(_hwnd)


@WNDPROC
def wnd_proc(hwnd, msg, wparam, lparam):
    global _restarts, _state, _close_hinted, _hover_btn, _hover_lang

    if msg == WM_CREATE:
        user32.SetTimer(hwnd, 1, 1000, None)
        start_monitor()
        user32.SetTimer(hwnd, 2, 800, None)
        return 0

    if msg == WM_DESTROY:
        user32.KillTimer(hwnd, 1)
        user32.KillTimer(hwnd, 2)
        notify_icon(NIM_DELETE)
        stop_monitor()
        user32.PostQuitMessage(0)
        return 0

    if msg == WM_CLOSE:
        if not _close_hinted:
            _close_hinted = True
            user32.MessageBoxW(
                hwnd,
                t("close_msg"),
                t("close_title"), MB_OK | MB_ICONINFORMATION,
            )
        show_window(False)
        return 0

    if msg == WM_TRAYICON:
        mouse_msg = lparam & 0xFFFF
        if mouse_msg == WM_RBUTTONUP:
            show_tray_menu()
        elif mouse_msg == WM_LBUTTONDBLCLK:
            show_window(not user32.IsWindowVisible(hwnd))
        return 0

    if msg == WM_COMMAND:
        cmd = wparam & 0xFFFF
        if cmd == ID_TRAY_TOGGLE:
            toggle_monitor()
        elif cmd == ID_TRAY_SHOW:
            show_window(not user32.IsWindowVisible(hwnd))
        elif cmd == ID_TRAY_EXIT:
            user32.DestroyWindow(hwnd)
        return 0

    if msg == WM_PAINT:
        paint(hwnd)
        return 0

    if msg == WM_LBUTTONDOWN or msg == WM_LBUTTONUP:
        x = lparam & 0xFFFF
        y = (lparam >> 16) & 0xFFFF
        li = hit_language(x, y)
        if li >= 0:
            if msg == WM_LBUTTONUP:
                set_language("zh" if li == 0 else "en")
            return 0
        i = hit_button(x, y)
        if i >= 0 and msg == WM_LBUTTONUP:
            activate_button(i)
        return 0

    if msg == WM_MOUSEMOVE:
        x = lparam & 0xFFFF
        y = (lparam >> 16) & 0xFFFF
        li = hit_language(x, y)
        if li != _hover_lang:
            _hover_lang = li
            user32.InvalidateRect(hwnd, None, True)
        i = hit_button(x, y)
        if i != _hover_btn:
            _hover_btn = i
            user32.InvalidateRect(hwnd, None, True)
        return 0

    if msg == WM_TIMER:
        tid = wparam
        if tid == 2:
            user32.KillTimer(hwnd, 2)
            notify_icon(NIM_ADD, balloon=True)
        if tid == 1 and _state == "running" and _proc is not None:
            rc = _proc.poll()
            if rc is not None:
                if rc == 75:
                    _restarts += 1
                    start_monitor()
                else:
                    _state = "stopped"
                    refresh()
        return 0

    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


def main() -> None:
    global _hicon, _hwnd, _font_status, _font_button, _font_lang, _wndproc_ref

    hinst = kernel32.GetModuleHandleW(None)
    _hicon = user32.LoadImageW(None, str(ICON), IMAGE_ICON, 0, 0, LR_LOADFROMFILE)
    if not _hicon:
        _hicon = user32.LoadIconW(None, ctypes.c_void_p(IDI_ARROW))

    _font_status = make_font(12)
    _font_button = make_font(15)
    _font_lang = make_font(13)

    wc = WNDCLASSEXW()
    wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
    wc.style = 0
    wc.lpfnWndProc = wnd_proc
    wc.hInstance = hinst
    wc.hIcon = _hicon
    wc.hIconSm = _hicon
    wc.hCursor = user32.LoadCursorW(None, ctypes.c_void_p(IDI_ARROW))
    wc.hbrBackground = ctypes.c_void_p(6)
    wc.lpszClassName = "SkipAdTrayWnd"
    if not user32.RegisterClassExW(ctypes.byref(wc)):
        err = kernel32.GetLastError()
        if err != 1410:
            raise ctypes.WinError(err)
    _wndproc_ref = wnd_proc

    _hwnd = user32.CreateWindowExW(
        0, "SkipAdTrayWnd", t("title_base"), WS_OVERLAPPEDWINDOW,
        CW_USEDEFAULT, CW_USEDEFAULT, WIN_W, WIN_H, None, None, hinst, None,
    )
    if not _hwnd:
        raise ctypes.WinError(kernel32.GetLastError())

    user32.SendMessageW(_hwnd, WM_SETICON, ICON_SMALL, _hicon)
    user32.SendMessageW(_hwnd, WM_SETICON, ICON_BIG, _hicon)
    user32.ShowWindow(_hwnd, 5)
    user32.UpdateWindow(_hwnd)
    refresh()

    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))


if __name__ == "__main__":
    main()
