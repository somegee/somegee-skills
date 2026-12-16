"""핫키 말하기 → 받아쓰기 → 지금 Claude 세션에 진짜 입력으로 넣기 (hc send) / 멈춤말 → hc interrupt.

channel 글은 Claude Code 가 '사용자 지시가 아님'으로 넘기므로, 말은 herdr 터미널에 직접 친 것처럼 넣는다.
듣기는 핫키(기본 Ctrl+F12)를 누를 때만: 누르면 녹음 시작, 다시 누르거나 말이 끝나고 조용하면 녹음 끝.
받아쓰기는 SenseVoice(빠름) + Whisper small(더 정확)를 같이 돌려 Whisper 가 제때 오면 그걸 쓴다.
"""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import threading
import time
import winsound
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import sounddevice as sd

from hotkey import HotkeyListener, parse_hotkey

log = logging.getLogger("live-screen.voice")

HERE = Path(__file__).parent
CONFIG = HERE / "voice.json"
RATE = 16000
SILENCE_END_S = 1.8          # 말한 뒤 이만큼 조용하면 녹음 끝
MAX_RECORD_S = 30
NO_SPEECH_GIVEUP_S = 6       # 눌렀는데 이만큼 아무 말 없으면 취소
WHISPER_WAIT_S = 4.0
CREATE_NO_WINDOW = 0x08000000

DEFAULTS = {
    "hotkey": "ctrl+f12",
    "mic": "",                         # 이 글자가 든 입력 장치 이름 (비우면 Windows 기본 마이크)
    "language": "ko",
    "stop_words": ["멈춰", "멈추고", "그만", "스톱", "정지", "중지", "취소"],
    "vocab": ["클로드", "메모장", "크롬", "터미널", "카카오톡", "유튜브", "디스코드", "노션"],   # Whisper 힌트 단어
}


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return cfg


def pick_mic(name_part: str) -> int | None:
    if not name_part:
        return None
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0 and name_part and name_part.lower() in d["name"].lower():
            return i
    return None


def beep(kind: str) -> None:
    tones = {"start": [(880, 70), (1320, 90)], "stop": [(1320, 70), (880, 90)], "cancel": [(400, 150)]}
    def run():
        for f, ms in tones.get(kind, []):
            winsound.Beep(f, ms)
    threading.Thread(target=run, daemon=True).start()


class Ears:
    """SenseVoice + Whisper. 처음 쓸 때 늦지 않게 뒤에서 미리 불러 둔다."""

    def __init__(self, vocab: list[str], language: str = "ko") -> None:
        self.vocab = vocab
        self.language = language
        self._sense = None
        self._whisper = None
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ears")

    def preload(self) -> None:
        threading.Thread(target=self._load, daemon=True).start()

    def _load(self) -> None:
        with self._lock:
            if self._sense is None:
                import sherpa_onnx
                d = HERE / "models" / "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
                self._sense = sherpa_onnx.OfflineRecognizer.from_sense_voice(
                    model=str(d / "model.int8.onnx"), tokens=str(d / "tokens.txt"), num_threads=2,
                    use_itn=True, language=self.language)
                log.info("SenseVoice 준비")
            if self._whisper is None:
                from faster_whisper import WhisperModel
                self._whisper = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=4)
                t = time.time()
                list(self._whisper.transcribe(np.zeros(RATE, dtype=np.float32), language=self.language, beam_size=1,
                                              max_new_tokens=8)[0])   # 첫 호출 예열 (힌트 없이 짧게)
                log.info("Whisper 예열 %.1f초", time.time() - t)
                log.info("Whisper small 준비")

    def _sense_text(self, audio: np.ndarray) -> str:
        s = self._sense.create_stream()
        s.accept_waveform(RATE, audio)
        self._sense.decode_stream(s)
        return s.result.text.strip()

    def _whisper_text(self, audio: np.ndarray) -> str:
        segs, _ = self._whisper.transcribe(audio, language=self.language, beam_size=1, vad_filter=True,
                                           condition_on_previous_text=False, max_new_tokens=120,
                                           initial_prompt=", ".join(self.vocab))
        return " ".join(s.text.strip() for s in segs).strip()

    def transcribe(self, audio: np.ndarray) -> tuple[str, dict]:
        self._load()
        t0 = time.time()
        fs = self._pool.submit(self._sense_text, audio)
        fw = self._pool.submit(self._whisper_text, audio)
        sense = fs.result()
        t_sense = time.time() - t0
        try:
            whisper = fw.result(timeout=max(0.1, WHISPER_WAIT_S - t_sense))
        except Exception:
            whisper = ""
        t_all = time.time() - t0
        text = whisper if whisper and not _looks_like_prompt(whisper, self.vocab) else sense
        return text, {"sense": sense, "whisper": whisper, "sense_s": round(t_sense, 2), "all_s": round(t_all, 2)}


def _looks_like_prompt(text: str, vocab: list[str]) -> bool:
    """말 없는 소리에 Whisper 가 힌트 단어를 줄줄이 읊는 경우."""
    words = [w.strip(" ,.") for w in text.split(",")]
    return len(words) >= 3 and sum(1 for w in words if w in vocab) >= len(words) - 1


