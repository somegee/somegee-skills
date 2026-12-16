"""핫키로 듣기 켜기/끄기 — Windows 정식 단축키 등록(RegisterHotKey).

키보드 후킹(SetWindowsHookEx)이 아니라서 다른 키 입력은 보지 않는다. 정한 조합이 눌렸을 때만 Windows 가 알려 준다.
그 조합은 Windows 가 우리에게만 넘기므로 게임에는 전달되지 않는다 → 게임에서 안 쓰는 조합을 고를 것.
"""
import ctypes
import logging
import threading
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable

log = logging.getLogger(__name__)

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostThreadMessageW.restype = wintypes.BOOL
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = wintypes.BOOL
user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
user32.PeekMessageW.restype = wintypes.BOOL

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
WM_HOTKEY, WM_QUIT = 0x0312, 0x0012
WM_APPLY = 0x8000 + 51  # WM_APP + 51: 등록을 바꿔 달라는 내부 신호
HOTKEY_ID = 0x5150
PANEL_HOTKEY_ID = 0x5151  # 보조 말풍선 켜고 끄기
MOD_NAMES = {"ctrl": MOD_CONTROL, "control": MOD_CONTROL, "alt": MOD_ALT, "shift": MOD_SHIFT, "win": MOD_WIN}
MOD_LABELS = (("Ctrl", MOD_CONTROL), ("Alt", MOD_ALT), ("Shift", MOD_SHIFT), ("Win", MOD_WIN))


def _key_table() -> dict[str, int]:
    keys = {chr(c).lower(): c for c in range(ord("A"), ord("Z") + 1)}
    keys.update({str(d): 0x30 + d for d in range(10)})
    keys.update({f"f{i}": 0x6F + i for i in range(1, 25)})
    keys.update({f"num{d}": 0x60 + d for d in range(10)})
    keys.update({"space": 0x20, "pause": 0x13, "scrolllock": 0x91, "insert": 0x2D, "home": 0x24, "end": 0x23,
                 "pageup": 0x21, "pagedown": 0x22, "backquote": 0xC0})
    return keys


KEYS = _key_table()
KEY_NAMES = {vk: name for name, vk in KEYS.items()}
# 수정키 없이 혼자 써도 되는 키 — 글자를 치는 키가 아니라서 다른 곳 입력을 망가뜨리지 않는다
SOLO_OK = {f"f{i}" for i in range(1, 25)} | {"pause", "scrolllock", "insert"}


@dataclass(frozen=True)
class Hotkey:
    mods: int
    vk: int

    @property
    def label(self) -> str:
        """메뉴·말풍선에 보일 이름 (예: Ctrl+Alt+J)."""
        name = KEY_NAMES.get(self.vk, f"0x{self.vk:02X}")
        key = name.upper() if len(name) == 1 or name.startswith(("f", "num")) else name.capitalize()
        return "+".join([*(lbl for lbl, bit in MOD_LABELS if self.mods & bit), key])

    @property
    def spec(self) -> str:
        """설정에 적는 모양 (예: ctrl+alt+j)."""
        return "+".join([*(lbl.lower() for lbl, bit in MOD_LABELS if self.mods & bit), KEY_NAMES.get(self.vk, "?")])


def parse_hotkey(text: str) -> Hotkey:
    """'ctrl+alt+j' → Hotkey. 쓸 수 없는 조합이면 ValueError (이유는 그대로 보여 준다)."""
    parts = [p for p in (text or "").lower().replace(" ", "").split("+") if p]
    if not parts:
        raise ValueError("핫키가 비어 있어요.")
    *mod_parts, key = parts
    mods = 0
    for m in mod_parts:
        if m not in MOD_NAMES:
            raise ValueError(f"'{m}' 은 수정키가 아니에요 (ctrl·alt·shift·win).")
        mods |= MOD_NAMES[m]
    if key not in KEYS:
        raise ValueError(f"'{key}' 키는 쓸 수 없어요.")
    if mods in (0, MOD_SHIFT) and key not in SOLO_OK:
        raise ValueError("글자 키를 혼자(또는 Shift 와만) 쓰면 그 글자를 어디서도 못 치게 돼요. Ctrl·Alt 를 같이 눌러 주세요.")
    return Hotkey(mods, KEYS[key])


class HotkeyListener:
    """핫키 하나를 등록해 두고, 눌리면 on_press() 를 부른다. set() 으로 바꾸거나 끈다(None)."""

    def __init__(self, on_press: Callable[[], None], hotkey_id: int = HOTKEY_ID) -> None:
        """핫키를 여럿 쓰면 하나에 하나씩 만들고 hotkey_id 를 다르게 준다."""
        self._on_press, self._id = on_press, hotkey_id
        self._thread_id = 0
        self._ready = threading.Event()
        self._applied = threading.Event()
        self._wanted: Hotkey | None = None
        self._ok = False
        self.current: Hotkey | None = None
        threading.Thread(target=self._loop, name="hotkey", daemon=True).start()
        self._ready.wait(3)

    def set(self, hotkey: Hotkey | None) -> bool:
        """등록을 바꾼다. 다른 프로그램이 이미 쓰는 조합이면 False (그때는 핫키 없이 지낸다)."""
        if not self._thread_id:
            return False
        self._wanted = hotkey
        self._applied.clear()
        user32.PostThreadMessageW(self._thread_id, WM_APPLY, 0, 0)
        if not self._applied.wait(3):
            return False
        return self._ok

    def close(self) -> None:
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)

    def _loop(self) -> None:
        self._thread_id = kernel32.GetCurrentThreadId()
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # 이 스레드의 메시지 줄을 만든다
        self._ready.set()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and msg.wParam == self._id:
                try:
                    self._on_press()
                except Exception:
                    log.exception("핫키 처리 실패")
            elif msg.message == WM_APPLY:
                self._apply()
        user32.UnregisterHotKey(None, self._id)

    def _apply(self) -> None:
        """등록은 등록한 스레드에서만 풀 수 있어서 여기(핫키 스레드)에서 한다."""
        user32.UnregisterHotKey(None, self._id)
        self.current, self._ok = None, True
        wanted = self._wanted
        if wanted is not None:
            self._ok = bool(user32.RegisterHotKey(None, self._id, wanted.mods | MOD_NOREPEAT, wanted.vk))
            if self._ok:
                self.current = wanted
                log.info("핫키 등록: %s", wanted.label)
            else:
                log.warning("핫키 등록 실패: %s (다른 프로그램이 쓰는 조합일 수 있음)", wanted.label)
        self._applied.set()
