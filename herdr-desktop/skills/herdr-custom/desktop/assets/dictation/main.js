// 말로 쓰기: 단축키(또는 탭 줄 Voice)로 켜면 팝업에 파동과 받아쓴 글이 나오고, 다시 누르면 보고 있는 세션에 글이 들어간다.
// 칸이 둘이다 — 레이아웃의 높이 0 칸(단축키를 받음)과 팝업(props.role = "panel"). 소리는 dictation.exe 가 듣는다.
// 그 프로그램의 원본과 빌드는 플러그인 desktop/native/dictation/.
import { View, div, svg } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import * as herdrApi from "herdr";
import { closeOverlay, focused, keys, layout, nextCommand, props, settings, spaces, theme } from "herdr";
import { chordOf, chordProblem, currentChord, keyLabel, saveChord } from "./keys.js";
import { DOUBLE_CTRL_LABEL, isDoubleCtrlOn, setDoubleCtrl, watchDoubleCtrl } from "./taps.js";
import { PANEL_WIDTH, cancel, closeKeySetting, openKeySetting, panelClosed, reset, setPanelAt, snapshot, toggle } from "./session.js";

// checking() 은 앱 0.1.16 부터 있다. 이름으로 import 하면 그 전 앱에선 mod 가 아예 안 뜬다 → 없으면 늘 false.
const checking = typeof herdrApi.checking === "function" ? herdrApi.checking : () => false;

const TICK_MS = 100;
const BAR_COUNT = 31;
const BAR_WIDTH = 4;
const BAR_MIN = 4;
const BAR_MAX = 44;
const NOISE_FLOOR = 0.3; // 조용한 방의 마이크 소음 크기
const TEXT_MAX = 180;
// transitions-dev 모션 토큰: micro 80ms(자주 바뀌는 작은 것), 기다림은 천천히 밝아졌다 어두워짐
const BAR_MOTION = { duration: 80, easing: "ease-out" };
const WAIT_PULSE = { from: 0.45, to: 1, period: 1400 };
const EDGE = 16, BELOW_TABS = 84;

const stop = (_e, cx) => cx.stop_propagation();

export function barHeight(levels, index) {
  const distance = Math.abs(index - (BAR_COUNT - 1) / 2); // 가운데가 지금 소리, 바깥으로 퍼져 나간다
  const level = Math.max(0, ((levels[distance] ?? 0) - NOISE_FLOOR) / (1 - NOISE_FLOOR));
  return BAR_MIN + (BAR_MAX - BAR_MIN) * level * (1 - distance / (BAR_COUNT * 0.75));
}

export const tail = (text) => (text.length > TEXT_MAX ? "…" + text.slice(-TEXT_MAX) : text);

const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

function targetName() {
  const f = focused();
  if (!f?.terminal) return null;
  const tab = spaces().flatMap((s) => s.tabs ?? []).find((t) => t.id === f.tab);
  return tab?.name || f.terminal;
}

function findNode(node, id) {
  if (!node || node.id === id) return node ?? null;
  return (node.children ?? []).reduce((found, child) => found ?? findNode(child, id), null);
}

export default class Dictation extends View {
  init(_props, cx) {
    this.isPanel = props()?.role === "panel";
    this.problem = null;
    this.handle = cx.focus_handle();
    if (checking()) return;
    if (this.isPanel) this.startPanel(cx);
    else this.startControl(cx);
  }

  startControl(cx) {
    reset();
    cx.spawn(async (cx) => {
      for (;;) {
        const command = await nextCommand();
        if (command === "toggle") toggle(cx);
        else if (command === "setkey") openKeySetting();
        else if (command === "cancel") cancel();
      }
    });
    const isSetting = () => snapshot().phase === "key";
    cx.spawn((cx) => watchDoubleCtrl(cx, () => isDoubleCtrlOn() || isSetting(), (cx) => {
      if (!isSetting()) { toggle(cx); return; }
      setDoubleCtrl(true);
      closeKeySetting();
    }));
  }

  startPanel(cx) {
    this.overlay = props().overlay;
    this.seen = snapshot();
    if (this.seen.phase === "idle") { closeOverlay(this.overlay); return; } // mod 가 다시 읽혀 주인 없는 팝업이 됐다
    if (this.seen.phase === "key") this.handle.focus();
    cx.timer.every(TICK_MS, (cx) => {
      const now = snapshot();
      if (now === this.seen) return;
      if (now.phase === "key" && this.seen.phase !== "key") { this.problem = null; this.handle.focus(); }
      this.seen = now;
      cx.notify();
    });
  }

  async close() {
    if (this.isPanel) panelClosed(this.overlay);
  }

  /** 팝업이 처음 뜰 자리 = 오른쪽 위 Voice 버튼 아래. 끌어 옮기면 앱이 그 자리를 기억한다 */
  placePanel(width) {
    const sidebar = findNode(layout(), "sidebar");
    if (!sidebar) return;
    const zoom = settings().zoom ?? 1;
    const left = sidebar.hidden ? 0 : (sidebar.size?.px ?? 0) * zoom;
    setPanelAt({ x: Math.max(EDGE, left + width - (PANEL_WIDTH + EDGE) * zoom), y: BELOW_TABS * zoom });
  }

