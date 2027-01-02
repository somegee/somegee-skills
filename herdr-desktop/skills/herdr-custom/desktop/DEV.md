# 데스크톱 앱 커스텀 — 구현 메모 (스크립트·mod 를 고칠 때만)

쓰거나 깔 때는 `SKILL.md` 2갈래와 `README.md` 만 보면 된다. 여기는 설치 스크립트·mod 코드를 고치거나,
앱 업데이트로 `고칠 문장 못 찾음` 이 나왔을 때 보는 곳이다.

## 플랫폼·앱 판 차이 (Windows·macOS, 0.35.0~) — 패치·mod 를 고칠 때 먼저 읽기

0.34.0 은 Windows 앱만 보고 만들어서 macOS 앱(0.1.21, 기본 mod 2026-12-16 판)에서 여러 곳이 깨졌다. **같은 앱 판 번호여도 플랫폼마다 기본 mod 문장·API 가 다르다.** 앞으로 기능을 더하거나 패치를 고칠 땐 아래를 지킨다.

**macOS 판이 Windows 판과 달랐던 곳(0.1.21, 2026-12-21 실측)**
- herdr 모듈에 `checking` 이 없다(Windows 0.1.16+ 엔 있음). gpui-base 에 `ScrollHandle` 이 없다(`HoverCard` 는 있음).
- agents: `leadPanes`·`labels` 가 없고 `lead(tab)`·`title(tab, l)` 로 이름을 짓는다. `nested` 로 거르는 줄이 없다.
- spaces: `spaceAvatar()` 없음(`[...w.name][0]?.toUpperCase()`), 스크롤 손잡이·`on_size_change` 없음, 이름 줄에 `SIDE_MIN` 없음, loading 줄이 한 줄 꼴.
- files: `under()` 없음, 제목이 `div().font_semibold().child("Files")` 한 꼴.
- tabs: 0.34.0 의 대안 패치가 macOS 원본에 없는 `lead` 변수를 새 문장에서 써서 '최신'인데 화면에 `lead is not defined` 가 떴다.
- 우리 mod 안의 경로: claude-notes `dataPath()` 가 이 PC 경로를 늘 `\` 로 만들어 macOS 에서 notes 를 못 읽었다 → 홈 경로에 `\` 가 없으면 `/` 로(0.35.0). 경로를 만들 땐 구분자를 홈·appHome 에서 따른다.

**패치를 더하거나 고칠 때**
1. 대안(`[(old, new), (old2, new2)]`)을 더하면 **그 대안의 new 문장이 쓰는 이름이 그 원본(old2 가 있는 판)에 실제로 있는지** 본다 — 다른 판에서 복사한 new 를 그대로 쓰지 않는다(`lead` 사례). 대안 이름 앞에 `# [mac]`·`# [win]` 주석으로 어느 판 문장인지 적는다.
2. 앱 API 중 판·플랫폼마다 있을 수도 없을 수도 있는 것(`checking`·`ScrollHandle` 등)은 **이름 import 하지 않는다**: `import * as herdrApi from "herdr"; const checking = typeof herdrApi.checking === "function" ? herdrApi.checking : () => false;`(my-files·resume-all·claude-branch 와 같은 꼴). 이름 import 는 없는 판에서 mod 가 통째로 안 뜬다.
3. 고정본(원본 그대로 두는 mod, nav-history)은 assets 를 고치지 않고 **설치 때 호환 층**을 씌운다: `install_nav_history.compat_main()` 이 `OPTIONAL_EXPORTS` 를 네임스페이스로 감싼다. 다른 이름이 또 문제면 그 목록에 더한다(해시 테스트는 assets 만 지킴).
4. `tests/test_platform_mods.py` 를 Windows·macOS 원본 둘 다로 돌린다: 모든 패치가 걸림 + 앱이 안 내보내는 import 없음 + 정의 안 된 이름 없음(tsc TS2304·2552·2305·2724·2307). 원본은 `tests/fixtures/<플랫폼>-<판>/` 또는 `HERDR_MOD_SRC`(앱 코드라 .gitignore — 그 테스트 머리말에 넣는 법). tsc 는 `npm i -g typescript` 또는 `HERDR_TSC`.
   - **진짜 macOS 원본이 없으면** 시험이 Windows 원본마다 `tests/make_mac_like_fixture.py` 로 'macOS 판처럼' 바꾼 원본을 임시로 만들어 같이 돌린다(보고된 macOS 차이 — leadPanes·labels·nested 없음, spaceAvatar·SIDE_MIN·ScrollHandle·on_size_change 없음, under() 없음, tabs 의 lead 없음, d.ts 에 checking·ScrollHandle 없음). 0.34.0 의 `lead` 버그를 이 흉내 원본이 TS2304 로 잡는 것을 확인했다. 새로 알게 된 macOS 차이는 이 흉내에 더한다. 흉내는 보고에 없는 차이를 못 잡으므로, macOS 에서 설치한 뒤 `--status` 의 `고칠 문장 못 찾음`·`!!` 가 최종 확인이다.
   - 대안이 한 항목에만 걸려야 하는데 macOS 쪽은 앞 항목이 두 줄 몫을 한꺼번에 고친 경우, 뒷 항목의 mac 대안은 앞 항목이 남긴 표시를 그대로 두는 것(`(MARK, MARK)`)으로 둔다(예: sidebar_switch `MAC_LABEL_MARK`).
5. `apply_patches` 는 못 찾은 문장을 **모두** 보여 준다(build 의 여러 단계를 끝까지 세어 `N곳: …`). 하나 고치고 다시 돌리는 일을 반복하지 않는다.

**경로·셸·키**
- PowerShell·`.exe`·`C:\\` 경로·`cmd` 는 **플랫폼 분기 안에서만** 쓴다. 판별은 파이썬 `scripts/platforms.py`(`HERDR_CUSTOM_PLATFORM=darwin` 으로 맥이 없는 PC 에서도 시험), mod 쪽은 `window()?.platform`(`"windows"`·`"macos"`).
- macOS 쪽 도구: `osascript`(저장 창·클립보드), `open`, `ps -eo pid=,ppid=,args=`, `base64 -D`(받기), `/tmp`. 셸 한 줄은 sh 꼴(`cd '<경로>' && …`, 작은따옴표는 `'\''`).
- 파이썬을 부를 땐 Windows `python`→`py`→`python3`, macOS·Linux `python3`→`python`(macOS 엔 python 이 없고, Windows python3 는 스토어 껍데기일 때가 많다 — 종료 코드 9009). 같이 쓰는 스크립트는 표준 라이브러리만, `-I` 로 돌린다.
- 단축키는 플랫폼별 표로 둔다(SKILL.md 「지원 플랫폼·키」). macOS 는 Cmd 중심이고, Alt(⌥)+방향키는 macOS 기본 keys.json 의 terminal 묶음(단어 이동)이 global 보다 먼저 먹는다 + 한글 자판에선 Option 이 Alt 로 안 잡힐 수 있다 → macOS 키는 Ctrl+Cmd 조합(사용자 결정 2026-12-21). 키 걸기·확인·`--remove` 는 플랫폼마다(`install_agents_name_only.SWITCH_KEYS_BY_PLATFORM`·`LEGACY_KEYS_BY_PLATFORM`, `install_image_paste.bindings`(Windows Ctrl+V·macOS Cmd+V, 공통 Ctrl+Shift+V)), 다른 플랫폼 판이 잘못 건 키는 값이 우리 것일 때만 걷어낸다.
- 플랫폼 전용 기능은 `setup.py` 의 `SUPPORT`·`UNSUPPORTED_WHY` 에 적는다 → 상태표 '이 플랫폼 미지원', 고르기 화면에서 빠지고 `--apply`·`--mine` 이 건너뜀.

**설치 뒤 검증(필수)**: `setup.py --status` 줄 끝 `!!`(appcheck — `herdr-app status` 의 errors 를 기능별로 + 이 PC 앱 선언 파일 `mods/tabs/gpui-kit.d.ts`·`herdr.d.ts` 와 import 대조)가 없어야 끝이다. 파일 비교만으로는 '최신'이어도 화면이 깨질 수 있다.

## 원본에서 다시 고치기 (patchlib, 0.3.0~)

