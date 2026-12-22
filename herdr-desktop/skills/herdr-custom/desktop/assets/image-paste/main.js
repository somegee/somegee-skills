// Ctrl+V (macOS Cmd+V), Ctrl+Shift+V. Remote transfers use Herdr.
import { View, div } from "gpui-kit";
import { focused, spaces, terminals, exec, run, appHome, nextCommand, notify, window } from "herdr";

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

function isLocal(f) {
  const space = spaces().find((s) => s.id === f.space);
  if (space && space.machine) return false;
  return !(f.terminal ?? "").includes("/");
}

async function paste() {
  const f = focused();
  if (!f?.terminal) return;
  if (!isLocal(f)) return run("terminal.paste");

  if (window()?.platform === "macos") {
    await saveMac();
    if (focused()?.terminal === f.terminal) run("terminal.paste");
    return;
  }

  const agent = () => {
    const t = terminals().find((item) => item.address === f.terminal);
    return t?.report?.app ?? t?.status?.app ?? t?.agent ?? t?.program?.key;
  };
  const originalAgent = agent();
  const codex = originalAgent === "codex";
  const helper = codex ? "has-image.exe" : "clipimg.exe";
  const r = await exec(`${appHome()}/mods/image-paste/${helper}`, []);
  if (focused()?.terminal !== f.terminal || agent() !== originalAgent) return;
  if (r.code !== 0 && r.code !== NO_IMAGE) {
    notify({ title: "클립보드 확인 실패", body: (r.stderr || "").slice(0, 200), level: "warning" });
    return;
  }
  if (codex && r.code === 0) {
    return run("terminal.send_key", { keys: "alt-v", terminal: f.terminal });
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
        }
      }
    });
  }

  render() {
    return div().size_full();
  }
}
