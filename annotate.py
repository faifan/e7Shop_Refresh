#!/usr/bin/env python3
"""
在 img/1.png（滚动前）和 img/2.png（滚动后）画出：
  - 黄色横条：每行物品图标的实测位置
  - 蓝色竖条：购买按钮检测区域
  - 绿色竖条：图标搜索列范围
"""
import numpy as np
import cv2
import os

BASE_DIR = r"D:\e7jaoben"
IMG_DIR  = os.path.join(BASE_DIR, "img")

WIN_BORDER_X = 21
WIN_BORDER_Y = 35

# 实测行中心Y（窗口坐标）
ROW_Y_PRE_SCROLL  = [244, 468, 677, 903]   # 对应客户区 209/433/642/868
ROW_Y_POST_SCROLL = [354, 573, 786, 1009]  # 对应客户区 319/538/751/974

ROW_HALF_HEIGHT = 40

# 图标搜索列（客户区X → 窗口X加偏移）
ICON_X_CENTER = 900   # 窗口坐标，实测~900
ICON_X1       = 800
ICON_X2       = 1010

# 购买按钮检测列（客户区X+边框）
BTN_X1 = WIN_BORDER_X + 1655
BTN_X2 = WIN_BORDER_X + 1760


def read_image(path):
    with open(path, 'rb') as f:
        data = np.frombuffer(f.read(), dtype=np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def annotate(img_name, row_y_list):
    orig = cv2.imread(os.path.join(IMG_DIR, img_name))
    if orig is None:
        print(f"读取失败: {img_name}")
        return
    img_h, img_w = orig.shape[:2]
    out_img = orig.copy()

    # 绿色：图标搜索列
    cv2.rectangle(out_img, (ICON_X1, 0), (ICON_X2, img_h), (0, 200, 0), 2)
    cv2.putText(out_img, "Icon", (ICON_X1 + 2, 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 200, 0), 1)

    # 蓝色：购买按钮检测列
    cv2.rectangle(out_img, (BTN_X1, 0), (BTN_X2, img_h), (255, 140, 0), 2)
    cv2.putText(out_img, "BuyBtn", (BTN_X1 + 2, 45),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 140, 0), 1)

    # 黄色横条：每行物品位置
    for i, wy in enumerate(row_y_list, 1):
        y1 = max(0, wy - ROW_HALF_HEIGHT)
        y2 = min(img_h, wy + ROW_HALF_HEIGHT)
        cv2.rectangle(out_img, (0, y1), (img_w, y2), (0, 220, 220), 2)
        cv2.line(out_img, (0, wy), (img_w, wy), (0, 255, 255), 1)
        cv2.putText(out_img, f"Row{i} y={wy}", (5, y1 + 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 220), 2)

    # 用模板在图标列内匹配
    for name, fname in [("MystMedal", "神秘奖牌.png"), ("CovBkmk", "誓约书签.png")]:
        path = os.path.join(IMG_DIR, fname)
        if not os.path.exists(path):
            continue
        tpl      = read_image(path)
        roi      = orig[WIN_BORDER_Y:, ICON_X1:ICON_X2]
        gray_img = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        gray_tpl = cv2.cvtColor(tpl, cv2.COLOR_BGR2GRAY)
        res = cv2.matchTemplate(gray_img, gray_tpl, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        th, tw = gray_tpl.shape[:2]
        ox = ICON_X1 + max_loc[0]
        oy = WIN_BORDER_Y + max_loc[1]
        color = (0, 255, 0) if max_val >= 0.82 else (0, 0, 255)
        cv2.rectangle(out_img, (ox, oy), (ox + tw, oy + th), color, 3)
        cv2.putText(out_img, f"{name} {max_val:.2f}", (ox, max(oy - 6, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2)
        print(f"  {img_name} [{name}]: score={max_val:.3f}  pos=({ox},{oy})"
              f"  {'FOUND' if max_val >= 0.82 else 'no'}")

    save_path = os.path.join(BASE_DIR, f"annotated_{img_name}")
    cv2.imwrite(save_path, out_img)
    print(f"保存: {save_path}\n")


def main():
    annotate("1.png", ROW_Y_PRE_SCROLL)
    annotate("2.png", ROW_Y_POST_SCROLL)


if __name__ == "__main__":
    main()
