// [herdr-custom claude-live] 우상단 Live — 화면 보기·음성 지시(live-screen)가 붙은 Claude 세션을 하나 둔다.
//
// 누르면: live 세션(이름표 claude.live=1, live-screen 이 켜질 때 스스로 붙임)이 있으면 그 창으로 간다.
// 없으면 보고 있는 탭과 같은 폴더·같은 권한 옵션으로, 바로 오른쪽 새 탭에서
//   claude --mcp-config <~/.claude/live-screen/live-screen.mcp.json> --dangerously-load-development-channels server:live-screen [옵션]
// 을 켠다. 말(Ctrl+F12)은 live 세션으로만 들어간다(live-screen 쪽 hc send).
// live-screen 본체(파이썬)는 install_claude_live.py 가 ~/.claude/live-screen/ 에 깐다 — 없으면 까닭을 보여 준다.
// 열 때: my-tabs 의 Live 버튼 → openOverlay({ mod: "claude-live", kind: "dialog", ... }).

import { View, div, svg } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { focused, terminals, panes, spaces, hc, exec, run, props, closeOverlay, theme, notify } from "herdr";
import * as herdrApi from "herdr";

const checking = typeof herdrApi.checking === "function" ? herdrApi.checking : () => false;

const WARN = "#e5a50a";
const LIVE_LABEL = "claude.live";
const CLAUDE_EXE_RE = /(^|[\\/])claude(\.exe)?$/i;
const NODE_RE = /^node(\.exe)?$/i;
const CLI_JS_RE = /claude-code[\\/].*cli\.m?js$/i;
const CHILD_DEPTH = 3; // 셸 → claude.exe 또는 셸 → cmd → node(npm 설치판)
const PS_TIMEOUT_MS = 15000;
// 새 live 세션에도 물려줄 옵션(claude-branch 와 같은 규칙 — mod 끼리 import 못 해서 복사). 세션을 정하는 옵션은 뺀다.
const KEEP_FLAGS = new Set(["--dangerously-skip-permissions", "--allow-dangerously-skip-permissions"]);
const KEEP_VALUE_FLAGS = new Set(["--permission-mode", "--model", "--add-dir", "--plugin-dir", "--settings"]);

// ---- 순수 함수(시험 대상) ----

// 살아 있는 live 세션 터미널(이 PC). 여럿이면 첫 번째.
export function findLive(list) {
  return [].concat(list ?? []).find((t) => t && t.state === "live" && !String(t.address ?? "").includes("/")
    && t.labels?.[LIVE_LABEL] === "1") ?? null;
}

export function keptFlags(argv) {
  const out = [];
  const args = Array.isArray(argv) ? argv.slice(1).map(String) : [];
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    const eq = a.indexOf("=");
    const name = eq > 0 ? a.slice(0, eq) : a;
    if (KEEP_FLAGS.has(a)) out.push(a);
    else if (KEEP_VALUE_FLAGS.has(name) && eq > 0) out.push(a);
    else if (KEEP_VALUE_FLAGS.has(a) && i + 1 < args.length && !args[i + 1].startsWith("-")) out.push(a, args[++i]);
  }
  return out;
}

export function liveArgv(mcpConfig, fgArgv) {
  return ["claude", "--mcp-config", mcpConfig, "--dangerously-load-development-channels", "server:live-screen",
    ...keptFlags(fgArgv)];
}

export function splitCommandLine(s) {
  const out = [];
  let cur = "", quoted = false, has = false;
  for (const ch of String(s ?? "")) {
    if (ch === '"') { quoted = !quoted; has = true; continue; }
    if (!quoted && /\s/.test(ch)) { if (has) { out.push(cur); cur = ""; has = false; } continue; }
    cur += ch; has = true;
  }
  if (has) out.push(cur);
  return out;
}

export function findClaudeArgv(list, rootPid) {
  const procs = [].concat(list ?? []).filter((p) => p && p.ProcessId);
  let level = [Number(rootPid)];
  for (let depth = 0; depth < CHILD_DEPTH && level.length; depth++) {
    const kids = procs.filter((p) => level.includes(Number(p.ParentProcessId)));
    for (const p of kids) {
      let argv = splitCommandLine(p.CommandLine);
      if (NODE_RE.test(String(p.Name ?? ""))) {
        const i = argv.findIndex((a) => CLI_JS_RE.test(a));
        if (i < 0) continue;
        argv = ["claude", ...argv.slice(i + 1)];
      }
      if (CLAUDE_EXE_RE.test(String(argv[0] ?? ""))) return argv;
    }
    level = kids.map((p) => Number(p.ProcessId));
  }
  return null;
}

// ---- 앱·PC 읽기 ----

