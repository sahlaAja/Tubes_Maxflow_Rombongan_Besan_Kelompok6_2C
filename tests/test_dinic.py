import pytest

from core.graph_model import SpatialGraphModel
from algorithms.maxflow.dinic import Dinic


def build_model(edges):
    """Membuat graf pengujian dari daftar edge."""
    model = SpatialGraphModel()

    for u, v, capacity in edges:
        model.add_weighted_edge(u, v, capacity)

    return model


def test_bfs_builds_level_graph():
    """BFS harus membentuk level setiap vertex yang terjangkau."""

    model = build_model([
        (0, 1, 3),
        (0, 2, 2),
        (1, 3, 2),
        (2, 3, 4),
        (1, 2, 1),
    ])

    solver = Dinic(model)

    solver._build_residual_graph(model.nx_graph)

    reachable = solver._build_level_graph(0, 3)

    assert reachable is True
    assert solver.level[0] == 0
    assert solver.level[1] == 1
    assert solver.level[2] == 1
    assert solver.level[3] == 2


def test_dfs_sends_blocking_flow():
    """DFS harus mengirimkan flow melalui Level Graph."""

    model = build_model([
        (0, 1, 3),
        (0, 2, 2),
        (1, 3, 2),
        (2, 3, 4),
        (1, 2, 1),
    ])

    solver = Dinic(model)

    solver._build_residual_graph(model.nx_graph)
    solver._build_level_graph(0, 3)

    solver.ptr = {
        node: 0 for node in solver.residual.nodes
    }

    first_flow = solver._send_flow(0, 3, float("inf"))
    second_flow = solver._send_flow(0, 3, float("inf"))
    third_flow = solver._send_flow(0, 3, float("inf"))

    assert first_flow == 2
    assert second_flow == 2
    assert third_flow == 0


def test_maximum_flow_is_correct():
    """Dinic harus menghasilkan Max-Flow sebesar 23."""

    model = build_model([
        (0, 1, 16),
        (0, 2, 13),
        (1, 2, 10),
        (2, 1, 4),
        (1, 3, 12),
        (3, 2, 9),
        (2, 4, 14),
        (4, 3, 7),
        (3, 5, 20),
        (4, 5, 4),
    ])

    solver = Dinic(model)

    path, max_flow = solver.run(0, 5)

    assert max_flow == 23
    assert path[0] == 0
    assert path[-1] == 5


def test_residual_graph_is_updated():
    """Kapasitas residual harus berubah setelah flow dikirim."""

    model = build_model([
        (0, 1, 3),
        (1, 2, 2),
        (0, 2, 1),
    ])

    solver = Dinic(model)

    _, max_flow = solver.run(0, 2)

    assert max_flow == 3

    assert solver.residual[0][1]["capacity"] == 1
    assert solver.residual[1][0]["capacity"] == 2

    assert solver.residual[1][2]["capacity"] == 0
    assert solver.residual[2][1]["capacity"] == 2


def test_dynamic_capacity_change():
    """Dinic harus menghitung ulang Max-Flow setelah kapasitas berubah."""

    model = build_model([
        (0, 1, 3),
        (0, 2, 2),
        (1, 3, 3),
        (2, 3, 2),
    ])

    solver = Dinic(model)

    _, initial_flow = solver.run(0, 3)

    assert initial_flow == 5

    _, updated_flow = solver.handle_dynamic_event({
        "edge": [0, 1],
        "new_weight": 1,
        "start": 0,
        "goal": 3,
    })

    assert updated_flow == 3

    assert model.nx_graph[0][1]["capacity"] == 1
    assert model.nx_graph[0][1]["weight"] == 1


def test_negative_capacity_is_rejected():
    """Kapasitas negatif harus menghasilkan ValueError."""

    model = build_model([
        (0, 1, 3),
        (1, 2, 2),
    ])

    solver = Dinic(model)

    with pytest.raises(ValueError):
        solver.handle_dynamic_event({
            "edge": [0, 1],
            "new_weight": -5,
            "start": 0,
            "goal": 2,
        })
