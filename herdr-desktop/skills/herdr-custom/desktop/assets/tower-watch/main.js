// [herdr-custom tower-watch] Tower 팝업이 닫혀 있어도 도는 감시 — 화면에 아무것도 그리지 않는다.
//
// Claude 세션들의 상태(주소:상태:턴)가 바뀔 때만 `python ~/.claude/tower-data/tower_cli.py tick` 을 부른다.
// tick 이 하는 일(판단은 전부 파이썬 쪽, 시험은 tests/test_tower.py):
//   - 일하는 중이라 들고 있던 지시를 그 세션의 턴이 끝나면 보낸다(queue/).
//   - Tower 가 맡긴 일이 끝나면 지휘 세션 입력창에 "[tower-watch] 끝남: ..." 을 넣어 보고하게 한다.
// 상태가 그대로여도 들고 있는 지시·맡긴 일이 남아 있으면 IDLE_RETRY_MS 마다 한 번 더 본다(놓친 변화 대비).
import { View, div } from "gpui-kit";
import { terminals, exec, home } from "herdr";
import * as herdrApi from "herdr";

const checking = typeof herdrApi.checking === "function" ? herdrApi.checking : () => false;

const CHECK_MS = 2000;
const IDLE_RETRY_MS = 20000;
const FAIL_BACKOFF_MS = 60000;
const TICK_TIMEOUT_MS = 120000;

// ---- 순수 함수(시험 대상) ----

// Claude 세션 상태 지문: 이게 바뀔 때만 tick 을 부른다.
export function signature(list) {
  return (list ?? [])
    .filter((t) => t?.state === "live" && (t.agent === "claude-code" || t.status?.app === "claude-code" || t.program?.key === "claude"))
    .map((t) => t.address + ":" + (typeof t.status === "object" ? t.status?.state : t.status) + ":" + (t.turn ?? ""))
    .sort()
    .join("|");
}

// 지금 tick 을 부를까: 지문이 바뀌었거나, 남은 일이 있고 마지막 tick 뒤 IDLE_RETRY_MS 가 지났으면.
export function shouldTick(sig, last, nowMs) {
  if (nowMs < (last.backoffUntil ?? 0)) return false;
  if (sig !== last.sig) return true;
  return (last.pending ?? 0) > 0 && nowMs - (last.at ?? 0) >= IDLE_RETRY_MS;
}

export function cliPath(homeDir) {
  return String(homeDir ?? "").replace(/[\\/]+$/, "") + "/.claude/tower-data/tower_cli.py";
}

export default class TowerWatch extends View {
  init(_props, cx) {
    this.last = { sig: null, at: 0, pending: 0, backoffUntil: 0 };
    this.busy = false;
    if (checking()) return;
    cx.timer.every(CHECK_MS, (tcx) => this.check(tcx));
  }

  check(cx) {
    if (this.busy) return;
    const now = Date.now();
    const sig = signature(terminals());
    if (!shouldTick(sig, this.last, now)) return;
    this.busy = true;
    cx.spawn(async () => {
      try {
        const cli = cliPath(home());
        const r = await exec("python", [cli, "tick"], { cwd: cli.replace(/\/tower_cli\.py$/, ""), timeout: TICK_TIMEOUT_MS });
        if (r.code !== 0) throw new Error(r.stderr || r.stdout);
        const out = JSON.parse(r.stdout.trim().split(/\r?\n/).pop() || "{}");
        this.last = { sig, at: Date.now(), pending: (out.queued ?? 0) + (out.open ?? 0), backoffUntil: 0 };
      } catch {
        // tower 가 아직 안 깔렸거나 python 이 없음 → 한동안 쉬었다 다시
        this.last = { ...this.last, sig, at: Date.now(), backoffUntil: Date.now() + FAIL_BACKOFF_MS };
      }
      this.busy = false;
    });
  }

  render() {
    return div().size_full();
  }
}
