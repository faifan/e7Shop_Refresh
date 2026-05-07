#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
坐标诊断工具
运行后会截取游戏画面，把所有关键坐标画上去保存为 debug_annotated.png
打开图片看圆圈/矩形是否落在正确位置，然后告诉我哪里偏了
"""

import ctypes
import ctypes.wintypes as wt
import time
import numpy as np
import cv2
from PIL import ImageGrab

WINDOW_TITLE = "第七史诗"
BASE_DIR     = r"D:\e7jaoben"

REF_W = 1920
REF_H = 1080

COORD_MAP = {
    "立即更新按钮": (128,  633),
    "弹窗确认按钮": (1150, 528),
    "上滑起点":     (815,  620),
    "上滑终点":     (815,  415),
}

BUY_BTN_REGION = (940, 0, 1012, REF_H)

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
    time.sleep(0.6)


def capture_window(hwnd):
    left, top, w, h = get_client_rect(hwnd)
    pil = ImageGrab.grab(bbox=(left, top, left + w, top + h))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def ref_to_img(rx, ry, img_w, img_h):
    """把 REF_W×REF_H 参考坐标换算到实际截图坐标"""
    return int(rx * img_w / REF_W), int(ry * img_h / REF_H)


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

    hwnd = find_window()
    if not hwnd:
        print(f"未找到窗口「{WINDOW_TITLE}」，请先启动游戏")
        return

    left, top, w, h = get_client_rect(hwnd)
    print(f"窗口客户区: {w}×{h}，屏幕位置 ({left}, {top})")
    print("正在激活游戏窗口…")
    activate_window(hwnd)

    frame = capture_window(hwnd)
    img_h, img_w = frame.shape[:2]
    out_img = frame.copy()

    # 画出各个点击坐标（红色圆圈 + 标签）
    for name, (rx, ry) in COORD_MAP.items():
        x, y = ref_to_img(rx, ry, img_w, img_h)
        cv2.circle(out_img, (x, y), 18, (0, 0, 255), 3)
        cv2.putText(out_img, name, (x + 22, y + 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        print(f"  {name}: 参考({rx},{ry}) → 截图({x},{y})")

    # 画出购买按钮检测列（蓝色竖条）
    bx1 = int(940 * img_w / REF_W)
    bx2 = int(1012 * img_w / REF_W)
    cv2.rectangle(out_img, (bx1, 0), (bx2, img_h), (255, 100, 0), 2)
    cv2.putText(out_img, "购买按钮检测列", (bx1, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 100, 0), 2)
    print(f"  购买按钮检测列: X {bx1}~{bx2} (参考 940~1012)")

    # 分析购买按钮颜色（取第1行中间区域做样本）
    sample_y_list = [178, 278, 378, 478]
    print("\n购买按钮区域颜色分析（绿色像素比例）：")
    for ref_y in sample_y_list:
        ay = int(ref_y * img_h / REF_H)
        y1 = max(0, ay - 22)
        y2 = min(img_h, ay + 22)
        roi = frame[y1:y2, bx1:bx2]
        if roi.size == 0:
            continue
        hsv      = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        green_lo = np.array([40,  50,  80], dtype=np.uint8)
        green_hi = np.array([90, 255, 255], dtype=np.uint8)
        mask     = cv2.inRange(hsv, green_lo, green_hi)
        ratio    = np.count_nonzero(mask) / mask.size

        center_bgr = roi[roi.shape[0] // 2, roi.shape[1] // 2].tolist()
        center_hsv = cv2.cvtColor(
            np.array([[center_bgr]], dtype=np.uint8),
            cv2.COLOR_BGR2HSV)[0][0].tolist()

        print(f"  行Y={ref_y}: 绿色占比={ratio:.3f}  "
              f"中心BGR={center_bgr}  HSV={center_hsv}  "
              f"{'✓可购买' if ratio > 0.12 else '✗不可购买'}")

        color = (0, 200, 0) if ratio > 0.12 else (0, 100, 200)
        cv2.rectangle(out_img, (bx1, y1), (bx2, y2), color, 2)
        cv2.putText(out_img, f"{ratio:.2f}", (bx1, y1 - 3),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

    save_path = fr"{BASE_DIR}\debug_annotated.png"
    cv2.imwrite(save_path, out_img)
    print(f"\n标注图已保存: {save_path}")
    print("请打开图片，检查：")
    print("  1. 红圈「立即更新按钮」是否落在按钮上")
    print("  2. 蓝色竖条是否覆盖购买按钮区域")


if __name__ == "__main__":
    main()
