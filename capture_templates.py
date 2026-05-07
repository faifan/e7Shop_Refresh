#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模板采集工具
运行后截取游戏画面，你点击想要识别的商品名称区域，
脚本自动裁剪保存为模板文件供 shop_bot.py 使用。

使用方法：
  1. 确保游戏秘密商店里有 神秘奖牌 或 誓约书签 在列表中
  2. 运行本脚本
  3. 在弹出窗口里点击商品名称（推荐点文字中心）
  4. 脚本会提示你输入商品名（1=神秘奖牌  2=誓约书签）
  5. 所有模板保存完毕后按 Q 退出
"""

import ctypes
import ctypes.wintypes as wt
import time
import os
import numpy as np
import cv2
from PIL import ImageGrab

WINDOW_TITLE  = "第七史诗"
BASE_DIR      = r"D:\e7jaoben"
TEMPLATE_DIR  = os.path.join(BASE_DIR, "templates")

CROP_HALF_W = 160
CROP_HALF_H = 35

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


def get_window_rect(hwnd):
    rc = RECT()
    _u32.GetWindowRect(hwnd, ctypes.byref(rc))
    left = rc.left
    top  = rc.top
    w    = rc.right  - rc.left
    h    = rc.bottom - rc.top
    return left, top, w, h


def get_client_rect(hwnd):
    pt = POINT(0, 0)
    _u32.ClientToScreen(hwnd, ctypes.byref(pt))
    rc = RECT()
    _u32.GetClientRect(hwnd, ctypes.byref(rc))
    return pt.x, pt.y, rc.right, rc.bottom


def activate_window(hwnd):
    _u32.ShowWindow(hwnd, 9)
    _u32.keybd_event(0x12, 0, 0, 0)
    _u32.SetForegroundWindow(hwnd)
    _u32.keybd_event(0x12, 0, 0x0002, 0)
    time.sleep(0.8)


def capture_client(hwnd):
    left, top, w, h = get_client_rect(hwnd)
    pil = ImageGrab.grab(bbox=(left, top, left + w, top + h))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR), w, h


# ── 状态 ──
click_queue  = []
display_img  = [None]

NAME_MAP = {
    "1": ("medal.png",    "神秘奖牌"),
    "2": ("bookmark.png", "誓约书签"),
}


def mouse_cb(event, x, y, flags, param):
    dw, dh, aw, ah = param
    if event == cv2.EVENT_LBUTTONDOWN:
        ax = int(x * aw / dw)
        ay = int(y * ah / dh)
        click_queue.append((x, y, ax, ay))
        cv2.circle(display_img[0], (x, y), 10, (0, 255, 0), 2)
        cv2.putText(display_img[0], f"#{len(click_queue)}", (x + 12, y - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

    os.makedirs(TEMPLATE_DIR, exist_ok=True)

    hwnd = find_window()
    if not hwnd:
        print(f"未找到窗口「{WINDOW_TITLE}」，请先启动游戏！")
        return

    print("正在激活游戏窗口并截图…")
    activate_window(hwnd)
    screenshot, aw, ah = capture_client(hwnd)
    print(f"截图尺寸：{aw}x{ah}")

    MAX_DISPLAY_W = 1400
    if aw > MAX_DISPLAY_W:
        scale = MAX_DISPLAY_W / aw
        dw    = MAX_DISPLAY_W
        dh    = int(ah * scale)
    else:
        dw, dh = aw, ah

    disp_img      = cv2.resize(screenshot.copy(), (dw, dh))
    display_img[0] = disp_img

    print()
    print("=" * 60)
    print("在弹出窗口里，点击你想识别的商品名称文字中心")
    print("点完后按 Q，然后根据提示输入这是哪个道具")
    print("=" * 60)

    win_name = "Template Capture - click item name, press Q when done"
    cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(win_name, dw, dh)
    cv2.setMouseCallback(win_name, mouse_cb, (dw, dh, aw, ah))

    while True:
        cv2.imshow(win_name, display_img[0])
        key = cv2.waitKey(50) & 0xFF
        if key in (ord('q'), ord('Q'), 27):
            break

    cv2.destroyAllWindows()

    if not click_queue:
        print("没有点击记录，退出。")
        return

    print()
    print("=" * 60)
    for i, (dx, dy, ax, ay) in enumerate(click_queue, 1):
        print(f"点击 #{i}  客户区坐标 ({ax}, {ay})")
        print(f"  请输入道具编号（1=神秘奖牌  2=誓约书签  s=跳过）：", end="")
        choice = input().strip()
        if choice not in NAME_MAP:
            print("  已跳过")
            continue

        fname, item_name = NAME_MAP[choice]

        x1 = max(0, ax - CROP_HALF_W)
        x2 = min(aw, ax + CROP_HALF_W)
        y1 = max(0, ay - CROP_HALF_H)
        y2 = min(ah, ay + CROP_HALF_H)
        tpl_img = screenshot[y1:y2, x1:x2]

        save_path = os.path.join(TEMPLATE_DIR, fname)
        cv2.imwrite(save_path, tpl_img)
        print(f"  已保存模板 [{item_name}] → {save_path}"
              f"  尺寸 {tpl_img.shape[1]}x{tpl_img.shape[0]}")

    print("=" * 60)
    print("模板采集完成！直接运行 shop_bot.py 即可。")


if __name__ == "__main__":
    main()