- my-agents·my-tabs·my-spaces는 기본 mod 코드의 문장을 찾아 고친다. **적용할 때마다 원본 `mods/<기본>/main.js` 에서 처음부터 다시 고친 내용을 만들고, 복제본과 다를 때만 덮어쓴다**(`scripts/patchlib.py`).
- 복제본을 손으로 고쳤으면 상태가 `손으로 고친 흔적` 이 되고 `--force` 없이는 덮지 않는다(덮을 땐 백업) → 계속 쓸 수정이면 설치 스크립트를 고친다.
- 덮어쓸 때 `mod.clone` 처럼 자기 이름 참조(`mods/tabs/…` 아이콘, `openOverlay({ mod: "agents" })`)를 복제본 이름으로 바꾸고, 줄바꿈은 원본(CRLF)을 따른다 — 안 하면 아이콘·팝업이 원본 mod 를 가리킨다.
- 앱 업데이트로 문장이 바뀌면 "고칠 문장을 못 찾음" 으로 멈춘다(엉뚱하게 고친 채 남지 않음) → 그 스크립트의 `PATCHES` 를 새 원본에 맞춘다. 원본에서 다시 만들기 때문에 앱 업데이트의 화면 개선도 설치를 다시 돌리면 들어온다.
- 앱 0.1.16(2026-11-16 기본 mod 갱신): tabs 의 이름 줄이 `const name = label(c, lead);` 로 바뀌었다(원본이 이미 이름 없는 탭에 프로그램 이름·에이전트 실시간 제목을 보임) → 상단 탭과 공간·상태·최근 목록은 Codex 제목 맨 뒤의 작업 폴더만 숨긴다. 공간 목록은 세션마다 프로그램 아이콘을 표시한다. spaces 는 공간 제목과 세션을 둥근 테두리 하나로 묶어 공간마다 목록 자식 하나를 만든다. 빈 공간도 남기고 원본 activeAt 계산을 유지한다. 시험: `tests/test_app_0116.py`(펼친 공간·빈 공간·좁은 목록은 node 로, 실제 원본은 `HERDR_MOD_SRC` 를 줄 때만).
- my-spaces 앵커: 원본 spaces `main.js` 에 `this.refreshMachines(cx);` 가 **2번** 나와 앵커로 못 쓴다 → 15000 타이머 줄(`cx.timer.every(15000, …)`)을 앵커로 쓴다. 앱 판마다 원본 문장이 달라(0.1.11 은 공간을 번호 `i`, 0.1.13 은 `w.id` 로 다룸) 몇 패치는 대안 문장을 둔다.

## my-spaces — 다른 공간으로 옮기기

- **앱엔 탭을 다른 공간으로 옮기는 명령이 없다**(`tab.move` 는 같은 공간 안 순서만).
- 순서: `space.select`(대상) → `terminal.park`(창만 떼고 계속 실행, 빈 원래 탭은 앱이 지움) → `terminal.keep {place:"tab"}`(선택된 공간에 새 탭) → keep 탭 이름이 터미널 주소(t18 등)가 되므로 원래 이름이면 `tab.rename` 으로 복원. 이름 없던 탭은 `tab.rename` 빈 이름으로 되돌린다(안 하면 `t18` 이 남는다).
- mod 의 `run()` 은 null 을 돌려줘 새 탭 id 를 못 받는다 → `cx.sleep` 으로 기다리며 `panes()` 에서 그 터미널의 pane·tab 을 찾는다.
- **park 가 끝나기 전에 keep 이 들어가면 keep 이 안 먹어 창 없는 세션이 된다**(계속 돌지만 화면에서 사라짐) → 원래 창이 떨어질 때까지(최대 8초) 기다린 뒤 keep, 끝내 안 떨어지면 옮기기를 취소하고 알림(원래 창에 그대로라 잃은 것 없음).
- keep 은 3초씩 최대 3번, **늦게라도 붙었으면 다시 보내지 않는다**(같은 세션 탭이 둘 생기지 않게). 끝내 못 붙이면 원래 공간에 되돌려 붙이고 알림. 대기 시간·횟수는 mod 위쪽 `MOVE_*` 상수.
- **끌기 상태가 남으면 나중 클릭에 세션이 옮겨진다**(0.2.x 버그): 세션 줄을 누른 채 목록 밖이나 ▾/▸ 위에서 놓으면 끌기 상태가 안 지워졌다. mod 의 `on_mouse_move` 는 버튼 눌림을 알려 주지 않는다 → 목록 밖으로 나감(`on_hover` false)·밖을 누름(`on_mouse_down_out`)·공간 줄 새로 누름·▾/▸ 에서 놓음에서 모두 끌기를 지운다.

## my-spaces — 빈 공간 남기기 (0.5.x)

- **앱엔 빈 공간이 없다**(공간엔 탭이 1개 이상, 마지막 탭을 닫으면 공간도 닫힘) → my-spaces 가 사라진 공간을 기억해 흐린 빈 줄로 그린다(0.5.0).
- 기억하는 곳: my-spaces 의 localStorage `spaces.kept`(이 화면에만 — 다른 PC·웹엔 안 보임). 내용은 기기·이름·폴더(첫 터미널이 있던 곳)·색.
- 남기는 것: **탭이 딱 1개였다가 사라진, 이름 붙인 공간만.**
  - 탭 여러 개인 공간을 통째로 닫은 것·이미 비어 있던(탭 0개) 공간을 지운 것은 안 남긴다(0.5.1 — 웹에서 지운 빈 공간이 앱에 흐린 줄로 되살아나던 것).
  - 이름을 안 붙인 공간(`spaces()[i].named` 가 false — 화면엔 폴더 이름이나 `~`)은 안 남긴다(0.5.4, 잠깐 연 셸로 봄. 예전 판이 저장해 둔 이름 없는 줄은 다시 켤 때 버린다).
  - **안의 세션이 살아 있는데 어느 공간에도 없으면** 안 남긴다(0.5.3 — 공간만 지우는 도구로 일부러 지운 것). 사라진 뒤 `hc ls` 로 살아 있는지 보고, 끌어 옮기는 중일 수 있어 `KEPT_LOOSE_WAIT_MS` 10초까지 다시 본다. `hc ls` 를 못 읽으면 남기는 쪽.
  - SKILL.md 2갈래 서버 프로그램과 같은 규칙.
- 기기 연결이 끊겨 공간이 안 보이는 것과 구별하려고 사라진 뒤 1.5초 동안 그 기기 화면이 `ready` 인지 다시 본다.
- 빈 줄을 누르면 `space.new {name, folder, machine}` 으로 되살린다(새 id 라 색은 `space.colors` 에 옮겨 적음, 폴더가 없어져 실패하면 폴더 없이 한 번 더). 세션을 끌어 놓으면 되살린 뒤 옮기고 같이 생긴 셸 탭을 닫는다 — **탭이 2개로 보일 때만 닫는다**(1개일 때 닫으면 공간이 또 닫힘).
- 같은 기기에 같은 이름 공간이 생기면 빈 줄은 스스로 사라진다. 되살린 공간은 그 기기 목록 맨 끝에 붙는다(원래 자리 아님). 대기 시간은 mod 위쪽 `KEPT_*` 상수.
- 참고: 앱 문서에 `tabs: []` 공간을 직접 넣으면 앱이 지우지 않고 보통 공간처럼 보여 준다(서버 프로그램이 쓰는 방식).

## '끝남' 표시 늦추기 (done-hold, 0.7.0)

- 앱 본체는 done 세션을 **보는 순간** idle 로 바꾼다(seen.json — mod 로 못 바꿈). 그래서 my-agents·my-tabs·my-spaces 복제본은 **표시만** 늦춘다.
- `scripts/done_hold.py` 가 mod 안의 `agents()`·`spaces()` 부름을 `shownAgents()`·`shownSpaces()` 로 바꿔, 보고 있는 세션이 보기 직전에 done 이었으면 그 세션·탭·공간의 idle 을 done 으로 보여 준다. 다른 세션(또는 셸 창)을 누르거나 다시 일하기 시작하면 놓는다.
- **5초 규칙(0.33.0, 사용자 요청 2026-12-18):** 끝남 세션을 `HOLD_MIN_VIEW_MS`(5000) 넘게 본 뒤 떠나야 쉬는 중. 그 안에 떠나면 `restoreDone` 이 `hc get` 으로 `state === "idle"`·`herdr.seen === turn` 을 확인하고 `herdr.seen=<turn-1>` 을 붙인다(「끝남으로 표시」와 같은 길 — 웹·다른 기기도 끝남으로 보임). 이름표가 반영돼 앱이 done 을 줄 때까지는 `unread` 로 표시를 유지하고, 다시 오면 그 세션을 다시 붙잡는다. 세 mod 가 다 부르지만 둘째부터는 이미 done 이라 건너뛴다. 렌더 안에서 기다리지 않는 `hc` 호출이므로 **앱에서 실제로 되는지는 사람이 눌러 확인**.
- **보는 중에 끝난 세션(0.33.1, 사용자 요청 2026-12-19):** 앱은 처음부터 idle(봤음, `herdr.seen=turn`)로 둔다. 포커스가 그대로인데 그 세션이 working·blocked(·done) → idle 로 바뀌면 그 순간부터 붙잡는다 — **5초는 끝난 때부터** 센다. 떠날 때 규칙은 위와 같다(5초 안이면 `restoreDone`). 앱·엔진 상태·소리는 그대로이고, mod 마다 따로 계산한다(같은 규칙이라 답이 같음).
- 동작 시험: `python -m pytest desktop/tests`(node 있으면 JS 까지).

