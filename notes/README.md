# Notes 0.23 — 기본 작업 목록 보기

Claude Code의 TaskCreate, TaskUpdate, TodoWrite가 성공하면 Python 훅이 세션별 체크리스트를 저장합니다. herdr의 Notes 패널에서 확인할 수 있습니다. 새 목록이 없는 세션에는 기존 노트가 있으면 그 내용을 표시합니다.

- 모델에 도구나 작성 규칙을 추가하지 않습니다. 일반 명령 실행, 파일 변경, Plan 모드 문서에서 진행률을 추측하지 않습니다.
- 0.22의 전용 입력 도구와 Claude 내부 /notes 편집 화면은 제공하지 않습니다. 기존 노트 파일은 변경하지 않습니다.
- Python 3.10 이상과 Claude Code가 필요합니다. 설치 후 새 세션에서 시작합니다.

```sh
claude plugin marketplace add somegee/somegee-skills
claude plugin install notes@somegee-skills --scope user
```

Codex는 별도 훅 설정이 필요합니다. PostToolUse에서 update_plan만 연결하고 Stop에서 같은 plan.py를 호출하면 최근 2 MiB의 세션 기록에서도 update_plan을 찾습니다. 해당 도구를 제공하지 않는 환경에서는 목록이 생성되지 않습니다. Codex의 계획 전용 모드는 수집하지 않습니다.

체크리스트는 사용자 홈의 .claude/notes-data/plans 아래 세션별 JSON 파일에 기록됩니다. 전용 도구 호출이나 네트워크 요청은 없습니다.
