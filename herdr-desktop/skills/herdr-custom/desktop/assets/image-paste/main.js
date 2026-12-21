// Ctrl+Shift+V(macOS 도 같은 키) 그림 붙여넣기 — 로컬 창도 되게 (Windows 2026-11-03, macOS 0.35.0)
// 앱은 Windows 로컬 창에 클립보드 '글자'만 붙인다. 그래서 로컬 창이면 먼저 clipimg.exe 가
// 클립보드 그림을 PNG로 저장하고 클립보드를 '복사한 파일'로 바꾼다 → 앱의 terminal.paste 가
// 끌어다 놓은 것처럼 경로를 넣고, Claude 가 그 경로를 그림으로 읽는다.
// (Claude 자체 Alt+V 는 PowerShell 로 클립보드를 읽어 느려서 안 씀)
// macOS: osascript 가 클립보드 그림을 /tmp/herdr-paste/paste-*.png 로 저장하고 클립보드를 그 경로 글자로 바꾼다 →
// terminal.paste 가 경로를 붙이고 Claude 가 그림으로 읽는다(추가 설치 없음 — pngpaste 등 안 씀).
// 다른 기기 창이면 그대로 terminal.paste (앱이 그림을 그 기기로 복사하고 경로를 붙임).
// keys.json: "terminal": { "ctrl-shift-v": "image-paste.paste" } (Windows·macOS 같음)
import { View, div } from "gpui-kit";
import { focused, spaces, exec, run, appHome, nextCommand, notify, window } from "herdr";

const NO_IMAGE = 2;
const MAC_DIR = "/tmp/herdr-paste"; // 한글·공백 없는 경로(Claude 가 그림 경로로 알아보기 쉽게)
const MAC_KEEP_DAYS = "+1"; // 하루 지난 그림은 지운다(find -mtime)
const MAC_NO_IMAGE = "NOIMG";
// 클립보드 그림 → PNG 파일, 클립보드는 그 경로 글자로. 그림이 없으면 NOIMG 만 찍는다.
export const MAC_SCRIPT = [
  "on run argv",
  "set p to item 1 of argv",
  "try",
  "set png to the clipboard as «class PNGf»",
  "on error",
  `return "${MAC_NO_IMAGE}"`,
  "end try",
  "set f to open for access (POSIX file p) with write permission",
  "try",
  "set eof f to 0",
  "write png to f",
  "close access f",
  "on error e",
  "close access f",
  "error e",
  "end try",
  "set the clipboard to p",
  "return p",
  "end run",
];

const pad = (n, w = 2) => String(n).padStart(w, "0");
export function pastePath(d) {
  return `${MAC_DIR}/paste-${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}-${pad(d.getMilliseconds(), 3)}.png`;
}

export function osascriptArgs(path) {
  return [...MAC_SCRIPT.flatMap((line) => ["-e", line]), path];
}

// 실패만 알린다(그림이 없으면 조용히 글자 붙여넣기로).
async function saveMac() {
  await exec("mkdir", ["-p", MAC_DIR]);
  await exec("find", [MAC_DIR, "-name", "paste-*.png", "-mtime", MAC_KEEP_DAYS, "-delete"]).catch(() => null);
  const r = await exec("osascript", osascriptArgs(pastePath(new Date())));
  if (r.code !== 0) notify({ title: "그림 저장 실패", body: (r.stderr || "").slice(0, 200), level: "warning" });
}

async function saveWindows() {
  const r = await exec(`${appHome()}/mods/image-paste/clipimg.exe`, []);
  if (r.code !== 0 && r.code !== NO_IMAGE) {
    notify({ title: "그림 저장 실패", body: (r.stderr || "").slice(0, 200), level: "warning" });
  }
}

function isLocal(f) {
  const space = spaces().find((s) => s.id === f.space);
  if (space && space.machine) return false;
  return !(f.terminal ?? "").includes("/");
}

async function paste() {
  const f = focused();
  if (f && f.terminal && isLocal(f)) {
    if (window()?.platform === "macos") await saveMac();
    else await saveWindows();
  }
  run("terminal.paste");
}

export default class ImagePaste extends View {
  init(_props, cx) {
    cx.spawn(async () => {
      for (;;) {
        const c = await nextCommand();
        if (c !== "paste") continue;
        try {
          await paste();
        } catch (e) {
          notify({ title: "그림 붙여넣기 실패", body: String(e).slice(0, 200), level: "warning" });
          run("terminal.paste");
        }
      }
    });
  }

  render() {
    return div().size_full();
  }
}
