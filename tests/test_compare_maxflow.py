"""Uji script perbandingan Max-Flow: hasil harus sama dengan NetworkX dan event harus re-init dari nol."""
from config.settings import CASES_DIR
from scripts.run_compare_maxflow import ALGORITHMS, collect

CASE_25 = CASES_DIR / "case_25_rombongan_besan.yaml"


def test_compare_script_matches_networkx_oracle():
    data = collect(CASE_25, repeats=1)
    assert set(data) == set(ALGORITHMS)
    for algo, stages in data.items():
        assert len(stages) == 4  # awal + 3 event
        for st in stages:
            assert st["flow"] == st["oracle"], f"{algo} {st['label']}"


def test_every_event_reinitializes_from_scratch():
    data = collect(CASE_25, repeats=1)
    for stages in data.values():
        for st in stages[1:]:
            assert st["counts"]["INITIALIZATION"] == 1