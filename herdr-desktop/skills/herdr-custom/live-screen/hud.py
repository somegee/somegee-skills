"""끌어 옮길 수 있는 작은 상태 막대. 쓸 때만 보이고, 캡처에는 안 찍힌다."""
from __future__ import annotations

import ctypes
import json
import queue
import time
import tkinter as tk
from pathlib import Path

WDA_EXCLUDEFROMCAPTURE = 0x11
GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
HWND_TOPMOST = -1
SWP_NOSIZE, SWP_NOACTIVATE, SWP_SHOWWINDOW = 0x0001, 0x0010, 0x0040
SHOW_AFTER_CALL_S = 4.0          # 도구 호출 뒤 이만큼 보이기
POS_FILE = Path(__file__).with_name("hud_pos.json")
BG, FG, ACCENT = "#1f2430", "#e6e6e6", "#ff6b6b"


class Hud:
    def __init__(self, on_stop) -> None:
        self.on_stop = on_stop
        self.q: queue.Queue = queue.Queue()
        prev_fg = ctypes.windll.user32.GetForegroundWindow()
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.overrideredirect(True)
        self.root.title("")            # 창 목록·변화 알림에 '새 창: tk'로 안 잡히게
        self.root.attributes("-alpha", 0.92)
        self.root.configure(bg=BG)
        frame = tk.Frame(self.root, bg=BG, padx=10, pady=5)
        frame.pack()
        self.dot = tk.Label(frame, text="●", fg=ACCENT, bg=BG, font=("Segoe UI", 10))
        self.dot.pack(side="left")
        self.label = tk.Label(frame, text="Claude 화면 보는 중", fg=FG, bg=BG, font=("맑은 고딕", 10))
        self.label.pack(side="left", padx=(6, 10))
        stop = tk.Label(frame, text="■ 멈춤", fg=BG, bg=ACCENT, font=("맑은 고딕", 9, "bold"), padx=8, pady=1, cursor="hand2")
        stop.pack(side="left")
        stop.bind("<Button-1>", lambda _e: self.on_stop())
        for w in (self.root, frame, self.dot, self.label):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
            w.bind("<ButtonRelease-1>", self._drag_end)
        self._drag = (0, 0)
        self.watching = False
        self.flash_until = 0.0
        self.say_until = 0.0
        self.visible = False
        self.hwnd = 0
        self.root.update_idletasks()
        self._prepare_window()
        self._restore_focus(prev_fg)
        self.root.after(100, self._tick)
        self.root.after(300, lambda: self._restore_focus(prev_fg))

    def _restore_focus(self, prev: int) -> None:
        """tk가 처음 만들어질 때 숨은 창이 포커스를 가져가면 원래 창에 돌려준다."""
        u = ctypes.windll.user32
        fg = u.GetForegroundWindow()
        if prev and fg and fg != prev and fg in (self.hwnd, self.root.winfo_id()):
            u.SetForegroundWindow(prev)

    # --- 다른 스레드에서 부르는 것 (큐로만 전달) ---
    def set_watching(self, on: bool) -> None:
        self.q.put(("watch", on))

    def flash(self, text: str) -> None:
        self.q.put(("flash", text))

    def say(self, text: str, secs: float) -> None:
        self.q.put(("say", (text, secs)))

    def quit(self) -> None:
        self.q.put(("quit", None))

    # --- tk 스레드 ---
    def _tick(self) -> None:
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "watch":
                    self.watching = val
                    self.label.config(text="Claude 화면 보는 중" if val else "Claude 화면 확인")
                elif kind == "flash":
                    self.flash_until = time.time() + SHOW_AFTER_CALL_S
                    if not self.watching:
                        self.label.config(text=val)
                elif kind == "say":
                    text, secs = val
                    self.label.config(text=text)
                    self.say_until = time.time() + secs
                    self.flash_until = max(self.flash_until, self.say_until)
                elif kind == "quit":
                    self.root.destroy()
                    return
        except queue.Empty:
            pass
        if self.say_until and time.time() >= self.say_until:
            self.say_until = 0.0
            self.label.config(text="Claude 화면 보는 중" if self.watching else "Claude 화면 확인")
        want = self.watching or time.time() < self.flash_until
        if want and not self.visible:
            self._show()
        elif not want and self.visible:
            self.root.withdraw()
            self.visible = False
        if self.visible:  # 깜빡이는 점
            self.dot.config(fg=ACCENT if int(time.time() * 2) % 2 else BG)
        self.root.after(250, self._tick)

    def _show(self) -> None:
        self.root.update_idletasks()
        x, y = self._load_pos()
        self.root.geometry(f"+{x}+{y}")
        u = ctypes.windll.user32
        prev = u.GetForegroundWindow()
        self.root.deiconify()          # tk 쪽 '숨김' 상태를 풀어야 실제로 보인다
        # 포커스를 뺏지 않고 맨 위에 보이기
        flags = SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW
        u.SetWindowPos(self.hwnd, HWND_TOPMOST, x, y, 0, 0, flags)
        if prev and u.GetForegroundWindow() in (self.hwnd, self.root.winfo_id()):
            u.SetForegroundWindow(prev)  # 혹시 뺏었으면 돌려준다
        self.visible = True

    def _prepare_window(self) -> None:
        u = ctypes.windll.user32
        self.hwnd = u.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        ex = u.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        ex = (ex | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        u.SetWindowLongW(self.hwnd, GWL_EXSTYLE, ex)
        u.SetWindowDisplayAffinity(self.hwnd, WDA_EXCLUDEFROMCAPTURE)

    def _load_pos(self) -> tuple[int, int]:
        try:
            p = json.loads(POS_FILE.read_text(encoding="utf-8"))
            return int(p["x"]), int(p["y"])
        except Exception:
            # 기본: 주 모니터 위 가운데
            w = self.root.winfo_reqwidth()
            sw = ctypes.windll.user32.GetSystemMetrics(0)
            return max(0, (sw - w) // 2), 8

    def _drag_start(self, e: tk.Event) -> None:
        self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def _drag_move(self, e: tk.Event) -> None:
        self.root.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    def _drag_end(self, _e: tk.Event) -> None:
        POS_FILE.write_text(json.dumps({"x": self.root.winfo_x(), "y": self.root.winfo_y()}), encoding="utf-8")

    def run(self) -> None:
        self.root.mainloop()
