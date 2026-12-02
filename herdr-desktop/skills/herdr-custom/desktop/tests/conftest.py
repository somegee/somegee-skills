"""모든 시험 공통: Tower 설치가 진짜 홈(~/.claude/tower-data)에 쓰지 않게 임시 폴더로 돌린다.

setup.py --apply(이름 없이)는 '없음'인 기능을 모두 깔기 때문에 tower 도 같이 깔린다.
"""
import pytest


@pytest.fixture(autouse=True)
def _tower_data_in_tmp(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("TOWER_DATA", str(tmp_path_factory.mktemp("tower-data")))
