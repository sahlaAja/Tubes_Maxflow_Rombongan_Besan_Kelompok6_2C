"""Uji Best Path: dicek terhadap brute-force (semua jalur sederhana) dan NetworkX."""
import random
from pathlib import Path

import networkx as nx
import pytest

from algorithms.maxflow.best_path import (
    edge_capacity,
    find_best_path,
    rank_paths,
    widest_path_value,
)
from algorithms.registry import AlgorithmRegistry
from cases.scenario_loader import ScenarioLoader
from config.settings import CASES_DIR

CASE_25 = CASES_DIR / "case_25_rombongan_besan.yaml"


def _brute_force_best(G, s, t, alpha):
    """Referensi lambat: enumerasi semua jalur, ambil yang memenuhi aturan definisi."""
    paths = list(nx.all_simple_paths(G, s, t))
    caps = {tuple(p): min(edge_capacity(G[u][v]) for u, v in zip(p, p[1:])) for p in paths}
    widest = max(caps.values())
    ok = [p for p in paths if caps[tuple(p)] >= alpha * widest]
    cost = lambda p: sum(G[u][v]["t_actual"] for u, v in zip(p, p[1:]))
    return widest, min(cost(p) for p in ok)


def _random_graph(seed, n=9):
    rnd = random.Random(seed)
    G = nx.DiGraph()
    for u in range(n):
        for v in range(u + 1, n):
            if rnd.random() < 0.4:
                G.add_edge(u, v, weight=rnd.randint(1, 20), t_actual=round(rnd.uniform(1, 5), 1))
    for u in range(n - 1):  # pastikan 0 -> n-1 terhubung
        G.add_edge(u, u + 1, weight=rnd.randint(1, 20), t_actual=round(rnd.uniform(1, 5), 1))
    return G


@pytest.mark.parametrize("seed", range(30))
@pytest.mark.parametrize("alpha", [0.0, 0.5, 0.8, 1.0])
def test_matches_brute_force_on_random_graphs(seed, alpha):
    G = _random_graph(seed)
    res = find_best_path(G, 0, 8, alpha=alpha)
    widest, best_time = _brute_force_best(G, 0, 8, alpha)
    assert res.widest_value == widest
    assert res.best.bottleneck >= alpha * widest
    assert res.best.travel_time == pytest.approx(best_time)


@pytest.mark.parametrize("seed", range(30))
def test_bottleneck_never_exceeds_max_flow(seed):
    G = _random_graph(seed)
    for u, v, d in G.edges(data=True):
        d["capacity"] = d["weight"]
    max_flow = nx.maximum_flow_value(G, 0, 8)
    assert widest_path_value(G, 0, 8) <= max_flow


def test_unreachable_returns_none():
    G = nx.DiGraph()
    G.add_edge(0, 1, weight=5)
    G.add_node(2)
    assert find_best_path(G, 0, 2) is None


def test_closed_edge_is_never_used():
    G = nx.DiGraph()
    G.add_edge(0, 1, weight=10, t_actual=1)
    G.add_edge(1, 3, weight=0, t_actual=1)  # edge tertutup total
    G.add_edge(0, 2, weight=4, t_actual=5)
    G.add_edge(2, 3, weight=4, t_actual=5)
    assert find_best_path(G, 0, 3, alpha=0.0).best.path == [0, 2, 3]


def test_invalid_alpha():
    with pytest.raises(ValueError):
        find_best_path(nx.DiGraph(), 0, 1, alpha=1.5)


def _run_case_25():
    loader = ScenarioLoader(CASE_25)
    model = loader.build_graph_model()
    plan = loader.get_execution_plan()
    solver = AlgorithmRegistry.create("ford_fulkerson", model)
    return solver, plan


def test_case_25_best_path_switches_after_first_event():
    solver, plan = _run_case_25()
    path, max_flow = solver.run(plan["start_node"], plan["goal_node"])
    assert max_flow == 76
    assert path == [0, 1, 3, 4, 5, 6, 8, 9, 16, 17, 18, 19]  # via Patung Sapi (tercepat)

    ev = plan["events"][0]  # edge 16 -> 17 menyempit jadi 10
    path, max_flow = solver.handle_dynamic_event(
        {"edge": tuple(ev["target_edge"]), "new_weight": ev["new_weight"],
         "start": plan["start_node"], "goal": plan["goal_node"]}
    )
    assert max_flow == 72
    assert 16 not in path and 10 in path  # pindah ke jalur Kasri


def test_best_path_is_logged_in_trace():
    solver, plan = _run_case_25()
    solver.run(plan["start_node"], plan["goal_node"])
    assert solver.delta_logs[-1]["event_type"] == "BEST_PATH_SELECTED"
    assert len(solver.delta_logs) == solver.step_count


def test_rank_paths_sorted():
    solver, plan = _run_case_25()
    infos = rank_paths(solver.graph, plan["start_node"], plan["goal_node"], top_k=10)
    keys = [(-i.bottleneck, i.travel_time) for i in infos]
    assert keys == sorted(keys)


@pytest.mark.parametrize("algo", ["ford_fulkerson", "dinic", "push_relabel"])
def test_best_path_same_for_all_maxflow_algorithms(algo):
    loader = ScenarioLoader(CASE_25)
    model, plan = loader.build_graph_model(), loader.get_execution_plan()
    solver = AlgorithmRegistry.create(algo, model)
    path, max_flow = solver.run(plan["start_node"], plan["goal_node"])
    assert max_flow == 76
    assert path == [0, 1, 3, 4, 5, 6, 8, 9, 16, 17, 18, 19]
    ev = plan["events"][0]
    path, max_flow = solver.handle_dynamic_event(
        {"edge": tuple(ev["target_edge"]), "new_weight": ev["new_weight"],
         "start": plan["start_node"], "goal": plan["goal_node"]}
    )
    assert max_flow == 72
    assert path == [0, 1, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 19]
