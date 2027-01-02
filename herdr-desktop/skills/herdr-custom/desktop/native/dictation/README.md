# 말로 쓰기 프로그램 (dictation.exe · double-ctrl.exe)

herdr 앱 mod 는 마이크를 못 쓰고 '같은 키 두 번 누르기'도 못 걸어서, 그 둘만 하는 작은 Windows 프로그램이다.

| 프로그램 | 하는 일 | 떠 있는 때 |
|---|---|---|
| `dictation.exe` | 기본 마이크를 듣고 tinyasr 로 한국어 받아쓰기(이 PC 안에서만), 글을 `hc connect` 로 보고 있는 터미널에 넣기 | 듣는 동안만(길어도 5분) |
| `double-ctrl.exe` | 오른쪽 Ctrl 을 0.5초 안에 두 번 눌렀는지. 어떤 키인지는 오른쪽 Ctrl 인지만 보고 적거나 보내지 않음 | 앱이 켜져 있고 이 설정이 켜진 동안 |

- 네트워크를 쓰지 않는다(글은 이 PC 의 herdr 코어에만 건넨다. 원격 기기 터미널이면 코어가 그 기기로 보낸다). 모델은 설치 스크립트(`scripts/install_dictation.py`)가 처음 한 번 받아 SHA-256 을 확인한다.
- 빌드: `python build.py` (Windows, Rust MSVC) → `assets/dictation/` 에 넣음. `src/` 를 고치면 꼭 다시 돌린다.
- 마이크 없이 끝까지 시험: `DICTATION_TEST_WAV=<16bit mono wav>` 를 주고 빌드하면 그 파일을 듣는다. 앱은 `HERDR_APP_HOME=<복사한 폴더> HC_SESSION=<이름> herdr-app` 으로 따로 띄운다(시험판을 쓰는 앱에 넣지 않는다).

## 가져온 것

- `vendor/tinyasr/`: https://github.com/dkaraush/tinyasr 커밋 `caecfc07cc1ebc5cc13337642ae7641c56455a6d` 의 `src/`·`include/` 그대로 (Apache-2.0, `vendor/tinyasr/LICENSE`)
- exe 에 들어간 Rust 라이브러리(`Cargo.lock`): cpal(Apache-2.0), dasp_sample·itoa·serde_core·serde_json·windows·windows-sys 계열(MIT 또는 Apache-2.0 — Apache-2.0 으로 씀), memchr(Unlicense 또는 MIT — Unlicense 로 씀), zmij(MIT, `LICENSE-zmij`)
- 모델(한국어·말소리 찾기)은 저장소에 없다.
