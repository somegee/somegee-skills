// [herdr-custom claude-branch] 보고 있는 Claude 세션을 새 탭에 갈래(branch)로 띄운다.
//
// claude 안 /branch 는 지금 창이 새 갈래로 넘어가서, 원래 세션을 계속 쓰려면 다른 터미널에서 --resume 해야 했다.
// 이 mod 는 반대로 지금 탭은 그대로 두고, 바로 오른쪽 새 탭에서
//   claude --resume <지금 세션 id> --fork-session [지금 claude 를 켤 때 쓴 권한·모델 옵션]
// 을 실행한다. 갈래 이름은 --name "<원래 이름>_br"(이미 있으면 _br2 …) — 탭·/resume 목록에서 원래 세션과 구분된다.
// (--fork-session = 대화를 복사해 새 세션 id 로 엶 — /branch 와 같은 일). 슬래시 명령을 치지 않으므로
// Claude 가 일하는 중에도 된다.
//
// 세션 id 는 이름표 claude.session(herdr-desktop 훅), 옵션·폴더는 그 터미널에서 지금 도는 claude 프로세스
// (hc get --json 의 foreground.argv·cwd)에서 읽는다. 셸에 claude 를 쳐서 켠 탭은 foreground 가 셸로 잡힐 수 있어
// 셸 아래(3단계까지) claude 프로세스의 명령줄을 읽는다(폴더는 셸 cwd) — Windows 는 PowerShell Win32_Process, macOS·Linux 는 ps.
// 다른 기기(원격, 주소 '<기기>/tNN') 탭도 된다(0.20.3): 그 기기 공간에 tab.new 하면 그 기기에서 돈다. 이름표·hc get 은
// 원격 주소 그대로 읽고, foreground 가 셸이면 그 기기에서 ps 로 셸 아래 claude 를 찾는다(Linux 등 ps 가 있는 기기).
// 열 때: my-tabs 의 Branch 버튼 → openOverlay({ mod: "claude-branch", kind: "dialog", ... }).
// 열리자마자 갈래를 만들고, 되면 알림을 띄우고 닫힌다. 안 되면 까닭을 보여 준다(Esc 로 닫힘).

import { View, div, svg } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { focused, terminals, spaces, hc, exec, run, props, closeOverlay, theme, notify, window } from "herdr";
import * as herdrApi from "herdr";

// checking() 은 앱 0.1.16 부터 있다. 이름으로 import 하면 0.1.15 에선 mod 가 아예 안 뜬다 → 없으면 늘 false.
const checking = typeof herdrApi.checking === "function" ? herdrApi.checking : () => false;

const SESSION_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const CLAUDE_EXE_RE = /(^|[\\/])claude(\.exe)?$/i;
const WARN = "#e5a50a";
// 갈래에도 그대로 물려줄 옵션. 세션을 정하는 옵션(--resume·--continue·--session-id·-p 등)과 첫 메시지는 뺀다.
const KEEP_FLAGS = new Set(["--dangerously-skip-permissions", "--allow-dangerously-skip-permissions"]);
const KEEP_VALUE_FLAGS = new Set(["--permission-mode", "--model", "--add-dir", "--plugin-dir", "--settings", "--mcp-config"]);

// ---- 순수 함수(시험 대상) ----

export function isClaudeProcess(fg) {
  return Boolean(fg) && Array.isArray(fg.argv) && CLAUDE_EXE_RE.test(String(fg.argv[0] ?? ""));
}

// 지금 claude 의 argv 에서 물려줄 옵션만 골라낸다(--x=v 꼴도 받음).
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

// 터미널 제목(= Claude 세션 이름) → 갈래 이름의 바탕. 일하는 중 표시(✳·점자 스피너)는 떼고, 이름 없는 기본 제목은 버린다.
const GENERIC_TITLE_RE = /^(claude( code)?|claude · .*)$/i;
export function baseTitle(raw) {
  const s = String(raw ?? "").replace(/^[\u2800-\u28FF\u2733\u273B\u2736\u273D\u2722·*\s]+/, "").trim();
  return s && !GENERIC_TITLE_RE.test(s) ? s : null;
}