## Agents 상세 카드 「끝남으로 표시」 (mark-done, 0.15.0)

- `scripts/mark_done.py` 가 my-agents 를 만들 때 넣는다(따로 고르는 기능이 아니라 my-agents 의 일부 — 이미 깔린 PC 는 my-agents 가 `낡음`으로 보이고 `--apply my-agents` 로 들어온다).
- 원리: 앱은 이름표 `herdr.seen` 이 `turn` 보다 작으면 끝남으로 다시 보여 준다. 그래서 `hc(["label", 주소, "herdr.seen=<turn-1>"])`. 지우기(`herdr.seen=`)는 화면이 안 바뀐다. 앱 명령에는 이름표 바꾸기가 없다(0.1.18).
- 0.30.0부터 세 칸 스위치를 쓰면 카드 상태 줄에 버튼을 넣는다. 스위치 없는 Agents 목록만 우클릭 메뉴를 유지한다. 공간 카드의 세션 닫기는 같은 주소와 패널을 확인한 다음 3초 안에 두 번 누르면 pane.close를 호출한다.
- **「쉬는 중으로 표시」(0.37.0, 사용자 요청 2026-12-23):** 끝남으로 보이는 세션의 같은 자리에 나온다(보고 있는 세션도). `markIdle` 이 이름표를 `herdr.seen=<turn>` 으로 올리고`shared("done.released")` 에 `{주소: 누른 시각}` 을 적는다(응답을 기다리기 전에 먼저 적고, 실패하면 뺀다). 다른 화면(웹)에서 누른 것은 이 PC 의 shared 에 안 적히므로, 이 앱에서 같은 세션을 보고 있으면 떠날 때까지 끝남으로 보이고 5초 안에 떠나면 끝남으로 되돌아간다(알려진 한계). 5초 붙잡기는 my-agents·my-spaces·my-tabs 가 따로 하므로, 셋 다 `holdDone` 첫머리에서 이 시각을 붙잡은 때와 견줘 놓는다. 숨은 칸은 늦게 그려지므로 '마지막으로 계산한 때' 뒤에 누른 것도 놓는다. 열쇠 이름은 `done_hold.RELEASE_KEY` 하나가 원천.
- 넓은 줄의 `.on_click(pane.focus)` 바로 뒤 `.when(Boolean(pic)` 문장을 짚어 우클릭을 단다 — 좁힌 줄·하위 에이전트 줄엔 안 넣는다.

## 세션 줄 정보·Agents 칸 높이 (row-info, 0.22.0)

- 무엇: 두 목록의 세션 줄에 터미널 주소(`t7`, 테두리 친 꼬리표 `addressTag` — 글자만 두면 옆의 지난 시간과 헷갈린다는 사용자 의견. 주소는 회색, 시간 태그만 상태 색으로)·지난 시간, 하루 넘게 쉰 세션 흐리게 / my-agents 줄 아이콘을 공간 색 칩으로 / my-spaces 접힌 공간 줄에 세션 수·가장 급한 상태, 기기 줄에 세션 수, 세션 없는 공간 줄 낮추기 / my-agents 칸 높이를 내용만큼만.
- 어디: 두 mod 가 같이 쓰는 도우미(`ROW_JS`)와 my-agents 쪽 패치는 `scripts/row_info.py`, my-spaces 쪽은 `install_spaces_tree.py` 의 `HELPERS`·`METHODS`(우리가 넣는 코드라 직접 고침)와 `ROW_PATCHES`(원본 공간 줄·기기 줄 문장). 순서는 my-agents `PATCHES → row_info.apply_agents → mark_done → done_hold` — mark_done 이 짚는 `.when(Boolean(pic), …` 문장은 그대로 둔다(칩은 `pic` 값만 바꿈).
- **지난 시간은 한 값을 나눠 쓴다.** my-agents 는 예전부터 자기 localStorage(`changed`)에 상태가 바뀐 시각을 적어 왔다. 그 값을 `shared("agent.since")`(지금 목록에 있는 세션만, 바뀔 때만 씀)로 내놓고 my-spaces 가 읽는다 — 앱이 주는 `agents()[i].since` 를 따로 쓰면 같은 세션이 두 목록에서 다른 시간으로 보일 수 있다. my-agents 가 레이아웃에 없을 때만 `a.since`.
- **색 칩**: `shared("space.colors")` 의 색 이름을 spaces mod 의 `MARK` 와 같은 표(`CHIP_MARK`)로 바꾼다. 목록에 프로그램이 둘 이상 섞여 있으면(`mixed`) 원래 프로그램 아이콘을 그대로 둔다.
- **높이 맞춤**: `layout.resize {id, px}` 는 mod 가 실행 중에 불러도 된다(2026-12-12 앱 0.1.21 실측 — 레이아웃 파일은 안 바뀌고 `layouts/.state/<이름>.json` 의 클릭 값만 바뀜, 위 칸은 weight 라 나머지를 가져감). render 가 줄 높이 합(`contentHeight`, 숫자는 `FIT_H` — **그리는 높이를 바꾸면 여기도**)을 `this.fitWant` 에 적고, 400ms 타이머 `fitTick` 이 바뀐 때만 보낸다(render 안에서 명령을 보내지 않음). 자기 칸 id 는 레이아웃에서 `content.mod === "my-agents"` 인 칸.
  - 한도: 두 목록 높이 합의 절반. mod 는 창·부모 칸 크기를 못 읽어서 my-spaces 가 자기 칸 높이를 `shared("spaces.height")` 로 내놓고(목록의 `on_size_change` + 머리줄 31, 500ms 타이머에서 2px 넘게 바뀐 때만), my-agents 는 자기 루트의 `on_size_change` 높이와 더한다. my-spaces 가 없으면 고정 한도(`FIT_FALLBACK_MAX`).
  - 방금 바꾼 높이가 위 목록 값에 반영되기 전엔 합이 틀리다 → **합이 한 박자(타이머 한 번) 그대로일 때만** 움직인다. 이걸 빼면 한도에 걸린 상태에서 높이가 한두 번 출렁인다.
  - 줄어드는 쪽은 2초(`FIT_SHRINK_TICKS`) 그대로일 때만 보낸다 — 줄 수가 잠깐 바뀌었다 돌아올 때 칸이 출렁이지 않게. 늘어나는 쪽은 바로.
  - my-spaces 가 레이아웃에 없으면 `spaces.height` 를 쓰지 않는다(shared 값은 파일에 남아서 옛 높이로 한도를 잘못 잡는다).
  - `on_size_change` 높이를 `settings().zoom` 으로 나누는 것은 앱 AGENTS.md 를 따른 것이고, 확대 배율 1.0 에서만 실측했다.
  - 끄기: `shared("agents.fit") === false`(정렬 팝업의 「높이를 내용에 맞춤」) → `layout.resize {weight: 1}` 한 번. `--remove` 도 레이아웃을 기본 agents 로 돌린 **뒤에** 같은 명령으로 푼다(먼저 풀면 아직 도는 mod 가 다시 맞춘다. 앱이 꺼져 있으면 못 풀어 안내만).
  - 사람이 두 목록 사이 선을 끌어 바꾸면 내용 높이가 다시 바뀔 때까지는 그대로 둔다.
- '세션 없는 공간' = Claude 같은 **에이전트 세션**이 0개인 공간(셸 탭만 있어도 해당). 선택된 공간과 워크트리 줄은 낮추지 않는다. 빈 공간 줄(`keptRow`)도 같은 높이.
- 시험: `tests/test_row_info.py`(패치 걸림·도우미 동작은 node 로). 실제 원본으로는 `HERDR_MOD_SRC` 폴더에 `agents.js`·`spaces.js` 를 두고 돌린다. 접힌 공간 표시·높이 맞춤이 화면에서 맞는지는 사람이 눌러 본다.

## 사이드바 세 칸 스위치 (sidebar-switch, 0.23.0)

