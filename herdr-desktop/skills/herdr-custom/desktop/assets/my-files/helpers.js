// ---- [herdr-custom my-files] 경로 이동·받기·열기·따라가기 ----
// scripts/install_my_files.py 가 원본 files mod 의 "const key = …" 줄 앞에 끼워 넣는 코드(이 파일만으로는 안 돈다).
// 원격 기기(mac·Linux) 파일은 hc(herdr 연결)로 이 컴퓨터에 받아 기본 프로그램으로 연다 — 새 포트·외부 전송 없음.
const mfChecking = typeof herdrApi.checking === "function" ? herdrApi.checking : () => false; // 앱 0.1.16+

// 경로 입력으로 옮겨 간 폴더: 그 탭(기준 위치)에 있는 동안만 유효
let mfJump = null;
function location() {
  const base = baseLocation();
  if (mfJump && mfJump.base === JSON.stringify(base)) return { ...base, cwd: mfJump.cwd, jumped: true };
  return base;
}
function mfJumpTo(cwd) { mfJump = cwd ? { base: JSON.stringify(baseLocation()), cwd } : null; }

const MF_DL_KEY = "my-files.downloads"; // {"<기기>|<원격 경로>": {local, size, mtime, at, changedAt, follow}}
const MF_LAST_DIR = "my-files.lastDir"; // 마지막에 저장한 폴더(처음엔 Downloads)
const MF_CLICK_PREVIEW = "my-files.clickPreview"; // true 면 이 컴퓨터 파일 클릭 = 글자 미리보기(원본 files 동작)
const MF_FOLLOW_MS = 3000; // 따라가기 확인 간격
const MF_FOLLOW_DAYS = 7; // 이만큼 안 바뀐 파일은 확인하지 않음
const MF_WARN_BYTES = 20 * 1024 * 1024; // 넘으면 받기 전에 알림
const MF_MAX_BYTES = 100 * 1024 * 1024; // 넘으면 안 받음(base64 를 통째로 메모리에 올림)
const MF_DIALOG_MS = 600000; // 저장 창·받기 최대 대기
const MF_CHANGED_MS = 2500; // "바뀐 파일을 받았습니다" 알림 시간
const MF_UNIX_RE = /^(Darwin|Linux)\b/;

