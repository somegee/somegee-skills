"""dictation(말로 쓰기) — 설치·제거, 단축키·모델·도는 exe 바꾸기, my-tabs Voice 버튼, mod 의 순수 함수.

  python -m pytest herdr-desktop/skills/herdr-custom/desktop/tests/test_dictation.py
"""
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
DESKTOP = os.path.dirname(HERE)
ASSETS = os.path.join(DESKTOP, "assets", "dictation")
sys.path.insert(0, os.path.join(DESKTOP, "scripts"))
sys.path.insert(0, HERE)
import featurelib as fl  # noqa: E402
import install_dictation as dictation  # noqa: E402
import install_tabs_agent_name as tabs  # noqa: E402
from test_feature_status import home, run, tree  # noqa: E402,F401  같은 가짜 앱 폴더

NODE = shutil.which("node")
SCRIPT = "install_dictation.py"
ACTION = "dictation.toggle"


@pytest.fixture
def with_models(home):  # noqa: F811
    """모델을 이미 받아 둔 상태(크기만 맞는 빈 파일) — 시험이 인터넷을 안 쓰게."""
    folder = home / "data" / "dictation"
    folder.mkdir(parents=True)
    for model in dictation.MODELS:
        with open(folder / model.name, "wb") as f:
            f.truncate(model.size)
    return home


def keys_of(home):  # noqa: F811
    return json.loads((home / "keys.json").read_text(encoding="utf-8"))


def write_keys(home, keys):  # noqa: F811
    (home / "keys.json").write_text(json.dumps(keys), encoding="utf-8")


def light_tree(home):  # noqa: F811
    return {p: v for p, v in tree(home).items() if os.sep + "data" + os.sep not in p}


def test_install_twice_then_remove(with_models):
    home = with_models
    assert run(home, SCRIPT, "--status")[0] == fl.EXIT_CODES[fl.MISSING]
    code, out = run(home, SCRIPT)
    assert code == 0 and "바뀜 → 최신" in out, out
    mod = home / "mods" / "dictation"
    assert sorted(os.listdir(mod)) == sorted(dictation.FILES + dictation.EXES)
    assert keys_of(home)["global"]["ctrl-shift-m"] == ACTION
    assert (home / "layouts" / "my-main.json").read_text(encoding="utf-8").count('"mod": "dictation"') == 1

    before = light_tree(home)
    code, out = run(home, SCRIPT)
    assert code == 0 and "변경 없음" in out, out
    assert light_tree(home) == before

    code, out = run(home, SCRIPT, "--remove")
    assert code == 0, out
    assert not mod.exists() and ACTION not in json.dumps(keys_of(home))
    assert "dictation" not in (home / "layouts" / "my-main.json").read_text(encoding="utf-8")
    assert (home / "data" / "dictation" / "ko.tzf").exists()


def test_key_chosen_in_the_popup_is_kept(with_models):
    write_keys(with_models, {"global": {"f8": ACTION}, "terminal": {}})
    code, out = run(with_models, SCRIPT)
    assert code == 0, out
    assert keys_of(with_models)["global"] == {"f8": ACTION}


def test_default_key_used_by_something_else_is_left_alone(with_models):
    write_keys(with_models, {"global": {}, "terminal": {"ctrl-shift-m": "terminal.copy"}})
    code, out = run(with_models, SCRIPT)
    assert code == 0 and "이미 쓰는 키" in out, out
    assert keys_of(with_models) == {"global": {}, "terminal": {"ctrl-shift-m": "terminal.copy"}}
    assert run(with_models, SCRIPT, "--status")[0] == 0


def test_missing_model_is_stale_not_latest(with_models):
    run(with_models, SCRIPT)
    (with_models / "data" / "dictation" / "ko.tzf").write_bytes(b"half")
    code, out = run(with_models, SCRIPT, "--status")
    assert code == fl.EXIT_CODES[fl.STALE] and "모델 ko.tzf 없음" in out, out