- my-agents 기능의 일부(기능 고르기 묶음이 4칸씩 차 있어 따로 두지 않음). 원천 `scripts/sidebar_switch.py` + mod `assets/sidebar-switch/`.
- 레이아웃: Spaces·Agents 칸을 `[sidebar-switch 칸 76px] + [stack sidebar-stack: my-spaces | my-agents]` 로 바꾼다(`placed`/`removed` 순수 함수, my-agents `--remove` 가 되돌림). stack 안 칸은 weight 1 — 높이 맞춤(row-info fitTick)은 스위치가 있으면 쉰다.
- 스위치 mod: 누르면 `setShared("sidebar.view")` + `run("layout.select", {stack, child})`. 거르기는 `sidebar.machine`(all·local·기기 이름)·`sidebar.busy`. 키는 안 걸었다(Ctrl+1/2/3 은 tab.select) — 팔레트 「사이드바: 공간/상태/최근」 = `sidebar-switch.<칸>` 명령.
- 알약 움직임: 앱 `.spring("left", {response: 363, damping: 0.58})` — designbookmark Segmented control 스프링(stiffness 300, damping 20)을 응답 주기 2π/√k·감쇠비 c/(2√k)로 옮긴 값. 확인 필요 숫자는 `.loop("opacity")`(타이머 안 씀).
- my-agents/my-spaces 패치는 **늘 넣고** 런타임에 `switchOn()`(레이아웃에 `"sidebar-switch"` 글자가 있나)으로 가른다 — 스위치가 없으면 예전과 똑같다. 늘 켜지는 고침: 프로그램이 섞여도 공간 칩(예전엔 Claude+Codex 가 섞이면 칩 대신 아이콘이라 공간이 안 보였다), 원격 기기 글자 → server 아이콘.
- 최근 칸: 스위치 mod(sidebar-switch)가 1초마다 `focused().agent` 를 보고 바뀌면 localStorage `seenAt` + shared `sidebar.seenAt` 에 시각을 적는다. **최근 칸에 들어올 때만 순서를 정하고**(`recentOrder`), 보는 동안 눌러도 안 바뀐다(사용자 요청 12-16 — 누를 때마다 위로 튀어 불편). 새 세션은 맨 위.
  - 들어온 걸 아는 법은 shared `sidebar.viewAt`(스위치가 칸을 고를 때마다 시각). **my-agents 안에서 적거나 재지 않는다** — 공간 칸을 보는 동안 my-agents 는 stack 에 숨어 render 가 안 돌아, 본 시각을 놓치고 공간→최근 복귀를 못 알아챘다(0.24.2 고침).
- **지난 시간(0.23.1 고침)**: stack 의 안 보이는 칸은 render 가 안 돈다(앱 AGENTS.md: 한 번 보인 칸은 숨어도 살아 있고 **타이머는 돈다**, 단 **처음 보이기 전엔 시작도 안 한다**). 예전엔 my-agents 가 render 안에서만 `track`·`shareSince` 를 해서, 「공간」만 보는 동안 `agent.since` 가 멈춰 방금 일한 세션이 7d 로 보였다. 고침 셋: ① my-agents `sinceTick`(2.5초 타이머)이 render 밖에서도 기록 ② my-spaces `sinceOf` = max(공유값, 앱 `a.since`) — my-agents 가 아직 시작 안 했어도 맞다 ③ `track` 이 늦게 발견한 변화에 now 대신 앱 `a.since` 를 적고, 같은 상태라도 앱 시각이 더 늦으면(안 보는 사이 일하고 다시 쉼) 고친다(앞날 시각은 기기 시계 차이라 무시). 모두 `row_info.py`·`install_spaces_tree.py`.
- 툴팁: `HoverCard.new(id).trigger(줄).content(카드).anchor("left_center")` — 사이드바 오른쪽에 뜬다(12-16 실측). 카드 notes 진행은 `~/.claude/notes-data`, 컨텍스트는 이 PC의 Claude 상태줄 기록 또는 Codex 세션의 마지막 token_count에서 읽는다. Codex CLI 0.178.0처럼 기본 12,000토큰을 제외하고 남은 비율을 반올림한다. 설치 시 Python 실행 경로와 읽기 코드를 두 목록에 넣는다. 10초 캐시, 줄에 마우스가 들어올 때 읽는다.

## 지금 하는 일(status.msg) — 0.34.0 에 뺌

예전엔 작업 중 세션 줄 아래·카드에 Claude 의 `status.msg` 를 작은 글씨로 보였다(my-agents 가 3초마다 `hc get` 으로 읽어 `shared("agent.msgs")` 로 나눔). 사용자 요청(2026-12-19)으로 줄·카드·조회를 모두 뺐다 — 다시 넣자고 제안하지 않는다. my-spaces 의 `sharedMsgs` 는 이름만 남은 "레이아웃에 my-agents 가 있나" 표시(지난 시간 나눠 쓰기용)다.

## + 메뉴 ccd 버튼 (0.11.2 에 뺌)

우상단 `+` 메뉴에 `claude --dangerously-skip-permissions` 를 정한 폴더에서 여는 버튼(programs.json 항목 + new-menu 복제본 my-new-menu + my-tabs 의 `+` 가 그걸 열게 하는 패치)이었다. 다른 사람에겐 "ccd 가 뭐지?"라 공개 플러그인에서 뺐다. 이미 깔린 PC 의 programs.json 항목·`mods/my-new-menu` 는 지우지 않는다(손으로 지움). my-tabs 를 다시 깔면 `+` 는 기본 new-menu 를 연다.

## 그림 붙여넣기 (image-paste)

Windows 로컬 Codex에서는 has-image.exe로 그림 유무만 확인하고 그림이면 terminal.send_key로 Alt+V를 보낸다. 클립보드 원본을 유지한다. 글자와 원격 창은 terminal.paste에 맡긴다.

앱은 Windows 로컬 창에 클립보드 **글자만** 붙인다. mod 가 `clipimg.exe`(설치 때 .NET Framework 4 `csc.exe` 로 빌드, 인터넷 안 씀)로 그림을 `C:\Users\Public\herdr-paste\paste-*.png` 에 저장하고 클립보드를 '복사한 파일'로 바꾼 뒤 `terminal.paste` → 경로가 들어가고 Claude 가 그림으로 읽는다. 원격 창이면 바로 `terminal.paste`(앱이 그림을 그 기기로 복사). Claude 자체 Alt+V 는 PowerShell 을 띄워 느려서 안 쓴다.
- **macOS(0.35.0)**: 빌드 없음. mod 가 `osascript` 로 `the clipboard as «class PNGf»` 를 `/tmp/herdr-paste/paste-*.png` 에 쓰고 클립보드를 그 **경로 글자**로 바꾼 뒤 `terminal.paste`(그림이 없으면 `NOIMG` → 그냥 글자 붙여넣기). 하루 지난 그림은 `find -mtime +1 -delete`. 키는 Cmd+V와 Ctrl+Shift+V. 제거하면 원래 설정을 복원한다. 참고: macOS 로컬 창은 앱의 `terminal.paste_image` 가 Ctrl+V 를 터미널로 넘겨 Claude 가 클립보드를 직접 읽기도 한다 — 이 mod 는 경로로 붙여 Codex 등 다른 프로그램에서도 되게 한다.

## 탭 x 두 번 눌러 닫기 (my-tabs close-confirm, 0.9.0)

- 원본 tabs 의 x 는 `on_click` 에서 바로 `run("tab.close")`. my-tabs 패치가 `this.closeArm`(준비된 탭 id)·`closeArmAt` 을 두고, 첫 클릭엔 준비만(빨간 바탕 `CLOSE_ARMED_BG`), `CLOSE_ARM_MS`(3초) 안의 두 번째 클릭에 닫는다.
- 원본 `init()` 엔 cx 가 없어 `init(_props, cx)` 로 바꾸고 `cx.timer.every(CLOSE_TICK_MS, …)` 로 시간이 지나면 준비를 풀고 다시 그린다(spaces mod 와 같은 방식).
- 상수는 mod 맨 위 `[herdr-use close-confirm]` 줄 아래.

## 종료된 Claude 세션 일괄 이어하기 (resume-all, 0.9.2)

