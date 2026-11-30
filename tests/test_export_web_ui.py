"""Uji ekspor UI web: aliran tiap frame harus valid dan akhirnya sama dengan NetworkX."""
import json
import re

import pytest

from scripts.export_web_ui import ALGORITHMS, DEFAULT_CASE, build_html, export_case


@pytest.fixture(scope="module")
def case():
    return export_case(DEFAULT_CASE, repeats=1)


def _final_flows(frames, n_edges):
    flows = [0.0] * n_edges
    for fr in frames:
        for i, v in fr["f"]:
            flows[i] = v
    return flows


@pytest.mark.parametrize("algo", ALGORITHMS)
def test_final_flow_matches_oracle_and_is_valid(case, algo):
    edges, s, t = case["edges"], case["source"], case["sink"]
    for st in case["stages"]:
        run = st["algos"][algo]
        assert run["flow"] == st["oracle"]
        flows = _final_flows(run["frames"], len(edges))
        balance = {}
        for e, f, cap in zip(edges, flows, st["caps"]):
            assert f <= cap + 1e-9
            balance[e["u"]] = balance.get(e["u"], 0) - f
            balance[e["v"]] = balance.get(e["v"], 0) + f
        assert balance.get(t, 0) == pytest.approx(run["flow"])
        assert all(abs(b) < 1e-6 for n, b in balance.items() if n not in (s, t))


def test_event_stage_starts_by_recomputing_from_zero(case):
    for st in case["stages"][1:]:
        for run in st["algos"].values():
            kinds = [fr["k"] for fr in run["frames"]]
            assert kinds[0] == "DYNAMIC_EVENT_APPLIED" and "INITIALIZATION" in kinds[:2]


def test_html_embeds_valid_json():
    html = build_html([export_case(DEFAULT_CASE, repeats=1)])
    assert "/*__DATA__*/" not in html and html.startswith("<!doctype html>")
    m = re.search(r"const DATA = (\{.*?\});\nconst EPS", html, re.S)
    assert json.loads(m.group(1).replace("<\\/", "</"))["cases"][0]["source"] == 0