@pytest.mark.skipif(os.name != "nt", reason="Windows 만: 도는 exe 는 못 덮는다")
def test_running_exe_is_replaced(tmp_path, monkeypatch):
    monkeypatch.setattr(dictation, "MOD_DIR", str(tmp_path))
    exe = tmp_path / "double-ctrl.exe"
    shutil.copyfile(os.path.join(os.environ["SystemRoot"], "System32", "waitfor.exe"), exe)
    old = subprocess.Popen([str(exe), "/t", "60", "herdr_dictation_test"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert not dictation.exe_state("double-ctrl.exe")
        dictation.put_exe("double-ctrl.exe")
        dictation.sweep_old_exes()
        assert dictation.exe_state("double-ctrl.exe")
    finally:
        old.kill()
        old.wait()
    dictation.sweep_old_exes()
    assert os.listdir(tmp_path) == ["double-ctrl.exe"]


def test_download_skips_blocked_and_wrong_files(monkeypatch):
    good = gzip.compress(b"model")
    model = dictation.Model("m", 5, hashlib.sha256(good).hexdigest())
    answers = iter([OSError("막힘"), good])

    def fake_fetch(_url):
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(dictation, "fetch", fake_fetch)
    assert dictation.download(model) == b"model"
    monkeypatch.setattr(dictation, "fetch", lambda _url: gzip.compress(b"other"))
    with pytest.raises(SystemExit) as stopped:
        dictation.download(model)
    assert "지문" in str(stopped.value)


def test_voice_button_only_when_mod_exists(tmp_path, monkeypatch):
    monkeypatch.setattr(tabs, "mod_js", lambda name: str(tmp_path / name / "main.js"))
    assert tabs.VOICE_ITEM not in json.dumps(tabs.patches(), ensure_ascii=False).replace('\\"', '"')
    (tmp_path / "dictation").mkdir()
    (tmp_path / "dictation" / "main.js").write_text("//", encoding="utf-8")
    bar = tabs.patches()[-1][1]
    assert bar.index(tabs.BAR_ADDONS) < bar.index(tabs.VOICE_ITEM) < bar.index('"files"')


def test_not_offered_on_macos(home, monkeypatch):  # noqa: F811
    monkeypatch.setenv("HERDR_CUSTOM_PLATFORM", "darwin")
    _code, out = run(home, "setup.py", "--choices", "--json")
    data = json.loads(out[out.index("{"):])
    assert "dictation" in [u["name"] for u in data["unsupported"]]


def test_shipped_exes_have_no_personal_paths():
    """공개 저장소 — 빌드한 PC 의 사용자 폴더 경로가 exe 에 남지 않게(native/dictation/build.py 로만 빌드)."""
    for name in dictation.EXES:
        with open(os.path.join(ASSETS, name), "rb") as f:
            data = f.read().lower()
        for word in (":\\users\\", ":/users/"):
            assert word.encode() not in data and word.encode("utf-16-le") not in data, name


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_mod_pure_functions(tmp_path):
    names = ("appHome keys readTextFile writeTextFile closeOverlay exec focused notify openOverlay run setShared shared "
             "layout nextCommand props settings spaces theme").split()
    stubs = {"herdr": "\n".join("export const %s = () => null;" % n for n in names),
             "gpui-kit": "export class View {}\nexport const div = () => {}, svg = () => {};",
             "gpui-base": "export const h_flex = () => {}, v_flex = () => {};"}
    for name, src in stubs.items():
        folder = tmp_path / "node_modules" / name
        folder.mkdir(parents=True)
        (folder / "package.json").write_text('{"type":"module","main":"i.js"}', encoding="utf-8")
        (folder / "i.js").write_text(src, encoding="utf-8")
    (tmp_path / "package.json").write_text('{"type":"module"}', encoding="utf-8")
    for name in dictation.FILES:
        shutil.copy(os.path.join(ASSETS, name), tmp_path)
    shutil.copy(os.path.join(HERE, "dictation.test.mjs"), tmp_path)
    r = subprocess.run([NODE, "--test", "dictation.test.mjs"], cwd=tmp_path, capture_output=True, timeout=60)
    assert r.returncode == 0, r.stdout.decode("utf-8", "replace")