- 재부팅·로그아웃·core 재시작으로 잃은 터미널은 같은 주소·이름표로 **셸만** 다시 뜬다(앱 AGENTS.md: 원래 명령은 다시 안 돌림). 플러그인 훅 `hooks/label_session.py` 가 붙인 `claude.session`(UUID)·`claude.project` 이름표는 남는다(재부팅 전 세션 id 그대로인 것 확인).
- 구성: 팝업 mod `assets/resume-all/`(place none, dialog — 레이아웃 칸 없음) + my-tabs 의 `Resume` 버튼(`install_tabs_agent_name.py` 의 `RESUME_PATCHES`). 버튼은 **`mods/resume-all/main.js` 가 있을 때만** 넣는다(없는데 버튼만 있으면 눌러도 아무것도 안 뜸) → setup 순서 resume-all → my-tabs, `install_resume_all.py` 설치·`--remove` 뒤엔 `refresh()` 로 my-tabs 를 다시 맞춘다. `terminals` import 는 `ensure_imports` 로 넣는다(done-hold 가 `agents` 를 덧붙이므로 import 줄을 문장으로 패치하지 않음).
- **후보 규칙이 두 곳에 있다** — my-tabs `resumableCount()` 와 resume-all `resumableTerminals()`(mod 끼리 import 불가). 한쪽만 고치면 버튼 숫자와 팝업 목록이 어긋난다 → `tests/test_resume_all.py::test_candidate_rule_matches_popup` 가 잡는다. 규칙: `state === "live"` · 주소에 `/` 없음(이 PC) · `!t.status && !t.program?.agent` · 두 이름표가 엄격한 패턴 · `panes()` 에 창이 있음.
- 기록 읽기 `read_sessions.py`(읽기만, 0.35.0 에 `.ps1` 에서 옮김 — Windows·macOS 공용, 표준 라이브러리, `python -I`): `$CLAUDE_CONFIG_DIR/projects` → `~/.claude/projects` 순으로 `<project>\<id>.jsonl` 을 한 번 훑는다. `cwd` = 처음 나오는 `"cwd"`, `last` = 마지막 assistant 줄(`{"parentUuid"` 로 시작 + `"role":"assistant"`)의 `timestamp`(없으면 파일 수정 시각으로 표시), 권한 모드 = `{"type":"permission-mode"…}` 줄 **과** user 줄의 최상위 `permissionMode`(도구 출력 속 같은 글자에 속지 않게 user 줄은 JSON 으로 파싱). 6MB 기록 약 2초. 입력은 첫 인자 `"<id>:<project>,…"` 하나, 양쪽 다 패턴 검사(base64 안 씀).
- (옛 .ps1 판의 함정 — PowerShell 5.1 `ConvertFrom-Json` 파이프는 배열을 한 덩어리로 감쌌다. 파이썬 판엔 없음.) 설치는 남은 `read_sessions.ps1` 을 지운다(`OLD_FILES`). mod 는 파이썬을 Windows `python`→`py`→`python3`, macOS `python3`→`python` 순으로 부른다(9009·127 이면 다음). 이어하기 줄의 `cd` 는 셸 이름으로 가른다: cmd `cd /d`, PowerShell `Set-Location`, sh 계열(`-zsh`·bash·셸 이름 모름 + macOS) `cd '…' &&`.
- 권한 옵션: 기록에 `bypassPermissions` 가 **한 번이라도** 있으면 `--dangerously-skip-permissions`(그 플래그로 시작해야만 들어가는 모드). 아니면 마지막 모드가 `acceptEdits`/`auto`/`dontAsk`/`plan` 이면 `--permission-mode <값>`, 그 밖(`default`/`manual`/없음)은 옵션 없음(`claude --help` 의 choices 기준).
- 폴더: claude 는 기록 폴더(`claude.project` = 시작 폴더의 영숫자 외 문자를 `-` 로 바꾼 이름)와 맞는 폴더에서 열어야 기록을 찾는다 → 셸 cwd·기록의 첫 cwd 중 slug 가 맞는 쪽, 셸 cwd 와 다르면 앞에 `Set-Location -LiteralPath '<폴더>'; `(cmd 면 `cd /d "<폴더>" && `). 줄 만들기 `resumeLine()` 은 `tests/test_resume_all.py` 가 node 로 확인.
- 보내기: mod 의 `hc(["send", 주소, 줄])`. 앱 프로세스엔 `HC_TERMINAL_ID` 가 없어 `<hc from>` 태그로 안 감싸진다(셸에 그대로 입력됨 확인). 오버레이가 닫히면 진행 중인 호출이 취소될 수 있어 **전부 보낸 뒤** `closeOverlay`.
- **삭제(0.12.0):** Ctrl+C·`/exit` 로 일부러 끈 세션도 후보가 돼서 줄마다 `삭제` 를 뒀다. `hc label <주소> claude.session= claude.project=`(`key=` 는 지우기, 서버 hc 로 확인)로 이름표만 지운다 → 두 곳 후보 규칙에서 빠져 버튼 숫자도 준다. 탭·셸·`.jsonl` 은 안 건드린다(되돌리기 어려운 지우기를 피함). 줄 클릭은 체크 토글이라 버튼은 `on_mouse_down`·`on_click` 둘 다 `stop_propagation`. 인자 만들기 `forgetArgs()` 는 테스트가 node 로 확인.
- 원격 기기는 뺐다: 기록이 그 기기에 있다. 읽기 스크립트는 이제 파이썬이라, 넣으려면 `exec(python3, ..., { on: machine })` 로 그 기기에 스크립트를 보내 돌리면 된다(아직 안 함).
- 시험: 2026-11-17 사용자 PC(herdr-app 0.1.16, 플러그인 0.9.1 위 손 적용)에서 `hc server stop` → `start` 뒤 여러 세션을 한 번에 이어하는 것까지 사용자가 확인. 플러그인판(0.9.2) my-tabs 패치는 서버에 앱 원본이 없어 가짜 원본으로만 시험했다 → PC 에서 `setup.py --apply resume-all,my-tabs --force` 뒤 `herdr-app check` 로 확인.

## 오른쪽 패널 Notes (claude-notes, 0.16.0)

- 레이아웃의 오른쪽 패널은 `panel`(column) 안 stack `panel-body` 로, 원본 tabs 의 `panelButton(id, …)` 이 `layout.select {stack: "panel-body", child: id}` + `layout.show {id: "panel"}` 로 펴고, 같은 칸이 켜져 있으면 `layout.hide` 로 접는다. 그래서 칸 id 를 `claude-notes` 로 stack 맨 앞에 넣고 FILES_BUTTON 앞에 `panelButton("claude-notes", …)` 한 줄만 넣으면 Files·Changes 와 똑같이 동작한다(`enabled` 목록과 상관없이 늘 보임).
- **우상단 버튼 묶음(button-bar, 0.24.3)**: `button_bar_patches()` 가 맨 마지막에 원본 `panelButton` 을 `buttonBar(items)` 로 바꾸고 Resume·Notes·Branch 줄과 Files·Changes 줄을 `.child(buttonBar([...]))` 하나로 합친다(순서 Resume·Branch·덧붙인 버튼·Notes·Files·Changes). 평소엔 아이콘만, **켜진 패널 칸·마우스 올린 칸(`this.barHover`)·이어할 세션이 있는 Resume(keep)·아이콘 없는 덧붙이기**만 이름이 펴진다. 켜진 패널 칸엔 바탕 알약이 `left`·`width` 스프링으로 따라가고, 마우스 올린 칸은 자기 바탕만 옅게. 움직임은 designbookmark 「Bottom Bar」(이름 300/26 → response 363·damping 0.75, 알약 340/28 → 341·0.76). 앱 스프링은 opacity·width·height·left·top 만 돼서 아이콘 튀기(scale)는 없다. 이름 너비는 `on_size_change` 로 재서 `this.barOpenW` 에 둔다(재기 전엔 글자 수 어림). 덧붙이기 `tabs_button` 은 묶음이 있으면 `addonItem_*` 항목으로 `/*addons*/` 자리(`addons.TABS_BAR_SLOT`)에 파일 이름 순으로, 없으면 예전처럼 Files 줄 왼쪽 버튼으로 들어간다. **플러그인에 우상단 버튼을 새로 넣을 땐 FILES_BUTTON 앞에 줄을 끼우지 말고 `button_bar_patches()` 의 items 에 항목을 더한다** — 줄로 끼우면 묶음 밖 버튼으로 남는다.
- 원본 tabs 의 `syncPanel` 은 패널을 공간마다 기억해(localStorage `panels`) 공간이 바뀌면 그 공간 것으로 되돌리고, 되돌릴 값이 `enabled`(files·changes)에 없으면 닫는다 → Notes 가 다른 공간으로 가면 접혔다. `NOTES_SYNC` 패치가 `now === "claude-notes"` 면 공간이 바뀐 것만 받아들이고 되돌리지 않게 한다(0.16.1). Files·Changes 는 원래대로 공간마다.
- 탭 줄은 한 줄(`flex_wrap` 안 씀)로 두고 `overflow_x_scroll` 로 가로로 굴린다. 칩·「다른 세션 탭」 버튼은 `flex_none` 이라 줄어들지 않는다. 바로 아래 1px 구분선(`theme().border`)으로 본문과 나눈다(0.16.2).
- **`herdr-app do mod.open {name}` 은 쓰지 않는다** — 레이아웃 맨 바깥에 그 mod 칸(320px)을 새로 넣고, 다시 불러도 그 칸은 안 빠진다(2026-11-25 실측, 팝업만 닫힘).
- 팝업(dialog)은 옮길 수 없고 가운데 세션을 가려서 패널로 바꿨다. mod 는 `props().overlay` 가 있으면 팝업 모양(Esc 닫기·둥근 테두리)으로도 그린다.
- 세션 찾기: `focused().terminal` → `terminals()` 의 `labels["claude.session"]`. 원격 주소는 `<기기>/tNN` 이라 `readTextFile(<홈 기준 상대 경로>, { on: 기기 })`, 이 PC 는 `appHome()` 의 `\.config\herdr-app` 앞을 홈으로 본다(HERDR_APP_HOME 을 바꾼 PC 는 못 찾음).
- `checking` 은 앱 0.1.16 부터라 이름으로 import 하지 않는다(`tests/test_resume_all.py::test_no_named_import_of_0116_only_exports` 가 assets 전부를 본다).