const mfIsWin = () => window()?.platform === "windows";
const mfBaseName = p => String(p).split(/[\\/]/).filter(Boolean).pop() ?? "file";
const mfParentDir = p => String(p).replace(/[\\/][^\\/]*$/, "") || "/";
const mfPsq = s => "'" + String(s).replace(/['‘’‚‛]/g, "$&$&") + "'";
const mfWinPath = p => mfIsWin() ? String(p).replace(/\//g, "\\") : p;
const mfKey = (on, full) => (on ?? "") + "|" + full;
const mfSplitKey = k => { const i = k.indexOf("|"); return { on: k.slice(0, i), full: k.slice(i + 1) }; };
const mfMB = n => (n / 1048576).toFixed(1) + "MB";
function mfDownloads() { return shared(MF_DL_KEY) ?? {}; }
function mfRemember(on, full, rec) { setShared(MF_DL_KEY, { ...mfDownloads(), [mfKey(on, full)]: rec }); }
function mfChangedNote(local) {
  notify({ title: "바뀐 파일을 받았습니다", body: mfBaseName(local) + " — 새로고침하면 보입니다", level: "info", timeout: MF_CHANGED_MS });
}

// 원격 파일 여러 개의 크기·수정 시각을 한 번에(없는 파일은 "x x")
const MF_STAT_SH = 'case "$(uname)" in Darwin) for p; do if [ -e "$p" ]; then stat -f "%z %m" "$p"; else echo "x x"; fi; done;; *) for p; do if [ -e "$p" ]; then stat -c "%s %Y" "$p"; else echo "x x"; fi; done;; esac';
function mfParseStats(stdout) {
  return String(stdout).trim().split("\n").map(l => {
    const [a, b] = l.trim().split(/\s+/);
    return a === "x" || a === undefined || a === "" ? null : { size: Number(a), mtime: Number(b) };
  });
}
async function mfRemoteStats(paths, on) {
  const r = await exec("sh", ["-c", MF_STAT_SH, "x", ...paths], { on });
  if (r.code !== 0) throw new Error(r.stderr || "파일 정보를 못 읽음");
  return mfParseStats(r.stdout);
}
async function mfRemoteStat(full, on) {
  const [st] = await mfRemoteStats([full], on);
  if (!st) throw new Error("원격에서 파일을 찾지 못함: " + full);
  return st;
}

// 받기는 원격에 sh·stat·base64 가 있어야 한다 → mac·Linux 기기만. 답(true 또는 까닭)은 기기마다 기억, 연결 실패는 기억하지 않음
const mfUnix = new Map();
async function mfCheckUnix(on) {
  if (mfUnix.has(on)) return mfUnix.get(on);
  let r;
  try { r = await exec("sh", ["-c", "uname"], { on }); }
  catch (_e) { return on + " 에서 sh 를 못 돌림 — 받기는 mac·Linux 기기만 됩니다(Windows 기기는 아직 안 됨)"; }
  const ans = r.code === 0 && MF_UNIX_RE.test(r.stdout.trim()) ? true
    : on + " 는 mac·Linux 기기가 아니라서 받을 수 없습니다(uname: " + (r.stdout.trim() || r.stderr.trim() || "?").slice(0, 40) + ")";
  mfUnix.set(on, ans);
  return ans;
}

// 따라가기: 받아 둔 파일을 원격 원본에 맞춰 MF_FOLLOW_MS 마다 확인, 바뀌면 같은 자리에 덮어쓰고 작은 알림.
// 패널 사본이 여럿이어도 같은 VM 이라 한 번만 돌게 막는다.
const mfPoll = globalThis[Symbol.for("my-files.follow")] ??= { at: 0, running: false };
function mfFollowGroups(all, now) {
  const byMachine = new Map();
  for (const [k, rec] of Object.entries(all)) {
    if (!rec || rec.follow === false || now - (rec.changedAt ?? rec.at ?? 0) > MF_FOLLOW_DAYS * 86400000) continue;
    const { on, full } = mfSplitKey(k);
    if (!on) continue;
    if (!byMachine.has(on)) byMachine.set(on, []);
    byMachine.get(on).push({ k, full, rec });
  }
  return byMachine;
}
async function mfFollowTick() {
  if (mfChecking() || mfPoll.running || Date.now() - mfPoll.at < MF_FOLLOW_MS - 500) return;
  mfPoll.running = true; mfPoll.at = Date.now();
  try {
    for (const [on, items] of mfFollowGroups(mfDownloads(), Date.now())) {
      if (mfUnix.has(on) && mfUnix.get(on) !== true) continue;
      let sts;
      try { sts = await mfRemoteStats(items.map(x => x.full), on); } catch (_e) { continue; }
      for (let j = 0; j < items.length; j++) {
        const { k, full, rec } = items[j], st = sts[j];
        if (!st || (st.size === rec.size && st.mtime === rec.mtime) || st.size > MF_MAX_BYTES) continue;
        if (!(await mfLocalExists(rec.local))) continue;
        try {
          await mfFetchTo(on, full, rec.local);
          setShared(MF_DL_KEY, { ...mfDownloads(), [k]: { ...rec, ...st, changedAt: Date.now() } });
          mfChangedNote(rec.local);
        } catch (_e) { /* 다음 차례에 다시 */ }
      }
    }
  } finally { mfPoll.running = false; }
}

// 다른 이름으로 저장 창(폴더·이름). 같은 이름이 있으면 "이름 (1).확장자" 를 미리 넣는다. 취소하면 null
async function mfSaveAs(name) {
  const dir = shared(MF_LAST_DIR) ?? "";
  if (mfIsWin()) {
    const ps = "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); & { param($name,$dir) Add-Type -AssemblyName System.Windows.Forms; Add-Type -AssemblyName System.Drawing; if(-not $dir -or -not (Test-Path -LiteralPath $dir)){ $dir = Join-Path ([Environment]::GetFolderPath('UserProfile')) 'Downloads' }; $b=[IO.Path]::GetFileNameWithoutExtension($name); $e=[IO.Path]::GetExtension($name); $n=$name; $i=1; while(Test-Path -LiteralPath (Join-Path $dir $n)){ $n = $b + ' (' + $i + ')' + $e; $i++ }; $f = New-Object System.Windows.Forms.Form; $f.TopMost=$true; $f.ShowInTaskbar=$false; $f.StartPosition='Manual'; $f.Location = New-Object System.Drawing.Point(-2000,-2000); $f.Size = New-Object System.Drawing.Size(1,1); $f.Show(); $f.Activate(); $d = New-Object System.Windows.Forms.SaveFileDialog; $d.InitialDirectory=$dir; $d.FileName=$n; $d.Filter='All files (*.*)|*.*'; $d.OverwritePrompt=$true; $d.Title='Save as'; if($d.ShowDialog($f) -eq [System.Windows.Forms.DialogResult]::OK){ [Console]::Out.Write($d.FileName) }; $f.Close() } " + mfPsq(name) + " " + mfPsq(dir);
    const r = await exec("powershell", ["-NoProfile", "-STA", "-Command", ps], { timeout: MF_DIALOG_MS });
    if (r.code !== 0) throw new Error(r.stderr.trim() || "저장 창을 열지 못함");
    return r.stdout.trim() || null;
  }
  const r = await exec("sh", ["-c", MF_SAVE_SH, "x", name, dir], { timeout: MF_DIALOG_MS });
  return r.code === 0 ? (r.stdout.trim() || null) : null;
}
const MF_SAVE_SH = 'd="$2"; [ -d "$d" ] || d="$HOME/Downloads"; b="${1%.*}"; e=""; [ "$b" != "$1" ] && e=".${1##*.}"; n="$1"; i=1; while [ -e "$d/$n" ]; do n="$b ($i)$e"; i=$((i+1)); done; osascript -e "on run argv" -e "POSIX path of (choose file name with prompt \\"Save as\\" default name (item 1 of argv) default location (POSIX file (item 2 of argv)))" -e "end run" "$n" "$d" 2>/dev/null';
async function mfLocalExists(p) {
  if (mfIsWin()) {
    const r = await exec("powershell", ["-NoProfile", "-Command", "Test-Path -LiteralPath " + mfPsq(p)]);
    return r.stdout.trim() === "True";
  }
  return (await exec("test", ["-e", p])).code === 0;
}
// 원격 → 이 컴퓨터: hc exec --on <기기> -- base64 -i <경로> 를 받아 디코드. 받다가 실패하면 원래 파일을 안 건드린다
const MF_FETCH_SH = 't=$(mktemp) || exit 1; hc exec --on "$1" -- base64 -i "$2" > "$t" || { rm -f "$t"; exit 1; }; case "$(uname)" in Darwin) base64 -D -i "$t" -o "$3";; *) base64 -d "$t" > "$3";; esac; c=$?; rm -f "$t"; exit $c';
async function mfFetchTo(on, full, dest) {
  if (mfIsWin()) {
    const ps = "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); & { param($m,$r,$d) $hc=(Get-Command hc -ErrorAction SilentlyContinue).Source; if(-not $hc){$hc=Join-Path $env:LOCALAPPDATA 'Programs\\herdr-core\\hc.exe'}; $o = & $hc exec --on $m -- base64 -i $r; if($LASTEXITCODE -ne 0){ throw ('받기 실패: ' + ($o -join ' ')) }; [IO.File]::WriteAllBytes($d,[Convert]::FromBase64String(($o -join ''))) } " + mfPsq(on) + " " + mfPsq(full) + " " + mfPsq(dest);
    const r = await exec("powershell", ["-NoProfile", "-Command", ps], { timeout: MF_DIALOG_MS });
    if (r.code !== 0) throw new Error(r.stderr.trim() || "받기 실패");
    return;
  }
  const r = await exec("sh", ["-c", MF_FETCH_SH, "x", on, full, dest], { timeout: MF_DIALOG_MS });
  if (r.code !== 0) throw new Error(r.stderr.trim() || "받기 실패");
}
async function mfOpenLocal(p) {
  if (mfIsWin()) await exec("explorer.exe", [mfWinPath(p)]);
  else await exec("sh", ["-c", 'if [ "$(uname)" = Darwin ]; then open "$1"; else xdg-open "$1"; fi', "x", p]);
}
async function mfRevealLocal(p) {
  if (mfIsWin()) await exec("explorer.exe", ["/select," + mfWinPath(p)]);
  else await exec("sh", ["-c", 'if [ "$(uname)" = Darwin ]; then open -R "$1"; else xdg-open "$(dirname "$1")"; fi', "x", p]);
}
// 경로 입력: 지금 탭의 기기에서 찾는다 → ["d"|"f"|"x", 전체 경로]
const MF_RESOLVE_SH = 'p="$1"; case "$p" in "~") p="$HOME";; "~/"*) p="$HOME/${p#??}";; esac; if [ -d "$p" ]; then printf "d\\n%s" "$(cd "$p" && pwd)"; elif [ -f "$p" ]; then printf "f\\n%s" "$(cd "$(dirname "$p")" && pwd)/$(basename "$p")"; else echo x; fi';
async function mfResolve(raw, on) {
  if (!on && mfIsWin()) {
    const r = await exec("powershell", ["-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); & { param($p) if($p -eq '~' -or $p.StartsWith('~/') -or $p.StartsWith('~\\')){ $p = $HOME + $p.Substring(1) }; if(Test-Path -LiteralPath $p -PathType Container){'d'; (Resolve-Path -LiteralPath $p).ProviderPath} elseif(Test-Path -LiteralPath $p -PathType Leaf){'f'; (Resolve-Path -LiteralPath $p).ProviderPath} else {'x'} } " + mfPsq(raw)]);
    return r.stdout.trim().split(/\r?\n/);
  }
  const r = await exec("sh", ["-c", MF_RESOLVE_SH, "x", raw], { on });
  return r.stdout.trim().split("\n");
}
// ---- [herdr-custom my-files] 끝 ----

