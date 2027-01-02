// 말로 쓰기 한 번 = dictation.exe 한 번. 소리와 글은 이 PC 밖으로 나가지 않는다.
// 상태는 이 모듈에 두고 보이지 않는 칸(조종)과 팝업이 같이 본다.
import { appHome, closeOverlay, exec, focused, notify, openOverlay, readTextFile, setShared, shared } from "herdr";
import * as fs from "fs/promises";

export const MOD = "dictation";
export const PANEL_WIDTH = 460;
const POLL_MS = 100;
const BEAT_MS = 1000;
const EXEC_TIMEOUT_MS = 400000; // dictation.exe 는 5분이면 스스로 멈춘다
const CLIPBOARD_SETTLE_MS = 200;
const COPY_TRIES = 3;
const MESSAGE_MS = 2500;
const ON_KEY = "dictation.on"; // 탭 줄 Voice 버튼이 보고 강조한다

const IDLE = { phase: "idle", text: "", levels: [], seconds: 0, silent: false, message: null };
let state = IDLE;
let session = null; // 지금 듣는 한 번: { request: null | "stop\n<터미널>" | "cancel" }
let overlay = null;
let panelAt = null;

export const snapshot = () => state;
export const setPanelAt = (at) => { panelAt = at; };

const requestCancel = () => { if (session) session.request = "cancel"; };
const showOn = (on) => { if (Boolean(shared(ON_KEY)) !== on) setShared(ON_KEY, on); };

function openPanel() {
  overlay = openOverlay({ mod: MOD, props: { role: "panel" }, kind: "window", key: MOD, width: PANEL_WIDTH, ...(panelAt ? { at: panelAt } : {}) });
}

function closePanel() {
  const id = overlay;
  overlay = null;
  if (id) closeOverlay(id);
}

export function reset() {
  requestCancel();
  state = IDLE;
  session = null;
  showOn(false);
}

export function toggle(cx) {
  if (!session) start(cx);
  else if (!session.request) session.request = stopRequest(targetTerminal(focused())); // 버리는 중이면 그대로 버린다
}

/** 칸에 다른 터미널을 잠깐 바꿔 띄웠으면(terminal.show) 화면에 보이는 그쪽 */
export const targetTerminal = (f) => f?.shown ?? f?.terminal ?? null;

/** 누른 순간 보고 있던 터미널을 같이 알려 dictation.exe 가 글을 바로 넣게 한다(클립보드를 안 거침, Enter 없음) */
export const stopRequest = (terminal) => (terminal ? `stop\n${terminal}` : "stop");

/** 버리고 닫는다 */
export function cancel() {
  requestCancel();
  state = IDLE;
  closePanel();
}

/** 팝업이 밖에서 닫혔으면(레이아웃 전환 등) 마이크를 켠 채 두지 않는다 */
export function panelClosed(id) {
  if (overlay !== id) return;
  overlay = null;
  state = IDLE;
  requestCancel();
}

export function openKeySetting() {
  requestCancel();
  state = { ...IDLE, phase: "key" };
  if (!overlay) openPanel();
}

export function closeKeySetting() {
  state = IDLE;
  closePanel();
}

function start(cx) {
  const mine = { request: null };
  session = mine;
  state = { ...IDLE, phase: "starting" };
  if (!overlay) openPanel();
  showOn(true);
  cx.spawn(async (cx) => {
    let result;
    try {
      result = await listen(cx, mine);
    } catch (e) {
      result = { error: String(e?.message ?? e).slice(0, 200) };
    }
    if (session === mine) session = null;
    showOn(false);
    if (mine.request === "cancel") return;
    try {
      await finish(cx, result);
    } catch (e) {
      notify({ title: "받아쓴 글을 넣지 못했습니다", body: `${result.text ?? ""} (${String(e?.message ?? e).slice(0, 120)})`, level: "warning", timeout: 15000 });
    }
  });
}