## 세션 갈래 (claude-branch, 0.17.0)

- 왜: claude 안 `/branch` 는 지금 프로세스가 새 갈래 세션으로 넘어가, 원래 세션을 쓰려면 다른 터미널에서 `claude --resume <원래 id>` 를 쳐야 했다.
- 방식: 지금 탭에 `/branch` 를 치지 않는다 — `hc send` 로는 슬래시 명령이 안 먹고, Claude 가 일하는 중이면 못 친다. 대신 `claude --resume <id> --fork-session`(대화를 복사해 새 세션 id 로 엶 = `/branch` 와 같은 일)을 **새 탭**에서 연다. 그래서 지금 탭 = 원래 세션, 새 탭 = 갈래(사용자 결정 2026-11-30, 새 탭 이름은 안 붙임 — 앱 기본 번호 → Claude 제목).
- 구성: 팝업 mod `assets/claude-branch/`(place none, dialog) + my-tabs 의 `Branch` 버튼(`BRANCH_PATCHES`, mod 가 있을 때만). 팝업은 열리자마자 일하고, 되면 알림 + `closeOverlay`, 안 되면 까닭을 그린다. `checking()` 이면 아무것도 안 한다(`herdr-app check` 가 init 을 진짜로 돌림).
- 세션 id = `focused().terminal` 의 이름표 `claude.session`. 옵션·폴더 = `hc(["get", 주소, "--json"])` 의 `foreground`(지금 도는 프로세스의 argv·cwd — `terminals()` 엔 없음). **Windows 에서 셸 탭에 `claude` 를 쳐서 켠 경우 foreground 가 셸(pwsh.exe, 셸 pid)로 잡힌다**(회사 PC 앱 0.1.18 실측, 2026-12-01 — `+` 메뉴처럼 argv 가 처음부터 claude 인 탭은 claude.exe 로 잡힘). 그래서 foreground 가 claude 가 아니면 `Get-CimInstance Win32_Process`(claude·node·cmd·pwsh·powershell 만, UTF-8 출력)로 셸 pid 아래 3단계까지 claude 를 찾는다 — 네이티브 `claude.exe` 는 자식, npm 판은 `cmd(claude.cmd) → node …\claude-code\cli.js` 라 손자(`findClaudeArgv`). 폴더는 셸 cwd(자식 cwd 는 Win32_Process 로 못 읽음). 그래도 없으면 멈춘다. npm 판은 가짜 목록 시험만, 실측은 네이티브만. 셸만 남은 탭은 Resume 쪽이 맡는다.
- **macOS·Linux 이 PC(0.35.0)**: 셸 아래 claude 찾기는 PowerShell 대신 `ps -eo pid=,ppid=,args=`(원격 기기와 같은 길, `processLister(platform, machine)`). 로그인 셸은 argv0 이 `-zsh`.
- 물려줄 옵션은 허용 목록(`KEEP_FLAGS`·`KEEP_VALUE_FLAGS`): 권한(`--dangerously-skip-permissions`·`--allow-dangerously-skip-permissions`·`--permission-mode`)·`--model`·`--add-dir`·`--plugin-dir`·`--settings`·`--mcp-config`. 세션을 정하는 `--resume`·`-c`·`--session-id`·`--fork-session`·`-p` 와 첫 메시지는 뺀다. 창 안에서 Shift+Tab 으로 바꾼 권한 모드는 안 따라간다(시작 옵션 기준).
- 갈래 이름(사용자 결정 2026-11-30): 갈래는 `/rename` 이름까지 복사해 탭·`/resume` 목록이 원래와 똑같아져서 `--name "<원래 이름>_br"` 을 붙인다(이미 있는 탭 이름이면 `_br2`, `_br3` …, 갈래의 갈래는 뒤 번호만 올림). 원래 이름 = `hc get` 의 `title`(Claude 가 내보내는 창 제목, 일하는 중 표시 ✳·점자 스피너는 뗌), 없거나 `Claude Code` 같은 기본 제목이면 이름 붙인 탭 이름, 그것도 없으면 `--name` 없이. 창 제목이 바뀌면 탭 이름은 title-sync 가 따라간다. `/resume` 목록의 `HEAD` 는 git 브랜치 칸(폴더가 git 저장소가 아니면 늘 HEAD)이라 손댈 수 없다.
- 새 탭: `run("tab.new", {space, folder, argv, focus: true})`. `focus: true` 면 **지금 탭 바로 오른쪽**에 생긴다(2026-11-30 `herdr-app do` 로 확인 — `focus: false` 는 맨 끝). argv 는 앱이 대화형 셸로 감싸 돌리므로(`powershell -NoExit -Command "& 'claude' …"`) claude 를 끝내도 셸이 남는다. 새 claude 가 시작하면 세션 이름표 훅이 새 id 를 단다.
- **원격 기기 탭(0.20.3~):** 막았던 것을 풀었다. 공간·탭 id 는 `<기기>/` 가 붙고 공간은 그 기기 core 문서에 있어(`SpaceInfo.machine`, 새 터미널은 그 기기에서 시작) 지금 공간에 `tab.new` 하면 그 기기에서 돈다 — 그래서 서버 웹 관제 화면에도 같은 탭이 보인다. 이름표는 `terminals()` 에 없으면 `hc get` 의 `labels`, 폴더는 그 기기 경로 그대로. foreground 가 셸이면 그 기기에서 `exec("ps", ["-eo", "pid=,ppid=,args="], {on})` → `psToProcs` → `findClaudeArgv`(Windows 기기면 ps 가 없어 실패 → '돌고 있지 않음'). Linux 서버는 셸에 `ccd` 를 쳐서 켠 탭도 foreground 가 claude 로 잡힌다(2026-12-09 `hc get homeserver/t70`).

## 말로 쓰기 (dictation, 0.38.0)

- 구성: mod `assets/dictation/` + Windows 프로그램 둘(원본 `native/dictation/`, 빌드 `build.py`). mod 칸이 둘이다 — 레이아웃의 높이 0 칸(단축키·double-ctrl.exe 를 받음)과 팝업(`props.role = "panel"`, `kind: "window"` 라 키보드를 안 뺏음). 상태는 `session.js` 모듈 변수로 같이 본다(같은 mod 의 사본은 모듈을 함께 씀). `shared` 엔 Voice 버튼이 볼 켜짐 여부와 설정만 둔다 — 받아쓴 글을 디스크에 남기지 않으려고.
- 한 번 듣기 = `dictation.exe` 한 번. mod → 프로그램 신호는 `data/dictation/<id>.ctl`(run·stop·cancel, 1초마다 다시 써서 살아 있음을 알림), 프로그램 → mod 는 `<id>.json`(임시 글·소리 크기), 마지막 글은 표준 출력. 끝나면 둘 다 지운다. 포트를 안 여는 것은 다른 프로그램·웹 페이지가 마이크를 켜지 못하게.
- 함정(실측): ① 앱이 `.ctl` 을 다시 쓰는 순간 파일이 잠깐 없다 → 없다고 바로 취소하면 글이 사라진다(8초 소식 없을 때만 취소). ② 클립보드에 쓴 직후엔 다른 프로그램이 잡고 있어 안 써질 때가 있다(10번 중 2번) → 0.2초 쉬고 읽어 확인한다(못 넣은 글을 둘 때만 씀). ③ Enter 없이 글만 넣는 앱·`hc` 명령은 없다(`hc send` 는 Enter 를 누름) → 아래 「글 넣기」. ④ cpal 은 가벼운 Xrun 도 오류로 준다.
- 글 넣기(0.39.0, `src/typing.rs`): mod 가 누른 순간의 `focused()` 의 `shown ?? terminal` 을 `.ctl` 에 `stop\n<주소>` 로 적으면 `dictation.exe` 가 `hc connect` 로 코어에 붙어(framed, `terminal.attach`) 붙여넣기와 같은 바이트를 보낸다. 글이 명령줄·디스크·클립보드에 안 남는다. 지킬 것: ① **지금 크기(`terminal.get`)로 `resumed: true` 붙기** — DATA 를 보내는 순간 그 연결의 크기가 터미널 크기가 된다(다르면 앱 화면이 흔들림). ② AUTOMATIC_INPUT(6) 대신 **DATA(0)** — 사람이 친 것으로 쳐야 코어가 '아직 안 보낸 글'로 알고, 다른 에이전트의 `hc send` 가 그 위에 Enter 를 누르지 않는다. ③ 괄호 표시(`ESC[200~`)는 첫 화면에 `?2004h` 가 있을 때만. 첫 화면의 끝은 `?9001h/l`. ④ 실패하면 다시 넣지 않고 클립보드에 두고 알린다. 보낸 뒤 답을 못 받은 것(`unsure`)은 이미 들어갔을 수 있어 `untyped` 와 나눠 "터미널을 먼저 보세요"로 알린다. x(버리기)는 보내기 직전까지 통한다. 코어 프로토콜 세대 1, hc 0.1.23 로 확인 — 로컬 Claude·원격 기기·없는 터미널.
- 오른쪽 Ctrl 두 번: `keys.json` 으로는 두 번 누르기·왼쪽/오른쪽을 못 가린다. 한국어 자판 설정(kbd101a)은 오른쪽 Ctrl 을 '한자' 키로 바꾸므로 키 이름이 아니라 자판 번호(E0 1D)로 본다. `double-ctrl.exe` 는 자기를 띄운 앱 창이 앞에 있을 때만 `tap` 을 찍고 끝나고, mod 가 다시 띄운다(exec 한도 10분이라 9분마다 `again`, 앱이 꺼지면 스스로 끝남).
- 도는 exe 는 못 덮으므로 설치는 이름을 바꿔 치우고(`*.old`) 새로 놓는다. 단축키는 이미 걸려 있으면(사용자가 바꾼 키 포함) 안 건드리고, Ctrl+Shift+M 을 다른 데 쓰면 안 건다.

