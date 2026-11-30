"""Uji skenario graf dinamis case_25: penurunan kapasitas dan penutupan total edge."""
import pytest

from algorithms.registry import AlgorithmRegistry
from cases.scenario_loader import ScenarioLoader
from config.settings import CASES_DIR

CASE_25 = CASES_DIR / "case_25_rombongan_besan.yaml"
ALGORITHMS = ["ford_fulkerson", "dinic", "push_relabel"]


def _stage_flows(algo):
    loader = ScenarioLoader(CASE_25)
    model, plan = loader.build_graph_model(), loader.get_execution_plan()
    s, t = plan["start_node"], plan["goal_node"]
    solver = AlgorithmRegistry.create(algo, model)
    path, flow = solver.run(s, t)
    flows, paths = [flow], [path]
    for ev in plan["events"]:
        path, flow = solver.handle_dynamic_event(
            {"edge": tuple(ev["target_edge"]), "new_weight": ev["new_weight"], "start": s, "goal": t}
        )
        flows.append(flow)
        paths.append(path)
    return model, flows, paths


@pytest.mark.parametrize("algo", ALGORITHMS)
def test_closure_event_collapses_flow_and_avoids_closed_edge(algo):
    model, flows, paths = _stage_flows(algo)
    assert flows == [76, 72, 67, 5]
    assert model.nx_graph[9][10]["weight"] == 0  # edge 9 -> 10 tertutup total
    last = paths[-1]
    assert last[0] == 0 and last[-1] == 19
    assert (9, 10) not in list(zip(last, last[1:]))


@pytest.mark.parametrize("algo", ALGORITHMS)
def test_full_cut_is_infeasible(algo):
    loader = ScenarioLoader(CASE_25)
    model, plan = loader.build_graph_model(), loader.get_execution_plan()
    solver = AlgorithmRegistry.create(algo, model)
    solver.run(plan["start_node"], plan["goal_node"])
    path, flow = solver.handle_dynamic_event(
        {"edge": (8, 9), "new_weight": 0, "start": plan["start_node"], "goal": plan["goal_node"]}
    )
    assert flow == 0
    assert path == []