// 원래 이름 + "_br". 이미 쓰는 이름이면 _br2, _br3 … 갈래의 갈래(이름이 _brN 으로 끝남)는 뒤 번호만 올린다.
export function branchName(base, taken) {
  if (!base) return null;
  const root = base.replace(/_br\d*$/, "");
  const used = new Set((taken ?? []).map(String));
  for (let n = 1; n < 100; n++) {
    const name = root + (n === 1 ? "_br" : "_br" + n);
    if (name !== base && !used.has(name)) return name;
  }
  return null;
}

export function branchArgv(session, fgArgv, name) {
  return ["claude", "--resume", session, "--fork-session", ...(name ? ["--name", name] : []), ...keptFlags(fgArgv)];
}

// Windows 는 셸에 claude 를 쳐서 켠 탭의 foreground 가 셸(pwsh)로 잡힌다 → 셸 아래 claude 프로세스를 찾는다.
// Win32_Process.CommandLine 을 argv 로 나눈다(큰따옴표로 묶인 공백 경로까지).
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

const CHILD_DEPTH = 3; // 셸 → claude.exe(네이티브) 또는 셸 → cmd(claude.cmd) → node(npm 설치판)
const NODE_RE = /^node(\.exe)?$/i;
const CLI_JS_RE = /claude-code[\\/].*cli\.m?js$/i;