class Voice:
    def __init__(self, hud, on_log=None) -> None:
        self.cfg = load_config()
        self.hud = hud
        self.terminal = os.environ.get("HC_TERMINAL_ID", "")
        self.ears = Ears(self.cfg["vocab"], self.cfg["language"])
        self.device = pick_mic(self.cfg["mic"])
        self._rec = threading.Event()
        self._busy = threading.Lock()
        self.last: dict = {}
        self.rec_info: dict = {}
        self.hotkey = HotkeyListener(self.on_hotkey)
        self.enabled = False

    def start(self) -> None:
        if not self.terminal:
            log.warning("HC_TERMINAL_ID 없음 — herdr 터미널 밖이라 음성 끔")
            return
        ok = self.hotkey.set(parse_hotkey(self.cfg["hotkey"]))
        if not ok:
            log.warning("핫키 %s 등록 실패 — 다른 세션·프로그램이 쓰는 중. 음성 끔", self.cfg["hotkey"])
            return
        self.enabled = True
        self.hc("label", self.terminal, "claude.live=1")   # herdr 우상단 Live 버튼이 이 탭을 찾는다
        log.info("음성 켬: 핫키 %s, 터미널 %s, 마이크 %s", self.cfg["hotkey"], self.terminal,
                 sd.query_devices(self.device)["name"] if self.device is not None else "기본")
        self.ears.preload()

    # 핫키: 녹음 중이면 끝, 아니면 시작
    def on_hotkey(self) -> None:
        if self._rec.is_set():
            self._rec.clear()
            return
        if not self._busy.acquire(blocking=False):
            return
        self._rec.set()
        threading.Thread(target=self._session, daemon=True).start()

    def _session(self) -> None:
        try:
            beep("start")
            log.info("핫키: 듣기 시작")
            self.hud.say("🎤 듣는 중… (Ctrl+F12로 끝)", 60)
            audio = self._record()
            self._rec.clear()
            log.info("녹음 끝: %s", self.rec_info)
            if audio is None:
                beep("cancel")
                if self.rec_info.get("max_rms", 0) < 0.0002:
                    self.hud.say("마이크 소리가 0 — 마이크 음소거·장치 확인", 6)
                else:
                    self.hud.say("말소리를 못 들어 취소", 3)
                return
            beep("stop")
            self.hud.say("받아쓰는 중…", 10)
            text, info = self.ears.transcribe(audio)
            self.last = {"text": text, **info, "audio_s": round(len(audio) / RATE, 1)}
            log.info("받아씀 %s", self.last)
            self.dispatch(text)
        except Exception:
            log.exception("음성 처리 실패")
            self.hud.say("음성 처리 실패 (로그 확인)", 4)
        finally:
            self._rec.clear()
            self._busy.release()

    def _record(self) -> np.ndarray | None:
        chunks: list[np.ndarray] = []
        state = {"spoke": False, "last_voice": time.time()}
        start = time.time()
        noise = []

        def cb(indata, frames, t, status):
            x = indata[:, 0].copy()
            chunks.append(x)
            rms = float(np.sqrt(np.mean(x * x)) + 1e-9)
            if len(noise) < 10:
                noise.append(rms)
                return
            floor = float(np.median(noise))
            if rms > max(0.004, floor * 4):
                state["spoke"] = True
                state["last_voice"] = time.time()

        with sd.InputStream(device=self.device, channels=1, samplerate=RATE, dtype="float32", blocksize=1600, callback=cb):
            while self._rec.is_set():
                now = time.time()
                if now - start > MAX_RECORD_S:
                    break
                if not state["spoke"] and now - start > NO_SPEECH_GIVEUP_S:
                    break
                if state["spoke"] and now - state["last_voice"] > SILENCE_END_S:
                    break
                time.sleep(0.05)
        levels = [float(np.sqrt(np.mean(c * c))) for c in chunks]
        self.rec_info = {"sec": round(len(chunks) * 0.1, 1), "spoke": state["spoke"],
                         "max_rms": round(max(levels), 4) if levels else 0,
                         "floor": round(float(np.median(noise)), 4) if noise else 0}
        if not state["spoke"] or not chunks:
            return None
        return np.concatenate(chunks)

    # 받아쓴 말 → 멈춤 / 보내기
    def dispatch(self, text: str) -> None:
        text = text.strip()
        if not text:
            self.hud.say("못 알아들음", 3)
            return
        stop, rest = split_stop(text, self.cfg["stop_words"])
        if stop:
            self.hc("interrupt", self.terminal)
            self.hud.say("⏹ 멈춤" + (f" → {rest}" if rest else ""), 5)
            if not rest:
                return
            time.sleep(1.0)       # 멈춘 화면이 정리될 틈
            text = rest
        self.hc("send", self.terminal, "[음성] " + text)
        self.hud.say(f"→ {text}", 5)

    def close(self) -> None:
        if self.enabled:
            self.hc("label", self.terminal, "claude.live=")
            self.enabled = False

    def hc(self, *args: str) -> None:
        r = subprocess.run(["hc", *args], capture_output=True, text=True, encoding="utf-8",
                           timeout=15, creationflags=CREATE_NO_WINDOW)
        log.info("hc %s → %s %s", args[0], r.returncode, (r.stdout + r.stderr).strip()[:200])


FILLERS = {"야", "아", "어", "잠깐", "잠깐만", "지금", "클로드", "클로드야", "일단", "자"}


def split_stop(text: str, stop_words: list[str]) -> tuple[bool, str]:
    """첫 낱말(앞에 '야·잠깐·지금·클로드' 같은 말이 붙으면 그다음 낱말)이 멈춤말이면 (True, 그 뒤 나머지).
    '주문 취소 버튼 눌러'처럼 가운데 든 말로는 멈추지 않는다."""
    head = re.sub(r"[,.!?~]", " ", text).split()
    lead = 0
    while lead < len(head) - 1 and head[lead] in FILLERS:
        lead += 1
    for i, w in enumerate(head[lead:lead + 1], start=lead):
        if any(w.startswith(s) for s in stop_words):
            rest = " ".join(head[i + 1:]).strip()
            rest = re.sub(r"^(하고|그리고|해|해줘|해 줘)\s*", "", rest)
            return True, rest
    return False, ""
