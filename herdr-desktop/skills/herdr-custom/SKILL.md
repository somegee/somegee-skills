---
name: herdr-custom
description: herdr 데스크톱 앱(Windows·macOS)을 만든 사람(somegee) 세팅 그대로 맞추는 커스텀 설치 + 서버·웹 관제 연동. 인자 `내세팅`(=mine·전부)이면 묻지 않고 모든 기능 + 앱 설정을 한 번에 깔고, `설치`(=install·커스텀)면 기능을 골라 깔고, `상태`(=status)면 상태표만. 기능 — 내 레이아웃 복제 + /rename → 탭 이름, Ctrl+V 그림·글자 붙여넣기(macOS Cmd+V, 공통 Ctrl+Shift+V), Agents 목록 세션명만, 탭 「Claude Code」·점선·x 두 번 눌러 닫기, Ctrl+N 새 터미널 탭, 마우스 뒤로·앞으로 버튼으로 방금 보던 세션 이동(Nav history), Spaces 공간별 세션 펼치기·끌어 옮기기·빈 공간 남기기, 우상단 Resume(재부팅 뒤 Claude·Codex 세션 일괄 이어하기), 우상단 Notes(보고 있는 세션의 notes 를 오른쪽 패널에서), 우상단 Branch(보고 있는 Claude·Codex 세션을 새 탭에 갈래로 — /branch 뒤 원래 세션 resume 번거로움 해결), 말로 쓰기(오른쪽 Ctrl 두 번 누르고 말하면 보고 있는 세션에 글 입력, Windows), 오른쪽 Files 확장 my-files(경로 입력 이동·클릭으로 열기·원격 기기 파일 받기·바뀌면 자동으로 따라 받기·우클릭 메뉴), 앱 설정(어두운 화면·통계 끔). 서버 쪽은 탭 이름 동기화·빈 공간 되돌리기(herdr-title-sync), '끝남/봤음' 이름표, 세션 이름표 훅. herdr 자체 사용법(hc 명령·연결)은 다루지 않는다 — `hc --help`·`herdr-app --help`를 본다. '새 PC에 내 herdr 세팅 깔아줘', 'herdr 내 세팅 그대로', 'herdr 커스텀 깔아줘', 'herdr 커스텀 상태', '플러그인 올렸으니 커스텀 맞춰줘', 'rename 하면 탭 이름 바뀌게', 'herdr 그림 붙여넣기', 'Ctrl+N 새 탭', '탭 x 바로 닫힘', 'Spaces 세션 펼치기', '재부팅 뒤 세션 한 번에 이어하기', 'herdr에서 notes 보기', 'notes 패널', 'herdr branch 버튼', 'herdr 마우스 뒤로가기', '마우스 옆 버튼으로 세션 이동', 'nav history', '세션 갈래 새 탭으로', 'herdr 음성 입력', '말로 쓰기', '오른쪽 Ctrl 두 번', '받아쓰기 팝업', 'herdr 원격 파일 받기', '맥미니 파일 PC에서 열기', 'Files 패널 경로 입력', 'herdr 탭 이름 동기화' 요청 시 사용.
argument-hint: "[내세팅|설치|상태]"
---

# herdr-custom — herdr 데스크톱 앱을 내 세팅으로 + 서버 연동

> herdr 자체 사용법(`hc` 명령, machine add, 연결)은 여기 적지 않는다 — `hc --help`, `hc <명령> --help`, `herdr-app --help`, `herdr-app commands`가 원천이다. 여기엔 **커스텀(앱 mod·레이아웃·키·설정)과 그 함정**만 있다.
> 서버 재설치 때 herdr 관련 손볼 것(PATH, 환경변수 물려받기, 서버 → PC SSH)은 `homeserver-recovery` 3.8b, 웹 서버 터미널의 `hc run` 이름표는 `somegee-front-dev`에 있다(2026-11-18 옮김).


## 세션 태그와 상세 카드 (0.30.0)

공간·상태·최근의 세션 줄에 번호와 시간을 같은 너비로 표시한다. 작업 중은 파란 working이 흐르고, 완료 시 초록색 시간 태그의 배경과 테두리가 2초마다 은은하게 밝아진다. 확인 필요는 주황색, 쉬는 중은 회색이다.
세션 위에 마우스를 올리면 다른 쉬는 세션의 상태 줄에 「끝남으로 표시」가, 끝남 세션(보고 있는 세션 포함)에는 「쉬는 중으로 표시」가 나온다(0.37.0 — 5초를 기다리지 않고 바로 쉬는 중). 공간·상태·최근 탭 카드의 「세션 닫기」는 같은 버튼을 3초 안에 두 번 눌러야 동작한다(상태·최근은 0.31.1). 분할한 탭에서는 해당 패널만 닫는다.

## 이 스킬의 파일 찾기 (K·PY)

1. **K = 스킬을 부를 때 받은 `Base directory for this skill: …` 를 먼저 쓴다.** 그게 지금 도는 판이다.
2. 그게 없을 때만 캐시에서 찾는다. 설정 폴더를 바꿔 쓰는 PC(`CLAUDE_CONFIG_DIR=~/.claude-keyring` 등)는 `~/.claude` 에 옛 판이 남아 있을 수 있으니 `CLAUDE_CONFIG_DIR` 를 먼저 본다(`sort -V` 필수 — 그냥 `ls`는 글자 순서라 0.10.0보다 0.9.x를 고른다):

```bash
K="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/herdr-desktop/*/skills/herdr-custom 2>/dev/null | sort -V | tail -1)"
[ -n "$K" ] || K="$(ls -d ~/.claude/plugins/cache/*/herdr-desktop/*/skills/herdr-custom 2>/dev/null | sort -V | tail -1)"
# 파이썬: macOS·Linux 는 python3 만 있는 경우가 많고, Windows 의 python3 은 스토어 안내 껍데기일 때가 많다
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) PY=python ;; *) PY="$(command -v python3 || command -v python)" ;; esac
```

아래 명령의 `$PY` 는 이 값이다(Windows PowerShell 에서 직접 칠 땐 `python`, macOS 터미널에선 `python3`).

## 지원 플랫폼·키 (0.35.0~ — Windows·macOS)

앱이 있는 PC 면 **Windows·macOS 둘 다** 상태 확인·설치가 된다. 기본 mod 원본이 플랫폼·앱 판마다 다르므로(같은 0.1.21 이어도 macOS 판 문장·API 가 다름) 패치마다 두 판 대안이 있고, `setup.py --choices --json` 이 기능마다 `platforms` 를 내고 미지원은 `unsupported`(까닭)로 따로 뺀다.

| 기능 | Windows | macOS | 플랫폼 차이 |
|---|---|---|---|
| title-sync·my-tabs·my-spaces·my-agents·my-files·nav-history·app-settings | ✅ | ✅ | 원본 문장이 다른 곳은 `# [mac]` 대안 패치, nav-history 는 설치 때 `checking` 호환 층 |
| claude-notes | ✅ | ✅ | notes 파일 경로 구분자를 홈 경로에서 따름(0.34.0 까지 macOS 에서 못 읽음) |
| image-paste | ✅ `clipimg.exe`(csc 빌드) | ✅ `osascript`(빌드 없음) | 그림 자리: `C:\Users\Public\herdr-paste` / `/tmp/herdr-paste` |
| resume-all | ✅ | ✅ | 기록 읽기 `read_sessions.py`(둘 다, 0.35.0 에 .ps1 에서 옮김) — 파이썬은 Windows `python`→`py`→`python3`, macOS `python3`→`python` |
| claude-branch | ✅ | ✅ | 셸 아래 claude 찾기: Windows PowerShell `Win32_Process` / macOS·원격 `ps` |
| dictation | ✅ | — 미지원 | 마이크를 듣는 프로그램(`dictation.exe`·`double-ctrl.exe`)을 Windows 용만 빌드해 둠 |
| newtab-key | ✅ | — 미지원 | macOS 는 앱 기본 Cmd+T 가 새 탭(Ctrl+N 은 Claude 입력 기록에 남김) |
| `*.bat` | ✅ | — | Windows 전용 바로가기. macOS 는 `python3 setup.py …` |

