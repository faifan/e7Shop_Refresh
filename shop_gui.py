#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
第七史诗秘密商店自动购买 — 图形界面
"""

import os
import sys
import time
import queue
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext

sys.path.insert(0, r"D:\e7jaoben")
import shop_bot as sb


class ShopBotGUI:
    def __init__(self, root: tk.Tk):
        self.root       = root
        self.msg_queue  = queue.Queue()
        self.stop_event = threading.Event()
        self.bot_thread = None

        root.title("第七史诗 · 秘密商店自动购买")
        root.resizable(True, True)
        root.minsize(660, 560)

        self._build_ui()
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._poll()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = self.root

        # 标题
        tk.Label(root, text="第七史诗 · 秘密商店自动购买",
                 font=("Microsoft YaHei", 13, "bold")).pack(pady=(10, 4))

        # 参数
        pf = ttk.LabelFrame(root, text="参数设置")
        pf.pack(fill="x", padx=12, pady=4)

        params = [
            ("刷新上限",      "var_rounds", "9999"),
            ("空刷上限",      "var_empty",  "21"),
            ("休息时间 (秒)", "var_rest",   "60"),
        ]
        for col, (label, attr, default) in enumerate(params):
            tk.Label(pf, text=label, font=("Microsoft YaHei", 9)).grid(
                row=0, column=col * 2, sticky="e", padx=(14, 3), pady=8)
            var = tk.StringVar(value=default)
            setattr(self, attr, var)
            ttk.Entry(pf, textvariable=var, width=9, justify="center").grid(
                row=0, column=col * 2 + 1, sticky="w", padx=(0, 10))

        # 按钮
        bf = tk.Frame(root)
        bf.pack(pady=6)
        self.btn_start = ttk.Button(bf, text="▶  开始", width=13, command=self._start)
        self.btn_start.pack(side="left", padx=14)
        self.btn_stop = ttk.Button(bf, text="■  停止", width=13, command=self._stop,
                                   state="disabled")
        self.btn_stop.pack(side="left", padx=14)

        # 统计
        sf = ttk.LabelFrame(root, text="统计")
        sf.pack(fill="x", padx=12, pady=4)

        font_stat = ("Microsoft YaHei", 10, "bold")
        self.lbl_rounds   = tk.Label(sf, text="总刷新:  0",  width=16, font=font_stat, anchor="w")
        self.lbl_medal    = tk.Label(sf, text="神秘奖牌:  0", width=16, font=font_stat, anchor="w")
        self.lbl_bookmark = tk.Label(sf, text="誓约书签:  0", width=16, font=font_stat, anchor="w")
        self.lbl_rounds.grid(  row=0, column=0, padx=18, pady=6, sticky="w")
        self.lbl_medal.grid(   row=0, column=1, padx=18, sticky="w")
        self.lbl_bookmark.grid(row=0, column=2, padx=18, sticky="w")

        # 日志
        lf = ttk.LabelFrame(root, text="运行日志")
        lf.pack(fill="both", expand=True, padx=12, pady=(4, 10))

        self.log_box = scrolledtext.ScrolledText(
            lf, state="disabled", height=20,
            font=("Consolas", 9), wrap="word",
            bg="#1e1e1e", fg="#d4d4d4", insertbackground="white")
        self.log_box.pack(fill="both", expand=True, padx=4, pady=4)

    # ── 控制 ──────────────────────────────────────────────────────────────────

    def _start(self):
        try:
            max_rounds   = int(self.var_rounds.get())
            empty_thresh = int(self.var_empty.get())
            rest_secs    = int(self.var_rest.get())
            assert max_rounds > 0 and empty_thresh > 0 and rest_secs > 0
        except Exception:
            self._append_log("⚠ 参数输入有误（须为正整数）")
            return

        self.stop_event.clear()
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")
        self._reset_stats()

        self.bot_thread = threading.Thread(
            target=self._bot_loop,
            args=(max_rounds, empty_thresh, rest_secs),
            daemon=True,
        )
        self.bot_thread.start()

    def _stop(self):
        self.stop_event.set()
        self.btn_stop.config(state="disabled")

    def _on_close(self):
        self.stop_event.set()
        self.root.destroy()

    def _reset_stats(self):
        self.lbl_rounds.config(  text="总刷新:  0")
        self.lbl_medal.config(   text="神秘奖牌:  0")
        self.lbl_bookmark.config(text="誓约书签:  0")

    # ── 消息队列 ──────────────────────────────────────────────────────────────

    def _poll(self):
        try:
            while True:
                msg = self.msg_queue.get_nowait()
                kind = msg[0]
                if kind == "log":
                    self._append_log(msg[1])
                elif kind == "stats":
                    _, rounds, medal, bookmark = msg
                    self.lbl_rounds.config(  text=f"总刷新:  {rounds}")
                    self.lbl_medal.config(   text=f"神秘奖牌:  {medal}")
                    self.lbl_bookmark.config(text=f"誓约书签:  {bookmark}")
                elif kind == "done":
                    self.btn_start.config(state="normal")
                    self.btn_stop.config(state="disabled")
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def _append_log(self, line: str):
        self.log_box.config(state="normal")
        self.log_box.insert("end", line + "\n")
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    # ── Bot 主循环（子线程）──────────────────────────────────────────────────

    def _bot_loop(self, max_rounds: int, empty_thresh: int, rest_secs: int):
        import ctypes

        # 把 shop_bot 的日志重定向到 GUI
        sb._gui_log = lambda line: self.msg_queue.put(("log", line))

        def log(msg: str):
            sb.log(msg)

        se = self.stop_event

        try:
            # DPI
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                try:
                    sb._u32.SetProcessDPIAware()
                except Exception:
                    pass

            # 加载模板
            templates = {}
            for name, path in sb.TEMPLATE_FILES.items():
                if not os.path.exists(path):
                    log(f"[错误] 模板缺失: {path}")
                    return
                img = sb.read_image(path)
                if img is None:
                    log(f"[错误] 无法读取: {path}")
                    return
                templates[name] = img
                log(f"模板已加载: [{name}]  {img.shape[1]}×{img.shape[0]}")

            # 找游戏窗口
            hwnd = sb.find_window()
            if not hwnd:
                log(f"[错误] 未找到窗口「{sb.WINDOW_TITLE}」，请先启动游戏")
                return

            _, _, w, h = sb.get_client_rect(hwnd)
            log(f"已找到游戏窗口  客户区 {w}×{h}")

            # 倒计时
            log("5 秒后开始，请切换到游戏秘密商店界面…")
            for i in range(5, 0, -1):
                if se.is_set():
                    log("已取消")
                    return
                log(f"  {i}…")
                time.sleep(1)

            round_num      = 0
            total_medal    = 0
            total_bookmark = 0
            total_bought   = 0
            empty_count    = 0

            while round_num < max_rounds and not se.is_set():
                round_num += 1
                log(f"─── 第 {round_num:>4}/{max_rounds} 轮 │ "
                    f"累计 {total_bought} 件 │ "
                    f"连续空刷 {empty_count}/{empty_thresh} ───")

                hwnd = sb.find_window()
                if not hwnd:
                    log("[警告] 游戏窗口丢失，5 秒后重试…")
                    for _ in range(5):
                        if se.is_set():
                            break
                        time.sleep(1)
                    continue

                bought_dict = sb.scan_and_buy(hwnd, templates)
                m  = bought_dict.get("medal",    0)
                bk = bought_dict.get("bookmark", 0)
                bought = m + bk

                if bought > 0:
                    total_medal    += m
                    total_bookmark += bk
                    total_bought   += bought
                    empty_count     = 0
                    log(f"本轮购买 {bought} 件"
                        + (f"（奖牌×{m}）" if m  else "")
                        + (f"（书签×{bk}）" if bk else "")
                        + f"，累计 {total_bought} 件")
                else:
                    empty_count += 1
                    log(f"未发现目标商品（连续空刷 {empty_count}/{empty_thresh}）")

                self.msg_queue.put(("stats", round_num, total_medal, total_bookmark))

                if se.is_set():
                    break

                log("刷新商店…")
                sb.do_refresh(hwnd)

                if empty_count >= empty_thresh:
                    log(f"连续 {empty_count} 次未购买 → 休息 {rest_secs} 秒")
                    end_time = time.time() + rest_secs
                    while time.time() < end_time and not se.is_set():
                        secs_left = int(end_time - time.time())
                        log(f"  休息中… 剩余 {secs_left} 秒")
                        time.sleep(min(10, secs_left + 0.1))
                    empty_count = 0
                    if not se.is_set():
                        log("休息结束，继续运行！")

                if not se.is_set():
                    time.sleep(0.3)

        except Exception as e:
            log(f"[异常] {e}")

        finally:
            log(f"脚本结束 │ 共运行 {round_num} 轮 │ "
                f"神秘奖牌 {total_medal} 件 │ 誓约书签 {total_bookmark} 件")
            self.msg_queue.put(("stats", round_num, total_medal, total_bookmark))
            self.msg_queue.put(("done",))
            sb._gui_log = None   # 恢复 shop_bot 命令行模式


# ── 入口 ──────────────────────────────────────────────────────────────────────

def main():
    root = tk.Tk()
    ShopBotGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
