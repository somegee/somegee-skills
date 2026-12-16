"""상시 화면 캡처 + 변화 감지 + 창 추적 (Windows, mss + ctypes)."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import io
import threading
import time
from dataclasses import dataclass, field

import mss
import numpy as np
from PIL import Image

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

THUMB_W, THUMB_H = 256, 144         # 변화 감지용 축소 크기
GRID_W, GRID_H = 32, 18             # 변화 영역 칸
PIXEL_DIFF = 24                     # 이만큼 밝기가 바뀐 점을 "바뀐 점"으로 셈 (0~255)
CELL_FRAC = 0.01                    # 칸 안 바뀐 점이 이 비율을 넘으면 칸이 바뀐 것 (글자 몇 개도 잡게)
MASK_EXES = {"herdr-app.exe", "windowsterminal.exe"}   # Claude 터미널 앱: 변화 감지에서 뺌
IGNORE_TITLES = ("Cua.AgentCursorOverlay",)            # cua-driver 커서 그림판 등
REPEAT_WINDOW_S = 20                # 이 시간 안에
REPEAT_LIMIT = 1                    # 같은 자리 변화가 이만큼 있었으면 되풀이(영상 등)로 보고 알리지 않음


def _iou(a: dict, b: dict) -> float:
    ix = max(0, min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]))
    iy = max(0, min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]))
    inter = ix * iy
    union = a["w"] * a["h"] + b["w"] * b["h"] - inter
    return inter / union if union else 0.0


def _inside(a: dict, b: dict) -> float:
    """a 넓이 중 b 안에 든 비율."""
    ix = max(0, min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]))
    iy = max(0, min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]))
    return ix * iy / (a["w"] * a["h"]) if a["w"] * a["h"] else 0.0


def _iou_any(a: dict, b: dict) -> bool:
    return a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]
SETTLE_MS = 450                     # 이만큼 안 바뀌면 "멈춤"
REGION_SETTLE_MS = 250              # 영역 지정 대기는 더 짧게 (그 창만 보니까)
ACTIVITY_DECAY = 0.8                # 칸별 "최근에 얼마나 자주 바뀌었나" 점수의 감쇠 (프레임마다)
ANIMATED_SCORE = 2.0                # 이 점수를 넘은 칸은 영상·애니메이션으로 보고 무시
ACTIVE_FPS = 6                      # 지켜보는 중 캡처 속도
IDLE_KEEP_S = 60                    # 마지막 도구 호출 뒤 이만큼은 계속 캡처


def set_dpi_aware() -> None:
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass


# ---------- 창 정보 ----------
def _title(hwnd) -> str:
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _cls(hwnd) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def _rect(hwnd):
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def _exe(pid: int) -> str:
    h = kernel32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        size = wt.DWORD(520)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value.rsplit("\\", 1)[-1]
        return ""
    finally:
        kernel32.CloseHandle(h)


def window_info(hwnd) -> dict:
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    x, y, w, h = _rect(hwnd)
    return {"hwnd": int(hwnd), "title": _title(hwnd), "class": _cls(hwnd),
            "exe": _exe(pid.value), "pid": pid.value, "bounds": {"x": x, "y": y, "w": w, "h": h}}


def foreground() -> dict | None:
    h = user32.GetForegroundWindow()
    return window_info(h) if h else None


def visible_windows(skip_hwnds: set[int] | None = None) -> list[dict]:
    out: list[dict] = []
    skip = skip_hwnds or set()
    proto = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or int(hwnd) in skip:
            return True
        if user32.GetWindow(hwnd, 4):  # GW_OWNER: 붙은 창은 대화상자일 수 있어 살림
            pass
        title = _title(hwnd)
        if not title or title.startswith(IGNORE_TITLES):
            return True
        if user32.GetWindowLongW(hwnd, -20) & 0x20:   # WS_EX_TRANSPARENT: 클릭 통과 그림판
            return True
        x, y, w, h = _rect(hwnd)
        if w < 40 or h < 30:
            return True
        cloaked = ctypes.c_int(0)
        try:
            ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
        except Exception:
            pass
        if cloaked.value:
            return True
        out.append(window_info(hwnd))
        return True

    user32.EnumWindows(proto(cb), 0)
    return out


# ---------- 모니터 ----------
@dataclass
class Monitor:
    id: str
    x: int
    y: int
    w: int
    h: int
    primary: bool

    def contains(self, px: int, py: int) -> bool:
        return self.x <= px < self.x + self.w and self.y <= py < self.y + self.h

    def as_dict(self) -> dict:
        return {"id": self.id, "x": self.x, "y": self.y, "w": self.w, "h": self.h, "primary": self.primary}


class _MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT),
                ("dwFlags", wt.DWORD), ("szDevice", wt.WCHAR * 32)]


def list_monitors() -> list[Monitor]:
    """Windows 장치 이름(DISPLAYn) 그대로 쓴다 - 디스플레이 설정 번호와 맞추기 위해."""
    mons: list[Monitor] = []
    proto = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HMONITOR, wt.HDC, ctypes.POINTER(wt.RECT), wt.LPARAM)

    def cb(hmon, _hdc, _rc, _lp):
        info = _MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(_MONITORINFOEXW)
        user32.GetMonitorInfoW(hmon, ctypes.byref(info))
        r = info.rcMonitor
        name = info.szDevice.rsplit(chr(92), 1)[-1]  # \\.\DISPLAY2 -> DISPLAY2
        mons.append(Monitor(name, r.left, r.top, r.right - r.left, r.bottom - r.top, bool(info.dwFlags & 1)))
        return True

    user32.EnumDisplayMonitors(None, None, proto(cb), 0)
    return sorted(mons, key=lambda m: m.id)


# ---------- 프레임 ----------
@dataclass
class Frame:
    monitor: Monitor
    ts: float
    rgb: np.ndarray            # (h, w, 3) uint8

    def to_jpeg(self, max_w: int, region: dict | None = None, quality: int = 80) -> tuple[bytes, dict]:
        img = Image.fromarray(self.rgb)
        ox, oy = 0, 0
        if region:
            ox, oy = int(region["x"]), int(region["y"])
            img = img.crop((ox, oy, ox + int(region["w"]), oy + int(region["h"])))
        scale = min(1.0, max_w / img.width)
        if scale < 1.0:
            img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=quality)
        mapping = {"image_px_to_screen": f"screen_x = {self.monitor.x + ox} + img_x / {scale:.4f}, "
                                         f"screen_y = {self.monitor.y + oy} + img_y / {scale:.4f}",
                   "scale": round(scale, 4), "origin": [self.monitor.x + ox, self.monitor.y + oy],
                   "image_size": [img.width, img.height]}
        return buf.getvalue(), mapping


@dataclass
class MonState:
    thumb: np.ndarray | None = None
    activity: np.ndarray | None = None                  # 칸별 바뀜 빈도 점수
    last_change: float = 0.0
    pending_cells: set = field(default_factory=set)
    settled_seq: int = 0


class Watcher:
    """백그라운드 스레드에서 화면을 계속 캡처하고 변화를 알린다."""

    def __init__(self, on_event):
        self.on_event = on_event            # (kind, text, meta) -> None
        self.lock = threading.Lock()
        self.cond = threading.Condition(self.lock)
        self.frames: dict[str, Frame] = {}
        self.monitors: list[Monitor] = []
        self.states: dict[str, MonState] = {}
        self.watching = False
        self.last_touch = 0.0
        self.change_seq = 0
        self.skip_hwnds: set[int] = set()
        self._fg_key = None
        self._win_keys: dict[int, str] = {}
        self._stop = False
        self.cycle_ms = 0.0
        self.ready = threading.Event()
        self.mask_pids: set[int] = set()      # 이 프로세스들의 창은 변화 감지에서 뺀다(Claude가 도는 터미널)
        self._mask_rects: list[tuple[int, int, int, int]] = []
        self._recent_boxes: dict[str, list] = {}

    # --- 바깥에서 부르는 것 ---
    def touch(self):
        with self.cond:
            self.last_touch = time.time()
            self.cond.notify_all()

    def set_watching(self, on: bool):
        with self.cond:
            self.watching = on
            self.last_touch = time.time()
            if on:
                self._fg_key = None
                self._win_keys = {w["hwnd"]: w["title"] for w in visible_windows(self.skip_hwnds)}
            self.cond.notify_all()

    def is_active(self) -> bool:
        return self.watching or (time.time() - self.last_touch) < IDLE_KEEP_S

    def latest(self, mon_id: str, max_age: float = 0.5) -> Frame | None:
        """버퍼의 최신 프레임. 오래됐으면 캡처가 돌 때까지 잠깐 기다린다."""
        self.touch()
        deadline = time.time() + 1.5
        with self.cond:
            while True:
                f = self.frames.get(mon_id)
                if f and time.time() - f.ts <= max_age:
                    return f
                if time.time() > deadline:
                    return f
                self.cond.wait(0.05)

    def wait_change(self, mon_id: str | None, timeout: float) -> dict | None:
        self.touch()
        with self.cond:
            start_seq = self.change_seq
            end = time.time() + timeout
            while self.change_seq == start_seq or (mon_id and self._last_change_mon != mon_id):
                left = end - time.time()
                if left <= 0:
                    return None
                self.last_touch = time.time()
                self.cond.wait(min(left, 0.2))
                if self.change_seq != start_seq and (not mon_id or self._last_change_mon == mon_id):
                    break
            return dict(self._last_change)

    def wait_region_change(self, region: dict, timeout: float) -> dict | None:
        """region(가상 데스크톱 px) 안만 보고: 바뀌기 시작한 뒤 SETTLE_MS 동안 그대로면 돌려준다."""
        self.ready.wait(5)
        mon = self.monitor_for_point(region["x"] + region["w"] // 2, region["y"] + region["h"] // 2)
        if mon is None:
            return None
        x1 = max(0, region["x"] - mon.x); y1 = max(0, region["y"] - mon.y)
        x2 = min(mon.w, x1 + region["w"]); y2 = min(mon.h, y1 + region["h"])
        step = max(1, int(max(x2 - x1, y2 - y1) / 320))   # 긴 변 320점 정도로 줄여 비교

        def crop(f: Frame) -> np.ndarray:
            return f.rgb[y1:y2:step, x1:x2:step].mean(axis=2)

        start = time.time()
        end = start + timeout
        base = None
        prev = None
        changed_at = None
        last_move = None
        last_ts = 0.0
        while time.time() < end:
            self.touch()
            with self.cond:
                self.cond.wait(0.05)
                f = self.frames.get(mon.id)
            if f is None or f.ts == last_ts or f.ts < start:
                continue
            last_ts = f.ts
            cur = crop(f)
            if base is None:
                base = prev = cur
                continue
            moved = (np.abs(cur - prev) > PIXEL_DIFF).mean() > 0.0002
            prev = cur
            if changed_at is None:
                if (np.abs(cur - base) > PIXEL_DIFF).mean() > 0.0002:
                    changed_at = last_move = f.ts
                continue
            if moved:
                last_move = f.ts
            elif (f.ts - last_move) * 1000 >= REGION_SETTLE_MS:
                return {"kind": "region_settled", "monitor": mon.id, "box": region,
                        "changed_after_ms": int((changed_at - start) * 1000),
                        "settled_after_ms": int((f.ts - start) * 1000)}
        return None

    def monitor_for_point(self, x: int, y: int) -> Monitor | None:
        for m in self.monitors:
            if m.contains(x, y):
                return m
        return None

    def stop(self):
        self._stop = True

    # --- 스레드 ---
    _last_change: dict = {}
    _last_change_mon: str | None = None

    def run(self):
        with mss.mss() as sct:
            self.monitors = list_monitors()
            self.states = {m.id: MonState() for m in self.monitors}
            self.ready.set()
            while not self._stop:
                if not self.is_active():
                    with self.cond:
                        self.cond.wait(0.5)
                    continue
                t0 = time.time()
                self._mask_rects = self._masked_rects()
                for m in self.monitors:
                    shot = sct.grab({"left": m.x, "top": m.y, "width": m.w, "height": m.h})
                    rgb = np.frombuffer(shot.rgb, dtype=np.uint8).reshape(shot.height, shot.width, 3)
                    now = time.time()
                    self._detect(m, rgb, now)
                    with self.cond:
                        self.frames[m.id] = Frame(m, now, rgb)
                        self.cond.notify_all()
                self._track_windows()
                self.cycle_ms = (time.time() - t0) * 1000
                time.sleep(max(0.0, 1.0 / ACTIVE_FPS - (time.time() - t0)))

    def _detect(self, m: Monitor, rgb: np.ndarray, now: float):
        st = self.states[m.id]
        small = np.asarray(Image.fromarray(rgb).convert("L").resize((THUMB_W, THUMB_H), Image.BILINEAR), dtype=np.float32)
        if st.thumb is None:
            st.thumb = small
            return
        diff = np.abs(small - st.thumb)
        st.thumb = small
        hot = (diff > PIXEL_DIFF).astype(np.float32)
        cells = hot.reshape(GRID_H, THUMB_H // GRID_H, GRID_W, THUMB_W // GRID_W).mean(axis=(1, 3))
        self._apply_mask(m, cells)
        changed = {(int(r), int(c)) for r, c in zip(*np.where(cells > CELL_FRAC))}
        # 자주 바뀌는 칸(영상 등)은 빼기: 바뀜 빈도 점수가 높으면 무시
        hit = np.zeros((GRID_H, GRID_W), dtype=np.float32)
        for r, c in changed:
            hit[r, c] = 1.0
        if st.activity is None:
            st.activity = np.zeros_like(hit)
        st.activity = st.activity * ACTIVITY_DECAY + hit
        animated = st.activity > ANIMATED_SCORE
        real = {cell for cell in changed if not animated[cell]}
        st.pending_cells -= {cell for cell in st.pending_cells if animated[cell]}
        if real:
            st.pending_cells |= real
            st.last_change = now
            return
        if st.pending_cells and (now - st.last_change) * 1000 >= SETTLE_MS:
            self._emit_settled(m, st)

    def _masked_rects(self) -> list[tuple[int, int, int, int]]:
        rects = []
        for w in visible_windows():
            if w["pid"] in self.mask_pids or w["exe"].lower() in MASK_EXES:
                b = w["bounds"]
                rects.append((b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]))
        return rects

    def _apply_mask(self, m: Monitor, cells: np.ndarray) -> None:
        cw, ch = m.w / GRID_W, m.h / GRID_H
        for x1, y1, x2, y2 in self._mask_rects:
            c1 = int(max(0, (x1 - m.x) // cw)); c2 = int(min(GRID_W, -(-(x2 - m.x) // cw)))
            r1 = int(max(0, (y1 - m.y) // ch)); r2 = int(min(GRID_H, -(-(y2 - m.y) // ch)))
            if c1 < c2 and r1 < r2:
                cells[r1:r2, c1:c2] = 0

    def _emit_settled(self, m: Monitor, st: MonState):
        rows = [r for r, _ in st.pending_cells]
        cols = [c for _, c in st.pending_cells]
        cw, ch = m.w / GRID_W, m.h / GRID_H
        box = {"x": int(m.x + min(cols) * cw), "y": int(m.y + min(rows) * ch),
               "w": int((max(cols) - min(cols) + 1) * cw), "h": int((max(rows) - min(rows) + 1) * ch)}
        area = len(st.pending_cells) / (GRID_W * GRID_H)
        st.pending_cells = set()
        info = {"kind": "settled", "monitor": m.id, "box": box, "area_pct": round(area * 100, 1), "ts": time.time()}
        with self.cond:
            self.change_seq += 1
            self._last_change = info
            self._last_change_mon = m.id
            self.cond.notify_all()
        if self.watching and area >= 0.003 and self._worth_reporting(m, box):
            self.on_event("screen", f"{m.id} 화면이 바뀌고 멈춤: 영역 x={box['x']} y={box['y']} "
                                    f"{box['w']}x{box['h']} (화면의 {info['area_pct']}%)",
                          {"kind": "screen", "monitor": m.id})

    def _worth_reporting(self, m: Monitor, box: dict) -> bool:
        """channel로 알릴 만한 변화인가: 활성 창과 겹치고, 같은 자리에서 되풀이되는 변화(영상 등)가 아닐 것."""
        now = time.time()
        recent = [(t, b) for t, b in self._recent_boxes.get(m.id, []) if now - t < REPEAT_WINDOW_S]
        repeats = sum(1 for _, b in recent if _iou(b, box) > 0.5 or _inside(box, b) > 0.6)
        self._recent_boxes[m.id] = recent + [(now, box)]
        if repeats >= REPEAT_LIMIT:
            return False
        fg = foreground()
        if not fg:
            return True
        fb = fg["bounds"]
        return _iou_any(box, {"x": fb["x"], "y": fb["y"], "w": fb["w"], "h": fb["h"]})

    def _track_windows(self):
        if not self.watching:
            return
        fg = foreground()
        key = (fg or {}).get("hwnd"), (fg or {}).get("title")
        if fg and key != self._fg_key and fg["hwnd"] not in self.skip_hwnds:
            if self._fg_key is not None:
                mon = self.monitor_for_point(fg["bounds"]["x"] + fg["bounds"]["w"] // 2,
                                             fg["bounds"]["y"] + fg["bounds"]["h"] // 2)
                self.on_event("focus", f"활성 창 바뀜: '{fg['title']}' ({fg['exe']}, {mon.id if mon else '?'})",
                              {"kind": "focus", "exe": fg["exe"]})
            self._fg_key = key
        now_wins = {w["hwnd"]: w for w in visible_windows(self.skip_hwnds)}
        for h, w in now_wins.items():
            if h not in self._win_keys:
                self.on_event("window_new", f"새 창: '{w['title']}' ({w['exe']})", {"kind": "window_new", "exe": w["exe"]})
        for h, title in self._win_keys.items():
            if h not in now_wins:
                self.on_event("window_closed", f"창 닫힘: '{title}'", {"kind": "window_closed"})
        self._win_keys = {h: w["title"] for h, w in now_wins.items()}