| 하는 일 | Windows | macOS |
|---|---|---|
| 그림 붙여넣기(image-paste) | Ctrl+V 또는 Ctrl+Shift+V | Cmd+V 또는 Ctrl+Shift+V |
| 사이드바 공간·상태·최근 칸 전환(my-agents) | Alt+← / Alt+→ | Ctrl+Cmd+← / Ctrl+Cmd+→ |
| 보이는 칸 순서로 세션 위·아래(my-agents) | Alt+↑ / Alt+↓ (앱 기본) | Ctrl+Cmd+↑ / Ctrl+Cmd+↓ (앱 기본 Cmd+[ / Cmd+] 도 됨) |
| 새 터미널 탭 | Ctrl+N(newtab-key) | Cmd+T(앱 기본) |
| 말로 쓰기(dictation) 켜기·멈추고 입력 | 오른쪽 Ctrl 두 번(0.5초 안) 또는 Ctrl+Shift+M — 팝업 「단축키 변경」에서 바꿈 | — |
| 탭 닫기 | Ctrl+Shift+W | Cmd+W |
| 패널 이동 | Alt+H/L | Cmd+Alt+방향키 |
| 기본 화면 복귀 | Ctrl+Alt+Shift+Esc | 앱 `AGENTS.md` 「Keys」 확인 |

- macOS 키는 사용자 결정(2026-12-21): Alt(⌥)+←/→ 는 macOS 앱 기본 keys.json 의 terminal 묶음(단어 이동)이 global 보다 먼저 먹고, 한글 자판에선 Option 이 Alt 로 안 잡혀 거의 안 먹었다. my-agents 설치는 macOS 에서 Alt+←/→ 를 걸지 않고, 0.34.0 이 걸어 둔 것(값이 sidebar-switch 일 때만)을 걷어낸다.
- Linux 앱은 시험한 적 없다(macOS 와 같은 길로 간다고만 가정).



## 인자로 불렸을 때 (`/herdr-desktop:herdr-custom <인자>`)

인자가 없거나 아래에 없는 말이면 이 절은 건너뛰고 요청에 맞는 절로 간다. **앱이 있는 PC(Windows·macOS)에서만 한다** — `herdr-app`이 없는 곳(서버 등)이면 "앱이 있는 PC 세션에서 다시 불러 주세요"라고만 하고 끝낸다. 플랫폼마다 되는 것·키는 위 「지원 플랫폼·키」.

- **`내세팅`(`mine`·`전부`·`내 세팅 그대로`)**: 새 PC나 앱을 다시 깐 뒤 만든 사람 세팅을 그대로 옮긴다. 기능마다 묻지 않는다.
  1. `$PY "$K/desktop/setup.py" --choices --json`을 읽는다(아무것도 안 바꿈). `app` 줄에 `10061`·`못 찾음`이면 앱을 트레이까지 끄고 다시 켜 달라고 하고 멈춘다.
  2. 기능은 묻지 않고, **AskUserQuestion 한 번**에 아래만 묻는다: ① 레이아웃(아래 「레이아웃 질문」 항목) ② `hand-edited`인 기능이 있을 때만: 덮을지(덮으면 `--force`).
  3. `$PY "$K/desktop/setup.py" --mine --layout "<고른 이름>" [--force]` — 모든 기능(레이아웃 복제 → mod → 키 → 앱 설정 순서)을 깐다. 최신인 건 안 건드린다.
  4. 1-3의 5·6단계(검증, 「사람이 눌러 볼 것」 전하기). 서버와 이어 쓸 PC면 2갈래(서버 쪽)도 깔려 있는지 한 줄 알린다.
  - "내 세팅"에 들어가는 것 = 1-1 표의 기능 전부. 2026-11-18 만든 사람 PC를 재 보니 쓰던 레이아웃(`somegee`)은 기본 `main` + 기능 칸뿐이라(구조 차이 없음) 기능을 다 깔면 같은 화면이 된다(이름만 `my-main`). 공간 이름·색, 연결한 기기, 창 위치는 사람마다 달라 옮기지 않는다.
  - 세팅을 새로 바꿨다면(설정 항목·키·레이아웃 칸) 그걸 기능으로 넣어야 "내 세팅"에 들어간다 — `install_app_settings.py`의 `WANTED`에 항목을 더하거나 새 기능 스크립트를 만든다.
- **레이아웃 질문** (`내세팅`·`설치` 공통, `--choices --json`의 `layout`을 보고 만든다 — 머리표 `레이아웃`, 단일 선택):
  - `shown`이 기본 레이아웃이 아니면(`shown_is_shipped: false`): 「지금 쓰는 `<shown>`에 얹기」를 첫 선택지로, `(추천)`.
  - `own`의 다른 내 레이아웃: 「`<이름>`에 얹기」(많으면 앞의 2개만 — 선택지 4개 한도).
  - 「새 레이아웃 `my-main` 만들기」 — `own`에 `my-main`이 이미 있으면 이 선택지는 빼고 Other(직접 입력)로 새 이름을 받게 질문 문장에 적는다. `shown`이 기본 레이아웃이면 이게 `(추천)`.
  - 고른 이름을 `--layout`으로 넘긴다. 있는 이름이면 거기로 전환해 얹고, 없는 이름이면 기본 `main`을 복제해 새로 만든 뒤 얹는다. 새 레이아웃은 기능 칸만 있는 깨끗한 판이라, 쓰던 레이아웃에 손으로 넣은 칸은 안 따라온다(쓰던 것은 그대로 남고 `Ctrl+Shift+L`로 돌아갈 수 있다).
  - 기본 레이아웃 이름(`main`·`terminals`·`win98`)은 못 쓴다(앱이 시작할 때 원본으로 되돌림) — 직접 입력으로 들어오면 다시 묻는다.
