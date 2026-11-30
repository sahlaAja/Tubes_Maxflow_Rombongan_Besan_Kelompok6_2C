import argparse
import json
import statistics
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

import networkx as nx

from algorithms.maxflow.best_path import edge_capacity, find_best_path
from algorithms.registry import AlgorithmRegistry
from cases.scenario_loader import ScenarioLoader
from config.settings import BASE_DIR, CASES_DIR

DEFAULT_CASE = CASES_DIR / "case_25_rombongan_besan.yaml"
TEMPLATE = BASE_DIR / "visualizer" / "template.html"
DEFAULT_OUT = BASE_DIR / "visualizer" / "index.html"
ALGORITHMS = ["ford_fulkerson", "dinic", "push_relabel"]
NAMES = {"ford_fulkerson": "Ford-Fulkerson", "dinic": "Dinic", "push_relabel": "Push-Relabel"}


def _event_cap(ev: Dict[str, Any]) -> float:
    return ev["new_weight"] if "new_weight" in ev else ev["new_capacity"]


def _oracle(graph: nx.DiGraph, s: int, t: int) -> float:
    ref = nx.DiGraph()
    ref.add_nodes_from(graph.nodes)
    for u, v, d in graph.edges(data=True):
        ref.add_edge(u, v, capacity=edge_capacity(d))
    return float(nx.maximum_flow_value(ref, s, t))


def _build_solver(yaml_path: Path, algo: str):
    loader = ScenarioLoader(yaml_path)
    model = loader.build_graph_model()
    solver = AlgorithmRegistry.create(algo, model)
    solver.compute_best_path = False  # Best path dihitung terpisah, bukan bagian dari frame
    return solver


def _stage_calls(plan: Dict[str, Any], solver):
    s, t = plan["start_node"], plan["goal_node"]
    calls = [("Awal", lambda: solver.run(s, t))]
    for i, ev in enumerate(plan.get("events", []), 1):
        calls.append((
            f"Event {ev.get('event_id', ev.get('step', i))}",
            lambda ev=ev: solver.handle_dynamic_event({
                "edge": tuple(ev["target_edge"]), "new_weight": _event_cap(ev),
                "start": s, "goal": t,
            }),
        ))
    return calls


def trace_algorithm(yaml_path: Path, algo: str, edges: List[Dict[str, Any]], plan: Dict[str, Any]):
    """Jalankan satu algoritma dan rekam frame (kondisi aliran) per log_step, per tahap."""
    solver = _build_solver(yaml_path, algo)
    graph = solver.graph
    pairs = [(e["u"], e["v"]) for e in edges]
    rec: Dict[str, Any] = {"frames": None, "flows": [], "nodes": {}}

    def edge_flows() -> List[float]:
        res = solver.residual
        out = []
        for u, v in pairs:
            cap = edge_capacity(graph[u][v])
            left = res[u][v]["capacity"] if res.has_edge(u, v) else cap
            out.append(round(max(0.0, cap - left), 6))
        return out

    def node_state() -> Dict[int, tuple]:
        if hasattr(solver, "height"):  # Push-Relabel: (tinggi, excess)
            return {n: (solver.height.get(n), round(float(solver.excess.get(n, 0.0)), 6)) for n in graph.nodes}
        if hasattr(solver, "level"):  # Dinic: (level BFS, -)
            return {n: (solver.level.get(n), None) for n in graph.nodes}
        return {}

    original = solver.log_step

    def recording_log_step(event_type: str, state_mutations: Dict[str, Any]) -> None:
        original(event_type, state_mutations)
        if rec["frames"] is None:
            return
        mutations = dict(solver.delta_logs[-1]["mutations"])
        mutations.pop("levels", None)  # level per node dibawa lewat perubahan node
        # Event: graf berubah dan semua algoritma menghitung ulang dari nol
        flows = [0.0] * len(pairs) if event_type == "DYNAMIC_EVENT_APPLIED" else edge_flows()
        changed = [[i, f] for i, (f, old) in enumerate(zip(flows, rec["flows"])) if abs(f - old) > 1e-9]
        rec["flows"] = flows
        nodes_now = node_state()
        node_changes = [[n, a, b] for n, (a, b) in nodes_now.items() if rec["nodes"].get(n) != (a, b)]
        rec["nodes"] = nodes_now
        rec["frames"].append({"k": event_type, "m": mutations, "f": changed, "n": node_changes})

    solver.log_step = recording_log_step

    stages = []
    for label, call in _stage_calls(plan, solver):
        rec.update(frames=[], flows=[0.0] * len(pairs), nodes={})
        _, flow = call()
        stages.append({"label": label, "flow": float(flow), "frames": rec["frames"]})
        rec["frames"] = None
    return stages


def time_algorithm(yaml_path: Path, algo: str, plan: Dict[str, Any], repeats: int) -> List[float]:
    """Median waktu eksekusi (ms) per tahap, tanpa perekaman frame."""
    runs: List[List[float]] = []
    for _ in range(max(1, repeats)):
        solver = _build_solver(yaml_path, algo)
        row = []
        for _, call in _stage_calls(plan, solver):
            t0 = time.perf_counter()
            call()
            row.append((time.perf_counter() - t0) * 1000.0)
        runs.append(row)
    return [statistics.median(r[i] for r in runs) for i in range(len(runs[0]))]


