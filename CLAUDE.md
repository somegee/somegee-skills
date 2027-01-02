# somegee-skills

개인 Claude Code 플러그인 마켓플레이스. 현재 `terminal-swarm`, `notes`(기본 체크리스트 훅), `pilot`(mod — 입력창 위 막대), `tree`(mod — 오른쪽 창 파일 트리), `herdr-desktop`(스킬 `herdr-custom` — herdr 데스크톱 앱 커스텀) 플러그인 관리.

## 구조

```
terminal-swarm/
  plugin.json          # 플러그인 메타데이터 (version 필수 관리)
  skills/
    terminal-swarm/
      SKILL.md         # Claude Code 스킬 정의
      scripts/
        swarm.py       # 메인 데몬 스크립트
notes/                 # 기본 체크리스트 훅
  .claude-plugin/plugin.json
  hooks/plan.py        # 기본 체크리스트 훅
  tests/test_plan.py
  types/index.d.ts
pilot/                 # mod 플러그인 (입력창 위 막대: 자동 effort·근거·다음 할 일·인계)
  .claude-plugin/plugin.json
  hooks/register.tsx   # 이벤트마다 훅 하나 → 기능 함수 호출
  hooks/state.ts       # $.state atom + readX/writeX (검사기가 다른 파일의 atom 을 못 읽음)
  tests/*.test.ts(x)
  types/index.d.ts
  NOTICE               # effortless·next-steps MIT 고지 — 빌려 온 코드가 남아 있는 한 지우지 않는다
tree/                  # mod 플러그인 (오른쪽 창 파일 트리, 마우스 전용)
  hooks/register.tsx   # 이벤트 연결만
  hooks/state.ts       # $.state atom + readX/writeX
  hooks/actions.ts     # 누르기·미리보기·diff·크기 그림·활동 표시
  hooks/view/*.tsx     # 그리기 (Acts 콜백만 받음)
  NOTICE               # claude-code-filetree MIT 고지
herdr-desktop/         # 스킬 플러그인 (herdr 데스크톱 앱 커스텀)
  .claude-plugin/plugin.json
  skills/herdr-custom/
    SKILL.md           # 커스텀 설치 안내(내세팅·설치·상태) + 함정
    desktop/           # 데스크톱 앱(Windows·macOS) 커스텀 일괄 설치 (setup.py, scripts/, assets/, Windows 용 *.bat)
    server/            # 서버 상주 탭 이름 동기화 (herdr_title_sync.py, systemd 서비스, tests/)
```

**이 저장소는 PUBLIC이다.** 비밀값·업무 내용을 올리지 않는다.

## 플러그인 수정 규칙

**모든 플러그인(terminal-swarm·notes 등) 공통: 수정할 때마다 그 플러그인의 `.claude-plugin/plugin.json` version 범프 필수** — 빠뜨리면 다른 PC(로컬·서버·회사)의 플러그인이 갱신되지 않음.

- 수정은 이 작업 폴더에서만 한다. `~/.claude/plugins/cache/...`·`~/.claude/plugins/marketplaces/somegee-skills`는 업데이트 때 덮어써지는 사본이라 직접 고치지 않는다.

```json
{
  "version": "1.5.12"  // 수정할 때마다 patch 버전 +1
}
```

버전 형식: semver (`major.minor.patch`)

## SKILL.md 동적 경로 탐색 패턴

스킬 내에서 `swarm.py` 경로를 찾을 때:

```bash
# 플러그인 캐시에서 최신 버전 탐색 (tail -1 = 최신, head -1 금지)
_swarm_py="$(ls ~/.claude/plugins/cache/*/terminal-swarm/*/skills/terminal-swarm/scripts/swarm.py 2>/dev/null | tail -1)"
# 로컬 폴백
[ -z "$_swarm_py" ] && _swarm_py=".claude/skills/terminal-swarm/scripts/swarm.py"
```

- `head -1` 사용 금지 — semver 정렬 시 1.10 < 1.9로 잘못 정렬됨
- `tail -1`로 사전순 마지막(= 최신 버전) 선택

## 새 mod 추가 시

새 mod 플러그인을 만들거나, 기존 mod에 화면(창·패널)을 처음 붙일 때는 착수 전에 사용자에게 한 줄 묻는다:
"herdr 데스크톱 앱에서도 보이게 herdr-desktop 쪽(보기 mod)도 같이 만들까요?"
- 같이 만들면 claude-notes 방식을 따른다: 플러그인은 데이터를 `~/.claude/<이름>-data/` 같은 버전과 무관한 고정 자리에 쓰고, herdr-desktop 의 `skills/herdr-custom/desktop/assets/<이름>/main.js` 는 그 파일을 읽기만 한다. 설치는 `scripts/install_*.py`, 버튼은 my-tabs 패치(DEV.md 참고).
- 데이터 자리를 `$.plugin.root` 아래나 버전별 폴더에 두지 않는다. 설정 폴더를 바꿔 써도(`CLAUDE_CONFIG_DIR=~/.claude-keyring` 등) 같은 자리여야 한다 — notes 0.22.3 사례(`notes/hooks/share-scope.ts` 의 `notesDataDir`).

## notes (훅) 규칙

