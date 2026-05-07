#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
坐标拾取器 — 支持任意窗口
用法：
  python get_coords.py                  # 列出所有窗口，交互选择
  python get_coords.py "窗口标题"        # 直接指定窗口标题（支持部分匹配）

在弹出的截图窗口里点击，控制台实时打印相对于游戏窗口的坐标。
按 Q 关闭。
"""

import sys
import ctypes
import ctypes.wintypes as wt
import time
import numpy as np
import cv2
from PIL import ImageGrab

_u32 = ctypes.windll.user32

MAX_DISPLAY_W = 1400

class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


# ── 窗口枚举 ─────────────────────────────────────────────

def list_all_windows():
    """返回所有可见且有标题的窗口 [(hwnd, title), ...]"""
    windows = []
    buf = ctypes.create_unicode_buffer(256)

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def _cb(h, _):
        if _u32.IsWindowVisible(h):
            _u32.GetWindowTextW(h, buf, 256)
            title = buf.value.strip()
            if title:
                windows.append((h, title))
        return True

    _u32.EnumWindows(_cb, 0)
    return windows


def find_window(title):
    """精确匹配优先，再做部分匹配"""
    hwnd = _u32.FindWindowW(None, title)
    if hwnd:
        return hwnd
    found = []
    buf = ctypes.create_unicode_buffer(256)

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def _cb(h, _):
        _u32.GetWindowTextW(h, buf, 256)
        if title in buf.value:
            found.append(h)
        return True

    _u32.EnumWindows(_cb, 0)
    return found[0] if found else 0


def pick_window_title():
    """从命令行参数读取标题，或交互式列出所有窗口让用户选择"""
    if len(sys.argv) > 1:
        return " ".join(sys.argv[1:])

    windows = list_all_windows()
    if not windows:
        print("没有找到任何可见窗口")
        sys.exit(1)

    print("可用窗口列表：")
    for i, (h, title) in enumerate(windows, 1):
        print(f"  {i:>3}. {title}")
    print()

    while True:
        raw = input(f"输入序号 (1-{len(windows)})，或直接输入窗口标题片段: ").strip()
        if not raw:
            continue
        if raw.isdigit():
            idx = int(raw) - 1
            if 0 <= idx < len(windows):
                return windows[idx][1]
        else:
            return raw
        print("输入无效，请重试")


# ── 窗口操作 ─────────────────────────────────────────────

def get_window_rect(hwnd):
    """GetWindowRect — 含标题栏和边框"""
    rc = RECT()
    _u32.GetWindowRect(hwnd, ctypes.byref(rc))
    left = rc.left
    top  = rc.top
    w    = rc.right  - rc.left
    h    = rc.bottom - rc.top
    return left, top, w, h


def activate_window(hwnd):
    _u32.ShowWindow(hwnd, 9)
    _u32.keybd_event(0x12, 0, 0, 0)
    _u32.SetForegroundWindow(hwnd)
    _u32.keybd_event(0x12, 0, 0x0002, 0)
    time.sleep(0.8)


def capture_window(hwnd):
    """截取整个窗口（含标题栏），返回 (bgr_image, w, h)"""
    left, top, w, h = get_window_rect(hwnd)
    pil = ImageGrab.grab(bbox=(left, top, left + w, top + h))
    img = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
    return img, w, h


# ── 鼠标回调 ─────────────────────────────────────────────

click_log   = []
_disp_img   = [None]   # mutable container so callback can update it

def mouse_cb(event, x, y, flags, param):
    dw, dh, aw, ah = param
    if event == cv2.EVENT_LBUTTONDOWN:
        ax = int(x * aw / dw)
        ay = int(y * ah / dh)
        click_log.append((ax, ay))
        print(f"  点击 #{len(click_log):>2}  显示({x:>4},{y:>4})"
              f"  →  实际窗口坐标({ax:>4},{ay:>4})")
        cv2.circle(_disp_img[0], (x, y), 8, (0, 0, 255), -1)
        cv2.putText(_disp_img[0], str(len(click_log)),
                    (x + 10, y - 5), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (0, 255, 255), 2)


# ── 主流程 ───────────────────────────────────────────────

def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

    title = pick_window_title()
    hwnd  = find_window(title)
    if not hwnd:
        print(f"未找到窗口「{title}」")
        sys.exit(1)

    left, top, w, h = get_window_rect(hwnd)
    print(f"\n找到窗口「{title}」")
    print(f"  屏幕位置 ({left}, {top})  窗口大小 {w}x{h}")
    print("正在激活并截图…")
    activate_window(hwnd)

    screenshot, aw, ah = capture_window(hwnd)
    print(f"截图尺寸：{aw}x{ah}")

    if aw > MAX_DISPLAY_W:
        scale = MAX_DISPLAY_W / aw
        dw    = MAX_DISPLAY_W
        dh    = int(ah * scale)
    else:
        dw, dh = aw, ah

    disp = cv2.resize(screenshot.copy(), (dw, dh))
    _disp_img[0] = disp

    print()
    print("=" * 60)
    print("在弹出窗口里点击任意位置，控制台实时打印坐标")
    print("按 Q 键关闭窗口")
    print("=" * 60)

    win_name = f"Coord Picker  [{title}]  press Q to quit"
    cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(win_name, dw, dh)
    cv2.setMouseCallback(win_name, mouse_cb, (dw, dh, aw, ah))

    while True:
        cv2.imshow(win_name, _disp_img[0])
        key = cv2.waitKey(50) & 0xFF
        if key in (ord('q'), ord('Q'), 27):
            break

    cv2.destroyAllWindows()

    print()
    print("=" * 60)
    print("所有点击坐标（相对于游戏窗口左上角）：")
    for i, (x, y) in enumerate(click_log, 1):
        print(f"  #{i}  ({x}, {y})")
    print("=" * 60)


if __name__ == "__main__":
    main()