  onKey(event, cx) {
    cx.stop_propagation();
    if (event.key === "escape") { closeKeySetting(); return; }
    const chord = chordOf(event);
    if (!chord) return;
    this.problem = chordProblem(chord, keys());
    if (this.problem) { cx.notify(); return; }
    cx.spawn(async (cx) => {
      try {
        await saveChord(chord);
        closeKeySetting();
      } catch (e) {
        this.problem = `저장하지 못했습니다: ${String(e?.message ?? e).slice(0, 120)}`;
        cx.notify();
      }
    });
  }

  render() {
    if (!this.isPanel) return div().id("dictation-control").size_full().on_size_change((size) => this.placePanel(size.width));
    const t = theme(), s = this.seen ?? snapshot();
    const card = v_flex().id("dictation-panel").w_full().p(16).gap(12).rounded(8).bg(t.popover).text_size(13);
    if (s.phase === "key") return this.keyCard(card, t);
    if (s.phase === "message") return card.child(this.header(t, s.message, t.blocked));
    return this.listenCard(card, t, s);
  }

  header(t, title, color, side = "") {
    return h_flex().items_center().gap(8)
      .child(svg("mods/dictation/mic.svg").size(16).flex_none().text_color(color))
      .child(div().flex_1().min_w(0).text_color(t.foreground).font_semibold().child(title))
      .child(div().flex_none().text_size(12).text_color(t.dim).child(side))
      .child(div().id("dictation-close").p(4).rounded(6).flex_none().text_color(t.dim).hover((el) => el.bg(t.hover))
        .on_mouse_down("left", stop).on_click(() => cancel())
        .child(svg("mods/pane/close.svg").size(12)));
  }

  listenCard(card, t, s) {
    const isListening = s.phase === "listening";
    const title = s.phase === "finishing" ? "글로 바꾸는 중입니다" : isListening ? "듣고 있습니다" : "준비하고 있습니다";
    const wave = h_flex().h(BAR_MAX).w_full().items_center().justify_center().gap(5)
      .children(Array.from({ length: BAR_COUNT }, (_, i) =>
        div().id(`bar-${i}`).w(BAR_WIDTH).flex_none().rounded(BAR_WIDTH / 2).bg(t.accent)
          .h(barHeight(s.levels, i)).transition("height", BAR_MOTION)));
    const name = targetName(), key = isDoubleCtrlOn() ? DOUBLE_CTRL_LABEL : keyLabel(currentChord());
    return card
      .child(this.header(t, title, isListening ? t.accent : t.dim, clock(s.seconds)))
      .child(s.phase === "finishing" ? wave.loop("opacity", WAIT_PULSE) : wave)
      .child(this.words(s.silent ? "마이크 소리가 들어오지 않습니다. Windows 마이크 설정을 확인하세요" : tail(s.text) || "말씀하세요")
        .min_h(44).text_size(15).text_color(s.text ? t.foreground : t.dim))
      .child(h_flex().items_center().gap(8).text_size(12).text_color(t.muted)
        .child(div().flex_1().min_w(0).overflow_hidden().whitespace_nowrap().child(name ? `→ ${name}` : "보고 있는 터미널이 없습니다"))
        .child(div().flex_none().child(`${key} 누르면 입력`))
        .child(div().id("dictation-key").flex_none().px(8).py(3).rounded(6).bg(t.raised).text_color(t.foreground)
          .hover((el) => el.bg(t.hover)).on_mouse_down("left", stop).on_click(() => openKeySetting())
          .child("단축키 변경")));
  }

  /** 한글이 낱말 중간에서 줄이 바뀌지 않게 낱말마다 따로 놓는다 */
  words(text) {
    return h_flex().w_full().flex_wrap().items_start().content_start().gap_x(4)
      .children(text.split(" ").map((word) => div().child(word)));
  }

  keyCard(card, t) {
    const isOn = isDoubleCtrlOn();
    return card.track_focus(this.handle).on_key_down((e, cx) => this.onKey(e, cx))
      .child(this.header(t, "새 단축키를 누르세요", t.accent, `지금 ${keyLabel(currentChord())}`))
      .child(div().text_size(12).text_color(this.problem ? t.blocked : t.muted)
        .child(this.problem ?? "예: Ctrl+Shift+M, Alt+M, F8. 그만두려면 Esc"))
      .child(h_flex().items_center().gap(8).text_size(12)
        .child(div().flex_1().text_color(t.foreground).child(`${DOUBLE_CTRL_LABEL} (0.5초 안)`))
        .child(div().id("double-ctrl").px(8).py(3).rounded(6).bg(isOn ? t.solid : t.raised).text_color(isOn ? t.solid_foreground : t.muted)
          .on_mouse_down("left", stop).on_click((_e, cx) => { setDoubleCtrl(!isOn); this.handle.focus(); cx.notify(); })
          .child(isOn ? "켜짐" : "꺼짐")));
  }
}
