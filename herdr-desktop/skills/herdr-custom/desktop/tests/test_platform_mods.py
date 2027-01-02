"""플랫폼·앱 판별 기본 mod 원본으로 복제본을 실제로 만들어 본다 (0.35.0 — macOS 판이 Windows 판과 달라 깨졌던 일).

기본 mod 원본(앱이 깐 mods/<agents|spaces|files|tabs>/main.js)과 그 판의 선언 파일(gpui-kit.d.ts)을
tests/fixtures/<플랫폼>-<앱 판>/ 에 둔다(앱 코드라 저장소에 올리지 않음 — .gitignore). 원본마다 세 가지를 본다:
  1. 모든 패치가 걸린다(고칠 문장 못 찾음 0곳) — 선택 기능(resume-all·notes·branch·nav-history) 있음/없음 둘 다
  2. 앱이 내보내지 않는 이름을 import 하지 않는다(appcheck.missing_imports — 예: macOS 의 herdr.checking, gpui-base.ScrollHandle)
  3. 정의 안 된 이름이 없다(tsc TS2304 — 예: 대안 패치가 그 원본에 없는 변수 lead 를 씀). tsc 가 없으면 이것만 건너뜀
     (npm i -g typescript, 또는 HERDR_TSC=<tsc 경로>)

fixture 폴더 꼴(둘 중 하나):
  tests/fixtures/macos-0.1.21/mods/<agents|spaces|files|tabs>/main.js + mods/tabs/gpui-kit.d.ts ("herdr" 모듈까지 담긴 것)
  <HERDR_MOD_SRC>/mac-0121/<agents|spaces|files|tabs>.js + gpui-kit.d.ts   (test_app_0116.py 와 같은 꼴)
  platform.txt("macos"·"windows")가 있으면 그것, 없으면 폴더 이름에 mac 이 들어가면 macOS.
새 판을 넣으려면: 그 PC 의 ~/.config/herdr-app/mods/{agents,spaces,files,tabs}/main.js 와 mods/tabs/gpui-kit.d.ts 를 위 꼴로 복사.
다른 곳에 둔 원본은 HERDR_MOD_SRC=<폴더> 또는 HERDR_MOD_FIXTURES=<폴더>[;<폴더>] 로(그 아래 판 폴더들).
진짜 macOS 원본이 없으면 Windows 원본마다 make_mac_like_fixture.py 로 'macOS 판처럼' 바꾼 원본을 임시로 만들어 같이 본다.
tsc 검사는 복제본 4개(선택 mod 있음/없음 두 벌 — my-tabs 버튼 없음/전부)와 assets 의 우리 mod JS(nav-history 는 호환 층을 씌운 설치본)를
그 판 gpui-kit.d.ts 와 한 폴더에 두고 돌린다. 실패로 보는 것: TS2304·TS2552(정의 안 된 이름), TS2305·TS2724(모듈에 없는 이름),
TS2307(없는 모듈). 그 밖의 타입 경고는 원본에도 많아서 안 본다.

  python -m pytest herdr-desktop/skills/herdr-custom/desktop/tests/test_platform_mods.py -v
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
sys.path.insert(0, HERE)
import appcheck  # noqa: E402

BASES = ("agents", "spaces", "files", "tabs")
OPTIONAL_MODS = ("resume-all", "claude-notes", "claude-branch", "dictation", "nav-history")  # 있으면 my-tabs 에 버튼·패치가 더 걸림
JSCONFIG = {"compilerOptions": {"target": "ES2022", "module": "ES2022", "moduleResolution": "bundler", "lib": ["ES2022"],
                                "allowJs": True, "checkJs": True, "strict": False, "noEmit": True, "skipLibCheck": True}}
FAIL_CODES = ("TS2304", "TS2552", "TS2305", "TS2724", "TS2307")
TS_ERROR = re.compile(r"^(.*?)\(\d+,\d+\): error (TS\d+): (.*)$", re.M)
ASSETS = os.path.join(os.path.dirname(HERE), "assets")


def base_js(fixture: str, base: str):
    for p in (os.path.join(fixture, "mods", base, "main.js"), os.path.join(fixture, base + ".js")):
        if os.path.exists(p):
            return p
    return None


def fixture_dirs() -> list:
    extra = [os.environ.get("HERDR_MOD_SRC", "")] + os.environ.get("HERDR_MOD_FIXTURES", "").split(os.pathsep)
    roots = [os.path.join(HERE, "fixtures")] + [p for p in extra if p]
    found = []
    for root in roots:
        for d in sorted(glob.glob(os.path.join(root, "*"))):
            if all(base_js(d, b) for b in BASES):
                found.append(d)
    return found


def mac_like_dirs(found: list) -> list:
    """진짜 macOS 원본이 없으면 Windows 원본마다 'macOS 판처럼' 바꾼 원본을 임시 폴더에 만든다(make_mac_like_fixture.py).
    보고된 macOS 차이만 흉내 내므로 진짜 원본 시험을 대신하지는 못하지만, 맥이 없는 PC 에서도 [mac] 대안이 걸리는지·
    lead 같은 정의 안 된 이름이 없는지는 본다. 흉내가 어긋나면(Windows 원본이 바뀜) 그 까닭으로 실패한다."""
    if any(platform_of(d) == "macos" and "like" not in os.path.basename(d) for d in found):
        return []
    import tempfile
    import make_mac_like_fixture as mk
    out = []
    for d in found:
        if platform_of(d) != "windows":
            continue
        dest = os.path.join(tempfile.mkdtemp(prefix="herdr-mac-like-"), "macos-like-from-" + os.path.basename(d))
        try:
            mk.main(d, dest)
        except SystemExit as e:
            MAC_LIKE_ERRORS.append("%s: %s" % (os.path.basename(d), e.code))
            continue
        out.append(dest)
    return out




def platform_of(fixture: str) -> str:
    try:
        with open(os.path.join(fixture, "platform.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "macos" if "mac" in os.path.basename(fixture).lower() else "windows"


MAC_LIKE_ERRORS = []
FIXTURES = fixture_dirs()
FIXTURES = FIXTURES + mac_like_dirs(FIXTURES)


def tsc_cmd():
    found = os.environ.get("HERDR_TSC") or shutil.which("tsc")
    return [found] if found else None


def fake_home(tmp, fixture: str, with_optional: bool) -> str:
    home = os.path.join(tmp, "home")
    for b in BASES:
        os.makedirs(os.path.join(home, "mods", b))
        shutil.copy(base_js(fixture, b), os.path.join(home, "mods", b, "main.js"))
    for name in OPTIONAL_MODS if with_optional else ():
        os.makedirs(os.path.join(home, "mods", name))
        with open(os.path.join(home, "mods", name, "main.js"), "w", encoding="utf-8") as f:
            f.write("//\n")
    return home


def build(tmp, fixture: str, with_optional: bool) -> tuple:
    home = fake_home(str(tmp), fixture, with_optional)
    out = os.path.join(str(tmp), "out")
    env = {**os.environ, "HERDR_APP_HOME": home, "PYTHONIOENCODING": "utf-8",
           "HERDR_CUSTOM_PLATFORM": "darwin" if platform_of(fixture) == "macos" else "win32"}
    r = subprocess.run([sys.executable, os.path.join(HERE, "platform_build.py"), out], capture_output=True, env=env, timeout=120)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    return json.loads(r.stdout.decode("utf-8")), out


def dts_of(fixture: str) -> str:
    for p in (os.path.join(fixture, "mods", "tabs", "gpui-kit.d.ts"), os.path.join(fixture, "gpui-kit.d.ts"),
              os.path.join(fixture, "tabs__gpui-kit.d.ts")):
        if os.path.exists(p):
            return p
    pytest.skip("fixture 에 gpui-kit.d.ts 없음: " + fixture)


def exports_of(fixture: str) -> dict:
    herdr = os.path.join(fixture, "herdr.d.ts")
    out = appcheck.exports_from(open(herdr, encoding="utf-8").read() if os.path.exists(herdr) else None, None)
    out.update(appcheck.exports_from(None, open(dts_of(fixture), encoding="utf-8").read()))
    return out


ids = [os.path.basename(f) for f in FIXTURES]


@pytest.mark.skipif(not FIXTURES, reason="tests/fixtures 에 기본 mod 원본 없음(앱 코드라 저장소엔 안 올림)")
@pytest.mark.parametrize("fixture", FIXTURES, ids=ids)
@pytest.mark.parametrize("with_optional", [True, False], ids=["optional-mods", "bare"])
def test_all_patches_apply_and_imports_exist(tmp_path, fixture, with_optional):
    result, out = build(tmp_path, fixture, with_optional)
    assert result == {c: "ok" for c in result} and len(result) == 4, result
    exports = exports_of(fixture)
    bad = {c: appcheck.missing_imports(open(os.path.join(out, c, "main.js"), encoding="utf-8").read(), exports) for c in result}
    assert not any(bad.values()), bad


def asset_mods() -> dict:
    """우리 mod 폴더 → {파일 이름: 내용}. nav-history 는 설치 때처럼 호환 층을 씌운다."""
    import install_nav_history as nh
    out = {}
    for d in sorted(os.listdir(ASSETS)):
        js = sorted(n for n in os.listdir(os.path.join(ASSETS, d)) if n.endswith(".js"))
        if not js:
            continue
        files = {n: open(os.path.join(ASSETS, d, n), "rb").read() for n in js}
        if d == "nav-history":
            files["main.js"] = nh.compat_main(files["main.js"])
        out[d] = files
    return out


def tsc_failures(folder: str, dts: str) -> list:
    shutil.copy(dts, os.path.join(folder, "gpui-kit.d.ts"))
    with open(os.path.join(folder, "jsconfig.json"), "w", encoding="utf-8") as f:
        json.dump(JSCONFIG, f)
    r = subprocess.run(tsc_cmd() + ["-p", os.path.join(folder, "jsconfig.json"), "--pretty", "false"],
                       capture_output=True, timeout=300, shell=os.name == "nt")
    text = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    assert "error TS5" not in text and r.returncode in (0, 1, 2), text[:500]  # 설정 오류면 검사가 안 돈 것
    return sorted({"%s %s: %s" % (os.path.basename(f), code, msg.strip()[:120])
                   for f, code, msg in TS_ERROR.findall(text) if code in FAIL_CODES and not f.endswith(".d.ts")})


@pytest.mark.skipif(not FIXTURES, reason="tests/fixtures 에 기본 mod 원본 없음")
@pytest.mark.skipif(not tsc_cmd(), reason="tsc 없음(npm i -g typescript 또는 HERDR_TSC)")
@pytest.mark.parametrize("fixture", FIXTURES, ids=ids)
@pytest.mark.parametrize("with_optional", [True, False], ids=["optional-mods", "bare"])
def test_no_undefined_names(tmp_path, fixture, with_optional):
    result, out = build(tmp_path, fixture, with_optional)
    dts = dts_of(fixture)
    problems = {clone: tsc_failures(os.path.join(out, clone), dts) for clone in result}
    if with_optional:  # assets 는 원본과 상관없으니 한 번만
        for name, files in asset_mods().items():
            d = os.path.join(str(tmp_path), "assets", name)
            os.makedirs(d)
            for n, data in files.items():
                with open(os.path.join(d, n), "wb") as f:
                    f.write(data)
            problems[name] = tsc_failures(d, dts)
    problems = {k: v for k, v in problems.items() if v}
    assert not problems, problems


def test_mac_like_fixture_could_be_made():
    assert not MAC_LIKE_ERRORS, MAC_LIKE_ERRORS


def test_fixture_folder_is_git_ignored():
    with open(os.path.join(HERE, "..", "..", "..", "..", ".gitignore"), encoding="utf-8") as f:
        assert "fixtures/" in f.read()