async function listen(cx, mine) {
  const home = appHome(), id = Date.now().toString(36);
  const data = `${home}/data/${MOD}`, ctl = `${data}/${id}.ctl`, statePath = `${data}/${id}.json`;
  await fs.writeFile(ctl, "run");
  let result = null;
  exec(`${home}/mods/${MOD}/dictation.exe`,
    ["--model", `${data}/ko.tzf`, "--vad", `${data}/silero_vad.onnx`, "--ctl", ctl, "--state", statePath], { timeout: EXEC_TIMEOUT_MS })
    .then((r) => { result = parseResult(r); }, (e) => { result = { error: String(e?.message ?? e).slice(0, 200) }; });
  let sent = "run", beatAt = Date.now();
  while (!result) {
    const want = mine.request ?? "run";
    if (want !== sent || Date.now() - beatAt > BEAT_MS) {
      const isWritten = await fs.writeFile(ctl, want).then(() => true, () => false); // 못 썼으면 다음 차례에 다시
      if (isWritten) { sent = want; beatAt = Date.now(); }
    }
    const text = await readTextFile(statePath).catch(() => null); // 막 바뀌는 중이면 다음 차례에
    if (text && !result && mine.request !== "cancel") state = { ...state, ...readState(text) };
    await cx.sleep(POLL_MS);
  }
  await fs.unlink(ctl).catch(() => null); // 보통은 dictation.exe 가 이미 지웠다
  return result;
}

export function parseResult({ code, stdout, stderr }) {
  try {
    return JSON.parse(stdout);
  } catch {
    return { error: (stderr || `받아쓰기 프로그램이 멈췄습니다 (종료 코드 ${code})`).slice(0, 200) };
  }
}

export function readState(text) {
  try {
    const s = JSON.parse(text);
    return { phase: s.phase === "finishing" ? "finishing" : s.ready ? "listening" : "starting", text: s.text ?? "",
      levels: s.levels ?? [], seconds: s.seconds ?? state.seconds, silent: Boolean(s.silent) };
  } catch {
    return {};
  }
}

async function finish(cx, result) {
  // cancelled 인데 여기 왔으면 앱이 한동안 멈춰 dictation.exe 가 스스로 버린 것이다
  const problem = result.cancelled ? "듣기가 끊겼습니다. 다시 눌러 주세요" : result.error;
  if (problem || !result.text) return showMessage(cx, problem ?? "말소리를 듣지 못했습니다");
  closePanel();
  state = IDLE;
  const why = whyKept(result);
  if (why) await keep(cx, result.text, why);
}

/** 터미널에 못 들어간 까닭. 들어갔으면 null */
export function whyKept({ typed, unasked, untyped, unsure }) {
  if (typed) return null;
  if (unasked) return unasked; // 사람이 멈춘 게 아니면 지금 보는 창이 넣을 곳이 아닐 수 있다
  if (unsure) return `들어갔는지 확인하지 못했습니다(${unsure}). 터미널을 먼저 보세요`;
  return untyped ? `터미널에 넣지 못했습니다(${untyped})` : "보고 있는 터미널이 없습니다";
}

async function showMessage(cx, message) {
  state = { ...IDLE, phase: "message", message };
  const mine = state;
  await cx.sleep(MESSAGE_MS);
  if (state !== mine) return;
  state = IDLE;
  closePanel();
}

/** 클립보드 기록 같은 다른 프로그램이 잡고 있으면 안 써질 때가 있어 읽어서 확인한다 */
async function copy(cx, text) {
  for (let i = 0; i < COPY_TRIES; i++) {
    cx.write_to_clipboard(text);
    await cx.sleep(CLIPBOARD_SETTLE_MS);
    if (cx.read_from_clipboard() === text) return true;
  }
  return false;
}

/** 터미널에 못 넣은 글을 잃지 않게 클립보드에 둔다 */
async function keep(cx, text, why) {
  if (!(await copy(cx, text))) throw new Error("클립보드를 쓸 수 없습니다");
  notify({ title: `${why}. 받아쓴 글은 클립보드에 있습니다`, body: text.slice(0, 120), level: "warning", timeout: 15000 });
}
