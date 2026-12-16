# herdr 데스크톱 앱 커스텀 (Windows)

herdr 데스크톱 앱(herdr-app)에 아래 기능들을 깔아 주는 묶음입니다. **기능마다 상태를 보고, 낡았거나 없는 것만 고칩니다** — 이미 최신인 기능의 파일은 건드리지 않습니다(다시 쓰면 그 직후 단축키가 잠깐 안 먹는 일이 있었음).
다른 PC 에서도 이 폴더를 통째로 옮겨 `1_설치.bat` 을 더블클릭하면 됩니다.

| # | 기능 | 어디서 보이나 |
|---|---|---|
| 1 | **기본 레이아웃을 내 것(`my-main`)으로 복제** — "설정해도 계속 기본값으로 돌아감" 해결. 아래 2~8 이 모두 이 위에 얹힘 | 화면 전체 |
| 2 | **`/rename` → 탭 이름 따라가기** — 세션 이름을 바꾸거나, 첫 대화 뒤 Claude 가 제목을 지으면 상단 탭 이름이 그걸로 바뀜 | 상단 탭 |
| 3 | **Ctrl+Shift+V 이미지 붙여넣기** — 클립보드가 그림이면 PNG 로 저장해 경로를 붙여 Claude 가 그림으로 읽음 (글자면 그냥 글자) | 터미널 |
| 4 | **좌하단 Agents 목록** — `공간이름 · 세션명` 대신 세션명만 + 작업 중인 세션 아래에 "지금 하는 일" + **줄 우클릭 「끝남으로 표시」**(열어 본 세션을 슬랙 '읽지 않음'처럼 다시 끝남으로. 쉬는 중이고 지금 안 보고 있는 세션만) + 줄 왼쪽에 **그 세션이 속한 공간의 색 칩**(프로그램이 섞여 있으면 원래 프로그램 아이콘), 오른쪽에 **터미널 주소**(`t7` — `hc` 가 쓰는 그 id)·지난 시간 + 하루 넘게 쉰 세션은 이름을 흐리게 + **칸 높이는 내용만큼만**(세션이 적으면 Agents 칸이 줄고 Spaces 가 나머지를 씀, 두 목록 높이 합의 절반까지. Agents 머리의 정렬 아이콘 → 「높이를 내용에 맞춤」으로 끔) | 좌하단 Agents |
| 5 | **상단 탭 바** — 이름 없는 Claude 탭은 `2` 대신 `Claude Code`(앱 0.1.16 부터는 앱이 직접 프로그램 이름·Claude 제목을 보여 줌) + 탭을 끌 때 놓일 자리에 점선 + **x 를 한 번 누르면 빨간 바탕, 3초 안에 한 번 더 눌러야 닫힘**(실수로 바로 닫히지 않게) | 상단 탭 |
| 6 | **Ctrl+N → 새 터미널 탭** — 앱 자체 기능(`tab.new`)을 Ctrl+N 에 건다. 예전판(Ctrl+N → 새 Claude 탭)은 키가 자주 안 먹어서 뺐고, 깔려 있으면 치운다. Claude 탭은 우상단 `+` 메뉴로 | 어디서든 Ctrl+N |
| 7 | **좌상단 Spaces 접기/펼치기** — 공간 줄 왼쪽 ▾/▸ 로 그 공간의 세션 목록을 펼침. 세션마다 이름 + 상태(작업 중 도는 표시 / `Needs you` / 끝남 채운 점 / 쉬는 중 빈 동그라미), 작업 중이면 아래 작은 글씨로 하는 일. 세션 줄을 누르면 그 창으로 이동, **끌어서 다른 공간 줄에 놓으면 그 공간으로 옮김**(같은 기기만, 대화는 안 끊김). 펼침 상태는 앱을 다시 켜도 유지(처음엔 선택된 공간만 펼침). **마지막 세션을 닫아 세션이 0개가 된 공간은 흐린 빈 줄로 남는다**(이름을 붙인 공간만) — 누르면 같은 이름·폴더·색으로 다시 열리고(기본 셸 탭 1개), 다른 세션을 끌어다 놓을 수도 있다. 줄 오른쪽 `×` 는 완전히 없애기 세션 줄 오른쪽엔 **터미널 주소(`t7`)와 지난 시간**, 하루 넘게 쉰 세션은 이름을 흐리게. **접힌 공간 줄엔 세션 수와 그 안에서 가장 급한 상태**(확인 필요 `!` / 끝남 점 / 작업 중 도는 표시), 기기 줄엔 그 기기의 세션 수. **세션이 없는 공간 줄은 낮고 흐리게**(선택된 공간은 그대로) | 좌상단 Spaces |
| 8 | **우상단 `Resume` — 종료된 Claude 세션 일괄 이어하기** — 재부팅·로그아웃 뒤 herdr 를 켜면 탭은 그대로인데 claude 는 꺼지고 셸만 남습니다. Files 왼쪽 `Resume` 버튼(이어할 세션이 있으면 강조 + `Resume 3` 처럼 개수)을 누르면 그런 탭 목록이 뜨고(마지막 답변 시각·권한 모드, 최근 순), 고른 탭마다 `claude --resume` 으로 이전 대화를 엽니다. 권한 옵션(`--dangerously-skip-permissions` 등)은 대화 기록을 보고 자동으로 붙입니다. 일부러 끈 세션은 줄 오른쪽 `삭제`로 목록에서 뺍니다(탭·대화 기록은 남음). 이 PC 탭만 | 우상단 |
| 9 | **앱 설정** — 어두운 화면 + 사용 통계 안 보냄 (`settings.json` 의 `appearance`·`telemetry` 두 항목만, 되돌리면 적용 전 값) | 앱 전체 |
| 10 | **우상단 `Notes` — 보고 있는 Claude 세션의 notes 를 오른쪽 패널에서** — notes 플러그인(0.22.0+)은 herdr 안에서 TUI 옆 창을 숨기므로, Files 왼쪽 `Notes` 를 누르면 오른쪽 패널(Files·Changes 자리)에 지금 보고 있는 세션의 목표·할 일·결과물·메모가 보입니다(보기만, 2초마다 새로 읽음). 다른 탭을 누르면 그 세션 노트로 바뀝니다 | 우상단 |
| 11 | **우상단 `Branch` — 보고 있는 Claude 세션을 새 탭에 갈래로** — claude 안 `/branch` 는 지금 창이 새 갈래로 넘어가서, 원래 세션을 계속 쓰려면 다른 터미널을 열어 `--resume` 해야 했습니다. Files 왼쪽 `Branch` 를 누르면 지금 탭은 원래 세션 그대로 두고, 바로 오른쪽 새 탭에서 `claude --resume <id> --fork-session`(지금까지 대화를 복사한 새 세션)을 엽니다. 갈래 이름은 `<원래 이름>_br`(이미 있으면 `_br2` …)로 붙어 탭과 `/resume` 목록에서 구분됩니다. 지금 claude 를 켤 때 쓴 권한·모델 옵션(`--dangerously-skip-permissions`·`--permission-mode`·`--model` 등)을 그대로 붙입니다. Claude 가 일하는 중에도 됩니다. `+` 메뉴로 연 Claude 탭이든, 셸 탭에서 `claude` 를 쳐서 켠 탭이든 됩니다(0.17.1). 이 PC 탭만 | 우상단 |
| 12 | **마우스 뒤로·앞으로 버튼으로 방금 보던 세션으로 이동** — 슬랙처럼 마우스 옆 버튼(뒤로)을 누르면 직전에 보던 세션·탭·공간(과 오른쪽 Files·Changes 패널)으로, 앞으로 버튼은 되돌아갑니다. 맨 위 띠(시스템 제목 표시줄 자리) 왼쪽의 ← → 아이콘도 같은 일을 하고, 띠 오른쪽에 최소화·최대화·닫기가 있습니다(띠 빈 곳을 끌면 창이 움직임). 서버 탭도 같습니다. 키는 걸지 않습니다(Alt+Shift 등이 안 먹어서 뺌). 원본 [dawidope/herdr-nav-history](https://github.com/dawidope/herdr-nav-history) 0.2.0(MIT)을 그대로 가져온 것이고, 앱 0.1.16 이상이 필요합니다. 창 버튼이 두 벌 안 되게 5번 `my-tabs` 가 탭 줄 창 버튼을 끕니다. 깔고 나서 **← → 아이콘을 처음 누르면 켜집니다**(알림 'Nav history on' — 명령 팔레트 `Nav history: start` 와 같음, 그 뒤로는 앱을 켤 때마다 저절로 켜짐). 켜졌는지는 `python setup.py` 상태 줄 괄호(켜짐·아직 안 켬·꺼 둠) | 맨 위 띠·마우스 |
| 13 | **오른쪽 Files 패널 확장(`my-files`) — 원격 기기 파일 받기·열기·자동 따라가기** — 맥미니 같은 원격 탭에서 에이전트가 만든 HTML·그림·PDF 를 이 PC 에서 봅니다. Files 위 입력 칸에 경로를 넣고 Enter 면 그 폴더로(파일이면 바로 받기·열기, 제목 옆 `⟲ 탭 폴더`로 돌아감). 이 PC 파일을 누르면 기본 프로그램으로 열립니다(글자 미리보기는 우클릭). 원격 파일을 처음 누르면 저장 창(처음엔 Downloads)이 뜨고 받은 뒤 다시 누르면 열립니다. 원격 원본이 바뀌면 3초 안에 같은 자리에 다시 받고 '바뀐 파일을 받았습니다' 알림만 띄웁니다(열어 둔 브라우저에서 F5). 우클릭: 받기·다른 위치로 받기·폴더에서 보기·따라가기 끄기·글자 미리보기·전체 경로 복사. 받기는 herdr 연결(`hc exec`)만 쓰고, mac·Linux 원격만 됩니다(100MB 넘는 파일은 안 받음) | 오른쪽 Files |
| 14 | **우상단 `Live` — 화면을 보고 말로 지시받는 Claude 세션(live 세션)** — 누르면 live 세션이 있으면 그 창으로 가고, 없으면 지금 보고 있는 탭과 **같은 폴더·같은 권한 옵션**으로 바로 오른쪽 새 탭에 켭니다. live 세션엔 `live-screen`(이 플러그인의 `live-screen/`)이 붙어 ① 모니터를 계속 캡처해 두고 Claude 가 최신 화면을 바로 받고, 화면이 바뀌고 멈출 때까지 기다리고(영역 지정 시 약 0.5초), 화면·창 변화를 channel 알림으로 받습니다 ② **Ctrl+F12** 를 누르고 말하면 이 PC 안에서 받아써서(Whisper small + SenseVoice) live 세션에 직접 친 것처럼 넣고(`hc send`), 첫마디가 「멈춰·멈추고·그만…」이면 하던 일을 멈춘 뒤(`hc interrupt`) 남은 말을 새 지시로 보냅니다. 클릭·입력은 하지 않습니다(cua-driver 몫). live 세션이 살아 있으면 버튼이 `Live ●` 로 강조됩니다. 준비물이 따로 있습니다 → 아래 「Live — 화면·음성」 | 우상단 |

4·5·7번(좌하단 Agents·상단 탭·좌상단 Spaces)에서 **'끝남' 세션은 눌러 봐도 끝남(채운 점)으로 남고, 다른 세션을 누를 때 '쉬는 중'(빈 동그라미)으로 바뀝니다**(앱 기본은 누르는 순간 바뀜 — 표시만 늦춤). 13번(마우스 뒤로·앞으로)으로 옮겨도 같고, 서버 탭도 같습니다.

## 준비물

- **herdr 데스크톱 앱** 설치되어 있고 **켜져 있을 것** (`%LOCALAPPDATA%\Programs\herdr-app\herdr-app.exe`)
- **Python 3.9 이상** (`python` 명령이 되어야 함)
- 3번(이미지 붙여넣기)은 Windows 기본 .NET Framework 4 의 `csc.exe` 로 작은 프로그램을 직접 빌드합니다(인터넷 다운로드 없음).
  `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe` 가 없으면 3번만 실패하고 나머지는 깔립니다.
- 14번(`Live`)은 준비물이 따로 있습니다(Python 3.11+·channel·마이크·cua-driver 등) → 아래 「Live — 화면·음성」.

## 설치

1. herdr 앱을 켭니다.
2. (Claude Code 에서는 `/herdr-desktop:herdr-custom 설치` 로 고르는 화면을 띄워 골라 깔 수도 있습니다.) 먼저 **`2_상태확인.bat`** (또는 `python setup.py`) — 기능마다 `최신` / `낡음(무엇이 다른지)` / `없음` / `손으로 고친 흔적` / `고칠 문장 못 찾음` 이 나옵니다. 아무것도 바꾸지 않습니다.
   **한 번에 전부(만든 사람 세팅 그대로):** `python setup.py --mine` (Claude Code 에서는 `/herdr-desktop:herdr-custom 내세팅`) — 1~9 를 모두 깝니다. 최신인 건 안 건드립니다.
3. **`1_설치.bat`** 더블클릭 (또는 `python setup.py --apply`) — 낡음·없음인 기능만 고칩니다. 몇 개만 고르려면 `python setup.py --apply title-sync,my-spaces`. 미리보기는 `python setup.py --dry-run`.
4. 끝에 나오는 결과에서 모든 기능이 `최신`, `바뀐 파일`, `앱: … 오류 없음`, 그리고 **「사람이 눌러 볼 것」**(바뀐 기능만)을 확인합니다.

여러 번 실행해도 결과는 같습니다(최신이면 `변경 없음`, 파일 시각도 그대로).

- 기능 이름: `title-sync`(1·2) · `image-paste`(3) · `my-agents`(4) · `my-tabs`(5) · `newtab-key`(6) · `my-spaces`(7) · `resume-all`(8 — 버튼은 5번 `my-tabs` 안에 있어 둘 다 필요) · `claude-notes`(10 — 버튼은 5번 안) · `claude-branch`(11 — 버튼은 5번 안) · `nav-history`(12 — 맨 위 띠, 5번과 같이) · `my-files`(13)
- **손으로 고친 흔적**: 설치본 mod 파일을 직접 고쳐 둔 경우입니다(설치 기록 `%USERPROFILE%\.config\herdr-app\.herdr-custom\installed.json` 과 비교). 그대로 두고 멈추며, 덮으려면 `--apply <이름> --force` — 덮기 전에 `.herdr-custom\backup\<시각>\` 로 백업합니다.
- 기능 하나만: `python scripts\install_<…>.py --status` / `--dry-run` / (옵션 없음 = 적용) / `--remove` 이 PC 의 앱 설정 폴더는 `%USERPROFILE%\.config\herdr-app\` 입니다.

## 확인 방법 (직접 눌러 보기)

| 기능 | 해 볼 것 |
|---|---|
| 2 | Claude 탭에서 `/rename 테스트` → 2초쯤 뒤 상단 탭 이름이 `테스트` |
| 3 | `Win+Shift+S` 로 캡처 → Claude 창에서 `Ctrl+Shift+V` → 그림 **한 장** 붙음 |
| 4 | Claude 가 일하는 중일 때 좌하단 Agents 에 세션명 + 아래 작은 글씨로 하는 일 / 쉬는 중 줄 우클릭 → 「끝남으로 표시」 → 그 줄·Spaces·상단 탭이 채운 점, 그 세션을 열면 다시 쉬는 중 / 보고 있는·끝남·작업 중 세션 우클릭 → 메뉴가 흐리고 이유 한 줄 / 줄 왼쪽 칩 색이 Spaces 의 그 공간 색과 같음, 오른쪽에 `t7` 같은 주소 / 세션을 하나 닫으면 Agents 칸이 그만큼 줄고 Spaces 가 넓어짐 / Agents 머리 정렬 아이콘 → 「높이를 내용에 맞춤」을 끄면 예전처럼 반반 |
| 5 | `+` 로 새 Claude 탭 → 탭 이름이 번호가 아님(`Claude Code` 또는 Claude 제목) / 탭을 끌면 점선 |
| 5 | 상단 탭의 x 를 한 번 누름 → x 바탕이 빨갛게(탭은 그대로) → 3초 안에 한 번 더 → 닫힘 / 한 번 누르고 3초 기다리면 원래 색으로 |
| 6 | `Ctrl+N` → 지금 공간에 새 터미널 탭 **하나** |
| 8 | 우상단 Files 왼쪽에 흐린 `Resume` → herdr **밖** PowerShell 에서 `hc server stop` → `hc server start`(재부팅과 같은 상태, 일하던 Claude 의 진행 중 답변은 잘림) → `Resume N` 으로 강조 → 누르면 팝업에 탭별 마지막 답변 시각·권한 배지 → `선택한 N개 이어하기`(Enter) → 각 탭에서 claude 가 이전 대화로 열리고 버튼 숫자가 줄어듦. 가볍게: 아무 셸 탭에 `hc label <t> claude.session=<기존 세션 id> claude.project=<기록 폴더 이름>` → `Resume 1` (끝나면 그 탭 닫기) |
| 10 | Claude 탭을 누른 채 우상단 `Notes` → 오른쪽 패널에 그 세션 notes 탭(목표·할 일·메모) → 다른 Claude 탭을 누르면 2초 안에 그 세션 노트로 → `Notes` 한 번 더 누르면 접힘 |
| 11 | Claude 탭을 누른 채 우상단 `Branch` → 바로 오른쪽 새 탭에 같은 대화가 `<원래 이름>_br` 이름으로 열림(`/status` 로 보면 세션 id 가 다름) → 원래 탭에서도 계속 이어서 쓸 수 있음 / 셸 탭·다른 기기 탭에서 누르면 까닭이 뜸(Esc 로 닫기) |
| 12 | 상단 왼쪽 ← 아이콘을 한 번 → 알림 'Nav history on'(켜짐, '모르는 명령' 알림이 뜨면 안 됨) → 탭·공간·서버 세션을 서너 군데 눌러 본 뒤 상단 왼쪽 ← 아이콘 또는 마우스 **뒤로** 버튼 → 방금 보던 곳으로, → 아이콘·**앞으로** 버튼 → 되돌아감 / 끝남(채운 점) 세션으로 뒤로 가도 그 점이 남고, 다른 세션으로 옮기면 빈 동그라미 / 팔레트 `Nav history: stop` 뒤 ← 아이콘 → 다시 켜짐(알림 'Nav history on') |
| 13 | 상단 Files → 패널 위 입력 칸에 `~/Downloads` + Enter → 그 폴더가 맨 위, 제목 옆 `⟲ 탭 폴더` 누르면 원래 폴더로 / 이 PC 파일 클릭 → 기본 프로그램으로 열림, 우클릭 → 「글자 미리보기」 / 원격(맥미니·서버) 탭에서 HTML 클릭 → 저장 창(처음엔 Downloads, 같은 이름이 있으면 `이름 (1)`) → 받는 동안 줄 옆 '받는 중…', 다 받으면 `⟳` → 다시 클릭 → 브라우저로 열림 / 원격에서 그 파일을 고침 → 3초 안에 '바뀐 파일을 받았습니다' 알림(창은 다시 안 뜸) → 브라우저 F5 / 우클릭 → 「따라가기 끄기」 → 표시가 `✓` / Windows 원격이면 '받을 수 없는 기기' |
| 14 | Claude 탭을 누른 채 우상단 `Live` → 바로 오른쪽 새 탭에 claude 가 같은 폴더로 켜짐 → 경고 창에서 'I am using this for local development' → 몇 초 뒤 버튼이 `Live ●` / 다른 탭에서 `Live` → live 세션 창으로 이동 / Ctrl+F12 → 삑 + 주 모니터 위 「🎤 듣는 중」 → "지금 몇 시인지 알려줘" → 약 2초 뒤 live 세션에 `[음성] 지금 몇 시인지 알려줘` / Claude 가 일하는 중 Ctrl+F12 → "멈추고 ○○ 해줘" → 멈춘 뒤 새 지시 |
| 4·5·7 | 다른 세션에 있을 때 끝난(채운 점) 세션을 누름 → **계속 채운 점**(탭 점·공간 점도 그대로) → 다른 세션을 누르면 그때 빈 동그라미 |
| 7 | 좌상단 공간 줄 왼쪽 ▾ 누르면 세션 목록이 접히고(▸) 다시 누르면 펼쳐짐 — 이때 **선택된 공간은 안 바뀜** / 세션 줄 누르면 그 창으로 이동 / 앱 껐다 켜도 펼침·접힘 그대로 / 공간을 끌어 순서 바꾸기도 그대로 됨 / 세션 없는 공간엔 버튼 없음 / 세션 줄을 다른 공간 줄로 끌면 그 줄에 점선 → 놓으면 그 공간으로 넘어가고 대화가 그대로 이어지며 탭 이름도 그대로 / 다시 원래 공간으로 끌어 옮기기 / 같은 공간 안에서 세션 줄을 다른 세션 줄 위로 끌면 그 줄에 점선 → 놓으면 그 탭 자리로 순서가 바뀜(상단 탭 순서도 같이, 0.7.2) / 목록 밖에 놓으면 취소 / 세션 줄 오른쪽에 주소(`t7`)·지난 시간(Agents 목록과 같은 값) / 세션이 있는 공간을 접으면(▸) 줄 오른쪽에 세션 수, 그 안에 끝남·확인 필요·작업 중이 있으면 표시도 / 세션 없는 공간 줄이 낮고 흐림 |

이 동작들은 SSH 나 `hc send` 로는 시험할 수 없고, 그 PC 앞에서 직접 눌러야 합니다.

## 상태 확인 · 되돌리기

- **`2_상태확인.bat`** — 아무것도 바꾸지 않고 기능별 상태만 보여 줌 (`python setup.py --status`, `--json` 가능)
- **`3_되돌리기.bat`** — 전부 해제하고 기본 레이아웃(`main`)으로 돌아감. 복제본 파일은 남겨 둠(`mods\resume-all\`·`mods\claude-notes\`·`mods\claude-branch\`·`mods\nav-history\` 만 지움 — 켜 둔 Nav history 창도 끔, 맨 위 띠는 레이아웃에서 빼고 제목 표시줄 설정을 되돌림, 지나온 기록 `data\nav-history\` 는 남김)
- **각자 덧붙인 기능**(복제본에 넣은 내 버튼·코드)은 `%USERPROFILE%\.config\herdr-app\.herdr-custom\addons\<이름>.json` 에 적어 두면 다시 설치해도 지켜집니다 — 꼴은 `scripts\addons.py` 맨 위. 이 폴더는 되돌리기도 안 건드립니다
- **완전 삭제** — 되돌리기 후 `%USERPROFILE%\.config\herdr-app\` 에서 `layouts\my-main.json`, `mods\my-agents\`, `mods\my-tabs\`, `mods\my-spaces\`, `mods\my-files\` 를 지움
- 화면이 망가졌을 때 비상 탈출: 앱에서 **`Ctrl+Alt+Shift+Esc`** (기본 화면으로 복귀)

## 알아 둘 점

- **기본 레이아웃·기본 mod 는 읽기 전용**입니다. 앱을 켤 때마다 원본으로 덮어쓰기 때문에 직접 고치면 안 되고, 이 묶음처럼 복제본을 고칩니다.
- **단축키가 mod 를 가리키면 앱이 그 mod 칸을 스스로 넣습니다.** 손으로 또 넣으면 두 번 동작합니다(그림 두 장). 설치 스크립트는 이를 감안해 중복이면 하나만 남깁니다.
- 이미지 붙여넣기 뒤 클립보드에는 그림 대신 PNG 파일이 남습니다(그림판에 바로 붙이기는 안 됨). 저장 위치 `C:\Users\Public\herdr-paste\`, 하루 지나면 자동 삭제. 다른 기기(원격) 창은 손대지 않습니다.
- **Ctrl+N 은 앱이 먼저 받습니다**(터미널 안에서도). 그래서 터미널 프로그램 쪽 Ctrl+N(Claude 입력 기록 아래로 이동 등)은 못 씁니다 — 기록 이동은 방향키 ↓ 로. 원래 단축키 설정은 `keys.json.bak-newtabkey` 로 백업됩니다. Ctrl+N 이 이미 다른 동작에 걸려 있으면 설치가 멈추고 알려 줍니다.
- **Nav history(12)는 설치만으로는 안 켜집니다 — 맨 위 띠 ← → 아이콘을 처음 누를 때 켜집니다**(팔레트 `Nav history: start` 로 켜도 같음). 켜지기 전엔 마우스 옆 버튼이 안 먹습니다. 마우스 옆 버튼은 mod 가 왼쪽 위에 띄운 2px 짜리 투명 창이 듣습니다(레이아웃 칸은 안 늘어남). `Nav history: stop` 으로 끈 뒤에도 아이콘을 누르면 다시 켜집니다. 키(Alt+Shift+←/→ 등)는 걸지 않고, 예전 판(0.19.x)이 건 키는 다시 설치할 때 걷어냅니다(다른 동작에 걸린 키는 그대로). 설정(`nav-history.json`: 마우스 끄기, 버튼 맞바꾸기, 기록 개수)은 팔레트 `Nav history: settings`.
- `Ctrl+Shift+V` 가 원래 하던 글자 붙여넣기는 그대로 됩니다(클립보드가 글자일 때). 원래 단축키 설정은 `keys.json.bak-imagepaste` 로 백업됩니다.
- 좌하단 Agents 에 안 보이는 Claude 탭이 있으면: 백그라운드로 돌던 세션을 `/resume` 으로 연 경우입니다 → `claude stop <id>` 후 그 탭에서 `claude --resume`.
- `Alt+위/아래` 는 Agents 목록 순서, `Ctrl+PageUp/PageDown` 이 상단 탭 순서입니다(버그 아님).

## Live — 화면·음성 (claude-live)

live 세션 = `claude --mcp-config ~/.claude/live-screen/live-screen.mcp.json --dangerously-load-development-channels server:live-screen` 로 켠 Claude 세션입니다. 우상단 `Live` 가 이 명령을 대신 칩니다(보고 있는 탭의 폴더·권한 옵션을 물려받음).

**준비물**
- **Windows 10(2004) 이상** — 화면 막대를 캡처에서 빼는 기능(`WDA_EXCLUDEFROMCAPTURE`)이 이 판부터 있습니다.
- **herdr 앱 + `hc`** — live 세션이 herdr 탭 안에서 돌아야 말이 그 세션으로 들어갑니다(탭 주소 `HC_TERMINAL_ID`). herdr 밖에서 켜면 화면 도구만 되고 음성은 꺼집니다.
- **Claude Code 의 channel 기능**(연구용 미리보기) — claude.ai 로그인이어야 하고, Team·Enterprise 조직은 관리자가 channels 를 켜야 합니다. 켤 때마다 개발용 채널 경고가 한 번 뜹니다(`I am using this for local development`). `claude -p`(비대화형)에선 channel 이 안 붙습니다.
- **Python 3.11 이상**(`py` 런처) — 설치가 `~/.claude/live-screen/.venv` 를 만들고 `requirements.txt`(mss·numpy·pillow·psutil·sherpa-onnx·sounddevice·faster-whisper)를 받습니다.
- **디스크·메모리** — 받아쓰기 모델 SenseVoice 약 230MB(설치 때 GitHub 에서), Whisper small 약 480MB(처음 말할 때 Hugging Face 에서 자동). live 세션 하나당 메모리 약 1GB.
- **마이크** — `~/.claude/live-screen/voice.json` 의 `mic`(장치 이름 일부, 비우면 Windows 기본 마이크). 웹캠 마이크는 스피커 소리도 들으니 영상을 크게 틀어 두면 섞일 수 있습니다.
- **화면 조작(클릭·입력)** — live-screen 은 보기만 합니다. 앱을 조작하려면 **cua-driver MCP**(trycua/cua 의 `cua-driver mcp`)를 Claude Code 에 붙이세요. Chrome 웹은 chrome-devtools-mcp 도 됩니다. cua-driver 의 기본(background) 글자 입력은 대상 창이 뒤에 있으면 조용히 무시될 수 있어, live-screen 으로 화면을 보고 확인한 뒤 `delivery_mode: foreground` 로 다시 하게 하면 됩니다.

**설정** `~/.claude/live-screen/voice.json` (없으면 설치가 `voice.example.json` 으로 만듦, 다시 설치해도 안 덮음)
- `hotkey`(기본 `ctrl+f12` — 다른 프로그램이 쓰면 바꾸기) · `mic` · `language`(기본 ko) · `stop_words`(첫마디가 이걸로 시작하면 멈춤) · `vocab`(Whisper 힌트 단어 — 자주 쓰는 앱·사람 이름)

**알아 둘 점**
- 핫키는 먼저 켠 live 세션 하나만 가집니다(live 세션은 하나만 두는 게 맞습니다).
- 말은 channel 이 아니라 `hc send` 로 넣습니다 — channel 글은 Claude Code 가 '사용자 지시가 아님'으로 넘겨서 지시로 못 씁니다. 화면 변화 알림만 channel 로 옵니다.
- 받아쓰기는 이 PC 안에서만 합니다. 화면은 Claude 가 도구를 부를 때만 그 한 장이 모델로 갑니다. 알림에서 빼는 것: Claude 터미널(herdr 창 등), 같은 자리에서 되풀이되는 변화(영상), 활성 창과 안 겹치는 변화.
- 코드를 고친 뒤엔 live 세션에서 `/mcp` → live-screen → Reconnect. 로그는 `~/.claude/live-screen/live_screen.log`.

## herdr 업데이트 후

커스텀은 **날아가지 않고** 업데이트도 정상 적용됩니다(업데이트가 덮어쓰는 건 기본 파일뿐). 4·5·7번 복제본(my-agents·my-tabs·my-spaces)은 새 기본 mod 에서 다시 만든 내용과 비교되므로, 앱이 바뀌면 `2_상태확인.bat` 에 `낡음` 으로 나오고 `1_설치.bat` 으로 새 버전의 기본 화면 개선을 받습니다. 복제본 `main.js` 를 손으로 고쳤으면 `손으로 고친 흔적` 으로 멈추니, 계속 쓸 수정이면 `scripts\` 의 설치 스크립트를 고치세요.

1. `2_상태확인.bat` — 모두 `최신` 이면 **할 일 없음**.
2. 새 버전의 탭 바·Agents·Spaces 개선을 받고 싶거나 화면이 깨졌으면:
   1. 앱에서 `Ctrl+Shift+L` 로 `main` 레이아웃으로 전환 (또는 `Ctrl+Alt+Shift+Esc`)
   2. `%USERPROFILE%\.config\herdr-app\` 의 `layouts\my-main.json`, `mods\my-agents\`, `mods\my-tabs\`, `mods\my-spaces\` 를 다른 폴더로 옮김(백업)
   3. `1_설치.bat` 다시 실행 → 새 버전을 다시 복제하고 수정만 다시 얹음
- 기본 mod 코드가 크게 바뀌면 스크립트가 **"고칠 문장을 못 찾음"** 으로 멈춥니다(엉뚱하게 고친 채로 남지 않음). 그때는 `scripts\install_agents_name_only.py` / `install_tabs_agent_name.py` / `install_spaces_tree.py` 의 `PATCHES` 를 새 코드에 맞춰야 합니다.

## 폴더 구성

```
herdr-custom/
├── 1_설치.bat / 2_상태확인.bat / 3_되돌리기.bat   더블클릭용 (setup.py --apply / --status / --remove)
├── setup.py                       전 기능 상태표·미리보기·고른 것만 적용·되돌리기
├── scripts/
│   ├── install_title_sync.py       2 (+ 1 레이아웃 복제)   --remove 로 개별 해제
│   ├── install_image_paste.py      3
│   ├── install_agents_name_only.py 4
│   ├── install_tabs_agent_name.py  5
│   ├── install_newtab_key.py       6 (예전 Ctrl+N 새 Claude 탭 치우기 포함)
│   ├── install_resume_all.py       8 (버튼은 5번 my-tabs 가 넣음)
│   ├── install_claude_notes.py     10 (버튼은 5번 my-tabs 가 넣음)
│   ├── install_claude_branch.py    11 (버튼은 5번 my-tabs 가 넣음)
│   ├── install_claude_live.py      14 (버튼은 5번 my-tabs 가 넣음, 실행 환경 ~/.claude/live-screen: venv·패키지·받아쓰기 모델)
│   ├── install_nav_history.py      12 (앱 0.1.16 문턱, 예전 판이 건 키 걷어내기, 맨 위 띠 칸 넣기·빼기는 top_bar.py)
│   ├── install_my_files.py         13 (오른쪽 패널 files 칸 → my-files, 끼우는 코드는 assets/my-files)
│   ├── done_hold.py                4·5·8 공용: '끝남'을 다른 세션 누를 때까지 끝남으로 보이기
│   ├── mark_done.py                4: Agents 줄 우클릭 「끝남으로 표시」(herdr.seen=turn-1)
│   ├── install_spaces_tree.py      8
│   ├── patchlib.py                 4·5·7 공용: 원본 mod 에서 다시 고친 내용 만들기(다를 때만 덮어씀)
│   ├── featurelib.py               공용: 상태 판정·미리보기·같은 내용이면 안 쓰기·설치 기록·백업
│   └── apphome.py                  앱 설정 폴더 위치(HERDR_APP_HOME 으로 바꿀 수 있음)
├── tests/                          상태 판정·같은 내용이면 안 씀·done_hold 테스트 (python -m pytest tests)
└── assets/
    ├── title-sync/                 mod 원본 (main.js, mod.json)
    ├── image-paste/                mod 원본 + clipimg.cs (설치 때 빌드)
    ├── nav-history/                12 원본 dawidope/herdr-nav-history 그대로(main.js, history.js, mod.json, LICENSE; keys*.json 은 원본 보관용·안 깖) + UPSTREAM.json(고정 commit·해시)
    ├── top-bar/                    12 맨 위 띠(← → + 창 버튼, 우리 mod)
    ├── claude-branch/              11 팝업 mod (main.js, mod.json, branch.svg) — 새 탭에 --fork-session
    ├── claude-live/                14 팝업 mod (main.js, mod.json, live.svg) — live 세션으로 이동 또는 새로 켜기
    ├── my-files/                   13 원본 files 에 끼워 넣는 코드 조각(helpers.js 맨 위 함수, methods.js 클래스 메서드) — 따로 깔리는 mod 가 아님
    ├── claude-notes/               오른쪽 패널 mod (main.js, mod.json, notes.svg) — notes 읽기만
    └── resume-all/                 9 팝업 mod (main.js, read_sessions.ps1 — 대화 기록 읽기만, mod.json, resume.svg)
../live-screen/                     14 live 세션에 붙는 MCP(channel) 서버 — 화면 캡처·변화 감지·막대·Ctrl+F12 음성(설치가 ~/.claude/live-screen 에 복사)
```


2026-11-04, herdr-core 0.1.16 기준으로 만들고 0.1.17 에서 확인함. 지금 7번(Spaces)은 2026-11-05 herdr-app 0.1.13 에서 시험 적용으로 확인함.
