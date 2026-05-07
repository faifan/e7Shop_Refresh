#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Epic Seven Secret Shop Auto-Buy Bot
Targets: 神秘奖牌 / 誓约书签
Dependencies: opencv-python Pillow numpy pyautogui
"""

import sys
import time
import os
import ctypes
import ctypes.wintypes as wt

import numpy as np
import cv2
import pyautogui
from PIL import ImageGrab

# Windows terminal UTF-8 fix
try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

pyautogui.FAILSAFE = True
pyautogui.PAUSE    = 0.05

# GUI hook — set to a callable(str) to redirect logs; None = print to console
_gui_log = None

# ── User config ──────────────────────────────────────────
MAX_ROUNDS      = 9999
EMPTY_THRESH    = 21      # consecutive refreshes without buy → rest
REST_SECS       = 60
MATCH_THRESH    = 0.85
CLICK_DELAY     = 0.40

WINDOW_TITLE    = "第七史诗"
BASE_DIR        = r"D:\e7jaoben"
IMG_DIR         = os.path.join(BASE_DIR, "img")

# ── Coordinates — raw 1962×1115 window space ─────────────
# All values measured with get_coords.py (GetWindowRect coords)
REF_W = 1962
REF_H = 1115

BUY_BTN_X        = 1725
REFRESH_BTN      = (312,  1026)
BUY_CONFIRM      = (1157, 803)
REFRESH_CONFIRM  = (1119, 732)

SCROLL_X         = 835
SCROLL_START_Y   = 770
SCROLL_END_Y     = 310

# Icon column search region — covers both pre-scroll and post-scroll rows
ICON_X1 = 800
ICON_X2 = 1010
ICON_Y1 = 150
ICON_Y2 = REF_H   # full height so bottom rows are always included

# ── Template files ───────────────────────────────────────
TEMPLATE_FILES = {
    "medal":    os.path.join(IMG_DIR, "神秘奖牌.png"),
    "bookmark": os.path.join(IMG_DIR, "誓约书签.png"),
}

# ── Windows API ──────────────────────────────────────────
_u32 = ctypes.windll.user32

class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

# ── Logging ──────────────────────────────────────────────
def log(msg: str):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    if _gui_log:
        _gui_log(line)
    else:
        print(line, flush=True)

# ── Image I/O ────────────────────────────────────────────
def read_image(path: str) -> np.ndarray:
    """cv2.imread fails on non-ASCII paths; use this instead."""
    with open(path, 'rb') as f:
        return cv2.imdecode(np.frombuffer(f.read(), dtype=np.uint8), cv2.IMREAD_COLOR)

def load_templates() -> dict:
    result = {}
    for name, path in TEMPLATE_FILES.items():
        if not os.path.exists(path):
            log(f"[错误] 模板缺失: {path}")
            sys.exit(1)
        img = read_image(path)
        if img is None:
            log(f"[错误] 无法读取: {path}")
            sys.exit(1)
        result[name] = img
        log(f"模板已加载: [{name}]  {img.shape[1]}×{img.shape[0]}")
    return result

# ── Window ───────────────────────────────────────────────
def find_window() -> int:
    hwnd = _u32.FindWindowW(None, WINDOW_TITLE)
    if hwnd:
        return hwnd
    found = []
    buf = ctypes.create_unicode_buffer(256)
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def _cb(h, _):
        _u32.GetWindowTextW(h, buf, 256)
        if WINDOW_TITLE in buf.value:
            found.append(h)
        return True
    _u32.EnumWindows(_cb, 0)
    return found[0] if found else 0

def get_client_rect(hwnd) -> tuple:
    pt = POINT(0, 0)
    _u32.ClientToScreen(hwnd, ctypes.byref(pt))
    rc = RECT()
    _u32.GetClientRect(hwnd, ctypes.byref(rc))
    return pt.x, pt.y, rc.right, rc.bottom

def capture_window(hwnd) -> np.ndarray:
    left, top, w, h = get_client_rect(hwnd)
    pil = ImageGrab.grab(bbox=(left, top, left + w, top + h))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)

def activate_window(hwnd):
    _u32.ShowWindow(hwnd, 9)
    _u32.keybd_event(0x12, 0, 0, 0)
    _u32.SetForegroundWindow(hwnd)
    _u32.keybd_event(0x12, 0, 0x0002, 0)
    time.sleep(0.5)

# ── Mouse ────────────────────────────────────────────────
def ref_to_screen(hwnd, rx: int, ry: int) -> tuple:
    left, top, w, h = get_client_rect(hwnd)
    return left + int(rx * w / REF_W), top + int(ry * h / REF_H)

def click_at(hwnd, rx: int, ry: int, delay: float = CLICK_DELAY):
    sx, sy = ref_to_screen(hwnd, rx, ry)
    pyautogui.click(sx, sy)
    time.sleep(delay)

def scroll_list_up(hwnd):
    """Drag upward to reveal items 5-6 at the bottom."""
    sx, sy0 = ref_to_screen(hwnd, SCROLL_X, SCROLL_START_Y)
    _,  sy1  = ref_to_screen(hwnd, SCROLL_X, SCROLL_END_Y)
    pyautogui.moveTo(sx, sy0, duration=0.15)
    time.sleep(0.05)
    pyautogui.mouseDown(button='left')
    time.sleep(0.05)
    pyautogui.moveTo(sx, sy1, duration=0.45)
    time.sleep(0.05)
    pyautogui.mouseUp(button='left')
    time.sleep(0.35)

# ── Recognition ──────────────────────────────────────────
def find_item(frame: np.ndarray, tpl: np.ndarray, name: str = ""):
    """
    Search template within icon column only.
    Returns (cx, cy, score) in raw frame coords, or None.
    """
    roi      = frame[ICON_Y1:ICON_Y2, ICON_X1:ICON_X2]
    gray_img = cv2.cvtColor(roi,  cv2.COLOR_BGR2GRAY)
    gray_tpl = cv2.cvtColor(tpl,  cv2.COLOR_BGR2GRAY)
    res      = cv2.matchTemplate(gray_img, gray_tpl, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(res)
    th, tw = gray_tpl.shape[:2]

    if max_val >= MATCH_THRESH:
        cx = ICON_X1 + max_loc[0] + tw // 2
        cy = ICON_Y1 + max_loc[1] + th // 2
        return cx, cy, max_val

    log(f"  [{name}] 未找到（最高置信度={max_val:.2f}）")
    # Save miss debug image
    dbg = frame.copy()
    ox = ICON_X1 + max_loc[0]
    oy = ICON_Y1 + max_loc[1]
    cv2.rectangle(dbg, (ox, oy), (ox + tw, oy + th), (0, 0, 255), 3)
    cv2.rectangle(dbg, (ICON_X1, ICON_Y1), (ICON_X2, ICON_Y2), (0, 255, 255), 2)
    cv2.putText(dbg, f"{name} {max_val:.2f}", (ox, max(oy - 6, 20)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
    cv2.imwrite(os.path.join(BASE_DIR, f"miss_{name.replace('/', '_')}.png"), dbg)
    return None

# ── Shop logic ───────────────────────────────────────────
def scan_and_buy(hwnd, templates: dict) -> dict:
    """Two-pass scan (pre-scroll + post-scroll). Returns {item_name: count}."""
    activate_window(hwnd)
    bought       = {}
    already_bought = set()   # items purchased in an earlier pass — skip in later passes
    for pass_num in range(2):
        if pass_num == 1:
            scroll_list_up(hwnd)
            time.sleep(0.45)
        frame = capture_window(hwnd)
        for name, tpl in templates.items():
            if name in already_bought:
                continue     # already bought this item this round, don't double-count
            hit = find_item(frame, tpl, name)
            if hit is None:
                continue
            cx, cy, score = hit
            log(f"  ✓ 发现 [{name}] 置信度={score:.2f}，准备购买…")
            click_at(hwnd, BUY_BTN_X, cy, delay=0.55)
            time.sleep(0.5)
            click_at(hwnd, BUY_CONFIRM[0], BUY_CONFIRM[1], delay=0.9)
            bought[name] = bought.get(name, 0) + 1
            already_bought.add(name)
            log(f"  [{name}] 购买完成！")
            time.sleep(0.4)
    return bought

def do_refresh(hwnd):
    click_at(hwnd, REFRESH_BTN[0], REFRESH_BTN[1], delay=0.6)
    time.sleep(0.5)
    click_at(hwnd, REFRESH_CONFIRM[0], REFRESH_CONFIRM[1], delay=1.1)

def save_debug_capture(hwnd):
    try:
        frame = capture_window(hwnd)
        path = os.path.join(BASE_DIR, "debug_capture.png")
        cv2.imwrite(path, frame)
        log(f"调试截图: {path}  {frame.shape[1]}×{frame.shape[0]}")
    except Exception as e:
        log(f"[警告] 调试截图失败: {e}")

# ── Main ─────────────────────────────────────────────────
def main():
    print()
    print("╔══════════════════════════════════════════════════╗")
    print("║     第七史诗 · 秘密商店 自动购买脚本              ║")
    print("║     目标: 神秘奖牌 / 誓约书签                    ║")
    print(f"║     最大 {MAX_ROUNDS} 轮  连续 {EMPTY_THRESH} 次无购买休息 {REST_SECS}s       ║")
    print("║     Ctrl+C 或鼠标移到屏幕左上角可随时中止         ║")
    print("╚══════════════════════════════════════════════════╝")
    print()

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            _u32.SetProcessDPIAware()
        except Exception:
            pass

    templates = load_templates()
    print()

    hwnd = find_window()
    if not hwnd:
        log(f"[错误] 未找到窗口「{WINDOW_TITLE}」，请先启动游戏。")
        sys.exit(1)

    left, top, w, h = get_client_rect(hwnd)
    log(f"已找到游戏窗口  客户区 {w}×{h}  屏幕位置 ({left}, {top})")
    save_debug_capture(hwnd)
    print()

    log("5 秒后开始，请切换到游戏秘密商店界面…")
    for i in range(5, 0, -1):
        log(f"  {i}…")
        time.sleep(1)
    print()

    round_num    = 0
    total_bought = 0
    empty_count  = 0

    try:
        while round_num < MAX_ROUNDS:
            round_num += 1
            log(f"─── 第 {round_num:>4}/{MAX_ROUNDS} 轮 │ "
                f"累计购买 {total_bought} 件 │ "
                f"连续空刷 {empty_count}/{EMPTY_THRESH} ───")

            hwnd = find_window()
            if not hwnd:
                log("[警告] 游戏窗口丢失，5 秒后重试…")
                time.sleep(5)
                continue

            bought = sum(scan_and_buy(hwnd, templates).values())

            if bought > 0:
                total_bought += bought
                empty_count   = 0
                log(f"本轮购买 {bought} 件，累计 {total_bought} 件")
            else:
                empty_count += 1
                log(f"未发现目标商品（连续空刷 {empty_count}/{EMPTY_THRESH}）")

            log("刷新商店…")
            do_refresh(hwnd)

            if empty_count >= EMPTY_THRESH:
                log(f"连续 {empty_count} 次未购买 → 休息 {REST_SECS} 秒")
                end_time = time.time() + REST_SECS
                while time.time() < end_time:
                    secs_left = int(end_time - time.time())
                    log(f"  休息中… 剩余 {secs_left} 秒")
                    time.sleep(min(10, secs_left + 0.1))
                empty_count = 0
                log("休息结束，继续运行！")

            time.sleep(0.3)

    except KeyboardInterrupt:
        print()
        log("脚本被用户中断（Ctrl+C）")

    print()
    log(f"脚本结束 │ 共运行 {round_num} 轮 │ 共购买 {total_bought} 件")


if __name__ == "__main__":
    main()