## 예전 ccd-key (0.9.0 에 뺌)

Ctrl+N 을 mod(`ccd-key.new`)가 받아 `tab.new {argv: claude --dangerously-skip-permissions}` 로 열었다. mod 파일을 다시 쓰거나 앱을 오래 켜 두면 키가 안 닿는 일이 잦아 뺐다. `install_newtab_key.py` 가 단축키(`ccd-key.new`)·레이아웃 칸·`mods/ccd-key/` 를 치우고 Ctrl+N 을 앱 자체 `tab.new` 로 건다. **키를 먼저 옮기고 칸을 뺀다** — 단축키가 mod 를 가리키는 동안엔 앱이 칸을 스스로 다시 넣는다.
- mod 안 표시 `[herdr-use …]`(close-confirm·resume-all·done-hold)는 0.11.0 이름 변경 뒤에도 그대로 둔다 — 이미 깔린 PC가 이 글자로 "고쳐 둔 자리"를 찾으므로 바꾸면 전부 낡음으로 보이고 다시 써진다.

## 오른쪽 Files 확장 (my-files, 0.24.0)

- 왜: 원격 기기(맥미니 등) 탭에서 에이전트가 만든 HTML·그림·PDF 를 PC 에서 볼 길이 없었다 — 원본 files 는 클릭하면 글자 미리보기(readTextFile)뿐. 사용자 PC(Windows 앱)에서 손으로 만든 시험판(2026-12-16, 사용자 확인 끝)을 patchlib 방식으로 옮겼다.
- 구성: 원본 `mods/files/main.js` + `PATCHES`(원본 문장을 짚는 곳, 10개) + 끼워 넣는 코드 `assets/my-files/helpers.js`(맨 위 함수 — `const key = …` 줄 앞)·`methods.js`(클래스 메서드 — `toggle` 앞). 우리 코드는 이름 앞에 `mf`/`MF_` 를 붙였다(원본의 안 보이는 함수와 겹치지 않게). 아이콘·mod.json 은 `mod.clone` 이 복사하고 `rename_self` 가 `mods/files/` → `mods/my-files/` 로 바꾼다.
- 레이아웃: 오른쪽 패널 stack `panel-body` 안 Files 칸의 `content.mod` 만 바꾼다. **칸 id 는 `files` 그대로** → my-tabs 의 `panelButton("files", …)`·공간별 패널 기억(syncPanel)·nav-history 기록이 그대로 그 칸을 가리킨다. stack 이 없거나 Files 칸이 1개가 아니면 복제 전에 멈춘다. `--remove` 는 칸만 `files` 로(폴더·받은 기록은 남김).
- **시험판과 충돌**: 새 기능이라 설치 기록 없는 `mods/my-files/main.js` 는 사람이 만든 것이다 → `Plan(unrecorded_is_hand=True)`(featurelib, 0.24.0)로 '낡음(설치 기록 없음)' 대신 `손으로 고친 흔적(설치 기록 없이 있음)` 으로 멈춘다. `--force` 면 백업 후 덮는다. 다른 기능은 이 표시를 안 켠다(0.7.x 이전 설치분이 기록 없이 남아 있어서).
- 경로 이동: 원본 `location()` 을 `baseLocation()` 으로 바꾸고 helpers 의 새 `location()` 이 `mfJump`(옮긴 폴더 + 옮길 때의 기준 위치)를 덮는다. 기준 위치(탭·기기)가 바뀌면 저절로 풀린다. 경로 찾기는 그 기기에서 `sh`(`~` 펼침) / 이 PC 가 Windows 면 PowerShell.
- 받기: `mfCheckUnix` 가 기기마다 `uname` 을 한 번 보고 Darwin·Linux 만 받는다(연결 실패는 기억 안 함). `mfRemoteStats` 는 여러 파일을 `sh -c MF_STAT_SH` 한 번으로(`stat -f "%z %m"` / `stat -c "%s %Y"`, 없는 파일 `x x`). 받기는 `hc exec --on <기기> -- base64 -i <경로>` — Windows 는 PowerShell(`Get-Command hc`, 없으면 `%LOCALAPPDATA%\Programs\herdr-core\hc.exe`)이 디코드해 `WriteAllBytes`, mac·Linux 는 임시 파일에 받은 뒤 `base64 -D`(Darwin)/`-d` — **받다가 실패하면 원래 파일을 안 건드린다**(시험판은 파이프라 빈 파일이 될 수 있었음). 원격 `base64 -i`: mac 은 입력 파일, GNU 는 `--ignore-garbage`(디코드에만 쓰임), uutils 0.10(우분투 26.04 서버)도 됨 — 서버에서 왕복 일치 확인(2026-12-16). 20MB(`MF_WARN_BYTES`) 넘으면 알림, 100MB(`MF_MAX_BYTES`) 넘으면 안 받음(base64 를 통째로 메모리에).
- 저장 창: Windows `-STA` PowerShell `SaveFileDialog`(화면 밖 1px TopMost 폼을 owner 로 — 창이 앞에 뜨게), mac `osascript choose file name`. **시험판의 mac 분기는 `prompt \"Save as\"` 따옴표가 sh 에서 풀려 osascript 인자가 쪼개졌다** — JS 문자열에서 `\\"` 로 고쳤고 `test_save_script_quotes_osascript_and_suggests_free_name` 이 지킨다. 같은 이름이면 `이름 (1).확장자`.
- 다시 누름: 원격이 안 바뀌었으면 연다. 바뀌었으면 **받기만 하고 안 연다**(사용자 요청 — 열어 둔 브라우저에서 F5). 우클릭 「열기」(force)는 받은 뒤 연다. "받는 중…" 은 실제로 받을 때만(stat 확인 때는 안 띄움 — 사용자 지적).
- 따라가기: `cx.timer.every(MF_FOLLOW_MS)` → `mfFollowTick`. 패널 사본이 여럿이어도 같은 VM 이라 `globalThis[Symbol.for("my-files.follow")]` 로 한 번만. `checking()`(이름 import 안 함 — `herdrApi.checking`, 0.1.15 에서도 mod 가 뜨게) 중엔 타이머를 안 건다. follow=false·7일(`MF_FOLLOW_DAYS`) 넘게 안 바뀐 것·로컬 파일이 지워진 것·이 PC 파일은 건너뛴다.
- 클릭 동작: 이 PC 파일 클릭 = 기본 프로그램(Windows `explorer.exe`, mac `open`, Linux `xdg-open`). `shared("my-files.clickPreview") === true` 면 원본처럼 글자 미리보기(우클릭 메뉴 「클릭하면 미리보기로」).
- 시험: `tests/test_my_files.py` — 원본이 서버에 없어 `FAKE_FILES` 는 시험판 diff 의 앞뒤 문장으로 만든 가짜다. 패치 걸림·`node --check`·설치/멱등/되돌리기/시험판 멈춤·셸 조각(stat·경로 찾기·저장 창 따옴표·받기 왕복)·받기·열기·따라가기 흐름(가짜 exec 위 node). **진짜 원본으로는 PC 에서 `HERDR_MOD_SRC=<앱 mods 폴더>` 를 주고 돌린다** — 못 찾는 문장이 있으면 `고칠 문장 못 찾음` 으로 멈춘다. 화면(입력 칸·메뉴 줄 모양)·Windows 저장 창·mac 앱은 사람이 눌러 본다.