// 프로세스 목록 [{ProcessId, ParentProcessId, Name, CommandLine}] 에서 rootPid 아래(CHILD_DEPTH 단계까지) claude 의 argv.
export function findClaudeArgv(list, rootPid) {
  const procs = [].concat(list ?? []).filter((p) => p && p.ProcessId);
  let level = [Number(rootPid)];
  for (let depth = 0; depth < CHILD_DEPTH && level.length; depth++) {
    const kids = procs.filter((p) => level.includes(Number(p.ParentProcessId)));
    for (const p of kids) {
      let argv = splitCommandLine(p.CommandLine);
      if (NODE_RE.test(String(p.Name ?? ""))) { // npm 설치판: node …\claude-code\cli.js <옵션>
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

// 셸 아래 claude 를 찾을 도구: 이 PC 가 Windows 면 PowerShell(Win32_Process), 그 밖(macOS·Linux)과 원격 기기는 ps (0.35.0).
export function processLister(platform, machine) {
  return !machine && platform === "windows" ? "powershell" : "ps";
}

// 원격 주소 '<기기>/tNN' 의 기기 이름. 이 PC 터미널이면 null.
export function machineOf(address) {
  const s = String(address ?? "");
  const i = s.lastIndexOf("/");
  return i > 0 ? s.slice(0, i) : null;
}

// `ps -eo pid=,ppid=,args=` 출력 → findClaudeArgv 가 읽는 꼴. Name 은 첫 낱말의 파일 이름.
export function psToProcs(text) {
  const out = [];
  for (const line of String(text ?? "").split(/\r?\n/)) {
    const m = line.match(/^\s*(\d+)\s+(\d+)\s+(.*)$/);
    if (!m) continue;
    const first = m[3].trim().split(/\s+/)[0] ?? "";
    out.push({ ProcessId: Number(m[1]), ParentProcessId: Number(m[2]), Name: first.split(/[\\/]/).pop(), CommandLine: m[3].trim() });
  }
  return out;
}

// ---- 지금 보고 있는 터미널 ----

function currentTarget() {
  const f = focused();
  const address = f?.terminal ?? f?.shown ?? null;
  if (!address) return { error: "보고 있는 터미널이 없습니다. Claude 탭을 누른 뒤 다시 누르세요." };
  const t = terminals().find((x) => x.address === address);
  const tab = spaces().flatMap((s) => s.tabs ?? []).find((tb) => tb.id === f?.tab);
  // 이름표는 terminals() 에 없으면 hc get 의 labels 로 다시 본다(원격 터미널).
  return { address, machine: machineOf(address), session: t?.labels?.["claude.session"] ?? null,
    space: f?.space ?? null, cwd: f?.cwd ?? null, tabName: tab?.named ? tab.name : null };
}

async function terminalInfo(address) {
  const res = await hc(["get", address, "--json"]);
  if (res.code !== 0) throw new Error((res.stderr || res.stdout || `종료 코드 ${res.code}`).trim().slice(0, 160));
  return JSON.parse(res.stdout || "{}");
}

// foreground 가 셸이면 그 아래 claude 를 찾아 { argv, cwd } (cwd 는 셸 것 — Win32_Process 로는 자식 cwd 를 못 읽음).
const PS_LIST = "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false); "
  + "Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(claude|node|cmd|pwsh|powershell)(\\.exe)?$' } "
  + "| Select-Object ProcessId,ParentProcessId,Name,CommandLine | ConvertTo-Json -Compress";
const PS_TIMEOUT_MS = 15000;

const PS_ARGS = ["-eo", "pid=,ppid=,args="];

async function claudeUnder(shell, machine) {
  const pid = Number(shell?.pid);
  if (!pid) return null;
  if (processLister(window()?.platform, machine) === "ps") { // macOS·Linux 이 PC, 또는 다른 기기의 ps (Windows 기기면 실패 → null)
    const r = await exec("ps", PS_ARGS, machine ? { on: machine, timeout: PS_TIMEOUT_MS } : { timeout: PS_TIMEOUT_MS });
    if (r.code !== 0) return null;
    const found = findClaudeArgv(psToProcs(r.stdout), pid);
    return found ? { argv: found, cwd: shell.cwd } : null;
  }
  const res = await exec("powershell", ["-NoProfile", "-Command", PS_LIST], { timeout: PS_TIMEOUT_MS });
  if (res.code !== 0 || !res.stdout.trim()) return null;
  const argv = findClaudeArgv(JSON.parse(res.stdout.trim()), pid);
  return argv ? { argv, cwd: shell.cwd } : null;
}

function takenNames() {
  return spaces().flatMap((s) => (s.tabs ?? []).map((tb) => tb.name));
}

export default class ClaudeBranch extends View {
  init(_props, cx) {
    this.error = null;
    this.handle = cx.focus_handle();
    this.handle.focus();
    if (checking()) return;
    const target = currentTarget();
    if (target.error) { this.error = target.error; return; }
    cx.spawn(async (cx) => {
      try {
        const info = await terminalInfo(target.address);
        const codex = info.status?.app === "codex";
        const session = codex ? info.labels?.["codex.session"] : info.labels?.["claude.session"] ?? target.session;
        if (!session || !SESSION_RE.test(session)) {
          throw new Error("세션 이름표가 없습니다. 첫 메시지를 보내고 다시 시도하세요.");
        }
        let fg = codex ? (info.foreground ?? info) : info.foreground ?? null;
        if (!codex && !isClaudeProcess(fg)) fg = (await claudeUnder(fg ?? info, target.machine).catch(() => null)) ?? fg;
        if (!codex && !isClaudeProcess(fg)) throw new Error("이 탭에서 Claude 가 돌고 있지 않습니다. claude 를 켠 탭에서 누르세요.");
        const name = branchName(baseTitle(info.title) ?? baseTitle(target.tabName), takenNames());
        const args = { argv: codex ? ["codex", "--no-daemon", "fork", session] : branchArgv(session, fg.argv, name), focus: true };
        const folder = fg.cwd || target.cwd;
        if (folder) args.folder = folder;
        if (target.space) args.space = target.space;
        run("tab.new", args); // focus: true 면 지금 탭 바로 오른쪽에 생긴다. 원격 공간이면 그 기기에서 돈다
        notify({ title: name ? `갈래 '${name}' 를 새 탭에 열었습니다` : "갈래를 새 탭에 열었습니다", body: "원래 세션은 이 탭에 그대로 있습니다.", level: "success" });
        closeOverlay(props().overlay);
      } catch (e) {
        this.error = `갈래를 못 만들었습니다: ${String(e?.message ?? e).slice(0, 200)}`;
        cx.notify();
      }
    });
  }

  render() {
    const t = theme();
    return v_flex().id("claude-branch").track_focus(this.handle)
      .on_key_down((e, cx) => {
        if (e.key !== "escape" && e.key !== "enter") return;
        closeOverlay(props().overlay);
        cx.stop_propagation();
      })
      .size_full().min_h(0).p(16).gap(10).rounded(8).bg(t.popover).text_size(13)
      .child(h_flex().items_center().gap(8)
        .child(svg("mods/claude-branch/branch.svg").size(16).text_color(t.foreground))
        .child(div().flex_1().text_size(15).font_semibold().text_color(t.foreground).child("Claude 세션 갈래 만들기"))
        .child(div().text_size(11).text_color(t.dim).child("Esc")))
      .child(div().text_size(12).text_color(this.error ? WARN : t.muted)
        .child(this.error ?? "새 탭에서 지금 대화를 복사한 갈래를 여는 중…"));
  }
}
