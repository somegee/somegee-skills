// 오른쪽 Ctrl 두 번(0.5초 안) — herdr 단축키로는 못 거는 것이라 double-ctrl.exe 가 살핀다.
// 그 프로그램은 두 번 눌리면 끝나고(여기서 다시 띄움), herdr 창이 앞에 있을 때만 반응한다.
import { appHome, exec, notify, setShared, shared } from "herdr";

const SETTING = "dictation.doubleCtrl";
const LIFE_MS = 600000; // 프로그램은 9분이면 스스로 "again" 을 내고 끝난다
const OFF_POLL_MS = 500;
const RETRY_MS = 5000;
const MAX_FAILURES = 3;

export const DOUBLE_CTRL_LABEL = "오른쪽 Ctrl 두 번";
export const isDoubleCtrlOn = () => shared(SETTING) !== false; // 정한 적 없으면 켜짐
export const setDoubleCtrl = (on) => setShared(SETTING, on);

/** isWanted() 인 동안 살피다가 두 번 눌리면 onTap(cx) */
export async function watchDoubleCtrl(cx, isWanted, onTap) {
  let failures = 0;
  while (failures < MAX_FAILURES) {
    if (!isWanted()) { await cx.sleep(OFF_POLL_MS); continue; }
    const answer = await exec(`${appHome()}/mods/dictation/double-ctrl.exe`, [], { timeout: LIFE_MS })
      .then((r) => r.stdout.trim(), (e) => `error: ${String(e?.message ?? e)}`);
    if (answer === "tap" || answer === "again") failures = 0;
    else { failures += 1; await cx.sleep(RETRY_MS); }
    await cx.sleep(1); // mod 가 그사이 다시 읽혔으면 여기서 끝난다 — 예전 사본까지 켜서 둘이 듣지 않게
    if (answer === "tap" && isWanted()) onTap(cx);
  }
  notify({ title: `${DOUBLE_CTRL_LABEL} 누르기를 쓸 수 없습니다`, body: "다른 단축키와 Voice 버튼은 그대로 됩니다.", level: "warning" });
}
