"""시험용: 가짜 앱 폴더(HERDR_APP_HOME)의 기본 mod 로 복제본 4개(my-agents·my-spaces·my-files·my-tabs)를 만들어 OUT 에 쓴다.
test_platform_mods.py 가 플랫폼·앱 판마다 subprocess 로 부른다(APP_HOME 은 import 때 정해져서 한 프로세스에서 못 바꿈).

  HERDR_APP_HOME=<가짜 앱 폴더> HERDR_CUSTOM_PLATFORM=darwin python platform_build.py <OUT>
결과: stdout 에 {"<복제본>": "ok" | "<못 만든 까닭>"} JSON. 파일은 OUT/<복제본>/main.js.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

import patchlib  # noqa: E402
import install_agents_name_only  # noqa: E402,F401  import 하면 patchlib.BUILDERS 에 등록된다
import install_spaces_tree  # noqa: E402,F401
import install_my_files  # noqa: E402,F401
import install_tabs_agent_name  # noqa: E402,F401


def main(out_dir: str) -> int:
    result = {}
    for clone, (base, build) in sorted(patchlib.BUILDERS.items()):
        try:
            data = patchlib.desired_clone(base, clone, build)
        except SystemExit as e:  # PatchError 포함
            result[clone] = str(e.code)
            continue
        os.makedirs(os.path.join(out_dir, clone), exist_ok=True)
        with open(os.path.join(out_dir, clone, "main.js"), "wb") as f:
            f.write(data)
        result[clone] = "ok"
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