def export_case(yaml_path: Path, repeats: int) -> Dict[str, Any]:
    loader = ScenarioLoader(yaml_path)
    raw = loader.data
    topo = raw.get("topology", raw)
    plan = loader.get_execution_plan()
    meta = loader.get_metadata()
    s, t = plan["start_node"], plan["goal_node"]

    nodes = [{"id": n["id"], "label": n.get("label", ""), "pos": n.get("pos", [0, 0])} for n in topo["nodes"]]
    edges = [{"u": e["from"], "v": e["to"], "cap": float(e["weight"]),
              "t": e.get("t_actual"), "road": e.get("road_name", "")} for e in topo["edges"]]
    events = [{"id": ev.get("event_id", ev.get("step", i)),
               "name": ev.get("name") or ev.get("description", ""),
               "desc": ev.get("description", ""),
               "edge": list(ev["target_edge"]), "cap": float(_event_cap(ev)),
               "t_new": ev.get("t_actual_new")} for i, ev in enumerate(plan.get("events", []), 1)]

    # Kondisi graf tiap tahap (kapasitas & waktu tempuh kumulatif) + best path acuan (Python)
    cap_now = {(e["u"], e["v"]): e["cap"] for e in edges}
    time_now = {(e["u"], e["v"]): e["t"] for e in edges}
    stage_meta = []
    for i in range(len(events) + 1):
        if i > 0:
            ev = events[i - 1]
            key = tuple(ev["edge"])
            cap_now[key] = ev["cap"]
            if ev["t_new"] is not None:
                time_now[key] = float(ev["t_new"])
        g = nx.DiGraph()
        g.add_nodes_from(n["id"] for n in nodes)
        for (u, v), c in cap_now.items():
            attrs = {"weight": c}
            if time_now[(u, v)] is not None:
                attrs["t_actual"] = time_now[(u, v)]
            g.add_edge(u, v, **attrs)
        res = find_best_path(g, s, t, alpha=0.8)
        stage_meta.append({
            "caps": [cap_now[(e["u"], e["v"])] for e in edges],
            "times": [time_now[(e["u"], e["v"])] for e in edges],
            "oracle": _oracle(g, s, t),
            "py_best_08": res.best.path if res else None,
        })

    stages = [dict(m, label="Awal" if i == 0 else f"Event {events[i - 1]['id']}", eventIdx=None if i == 0 else i - 1,
                   algos={}) for i, m in enumerate(stage_meta)]
    for algo in ALGORITHMS:
        traced = trace_algorithm(yaml_path, algo, edges, plan)
        medians = time_algorithm(yaml_path, algo, plan, repeats)
        for i, tr in enumerate(traced):
            counts = Counter(f["k"] for f in tr["frames"])
            stages[i]["algos"][algo] = {"flow": tr["flow"], "ms": round(medians[i], 4),
                                        "counts": dict(counts), "frames": tr["frames"]}
    return {
        "id": meta.get("case_id", yaml_path.stem),
        "title": meta.get("title", yaml_path.stem),
        "description": raw.get("description", ""),
        "meta": {k: v for k, v in meta.items() if k not in ("case_id", "title", "description")},
        "source": s, "sink": t, "nodes": nodes, "edges": edges, "events": events, "stages": stages,
    }


STANDALONE_HEAD = (
    '<!doctype html>\n<html lang="id">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
)


def build_html(cases: List[Dict[str, Any]], template_path: Path = TEMPLATE, standalone: bool = True) -> str:
    payload = {"algorithms": ALGORITHMS, "names": NAMES, "cases": cases}
    data = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    html = template_path.read_text(encoding="utf-8")
    marker = "/*__DATA__*/null"
    if marker not in html:
        raise ValueError(f"Penanda {marker!r} tidak ada di {template_path}")
    html = html.replace(marker, data, 1)
    return STANDALONE_HEAD + html if standalone else html


def main(argv: Optional[List[str]] = None) -> None:
    ap = argparse.ArgumentParser(description="Ekspor simulasi Max-Flow ke HTML mandiri.")
    ap.add_argument("scenarios", nargs="*", help="File YAML skenario (default: case_25).")
    ap.add_argument("-o", "--output", default=str(DEFAULT_OUT))
    ap.add_argument("-n", "--repeats", type=int, default=20, help="Ulangan untuk median waktu.")
    ap.add_argument("--fragment", action="store_true",
                    help="Tanpa doctype/head (untuk ditempel ke halaman lain).")
    args = ap.parse_args(argv)

    paths = [Path(p) for p in args.scenarios] or [DEFAULT_CASE]
    cases = [export_case(p, args.repeats) for p in paths]
    out = Path(args.output)
    out.write_text(build_html(cases, standalone=not args.fragment), encoding="utf-8")
    print(f"[SUCCESS] UI web ditulis ke: {out} ({out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()