const PS_CONFIG = "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false); "
  + "$p = Join-Path ([Environment]::GetFolderPath('UserProfile')) '.claude\\live-screen\\live-screen.mcp.json'; "
  + "if (Test-Path $p) { $p }";
const PS_LIST = "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false); "
  + "Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(claude|node|cmd|pwsh|powershell)(\\.exe)?$' } "
  + "| Select-Object ProcessId,ParentProcessId,Name,CommandLine | ConvertTo-Json -Compress";

async function mcpConfigPath() {
  const r = await exec("powershell", ["-NoProfile", "-Command", PS_CONFIG], { timeout: PS_TIMEOUT_MS });
  return r.code === 0 ? r.stdout.trim() : "";
}

async function terminalInfo(address) {
  const res = await hc(["get", address, "--json"]);
  if (res.code !== 0) throw new Error((res.stderr || res.stdout || "종료 코드 " + res.code).trim().slice(0, 160));
  return JSON.parse(res.stdout || "{}");
}

// 보고 있는 탭에서 돌던 claude 의 argv(권한·모델 옵션을 물려주려고). 셸이면 그 아래를 찾고, 없으면 null.
async function viewedClaudeArgv(info) {
  const fg = info.foreground ?? null;
  if (fg && Array.isArray(fg.argv) && CLAUDE_EXE_RE.test(String(fg.argv[0] ?? ""))) return fg.argv;
  const pid = Number((fg ?? info)?.pid);
  if (!pid) return null;
  const res = await exec("powershell", ["-NoProfile", "-Command", PS_LIST], { timeout: PS_TIMEOUT_MS });
  if (res.code !== 0 || !res.stdout.trim()) return null;
  return findClaudeArgv(JSON.parse(res.stdout.trim()), pid);
}

export default class ClaudeLive extends View {
  init(_props, cx) {
    this.error = null;
    this.status = "live 세션을 찾는 중…";
    this.handle = cx.focus_handle();
    this.handle.focus();
    if (checking()) return;
    const live = findLive(terminals());
    if (live) {
      if (panes().some((p) => p.terminal === live.address)) {
        run("pane.focus", { terminal: live.address });
        closeOverlay(props().overlay);
        return;
      }
      this.error = "live 세션(" + live.address + ")이 화면 밖에 있습니다. hc attach " + live.address + " 로 붙이거나 그 세션을 끈 뒤 다시 누르세요.";
      return;
    }
    const f = focused();
    const address = f?.terminal ?? f?.shown ?? null;
    if (address && String(address).includes("/")) {
      this.error = "live 는 이 PC 에서만 켭니다. 이 PC 의 탭을 누른 뒤 다시 누르세요.";
      return;
    }
    this.status = "새 탭에서 live 세션을 켜는 중…";
    cx.spawn(async (cx) => {
      try {
        const mcp = await mcpConfigPath();
        if (!mcp) throw new Error("live-screen 이 안 깔려 있습니다 — setup.py --apply claude-live 로 까세요.");
        const info = address ? await terminalInfo(address).catch(() => ({})) : {};
        const argv = liveArgv(mcp, await viewedClaudeArgv(info).catch(() => null));
        const args = { argv, focus: true };
        const folder = info.foreground?.cwd || info.cwd || f?.cwd;
        if (folder) args.folder = folder;
        if (f?.space) args.space = f.space;
        run("tab.new", args);
        notify({ title: "live 세션을 새 탭에 켰습니다", level: "success",
          body: "경고 창이 뜨면 'I am using this for local development' 를 고르세요. 그 뒤 Ctrl+F12 로 말하면 이 세션에 들어갑니다." });
        closeOverlay(props().overlay);
      } catch (e) {
        this.error = "live 세션을 못 켰습니다: " + String(e?.message ?? e).slice(0, 220);
        cx.notify();
      }
    });
  }

  render() {
    const t = theme();
    return v_flex().id("claude-live").track_focus(this.handle)
      .on_key_down((e, cx) => {
        if (e.key !== "escape" && e.key !== "enter") return;
        closeOverlay(props().overlay);
        cx.stop_propagation();
      })
      .size_full().min_h(0).p(16).gap(10).rounded(8).bg(t.popover).text_size(13)
      .child(h_flex().items_center().gap(8)
        .child(svg("mods/claude-live/live.svg").size(16).text_color(t.foreground))
        .child(div().flex_1().text_size(15).font_semibold().text_color(t.foreground).child("Claude live (화면·음성)"))
        .child(div().text_size(11).text_color(t.dim).child("Esc")))
      .child(div().text_size(12).text_color(this.error ? WARN : t.muted).child(this.error ?? this.status));
  }
}
