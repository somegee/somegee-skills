import { View, div, svg } from "gpui-kit";
import { h_flex } from "gpui-base";
import { run, openOverlay, theme, window, readTextFile, appHome } from "herdr";

// [herdr-custom nav-history] 맨 위 띠: 왼쪽 ← → (방금 보던 세션으로 뒤로·앞으로), 오른쪽 창 버튼.
// 레이아웃 맨 위 칸(window_drag)에 들어 있어 빈 곳을 끌면 창이 움직이고 더블클릭하면 최대화된다.
// 시스템 제목 표시줄은 설치 스크립트가 끈다(titlebar none) — 창 버튼은 이 띠가 그리고, 상단 탭 줄(my-tabs)의 창 버튼은 뺀다.
// 맥은 시스템 신호등 버튼이 그대로 이 띠 위에 뜨므로(window().buttons 거짓) 왼쪽을 비운다.

const NAV_MOD = "nav-history";
const NAV_START_SIZE = 2; // 원본 SIZE — 1 이하면 앱이 창 비율로 읽는다
const NAV_START_WAIT_MS = 5000; // 막 켠 뒤 기록 파일이 생기기 전에 또 누르면 다시 켜지 않는다
const MAC_LIGHTS_PX = 76; // 맥 신호등 버튼 자리(workspace-chrome 과 같은 값)
let navStartedAt = 0;

async function navFileExists(path) {
  try { return (await readTextFile(path)) !== null; } catch { return false; }
}

// nav-history 가 켜져 있으면 menu-back/menu-forward(설정 'keys' 와 상관없이 되는 명령), 아니면 먼저 켠다.
// 켜기 = 그 mod 를 역할 없이 창으로 연다(팔레트 'Nav history: start' 와 같은 start 역할). mod.open 은 안 쓴다.
// 켜졌는지는 기록 파일로 가른다(mod 명령은 commands() 에 안 나옴): history.json 이 있고 off 가 없으면 켜짐.
function navClick(dir, cx) {
  cx.spawn(async () => {
    const base = `${appHome().replace(/[\\/]+$/, "")}/data/${NAV_MOD}`;
    if (await navFileExists(`${base}/history.json`) && !(await navFileExists(`${base}/off`))) { run(`${NAV_MOD}.menu-${dir}`); return; }
    if (Date.now() - navStartedAt < NAV_START_WAIT_MS) return;
    navStartedAt = Date.now();
    openOverlay({ mod: NAV_MOD, kind: "window", frame: "none", width: NAV_START_SIZE, height: NAV_START_SIZE, at: { x: 0, y: 0 } });
  });
}

export default class TopBar extends View {
  render() {
    const t = theme();
    const w = window();
    const isWin = w?.platform === "windows";
    const macLights = w?.platform === "macos" && !w?.fullscreen;
    const stop = (_e, cx) => cx.stop_propagation();
    const button = (id, label, action, width) => div().id(id).w(width).h(26).flex_none().flex().items_center().justify_center().rounded(6)
      .text_color(t.dim).hover(s => s.bg(t.hover).text_color(t.foreground))
      .on_mouse_down("left", stop).on_click(action).child(label);
    return h_flex().size_full().min_w(0).px(8).gap(2).items_center().bg(t.chrome).border_b(1).border_color(t.border)
      .when(macLights, el => el.pl(MAC_LIGHTS_PX))
      .child(button("nav-back", "←", (_e, cx) => navClick("back", cx), 28))
      .child(button("nav-forward", "→", (_e, cx) => navClick("forward", cx), 28))
      .child(div().flex_1())
      .when(w?.buttons, el => el
        .child(button("minimize", isWin ? svg("mods/tabs/win-min.svg").size(16) : "−", () => run("window.minimize"), 40))
        .child(button("maximize", isWin ? svg(`mods/tabs/${w.maximized ? "win-restore" : "win-max"}.svg`).size(16) : "□", () => run("window.maximize"), 40))
        .child(button("close-window", isWin ? svg("mods/tabs/win-close.svg").size(16) : svg("mods/pane/close.svg").size(13), () => run("window.close"), 40)));
  }
}