## 마우스 뒤로·앞으로 (nav-history, 0.19.0 → 0.21.0)

- **원본을 그대로 가져온다.** `dawidope/herdr-nav-history` 0.2.0(MIT) commit `94615d564c84f032a214ee46fadbd7aa306e4670`(2026-12-03). `assets/nav-history/` 의 `main.js`·`history.js`·`mod.json`·`LICENSE`·`keys.json`·`keys.macos.json` 는 원본과 바이트까지 같다(git blob 해시로 확인). 해시는 `UPSTREAM.json`, 테스트 `test_nav_history.py` 가 지킨다 — 고치려면 원본에 올리거나 이 파일을 새 commit 으로 바꾼다(그 전에 새 코드 검토). 원본 시험(`tests/nav_history_upstream.test.mjs`, 15개)은 import 경로만 바꿔 같이 돈다. eol 은 `.gitattributes` 로 LF 고정.
- 검토(2026-12-09): 네트워크·`exec`·`eval` 없음. 읽고 쓰는 파일은 앱 홈의 `nav-history.json`, `data/nav-history/history.json`·`off` 뿐. 앱 명령은 `pane.focus`·`layout.select/show/hide`·`mod.open`(스스로 켤 때)뿐. `herdr-app check` 통과.
- **동작 원리:** mod 는 마우스를 '그려지는 동안만' 듣는데 기본 레이아웃엔 새 mod 칸이 없다 → 켜면 `place: none` mod 가 스스로 왼쪽 위 2px 짜리 틀 없는 창(`keep: true`)을 연다. 이 창이 `focused()`·`panels` 를 매번 읽어 '장소(pane + 옆 패널)' 를 기록하고, 옆 버튼은 `on_window_mouse_up("back"|"forward")`, 이동은 `run("pane.focus", {pane})`(탭·공간도 같이 고름). 레이아웃을 바꾸면 창이 닫히는데 스스로 다시 연다. `Nav history: stop` 은 `data/nav-history/off` 를 남겨 모든 레이아웃에서 끈다(`start` 가 지움).
- **설치 규칙(0.20.0~):** mod 파일 4개 복사 + my-tabs 다시 맞추기(`install_tabs_agent_name.refresh()`, 상단 탭 바 맨 왼쪽 ← → 아이콘 `NAV_PATCHES` — `button()` 도우미로 `run("nav-history.menu-back")`·`menu-forward`). **키는 안 건다**(사용자 결정 2026-12-09: Alt+Shift+←/→ 가 안 먹었고, mod 가 안 켜졌을 땐 '모르는 명령' 알림만 떴음). 0.19.x 가 건 키(값이 `nav-history.*` 인 것)는 설치·제거 때 걷어낸다 — 사람이 다른 동작에 건 키는 안 건드린다. keys.json 이 없거나 깨져 있으면 새로 만들거나 덮지 않는다. 앱 0.1.16 미만이면 오류로 막는다(`checking` 이름 import, `MIN_APP`; `test_no_named_import_of_0116_only_exports` 는 이 폴더만 건너뜀). **`herdr-app do mod.open` 으로 켜지 않는다**(claude-notes 에서 바깥 칸이 생긴 적이 있음) — 켜기는 아이콘(아래 0.20.1)이나 팔레트 `Nav history: start`. 제거는 `nav-history.stop` 을 앱에 보내 창을 끈 뒤 폴더를 지운다. 아이콘은 `herdr-app check` 로 my-tabs 전체가 통과하는 것까지 확인했다.
- **맨 위 띠(0.21.0):** ← → 를 탭 줄에서 레이아웃 맨 위 띠(우리 mod `assets/top-bar`, 32px, `window_drag`)로 옮겼다 — 시스템 제목 표시줄이 보이던 PC 에서 그 빈 띠 안에 ← → 를 넣고 싶다는 요청(2026-12-09). 띠가 `titlebar: none` 으로 시스템 띠를 끄고 창 버튼을 그리므로(`window().buttons`, 맥은 신호등 자리 76px 비움) my-tabs 는 `NAV_PATCHES` 로 탭 줄 창 버튼을 끈다(`WIN_ANCHOR`). `top_bar.py`(순수 함수): 맨 바깥부터 자식 하나뿐인 row/column 을 따라 처음 만나는 column 맨 앞에 넣고, 없으면(기본 main 복제본은 맨 바깥이 row) `top-bar-frame` column 으로 감싸며 맨 바깥 전용 항목(`ROOT_KEYS`)을 옮긴다. 넣기 전 titlebar 값은 띠 칸 `props.titlebar_was` 에 두고 뺄 때 되돌린다 — 왕복은 `test_top_bar.py`. 창 버튼 그림은 기본 `mods/tabs/win-*.svg` 를 그대로 쓴다(복사 안 함). 아래 0.20.1 의 `navClick` 은 이제 `assets/top-bar/main.js` 안에 있다(시험 틀이 그 파일에서 잘라 씀).
- **아이콘이 켠다(0.20.1):** 0.20.0 은 설치 뒤 팔레트 start 를 사람에게 맡겼는데, 회사 PC 에서 그 안내를 놓쳐 ← → 아이콘이 '모르는 명령' 알림만 띄웠다(0.19.x 키가 안 먹은 것도 같은 원인으로 봄). 그래서 my-tabs 의 `navClick(dir, cx)`(`NAV_JS`)가 누를 때마다 `data/nav-history/history.json` 이 있고 `off` 가 없는지 읽어(`readTextFile`, 없으면 null) 켜져 있으면 `nav-history.menu-<dir>` 를, 아니면 `openOverlay({ mod: "nav-history", kind: "window", frame: "none", width: 2, height: 2, at: {x:0,y:0} })` 로 켠다. 역할(`props.role`) 없이 열면 원본이 'start' 로 읽어 off 를 지우고 추적 창을 띄운 뒤 스스로 닫히고 'Nav history on' 알림을 낸다 — 팔레트 start(`mod.open {name}`)와 같은 역할이지만 `mod.open` 을 안 거친다. 켠 뒤 5초(`NAV_START_WAIT_MS`) 안에 또 누르면 다시 켜지 않는다(기록 파일이 생기기 전). 켜기만 하고 그 클릭의 뒤로·앞으로는 보내지 않는다(막 켠 기록은 비어 있음). `Nav history: stop` 뒤에도 아이콘을 누르면 다시 켠다(누른 것 자체가 쓰겠다는 뜻). 왜 기록 파일인가: `commands()` 는 mod 명령을 안 보이고, 열린 창 목록 API 가 없다. 한계: 파일은 있는데 추적 창이 없는 드문 경우(앱 reset 등)엔 여전히 '모르는 명령' 알림 — 그땐 팔레트 start. 원본의 이 약속(역할 없음 = start, off 지움, 기록 자리, SIZE)은 `test_start_overlay_matches_upstream_start_role` 이 지킨다. `install_nav_history.py` 상태 줄 괄호에 켜짐·아직 안 켬·꺼 둠(`Plan.note` — 최신일 때만 보이고 적용할 일로 치지 않음).
- **끝남 유지(done-hold)와의 관계:** done-hold 는 `agents()` 의 `focused` 가 바뀌는 순간 '직전에 done 이었나' 만 본다(`done_hold.py`). 뒤로 가기는 Agents 목록 줄을 누르는 것과 똑같이 `run("pane.focus", {pane})` 이라 **포커스가 바뀌는 길이 같다**(원본 agents mod: `run("pane.focus", { pane: a.pane })`). 그래서 같은 규칙이 그대로 돈다. `tests/done_hold_check.mjs` 에 서버 주소(`hs/t1`)·연달아 지나가기 장면을 더해 확인. **앱 안에서 실제로 눌러 본 시험은 아직 없다**(끝남 세션을 눌러 '봤음'으로 바꾸는 부작용이 있어 사용자가 직접).
- **서버(원격 기기) 탭:** 원격 pane id 는 `<기기>/p…` 로 `panes()`·`focused().pane`·`pane.focus` 가 모두 같은 꼴을 쓰고, Agents 목록도 원격 줄에 같은 `pane.focus` 를 쓴다 → 기록·이동 모두 이 PC 세션과 같은 길이라 코드상 된다. **알려진 한계(코드로 본 추정, 미실측):** ① `load()`·`step()` 은 `panes()` 에 없는 pane 을 기록에서 **버린다** — 앱을 막 켠 직후 원격 기기 레이아웃이 아직 `loading` 이거나 기기가 끊겨 있으면 그 기기 장소가 기록에서 빠질 수 있다. ② 레이아웃의 터미널 칸(`pane` 이 null)은 장소로 안 센다. 불편하면 원본에 알리거나 `trackerRender` 가 `machines()` 가 다 `ready` 일 때까지 기다리게 패치(그러면 UPSTREAM 고정을 깨니 patchlib 방식으로).