- **`상태`(`status`)**: `$PY "$K/desktop/setup.py" --status` 결과를 기능별 한 줄로 전하되, 기능 이름만으론 뭔지 모르니 \`BLURB\` 한 문장(상태표의 └ 줄)을 같이 적는다. 아무것도 안 바꾼다.
- **`설치`(`install`·`커스텀`·`세팅`)**: 아래 순서. 1-3 행동 가이드의 규칙(최신은 안 건드림, 손으로 고친 흔적은 멈춤)은 그대로다.
  1. `$PY "$K/desktop/setup.py" --choices --json`을 읽는다(아무것도 안 바꿈). `app` 줄에 `10061`·`못 찾음`이 있으면 앱을 트레이까지 끄고 다시 켜 달라고 하고 멈춘다.
  2. **AskUserQuestion**으로 `groups`마다 질문 하나 + 레이아웃 질문 하나(위 「레이아웃 질문」 항목, 단일 선택). 한 번에 질문 4개까지라 묶음이 4개면(0.24.0~) 첫 번째에 기능 묶음 4개, 두 번째에 레이아웃 질문(과 4단계의 덮을지 질문)을 묻는다. 기능 질문은 (`multiSelect: true`, 머리표 = `title`). 선택지 이름 = `label`, 설명 = `state_label`(낡음이면 `detail` 요약) + `desc` 한 줄. `recommended`면 이름 끝에 `(추천)`. `state`가 `patch-missing`·`error`인 기능은 선택지에서 빼고 질문 문장에 "○○는 지금 깔 수 없음(이유)"로 적는다. `unsupported`(이 플랫폼 미지원, 예: macOS 의 newtab-key)는 묶음에 아예 없다 — 질문 문장에 "○○는 이 플랫폼에서 안 씀(`why`)"으로 한 마디. 선택지의 `problems`(앱 오류·앱에 없는 import)가 비어 있지 않으면 설명 끝에 "!! 앱에서 안 뜰 수 있음"을 붙인다. 묶음의 선택지가 2개 미만이 되면 그 질문은 빼고 남은 묶음에 덧붙이지 않는다(질문당 4개 한도).
  3. 고른 기능의 `needs`가 안 골렸으면 더한다(`resume-all`·`claude-notes`·`claude-branch`·`dictation`의 버튼은 `my-tabs` 안에 있고, `nav-history`의 맨 위 띠가 있으면 `my-tabs`가 탭 줄 창 버튼을 꺼야 두 벌이 안 된다). 더한 것은 한 줄로 알린다. 아무것도 안 골랐으면 끝낸다.
  4. 고른 것 중 `hand-edited`가 있으면 어떤 파일인지 알리고 덮을지 묻는다(덮으면 `--force`, 아니면 그 기능은 뺀다).
  5. `$PY "$K/desktop/setup.py" --apply <이름,…> --layout "<고른 이름>" [--force]` → 1-3의 5·6단계(검증, 「사람이 눌러 볼 것」 전하기).

---

# 1갈래. 데스크톱 앱 커스텀 (Windows·macOS) — `$K/desktop/`

기능 13개(+레이아웃 복제)를 **기능별로** 보고 고른 것만 깐다(0.8.0~). 원본 mod 문장 찾아 패치·CRLF·자기 이름 바꾸기·칸 중복 정리 같은 기계적인 일은 스크립트가 하고, **언제 무엇을 돌릴지는 1-3 행동 가이드대로 에이전트가 정한다.** 최신인 기능을 다시 쓰는 일은 하지 않는다(`--mine`도 낡음·없음인 것만 쓴다) — 안 바뀐 mod 파일을 다시 쓰면 그 직후 Ctrl+N이 한동안 안 먹었다(0.5.4·0.7.0·0.7.2 재적용 때, 원인은 "mod 파일을 다시 쓰면 앱이 mod를 다시 띄우는 사이 키가 안 닿음"으로 **추정**, 미검증).

- 고르는 화면으로 깔기: `/herdr-desktop:herdr-custom 설치`(맨 위 「인자」 절, 0.10.0). 묶음·추천·함께 필요한 기능은 `setup.py --choices --json`이 낸다 — 기능을 더하면 `setup.py`의 `GROUPS`·`SHORT`(·`NEEDS`)에도 넣는다(테스트가 빠뜨린 걸 잡음).
- 사람이 읽고 눌러 볼 것: `desktop/README.md`(「확인 방법」 표)
- 스크립트·mod를 고칠 때, `고칠 문장 못 찾음`이 나왔을 때: `desktop/DEV.md`(patchlib, 공간 옮기기·빈 공간·done-hold·그림 붙여넣기·resume-all 구현)

## 1-1. 기능

| 이름 | 기능 | 스크립트 |
|---|---|---|
| `title-sync` | 기본 레이아웃을 내 것(`my-<이름>`)으로 복제(나머지가 이 위에 얹힘) + `/rename`·Claude 자동 제목 → 상단 탭 이름 | `install_title_sync.py` |
| `image-paste` | Ctrl+V 그림·글자 붙여넣기(macOS Cmd+V, 공통 Ctrl+Shift+V) (image-paste mod + Windows clipimg.exe·has-image.exe / macOS `osascript`, 0.35.0) — **키를 받는 mod** | `install_image_paste.py` |
| `my-agents` | 좌하단 Agents: 세션명만(작업 중 '하는 일' 줄은 0.34.0 에 뺌) + **카드 상태 줄 「끝남으로 표시」**(슬랙 '읽지 않음으로 표시'처럼 쉬는 중 세션을 다시 끝남으로, 0.15.0 — `mark_done.py`) + 줄마다 공간 색 칩(프로그램이 섞여도 칩, 아이콘은 옆에 작게 — 0.23.0)·터미널 주소(`t7`), 하루 넘게 쉰 세션 흐리게, **칸 높이는 내용만큼만**(`layout.resize`, 두 목록 합의 절반까지 — 정렬 메뉴 「높이를 내용에 맞춤」으로 끔, 0.22.0 — `row_info.py`) + **사이드바 세 칸 스위치**(Spaces·Agents 를 한 칸 stack 으로 합치고 위에 `공간 · 상태 · 최근` 스프링 알약 + 기기·「일하는 것만」 거르기, 세션 줄에 마우스를 올리면 오른쪽 카드 — 0.23.0, `sidebar_switch.py`·`assets/sidebar-switch`. Alt+↑/↓ 는 지금 보이는 칸 순서로 세션 이동 — 0.31.0, Alt+←/→ 는 공간·상태·최근 칸 전환(끝에서 돌아감) — 0.32.0) | `install_agents_name_only.py` |
| `resume-all` | 우상단 `Resume` 버튼(Files 왼쪽, my-tabs 안) → 팝업: 재부팅·core 재시작 뒤 **셸만 남은 Claude 세션**을 골라 각 탭에 `claude --resume <id> [권한 옵션]` 입력(탭 자리·이름 그대로). 마지막 답변 시각·권한 모드 배지, 권한 옵션은 기록에서 자동 판별, 시작 폴더가 다르면 옮겨서 엶. 줄마다 `삭제`(일부러 끈 세션을 목록에서 뺌 — 0.12.0). 이 PC 터미널만(0.9.2) | `install_resume_all.py` |
| `claude-notes` | 우상단 `Notes` 버튼(Files 왼쪽, my-tabs 안) → **오른쪽 패널**(Files·Changes 와 같은 stack `panel-body` 칸)에 지금 보고 있는 Claude·Codex 세션의 notes 탭(목표·할 일·결과물·메모, 보기만, 2초마다 다시 읽음). 그 세션이 만든 탭 먼저, 다른 세션 탭은 펼쳐서. 다른 공간으로 가도 열린 채이고 Notes 버튼으로만 접힌다(원본은 패널을 공간마다 기억해 되돌림 — 0.16.1). 원격 기기 탭은 그 기기에서 읽는다. notes 플러그인 0.22.0+ 는 herdr 안에서 TUI 옆 창을 저절로 안 열므로(설정 `hideInHerdr`) 이것으로 본다(0.16.0) | `install_claude_notes.py` |
| `claude-branch` | 우상단 `Branch` 버튼(Files 왼쪽, my-tabs 안) → 지금 보고 있는 Claude·Codex 세션을 **바로 오른쪽 새 탭**에 `claude --resume <id> --fork-session`(대화 복사 = `/branch` 와 같은 일)으로 연다. 갈래 이름은 `--name "<원래 이름>_br"`(겹치면 `_br2` …). 지금 탭은 원래 세션 그대로라 두 갈래를 다 쓴다(`/branch` 는 지금 창이 갈래로 넘어가 원래 세션을 따로 resume 해야 했음). 지금 claude 의 권한·모델 옵션을 물려줌, Claude 가 일하는 중에도 됨, 서버 등 **다른 기기 탭도 됨**(0.20.3 — 갈래는 그 기기 공간에 열려 웹 관제 화면에도 보임) | `install_claude_branch.py` |
| `dictation` | **Windows 전용**(0.38.0). 말로 쓰기: **오른쪽 Ctrl 두 번**(0.5초 안)·Ctrl+Shift+M·우상단 `Voice` 버튼으로 켜면 오른쪽 위 팝업에 파동과 받아쓴 글이 나오고, 다시 누르면 **그때 보고 있는 터미널**에 글이 들어간다(Enter 는 안 누름 — 잘못 들은 말이 바로 실행되지 않게. 0.39.0~ 클립보드를 거치지 않음). 받아쓰기(tinyasr, 한국어)는 PC 안에서만 하고, 설치할 때 모델 38MB 를 한 번 받는다. 팝업 x = 버리기, 「단축키 변경」 = 키 조합 바꾸기·오른쪽 Ctrl 두 번 끄기 | `install_dictation.py` |
| `my-files` | 오른쪽 Files 패널을 복제본으로(0.24.0): **경로 입력 칸**(지금 탭의 기기 기준, `~` 됨 — 폴더면 맨 위로, 파일이면 그 폴더로 옮긴 뒤 받기·열기, 옮긴 상태면 제목 옆 `⟲ 탭 폴더`) / **이 PC 파일 클릭 = 기본 프로그램으로 열기**(원본의 글자 미리보기는 우클릭 메뉴로, 메뉴 「클릭하면 미리보기로」로 되돌림 — `shared("my-files.clickPreview")`) / **원격(mac·Linux) 파일 클릭**: 처음엔 저장 창(처음 Downloads, 그다음 마지막 폴더, 같은 이름이면 `이름 (1)`) → 받기, 받아 둔 파일은 바로 열기, 원격이 바뀌었으면 **받기만 하고 안 엶**(열어 둔 브라우저에서 F5) / **자동 따라가기**(3초마다 기기별 `stat` 한 번, 7일 넘게 안 바뀐 것은 안 봄) / 줄 표시 `⟳`(따라감)·`✓`(끔)·받는 중… / 우클릭 메뉴(받기·열기·다른 위치로 받기·폴더에서 보기·따라가기·글자 미리보기·전체 경로 복사). 받기는 `hc exec --on <기기> -- base64 -i` 뿐(새 포트·외부 전송 없음), 20MB 넘으면 알림·100MB 넘으면 안 받음, Windows 원격은 까닭만 띄움. 칸 id 는 `files` 그대로라 상단 Files 버튼이 그대로 연다 | `install_my_files.py` |
| `my-tabs` | 상단 탭: 이름 없는 Claude 탭은 `Claude Code`(앱 0.1.16부터는 원본 `label()`이 프로그램 이름·Claude 실시간 제목을 보여서 그대로 둠) + 끌 때 점선 + **x는 두 번 눌러 닫기**(첫 번째엔 빨간 바탕, 3초 안에 한 번 더 — 0.9.0) + resume-all이 있으면 우상단 `Resume` 버튼(이어할 세션이 있으면 강조 + 개수) + claude-notes가 있으면 `Notes` 버튼 + claude-branch가 있으면 `Branch` 버튼 | `install_tabs_agent_name.py` |
| `newtab-key` | **Windows 전용**(macOS 는 앱 기본 Cmd+T). Ctrl+N → 앱 자체 `tab.new`(새 터미널 탭). mod 없이 keys.json 한 줄. 예전 `ccd-key`(Ctrl+N → ccd 새 Claude 탭, 키를 받는 mod)가 남아 있으면 치운다(0.9.0 — 키가 자주 안 먹어서 뺌) | `install_newtab_key.py` |
| `nav-history` | **마우스 옆 버튼(뒤로·앞으로)** 과 **맨 위 띠 왼쪽 ← → 아이콘**(슬랙처럼, 0.21.0 — 우리 mod `top-bar`, 레이아웃 맨 위 32px `window_drag` 칸. 시스템 제목 표시줄을 끄고(맨 바깥 `titlebar: none`) 창 버튼도 띠가 그림 → my-tabs 는 `NAV_PATCHES` 로 탭 줄 창 버튼을 끔. 레이아웃 손보기는 `top_bar.py`, 빼면 넣기 전 모양으로)으로 방금 보던 세션·탭·공간(과 오른쪽 Files·Changes 패널)을 오간다(0.20.0). **키는 걸지 않는다**(사용자 결정 2026-12-09 — Alt+Shift+←/→ 가 안 먹음, 0.19.x 가 건 키는 설치·제거 때 걷어냄). 원본 `dawidope/herdr-nav-history` 0.2.0(MIT)을 commit `94615d5` 로 **고정해 `assets/nav-history/` 에 원본 그대로** 둔다(`UPSTREAM.json` 의 해시를 테스트가 지킴 — 고치지 않고, 올릴 땐 새 코드를 검토한 뒤 같이 바꿈). 앱 0.1.16 미만이면 설치를 막는다. 설치만으로는 안 켜지고 **← → 아이콘을 처음 누르면 아이콘이 켠다**(0.20.1, 팔레트 `Nav history: start` 와 같은 start 역할 — 0.20.0 은 '모르는 명령' 알림만 떴음). 상태 줄 괄호에 켜짐·아직 안 켬·꺼 둠. 창 버튼이 두 벌 안 되게 my-tabs 가 필요하다 | `install_nav_history.py` |
| `my-spaces` | 공간 카드의 세션 닫기는 같은 버튼을 3초 안에 두 번 누를 때만 실행하며 버튼을 벗어나면 취소(0.30.0). 좌상단 Spaces: 공간 이름과 세션을 둥근 테두리로 묶고 활성 공간에는 순위 색 표시(0.29.0), ▾/▸로 펼치기 + 상태, 누르면 그 창으로, 다른 공간으로 끌어 옮기기(같은 기기만), 같은 공간 안 순서 바꾸기(`tab.move`, 0.7.2), 세션 0개 공간을 빈 줄로 남기기 + 세션 줄에 터미널 주소(`t7`)·지난 시간, 하루 넘게 쉰 세션 흐리게, 접힌 공간 줄에 세션 수·가장 급한 상태, 기기 줄에 세션 수, 세션 없는 공간 줄은 낮고 흐리게(0.22.0) | `install_spaces_tree.py` |
| `app-settings` | 앱 설정 `settings.json`의 두 항목만: 어두운 화면(`appearance: dark`) + 사용 통계 안 보냄(`telemetry: false`). 되돌리면 적용 전 값 | `install_app_settings.py` |

my-agents·my-tabs·my-spaces는 '끝남' 세션을 눌러 봐도 끝남으로 보이다가 **5초 넘게 본 뒤 다른 세션을 누를 때** '쉬는 중'으로 바꾼다(done-hold, 0.7.0 — 표시만 늦춤 / 0.33.0 — 5초 안에 떠나면 이름표 `herdr.seen=<turn-1>`로 다시 끝남 / 0.37.0 — 카드 「쉬는 중으로 표시」를 누르면 5초와 상관없이 바로 쉬는 중).

## 1-2. 명령 (`$K/desktop/`, 자세한 건 `setup.py --help`)

- `setup.py` = `--status` = `--check`: 전 기능 상태표. **아무것도 안 바꾼다**(앱이 꺼져 있어도 파일만 보고 나옴). `--json` 가능.
- `setup.py --dry-run [이름,…]`: 적용하면 쓸 파일(줄 수)·할 일. 아무것도 안 쓴다.
- `setup.py --apply`: 낡음·없음인 기능만. `--apply title-sync,my-spaces`: 고른 것만. **최신인 기능은 건드리지 않는다**(파일 시각도 그대로). 끝에 바뀐 기능 / 그대로인 기능 / 멈춘 기능 / 바뀐 파일 / 사람이 눌러 볼 것을 따로 보여 준다.
- 기능 하나: `scripts/install_<…>.py --status [--json]` / `--dry-run` / (옵션 없음 = 낡음·없음이면 적용) / `--force` / `--remove`.
- 상태: `최신` · `낡음(무엇이 다른지)` · `없음` · `손으로 고친 흔적` · `고칠 문장 못 찾음(앱 업데이트)` · `오류`. 기능 스크립트 `--status` 종료 코드 0 / 10 / 11 / 12 / 13 / 14.
- **손으로 고친 흔적**은 설치 기록으로 가린다: 스크립트가 mod 파일을 쓸 때마다 해시를 `~/.config/herdr-app/.herdr-custom/installed.json`에 적는다. 설치본이 플러그인판과도, 마지막으로 스크립트가 쓴 내용과도 다르면 손으로 고친 것. 기록이 없는 파일(0.7.x 이전 설치분)은 알 수 없어 `낡음(설치 기록 없음)`으로 나온다 — `--apply`를 한 번 돌리면 플러그인판과 같은 파일은 **mod 파일을 건드리지 않고 기록만** 남겨(모두 최신이어도), 그 뒤부터 가려진다(0.8.1). 섞인 파일(keys.json·programs.json·레이아웃)은 해당 항목만 본다.
- `--layout <이름>`(`--apply`·`--mine`·`--dry-run`과 함께): 얹을 레이아웃. 있는 이름이면 전환해 얹고, 없으면 `main`을 복제해 새로 만든다. 안 주면 지금 보이는 내 레이아웃(기본 레이아웃을 쓰는 중이면 `my-<이름>`으로 복제). 상태표의 `레이아웃:` 줄이 지금·얹힐 곳·내 레이아웃 목록이다.
- `setup.py --mine`: 모든 기능을 한 번에(= `--apply <전부>`, 최신은 안 건드림).
- `1_설치.bat` = `--apply`, `2_상태확인.bat` = `--status`, `3_되돌리기.bat` = 전부 `--remove`. **`.bat` 은 Windows 전용** — macOS 는 `python3 setup.py --apply` 등으로 직접.
- 상태 줄 끝 `!! …`(0.35.0): 파일은 맞아도 앱에서 안 뜰 것 — `앱 오류: mod <이름>: …`(`herdr-app status` 의 errors 를 그 mod 를 가진 기능에 붙임) 또는 `앱에 없는 import(<mod>): herdr.checking`(이 PC 앱의 선언 파일과 맞춰 봄). '최신'이어도 화면이 깨진 것이다. `--json` 의 `problems`.
- `고칠 문장 못 찾음`은 첫 하나가 아니라 **못 찾은 문장을 모두**(단계가 여러 개여도) `N곳: a / b / …` 로 보여 준다(0.35.0).

## 1-3. 에이전트 행동 가이드 — 커스텀을 깔거나 플러그인 업데이트 뒤 다시 맞출 때

1. **먼저 본다.** `$PY "$K/desktop/setup.py" --status`. 플러그인을 올린 뒤라면 이전 판과 바뀐 스크립트도 본다: `diff -rq <이전 판>/skills/herdr-custom/desktop "$K/desktop"`(이전 판 = `ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/herdr-desktop/*/ | sort -V`에서 끝에서 두 번째). 앱 응답은 상태표 아래 `앱:` 줄(또는 `herdr-app status`) — `10061`(macOS 는 `Connection refused`·`os error 61`)이면 트레이까지 완전히 끄고 다시 켜라고 안내한다(복제본을 새로 만들거나 기본 레이아웃을 복제·전환할 땐 앱이 응답해야 함).
2. **사용자에게 보고하고 고르게 한다.** 기능마다 최신/낡음/없음과, 낡음이면 무엇이 달라지는지 한 줄(`--dry-run <이름>` 결과나 diff에서). **사용자가 고른 것만 적용한다.** "전부 맞춰"라고 하면 낡음·없음만(`--apply`).
3. **손으로 고친 흔적이면 멈춘다.** 사용자가 시험 적용 중인 것일 수 있다. 어떤 파일인지와 백업 위치(`~/.config/herdr-app/.herdr-custom/backup/<시각>/`)를 알리고 **확인을 받은 뒤에만** `--apply <이름> --force`. `고칠 문장 못 찾음`이면 적용하지 말고 그 스크립트의 `PATCHES`를 새 원본에 맞추는 일로 넘긴다(`DEV.md`). **고친 부분을 계속 쓸 거면 덮기 전에 1-5 덧붙이기(addons)로 옮기자고 먼저 제안한다** — 그러면 덮어도 안 사라진다.
4. **적용.** 고른 기능만: `setup.py --apply <이름,…>`(또는 그 기능 스크립트).
5. **검증.** 다시 `--status`로 고른 기능이 `최신`이 됐는지, 결과의 `바뀐 파일:`에 안 고른 기능의 파일이 없는지 본다(예외: resume-all·claude-notes·claude-branch·dictation은 버튼 연결을 맞추려고 my-tabs를 다시 만들 수 있음 — 결과에 따로 적힘). **앱 오류 확인은 필수다**: 상태 줄 끝 `!!`(앱 오류·앱에 없는 import)와 `앱:` 줄의 오류(`herdr-app status`의 errors)가 하나라도 있으면 '최신'이어도 성공으로 보고하지 않는다 — 어느 기능의 무슨 오류인지 전하고 DEV.md 「플랫폼·앱 판 차이」로 넘긴다(0.34.0 macOS 에서 nav-history·my-tabs 가 '최신'인데 화면에서 깨졌다). 결과 아래 `덧붙이기 —` 줄에 `!!`(못 넣음)가 있으면 그것도 전한다(1-5).
6. **사람 확인으로 넘긴다.** 키·화면 동작은 에이전트가 시험할 수 없다. 결과의 「사람이 눌러 볼 것」(바뀐 기능만)을 그대로 전한다. **image-paste(Ctrl+V, macOS Cmd+V)처럼 키를 받는 mod를 다시 썼다면 "처음 한 번 안 먹으면 앱 창을 클릭하고 영문 상태에서 다시 누르기"를 같이 안내한다**(결과에 ※로 나옴).

- 에이전트가 직접 해도 되는 진단: `herdr-app do <명령>`으로 mod 명령을 보내 결과를 본다. 예: `herdr-app do tab.new` → 새 탭을 `hc get <t> --json`으로 보고 cwd·argv 확인 → 시험 탭은 `herdr-app do tab.close '{"id":"<탭 id>","confirmed":true}'`로 닫기. **키가 앱에 닿는지(사람)와 mod가 맞게 도는지(에이전트)를 이렇게 나눠 본다.**
- 이미 기본 레이아웃이 아닌 내 레이아웃(예: 직접 복제한 것)을 쓰는 중이면 **새로 복제하지 않고 그 레이아웃에 얹는다.**

## 1-4. 쓸 때 함정

- **`herdr-app do`/`status`가 `no Herdr window ... (os error 10061)`이면** 앱이 명령을 못 받는 상태다. 오래 떠 있던 앱 프로세스가 이러기도 한다 → 트레이까지 완전히 끄고 다시 켠다. SSH 세션에서도 같은 오류가 난다(앱 창에 못 붙음) → 원격에선 파일만 `hc file write --on pc`로 쓰고 레이아웃 전환은 사람이 한다. newtab-key(keys.json만 고침)는 앱 응답 없이도 깔리지만 my-agents·my-tabs·my-spaces(mod 복제 — 복제본이 아직 없을 때)와 기본 레이아웃 복제·전환은 앱이 응답해야 한다. 상태 확인(`--status`·`--dry-run`)은 앱 없이 된다.
- **기본 레이아웃·기본 mod는 읽기 전용이다.** 앱이 시작할 때 원본으로 되돌리고 고친 파일은 `<이름>-edited`로 치운다 → 고치려면 `layout.clone`·`mod.clone`으로 복제본을 고친다.
- **단축키가 mod를 가리키면 앱이 그 mod 칸을 스스로 넣는다.** 손으로 또 넣으면 두 번 동작한다(그림 두 장). 설치 스크립트는 중복이면 하나만 남긴다.
- mod는 **레이아웃에 칸이 있어야 돈다**(높이 0 칸이면 화면엔 안 보임).
- 복제본 `main.js`를 손으로 고치면 다음 적용 때 `손으로 고친 흔적`으로 멈춘다 → 계속 쓸 수정이면 설치 스크립트를 고친다(`DEV.md`). 앱 업데이트의 화면 개선은 설치를 다시 돌리면 들어온다(원본에서 다시 만듦).
- **끌어 옮기다 세션이 화면에서 사라지면 죽은 게 아니라 떼어진 채 남은 것이다.** `hc ls`엔 보이고, `hc get <t> --json`으로 보면 `keep:false`에 `herdr.space` 이름표가 없다. (0.3.0부터는 못 붙이면 원래 공간에 되돌리고 알림을 띄우지만, 그래도 사라졌을 때) 되살리기: ① `herdr-app do space.select '{"id":"<공간 id>"}'` ② `herdr-app do terminal.keep '{"terminal":"<t>","place":"tab"}'` ③ `tab.rename`으로 탭 이름 되돌리기. 공간 id는 같은 공간에 있는 다른 세션의 `herdr.space` 이름표에서 알 수 있다.
- **앱에서 공간(space)을 지우면 안의 세션도 같이 꺼진다**(2026-11-17 실측 — 지운 뒤 `hc ls`에 없음). 세션을 살리려면 먼저 다른 공간으로 끌어 옮긴 뒤 지운다. 웹 휴지통은 다르다 — 공간만 지우고 세션은 떼어진 채 남긴다(2-2).
- **resume-all(우상단 Resume):** 후보 = 이 PC의 살아 있는 셸 중 에이전트가 안 돌고, 세션 이름표 `claude.session`·`claude.project`가 있고, 화면에 창이 있는 것. 세션 이름표 훅(0.4.0~)이 깔리기 전에 시작한 세션은 이름표가 없어 안 나온다. `/exit`·Ctrl+C로 claude만 끄고 셸을 남긴 탭도 후보라 팝업에서 체크로 고르거나, 줄 오른쪽 `삭제`로 뺀다(그 터미널의 세션 이름표 두 개를 지움 — 탭·대화 기록은 그대로, 그 탭에서 claude를 다시 켜면 훅이 새로 단다). 이어한 claude가 상태를 보고하면 후보에서 빠져 버튼 숫자가 준다. 기록은 `read_sessions.py`(Windows·macOS 공용, 0.35.0)가 이 PC 의 `CLAUDE_CONFIG_DIR`/`~/.claude` 에서 읽는다 — 이 PC 터미널만 후보이고 원격 기기 터미널은 안 나온다(기록이 그 기기에 있음). 파이썬이 없으면 팝업에 '파이썬을 못 찾아…'가 뜬다.
- **claude-notes(우상단 Notes):** 세션은 이름표 `claude.session` 또는 `codex.session`(세션 이름표 훅)으로 찾는다 — 훅 전에 시작한 세션은 '이름표가 없습니다'. 기본 체크리스트 파일 `~/.claude/notes-data/plans/<세션>.json`을 먼저 읽는다. 이전 노트 파일은 `~/.claude/notes-data/live/<세션>.json` 의 `file`(notes 0.22.0+)을 따르고, 없으면 `sessions/<id>.json` → `_all.json`. 레이아웃에 오른쪽 패널(stack `panel-body`)이 없으면(기본 레이아웃을 복제하지 않은 경우) 설치가 멈춘다. herdr 안 TUI 에도 다시 보고 싶으면 `/config` → notes → "herdr 안에서는 notes 창 숨기기" 끔. 팝업(dialog)으로 쓰던 0.16.0 이전 개인 덧붙이기(`.herdr-custom/addons/claude-notes.json`)가 있으면 버튼이 둘이 되니 지운다.
- **my-files(오른쪽 Files):** 받은 기록은 `shared("my-files.downloads")`(`{"<기기>|<원격 경로>": {local, size, mtime, at, changedAt, follow}}`), 마지막 저장 폴더는 `shared("my-files.lastDir")` — `--remove` 는 레이아웃 칸만 `files` 로 되돌리고 이 기록·`mods/my-files` 는 남긴다. 따라가기는 **앱이 켜져 있을 때만** 돈다(다시 켜면 다음 확인 때 따라잡음). 로컬 파일을 지웠으면 건너뛴다. HTML 이 옆 폴더의 css·그림을 불러 쓰면 파일 하나만 받아서는 깨진다(폴더째 받기는 아직 없음). 설치 기록 없이 `mods/my-files` 가 이미 있으면(손으로 만든 시험판) `손으로 고친 흔적(설치 기록 없이 있음)` 으로 멈춘다 → 확인 뒤 `--force`(백업 후 덮음). mac 앱 분기(`osascript` 저장 창·`open`·`base64 -D`)는 코드·셸 시험만 했고 mac 앱 실측은 아직이다.
- **claude-branch(우상단 Branch):** 세션 id 는 이름표 `claude.session`, 옵션·폴더는 그 탭에서 지금 도는 claude 프로세스(`hc get --json` 의 `foreground`, 셸에 claude 를 쳐서 켠 탭은 foreground 가 셸일 수 있어 셸 아래 claude 프로세스의 명령줄 — Windows 는 PowerShell `Win32_Process`(0.17.1), macOS·원격 기기는 `ps -eo pid=,ppid=,args=`(0.35.0))에서 읽는다 → 이름표가 없거나(훅 전에 시작) claude 가 꺼진 셸 탭이면 까닭만 띄운다. 창 안에서 Shift+Tab 으로 바꾼 권한 모드는 안 따라가고 시작 옵션을 따른다. 갈래는 대화 복사본이라 원래 세션과 따로 쌓인다.
- **dictation(말로 쓰기, Windows):** 글은 클립보드를 거치지 않고 herdr 코어(`hc connect`)로 바로 들어간다(0.39.0~, 원격 기기 터미널도 됨). 못 넣었을 때(보고 있는 터미널 없음·코어 오류·5분 지남·마이크 끊김)만 글을 잃지 않게 클립보드에 두고 까닭을 알린다 — 이때는 복사해 둔 것이 바뀐다. `double-ctrl.exe` 는 앱이 켜져 있는 동안 늘 떠 있다(오른쪽 Ctrl 인지만 보고 적거나 보내지 않음, 「단축키 변경」에서 끄면 9분 안에 사라짐). **회사처럼 보안 프로그램이 있는 PC 에서는 서명 없는 exe·키 감지를 막을 수 있다** — 막히면 오른쪽 Ctrl 두 번만 끄고 Ctrl+Shift+M 으로 쓰고, `dictation.exe` 까지 막히면 이 기능은 못 쓴다(보안 설정을 우회하지 않는다). 모델을 못 받으면(망 차단) 설치가 멈추며 받을 주소와 놓을 자리를 알려 준다. '마이크 소리가 들어오지 않습니다' = Windows 설정 → 개인 정보 → 마이크 → 데스크톱 앱 허용.
- **재부팅 재현 = `hc server stop` → `hc server start`**(herdr **밖** 터미널 — Windows PowerShell·macOS 터미널.app 에서. herdr 안 터미널은 같이 죽는다). `hc server restart`는 프로그램을 안 끊어서 재현이 안 된다. 일하던 Claude의 진행 중 턴은 잘린다. 가벼운 시험: 아무 셸 탭에 `hc label <t> claude.session=<기존 세션 id> claude.project=<기록 폴더 이름>` → `Resume 1`로 뜬다(다른 폴더 세션이면 폴더 옮기기까지 시험됨). 끝나면 그 탭을 닫는다.
- **nav-history(마우스 뒤로·앞으로):** 마우스 버튼은 mod 가 왼쪽 위 2px 짜리 창(`place: none` + 스스로 여는 kept window)으로 듣는다 → 레이아웃에 칸을 안 넣고, **`herdr-app do mod.open`·`run("mod.open")` 으로 켜지 않는다**(claude-notes 에서 칸이 바깥에 생긴 적이 있음). 맨 위 띠 ← → 아이콘은 `data/nav-history/history.json` 이 있고 `off` 가 없으면 `nav-history.menu-back/menu-forward`(설정 `keys` 와 상관없이 되는 명령)를, 아니면 `openOverlay({mod: "nav-history", kind: "window"})`(역할 없음 = 원본 start)로 켠다 — mod 명령은 `commands()` 에 안 나와서 기록 파일로 가른다. 키는 안 건다. 서버 탭·끝남 유지가 어떻게 되는지는 `desktop/DEV.md` 「마우스 뒤로·앞으로」.
- **맨 위 띠(nav-history, 0.21.0):** 시스템 제목 표시줄은 레이아웃 **맨 바깥 칸**의 `titlebar: none` 으로만 꺼진다. 앱이 mod 칸을 넣으며 맨 바깥을 한 겹 더 감싸면 그 설정이 안쪽에 남아 안 먹고 빈 시스템 띠가 다시 보인다(2026-12-09 실측) — 띠 설치가 맨 바깥에 다시 건다. 띠 칸의 `props.titlebar_was` 가 넣기 전 값(감쌌으면 `wrapped`)이라 손으로 지우지 않는다.
- **(Windows) Ctrl+N은 앱이 먼저 받는다**(터미널 안에서도) → Claude 입력 기록 이동은 ↓ 키로. Ctrl+N이 이미 다른 동작에 걸려 있으면 설치가 멈춘다. 예전 ccd-key(mod가 키를 받음)는 자주 안 먹어서 0.9.0에 앱 자체 `tab.new`로 바꿨다 — Claude 탭은 우상단 `+` 메뉴로 연다.
- 탭 x 두 번 눌러 닫기는 **상단 탭 x만**이다. `Ctrl+Shift+W`(macOS Cmd+W, tab.close)·우클릭 메뉴 닫기는 그대로 바로 닫힌다.
- Windows 로컬 Codex는 원본 그림을 유지하고 Alt+V를 보낸다. Windows 로컬 Claude Code는 그림 붙여넣기 뒤 클립보드에 그림 대신 파일(`C:\Users\Public\herdr-paste\paste-*.png`)이 남는다.
- 원래 단축키 설정은 `keys.json.bak-imagepaste`·`keys.json.bak-ccdkey`로 백업된다. 화면이 망가지면 앱에서 `Ctrl+Alt+Shift+Esc`(기본 화면 복귀).
- 왼쪽 Agents에 안 보이는 Claude 탭 = 백그라운드로 돌던 세션을 `/resume`으로 연 경우 → `claude stop <id>` 후 그 탭에서 `claude --resume`.
- `Alt+위/아래`(macOS `Ctrl+Cmd+↑/↓` 또는 앱 기본 `Cmd+[`/`Cmd+]`, 앱 `agent.next/prev`)는 사이드바에 지금 보이는 칸의 목록 순서로 세션을 옮긴다(0.31.0) — 공간 칸 = 기기 → 공간 → 탭(접힌 공간도 거침, my-spaces 가 `setAgentOrder`), 상태·최근 칸 = 화면 순서(my-agents). 스위치가 없으면 Agents 목록 순서. `Alt+←/→`(macOS `Ctrl+Cmd+←/→`)는 세 칸 스위치 왼쪽·오른쪽 칸(`sidebar-switch.prev/next`, my-agents 설치가 keys.json 에 플랫폼별로 건다 — `install_agents_name_only.SWITCH_KEYS_BY_PLATFORM`, macOS 는 Ctrl+Cmd+↑/↓ = agent.prev/next 도 걸고 예전 Alt+←/→ 는 걷어냄. 앱 기본(Windows `pane.go:left/right`) 이거나 비어 있을 때만 바꾸고 손으로 건 다른 동작은 그대로, `--remove` 면 앱 기본으로 되돌림, 백업 `keys.json.bak-sidebarkeys`. 패널 이동은 Alt+H/L). `Ctrl+PageUp/PageDown`은 상단 탭 순서다(버그 아님).
- 설정 폴더 `~/.config/herdr-app/`(`AGENTS.md`가 앱 전체 설명서 — 단축키 규칙은 「Keys」 절).


## 1-5. 각자 덧붙인 기능 지키기 — 덧붙이기(addons, 0.14.0)

복제본(`my-tabs`·`my-spaces`·`my-agents`)은 설치·업데이트 때마다 **기본 mod 에서 처음부터 다시 만든다**. 그래서 플러그인 밖에서 복제본에 버튼·코드를 더 넣어 두면 다음 `설치`·`내세팅`·`--apply` 때 말없이 사라졌다(설치 기록상 '우리가 쓴 파일'이면 손으로 고친 흔적으로도 안 잡힘).
- 지키는 법: `~/.config/herdr-app/.herdr-custom/addons/<이름>.json`에 적어 둔다. 복제본을 만들 때마다(`patchlib.desired_clone`) 플러그인 패치 다음에 같이 건다. 꼴과 규칙은 `desktop/scripts/addons.py` 맨 위.
  - `tabs_button`: 상단 탭 바 Files 왼쪽에 버튼 → 그 mod 를 dialog 로 연다(`{"mod","label","icon","width","height"}`, 그 mod 가 깔려 있을 때만).
  - `patches`: `{"my-tabs": [["원래 문장", "바꿀 문장"], ...]}` — 플러그인 패치를 다 건 뒤 내용 기준.
- 못 거는 덧붙이기(문장 못 찾음·형식 오류·여는 mod 없음)는 **그것만 빼고** 나머지는 그대로 만든다. 한 덧붙이기 안의 패치는 다 걸리거나 하나도 안 걸린다.
- 상태표·적용 결과 아래 `덧붙이기 — my-tabs: 덧붙이기 <이름>` 줄로 보인다. `!!`로 시작하는 줄(못 넣음)이면 기능 상태가 '최신'이어도 그 버튼·코드가 빠진 것이니 사용자에게 알린다(앱 업데이트로 문장이 바뀐 경우가 많음).
- **설치·업데이트·되돌리기는 이 폴더를 만들거나 지우지 않는다**(`--remove`·`3_되돌리기.bat`도 안 건드림). 각자 넣은 mod 폴더(`mods/<각자 이름>`)도 플러그인 기능 목록에 없으면 건드리지 않는다.
- 에이전트가 덧붙이기 파일을 새로 쓰는 건 **사용자가 그 기능을 요청했거나 옮기기를 승인했을 때만**이다. 있는 파일을 지우지 않는다.
- 사용자가 "복제본에 이런 버튼/기능 붙여줘"처럼 플러그인에 없는 개인 기능을 원하면, 플러그인을 고치지 말고 그 PC 에 mod 폴더 + 덧붙이기 파일로 넣는다(공개 플러그인에 개인 서비스용 코드를 넣지 않는다).
- 문장은 기본 mod 이름 기준(`mods/tabs/…`)으로 적는다 — 설치된 `my-tabs/main.js`에서 복사하면 `mods/my-tabs/`라 안 맞는다.

---

# 2갈래. 서버·웹 관제 연동 — `$K/server/`, `hooks/`

앱 mod(1갈래)는 그 PC 화면에서만 돈다. 여기는 **서버가 엔진 문서·이름표를 직접 고쳐서** 앱이 꺼져 있어도, 앱이 업데이트돼도, 웹 관제 화면에서도 같은 상태가 보이게 하는 것들이다.

## 2-1. 서버 상주 탭 이름 동기화 (herdr-title-sync)

Claude는 `/rename` 이름을 **창 제목**으로 내보내고, 서버 herdr-core는 자기가 보는 모든 기기의 터미널 제목을 한 목록(`terminal.list`)으로 갖는다. 앱 사이드바는 머신마다 엔진 문서 `herdr-app`으로 그리므로, **서버 상주 프로그램이 그 문서의 탭 이름을 직접 고친다.**

- 설치(서버, 플러그인 버전이 바뀌어도 서비스가 안 끊기게 고정 위치로 복사):
  ```bash
  mkdir -p ~/.local/share/herdr-title-sync ~/.config/systemd/user
  cp "$K/server/herdr_title_sync.py" ~/.local/share/herdr-title-sync/
  cp "$K/server/herdr-title-sync.service" ~/.config/systemd/user/
  systemctl --user daemon-reload && systemctl --user enable --now herdr-title-sync
  ```
  플러그인을 갱신한 뒤 스크립트가 바뀌었으면 `cp` 다시 + `systemctl --user restart herdr-title-sync`. 바뀌었는지: `diff -q ~/.local/share/herdr-title-sync/herdr_title_sync.py "$K/server/herdr_title_sync.py"`.
- 확인: `journalctl --user -u herdr-title-sync -n 20`(「탭 이름 바꿈」), 시험만: `python3 herdr_title_sync.py --once --dry-run`, 테스트: `python3 -m pytest "$K/server/tests"`.
- 규칙: 이름 없던 탭은 바로 제목으로 / 직접 이름 붙인 탭은 제목이 **바뀔 때만** / Claude 창이 둘 이상인 탭·「Claude Code」 기본 제목은 안 건드림 / 문서 version을 맞춰 써서 앱과 동시에 바뀌면 다음 차례(3초)에 다시.
- 한계: `/rename` 안 한 세션도 Claude 자동 제목이 붙어 이름 없던 탭에 들어간다(제목만으론 구별 불가). 앱 문서 형식이 바뀌면 손봐야 한다.
- **1갈래 title-sync mod와 어느 쪽을 쓰나**: 서버가 machine add로 보고 있는 PC는 서버 동기화만으로 충분하다. 서버와 안 이어진 PC(혼자 쓰는 PC)는 앱 mod를 깐다. 둘 다 있어도 같은 이름을 쓰므로 해는 없다.

## 2-2. 빈 공간 되돌리기 (같은 프로그램, 0.5.2)

앱에서 마지막 탭을 닫아 사라진 공간을 **문서에 탭 0개 공간(`tabs: []`)으로 되돌린다** — 앱은 그런 공간을 지우지 않고 보통 공간처럼 보여 주므로, 앱·웹·다른 PC가 같은 빈 공간을 본다(1갈래 my-spaces의 흐린 줄은 그 PC에만 보임 — 서버와 이어진 PC에선 진짜 빈 공간이 생기면서 흐린 줄은 스스로 사라진다).
- 되돌리는 것: **탭이 딱 1개였던, 이름 있는 공간**이 사라졌고 그 안의 세션이 죽었거나 다른 공간으로 옮겨졌을 때. 같은 id·같은 자리.
- 안 되돌리는 것: 탭 여러 개인 공간을 통째로 닫음 / 이미 비어 있던 공간을 지움 / 이름 없는 공간(문서 name이 "") / **세션이 살아 있는데 어느 공간에도 없음**(공간만 지우는 도구로 일부러 지운 것). 끌어 옮기는 도중에도 잠깐 이 상태라 `KEEP_WAIT_SECONDS`(10초) 지켜본 뒤 판단한다.
- 서버와 이어진 기기만 본다. 프로그램을 다시 켠 직후 첫 차례는 기억만 한다(그 사이 사라진 공간은 못 되돌림).
- 빈 공간을 없애려면: 앱에서 그 공간 우클릭 Close(또는 문서에서 그 공간을 지우는 도구).
- 확인: `journalctl --user -u herdr-title-sync | grep 되돌림`

## 2-3. '끝남' → '쉬는 중' (봤음 표시)

0.37.1부터 Codex 터미널 제목이 `[ ! ] Action Required`처럼 시작하면 Agents·Spaces·탭에 답 기다림(blocked)을 표시한다. 답하면 엔진 상태를 다시 따른다. 제목 표시가 꺼져 있으면 이 보정은 동작하지 않는다.

엔진 상태 `done` = "사용자가 안 보는 사이 끝남". **앱 본체는 끝남 세션을 보는 순간 엔진 상태를 `idle`로 바꾼다**(seen.json) — 웹 같은 다른 화면에서 본 세션은 `done`으로 남는다. 그래서 **엔진 상태만으로 끝남/쉬는 중을 가르면 앱과 어긋난다.** 끝남 판정은 이 둘을 같이 본다:
- 엔진 `done` 이고 `herdr.seen < turn`(또는 이름표 없음) → 끝남 / `herdr.seen >= turn` → 쉬는 중
- 엔진 `idle` 이고 이름표가 있는데 `herdr.seen < turn` → **끝남**(앱이 본 뒤 「끝남으로 표시」·5초 안에 떠나기로 turn-1 이 된 것) / 그 밖 → 쉬는 중
- 「끝남으로 표시」는 엔진 `done`·`idle` 둘 다 받는다(일하는 중·답 기다림만 막음). 엔진 `done`만 받으면 앱에서 본 세션은 되돌릴 수 없다.
- **앱**: 앱이 탭을 보면 엔진 터미널에 이름표 `herdr.seen=<본 턴 번호>`를 붙인다 → `turn`과 같으면 봤음. 엔진 이름표라 서버에서도 `hc get --json`의 `labels`로 보인다(앱 실행 파일에도 이 이름이 있다).
- **다른 화면(웹 관제 등)**: 이 이름표를 읽으면 앱에서 본 끝남을 쉬는 중으로 보일 수 있고, 그 화면에서 봤을 때 `hc label <t> herdr.seen=<turn>`으로 올리면 앱과 맞춰진다. 앱은 남이 올린 이름표를 따른다(아래 줄).
- **끝남으로 되돌리기(0.15.0, 회사 PC 앱 0.1.18 실측)**: `hc label <t> herdr.seen=<turn-1>`이면 앱을 다시 켜지 않아도 Agents·Spaces·상단 탭이 다시 끝남이 된다(원격 기기 세션 `macmini/t2`도 같음) — 앱은 남이 바꾼 이름표를 따른다. 이름표를 지우기만(`herdr.seen=`) 하면 화면이 안 바뀐다. 지금 보고 있는 세션에 붙이면 앱이 곧바로 다시 봤음으로 붙인다. 앱의 Agents 상세 카드 「끝남으로 표시」(1갈래 my-agents)가 이것이다.
- 언제 '봤음'으로 치나: **done 세션을 연 순간이 아니라, 5초 넘게 열어 본 뒤 다른 세션을 누를 때.** 앱은 1갈래 done-hold로 보는 동안 표시를 늦추고, 5초 안에 떠나면 이름표를 turn-1로 내려 끝남으로 되돌린다(0.33.0). 다른 화면도 같은 규칙을 따르는 게 좋다(페이지를 그냥 떠나면 기록 안 함).

## 2-4. 세션 이름표 훅 — `hooks/label_session.py`

플러그인이 `SessionStart`(새로·/clear·resume)마다 herdr 터미널에 `claude.session=<세션 id>`·`claude.project=<기록 폴더 이름>` 이름표를 단다.
웹 관제 화면이 이 둘로 `~/.claude/projects/<project>/<session>.jsonl`을 찾아 대화를 보여 준다. herdr 밖에서는 아무것도 안 한다.
- 훅은 백그라운드(`async`, 0.9.1)로 돈다 — 세션 시작을 막지 않는 대신 이름표가 몇 초 늦게 붙을 수 있다(보안 프로그램 있는 Windows는 셸 하나 띄우는 데 1초쯤). 이름표를 읽는 쪽은 없으면 나중에 다시 읽게 만든다.
- 이름표가 안 보이면: 그 터미널의 claude를 한 번 다시 켠다(훅은 세션 시작 때만 돈다). `hc get --json -- tN`의 `labels`로 확인.
- **대화형이 아닌 claude(`claude -p`·Agent SDK)는 이름표를 안 단다**(0.20.2). 훅·스크립트가 띄운 `claude -p` 는 부모 창의 `HC_TERMINAL_ID` 를 물려받아 부모 창 이름표를 자기 세션으로 덮었고, Branch·Resume 이 엉뚱한 요약 세션을 열었다. 훅의 `CLAUDE_CODE_ENTRYPOINT` 가 `sdk` 로 시작하면 건너뛴다(대화형은 `cli`, `claude -p` 는 부모가 `cli` 여도 `sdk-cli` — 2026-12-09 재현). 이미 덮인 이름표는 그 탭 claude 가 다시 시작(/clear·resume·새로)할 때 고쳐진다. 덮였는지는 이름표가 가리키는 `.jsonl` 의 `"entrypoint"` 가 `sdk-cli` 인지로 안다.
- `python`이나 `python3` 중 하나가 PATH에 있어야 한다.
