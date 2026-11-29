
import pytest

from core.graph_model import SpatialGraphModel
from algorithms.maxflow.push_relabel import PushRelabel


def build_model(edges):
    """Membuat graf pengujian dari daftar edge."""
    model = SpatialGraphModel()

    for u, v, capacity in edges:
        model.add_weighted_edge(u, v, capacity)

    return model


def test_maximum_flow_simple_graph():
    """Push-Relabel harus menghitung Max-Flow graf sederhana."""

    model = build_model([
        (0, 1, 10),
        (1, 2, 7),
        (0, 2, 3),
    ])

    solver = PushRelabel(model)

    path, max_flow = solver.run(0, 2)

    assert max_flow == 10
    assert path[0] == 0
    assert path[-1] == 2


def test_maximum_flow_multiple_paths():
    """Memastikan Max-Flow benar pada graf dengan beberapa jalur."""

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

    solver = PushRelabel(model)

    path, max_flow = solver.run(0, 5)

    assert max_flow == 23
    assert path[0] == 0
    assert path[-1] == 5


def test_push_and_relabel_operations():
    """Memastikan operasi Push dan Relabel benar-benar dilakukan."""

    model = build_model([
        (0, 1, 5),
        (1, 2, 5),
    ])

    solver = PushRelabel(model)

    _, max_flow = solver.run(0, 2)

    assert max_flow == 5
    assert solver.push_count > 0
    assert solver.relabel_count > 0


def test_residual_graph_update():
    """Memastikan kapasitas residual diperbarui setelah Push."""

    model = build_model([
        (0, 1, 3),
        (1, 2, 2),
        (0, 2, 1),
    ])

    solver = PushRelabel(model)

    _, max_flow = solver.run(0, 2)

    assert max_flow == 3

    assert solver.residual[0][1]["capacity"] == 1
    assert solver.residual[1][0]["capacity"] == 2

    assert solver.residual[1][2]["capacity"] == 0
    assert solver.residual[2][1]["capacity"] == 2


def test_dynamic_capacity_change():
    """Max-Flow harus dihitung ulang setelah kapasitas edge berubah."""

    model = build_model([
        (0, 1, 3),
        (0, 2, 2),
        (1, 3, 3),
        (2, 3, 2),
    ])

    solver = PushRelabel(model)

    _, initial_flow = solver.run(0, 3)

    assert initial_flow == 5

    _, updated_flow = solver.handle_dynamic_event({
        "edge": [0, 1],
        "new_weight": 1,
        "start": 0,
        "goal": 3,
    })

    assert updated_flow == 3
    assert model.nx_graph[0][1]["weight"] == 1


def test_negative_capacity_is_rejected():
    """Kapasitas negatif harus menghasilkan ValueError."""

    model = build_model([
        (0, 1, 3),
        (1, 2, 2),
    ])

    solver = PushRelabel(model)

    with pytest.raises(ValueError):
        solver.handle_dynamic_event({
            "edge": [0, 1],
            "new_weight": -5,
            "start": 0,
            "goal": 2,
        })


def test_no_path_returns_zero_flow():
    """Graf tanpa jalur menuju sink harus menghasilkan Max-Flow nol."""

    model = build_model([
        (0, 1, 5),
        (2, 3, 5),
    ])

    solver = PushRelabel(model)

    path, max_flow = solver.run(0, 3)

    assert max_flow == 0
    assert path == []