- 테스트: `python3 notes/tests/test_plan.py`, 검증: `claude plugin validate notes` (저장소 루트에서 `claude plugin validate .` 도)
- 개발 중 실행: `claude --plugin-dir notes` 로 띄우고 고친 뒤 `/reload-plugins`
- 데이터는 `$.plugin.root` 아래에 두지 않는다 — 마켓플레이스 설치본은 버전마다 폴더가 바뀌어 사라진다. 노트는 `~/.claude/notes-data/` 에 둔다.

## pilot (mod) 규칙

- 테스트: `claude plugin test pilot`, 검증: `claude plugin validate pilot`
- `read`/`update` 는 `hooks/state.ts` 안에서만 부른다. 다른 파일은 `readX($)`/`writeX($, v)` 를 쓴다(검사기가 import 한 atom 을 거절).
- `$` 는 화살표 함수에 넘기지 않는다(검사기 거절). 넘길 땐 `function` 선언으로.
- 사람이 보지 않는 세션(`isInteractive` 거짓)에선 아무것도 하지 않는다 — 크론 `claude -p` 비용·동작 보호.
- `session.compact` 훅은 `compactModel` 이 '원래대로'가 아닐 때만 단다(회사 PC 보안 모듈이 막으면 세션마다 알림).
- 설정은 `/config`(userConfig)로만 바꾼다 — 막대에 설정 띠를 두지 않는다(2026-10-30 결정).
- 공개 저장소다: 문구에 개인 이름·호칭을 넣지 않는다.

## tree (mod) 규칙

- 테스트: `claude plugin test tree`, 검증: `claude plugin validate tree`
- 개발 중 실행: `claude --plugin-dir tree`
- 경로는 늘 '/' 절대 경로로 들고 다니고 비교는 `idOf`(윈도우 소문자). 복사·열기 때만 `nativePath`(윈도우 '\').
- 경로 복사는 **늘 절대 경로**(사용자 결정 2026-11-02). 상대 경로 옵션을 만들지 않는다.
- 마우스 전용(2026-11-02 결정): 단축키(hotkey)를 달지 않는다.
- `read`/`update` 는 `hooks/state.ts` 안에서만(pilot 과 같은 검사기 제약).
- purisia/project-tree 는 라이선스가 없어 코드를 가져오지 않는다(아이디어만).

## herdr-desktop (스킬) 규칙

- 테스트: `python -m pytest herdr-desktop/skills/herdr-custom/server/tests herdr-desktop/skills/herdr-custom/desktop/tests`, 검증: `claude plugin validate herdr-desktop`
- **Windows·macOS 둘 다 지원한다(0.35.0~).** 데스크톱 패치·mod·키를 고칠 땐 `desktop/DEV.md` 「플랫폼·앱 판 차이」를 먼저 읽고, `tests/test_platform_mods.py` 를 두 플랫폼 기본 mod 원본(`tests/fixtures/`, 저장소 밖)으로 돌린다. PowerShell·`.exe`·`C:\\` 는 플랫폼 분기 안에서만, 선택적 앱 API(`checking`·`ScrollHandle`)는 이름 import 금지.
- 공개 저장소다: 집 PC IP·사용자명·개인 서비스(웹 관제 화면) 코드 경로를 넣지 않는다. 그런 건 비공개 메모리에 둔다.
- 서버 서비스는 플러그인 캐시 경로를 직접 가리키지 않는다(버전마다 바뀜) → `~/.local/share/herdr-title-sync/`로 복사해 돌린다.
- 말로 쓰기 프로그램(`desktop/native/dictation/src`)을 고치면 `python build.py` 로 다시 빌드해 exe 를 같이 커밋한다(직접 `cargo build` 한 exe 는 사용자 폴더 경로가 남아 넣지 않는다 — 테스트가 잡음).
- `*.bat`은 CRLF(`.gitattributes`). 키·화면 동작은 SSH로 시험할 수 없다 — 사람이 그 PC에서 눌러 본다.

## Hook 설정 규칙 (terminal-swarm)

터미널 스웜 훅은 `command` 타입으로 정의:

```json
{ "type": "command", "command": "..." }
```

- `daemon` 타입 사용 금지 — 데몬 미실행 시 에러 발생
- Windows Python 절대 경로 (`C:/Python313/python.exe`) 하드코딩 금지 — bash 호환 깨짐
- 훅 명령에서 Python 경로는 `~/.swarm/config.json`의 `python_path` 참조

## Windows 호환 주의사항

- 경로 구분자: bash 스크립트에서 `\` 금지, `/` 사용
- BAT 파일의 semver 버전 탐색: regex 패턴 사용 (`[0-9]+\.[0-9]+\.[0-9]+`)
- `pyte` 의존성: alt screen(TUI 앱) 캡처에 필요, 배치파일에서 자동 감지
- PTY 세션에서 환경변수 상속 주의 — `NO_FLICKER` 등이 PTY에 상속되면 한글 깨짐

## 개발 흐름

1. 플러그인 코드 수정 (`swarm.py`·`SKILL.md` / `notes/hooks/register.tsx` 등)
2. 그 플러그인의 `plugin.json` version 범프 (patch +1)
3. 로컬 테스트: terminal-swarm은 `python swarm.py status`, notes는 `python3 notes/tests/test_plan.py`
4. 커밋 → PR → 머지
5. 플러그인 캐시 갱신 확인: `ls ~/.claude/plugins/cache/*/terminal-swarm/`
