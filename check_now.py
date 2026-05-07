#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只截图+识别，不点任何按钮，生成 check_medal.png / check_bookmark.png 供调试"""
import ctypes
import ctypes.wintypes as wt
import time
import os
import numpy as np
import cv2
from PIL import ImageGrab

BASE_DIR     = r"D:\e7jaoben"
IMG_DIR      = os.path.join(BASE_DIR, "img")
WINDOW_TITLE = "第七史诗"

ICON_X1      = 779
ICON_X2      = 989
ICON_Y1      = 150
ICON_Y2      = 1000
MATCH_THRESH = 0.85

_u32 = ctypes.windll.user32

class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def find_window():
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


def capture_window(hwnd):
    pt = POINT(0, 0)
    _u32.ClientToScreen(hwnd, ctypes.byref(pt))
    rc = RECT()
    _u32.GetClientRect(hwnd, ctypes.byref(rc))
    pil = ImageGrab.grab(bbox=(pt.x, pt.y, pt.x + rc.right, pt.y + rc.bottom))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def read_image(path):
    with open(path, 'rb') as f:
        return cv2.imdecode(np.frombuffer(f.read(), dtype=np.uint8), cv2.IMREAD_COLOR)


def activate_window(hwnd):
    _u32.ShowWindow(hwnd, 9)
    _u32.keybd_event(0x12, 0, 0, 0)
    _u32.SetForegroundWindow(hwnd)
    _u32.keybd_event(0x12, 0, 0x0002, 0)
    time.sleep(0.6)


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

    hwnd = find_window()
    if not hwnd:
        print("未找到游戏窗口")
        return

    activate_window(hwnd)
    frame = capture_window(hwnd)
    print(f"截图尺寸: {frame.shape[1]}x{frame.shape[0]}")

    templates = [
        ("神秘奖牌", "medal",    os.path.join(IMG_DIR, "神秘奖牌.png")),
        ("誓约书签", "bookmark", os.path.join(IMG_DIR, "誓约书签.png")),
    ]

    for name, key, path in templates:
        tpl      = read_image(path)
        roi      = frame[ICON_Y1:ICON_Y2, ICON_X1:ICON_X2]
        gray_img = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        gray_tpl = cv2.cvtColor(tpl, cv2.COLOR_BGR2GRAY)
        res = cv2.matchTemplate(gray_img, gray_tpl, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        th, tw = gray_tpl.shape[:2]

        dbg = frame.copy()
        ox = ICON_X1 + max_loc[0]
        oy = ICON_Y1 + max_loc[1]
        color = (0, 220, 0) if max_val >= MATCH_THRESH else (0, 0, 255)
        cv2.rectangle(dbg, (ox, oy), (ox + tw, oy + th), color, 3)
        cv2.rectangle(dbg, (ICON_X1, ICON_Y1), (ICON_X2, ICON_Y2), (0, 255, 255), 2)
        cv2.putText(dbg, f"{name} {max_val:.2f}", (ox, max(oy - 6, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)

        status    = "FOUND" if max_val >= MATCH_THRESH else "MISS"
        save_path = os.path.join(BASE_DIR, f"check_{key}.png")
        cv2.imwrite(save_path, dbg)
        print(f"[{name}] {status}  置信度={max_val:.3f}  保存: {save_path}")


if __name__ == "__main__":
    main()
