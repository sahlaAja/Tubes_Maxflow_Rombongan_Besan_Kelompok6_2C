"""Bandingkan Ford-Fulkerson, Dinic, dan Push-Relabel pada satu skenario Max-Flow.

Satu tabel berisi: Max-Flow tiap tahap (awal + tiap event), pembanding NetworkX
(oracle), waktu eksekusi (median dari beberapa ulangan), dan jumlah kerja internal.

Contoh:
    python -m scripts.run_compare_maxflow
    python -m scripts.run_compare_maxflow cases/scenarios/case_25_rombongan_besan.yaml -n 50
    python -m scripts.run_compare_maxflow --close 8,9          # tambah event what-if: tutup edge 8->9
    python -m scripts.run_compare_maxflow --md output/compare_case_25.md
"""
import argparse
import statistics
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx

from algorithms.maxflow.best_path import edge_capacity
from algorithms.registry import AlgorithmRegistry
from cases.scenario_loader import ScenarioLoader
from config.settings import CASES_DIR

DEFAULT_CASE = CASES_DIR / "case_25_rombongan_besan.yaml"
ALGORITHMS = ["ford_fulkerson", "dinic", "push_relabel"]
NAMES = {"ford_fulkerson": "FordFulkerson", "dinic": "Dinic", "push_relabel": "PushRelabel"}


def oracle_max_flow(graph: nx.DiGraph, source: int, sink: int) -> float:
    """Max-flow referensi dari NetworkX pada kapasitas graf saat ini."""
    ref = nx.DiGraph()
    ref.add_nodes_from(graph.nodes)
    for u, v, data in graph.edges(data=True):
        ref.add_edge(u, v, capacity=edge_capacity(data))
    return float(nx.maximum_flow_value(ref, source, sink))


def work_text(algo: str, c: Counter) -> str:
    """Unit kerja berbeda tiap algoritma, jadi tidak dijumlahkan menjadi satu angka."""
    if algo == "ford_fulkerson":
        return f"{c['AUGMENTING_PATH_FOUND']} jalur augmentasi"
    if algo == "dinic":
        return f"{c['LEVEL_GRAPH_BUILT']} fase BFS"
    return f"{c['PUSH']} push + {c['RELABEL']} relabel"


def run_once(yaml_path: Path, algo: str, extra_closures: List[Tuple[int, int]]) -> List[Dict[str, Any]]:
    loader = ScenarioLoader(Path(yaml_path))
    model = loader.build_graph_model()
    plan = loader.get_execution_plan()
    s, t = plan["start_node"], plan["goal_node"]

    solver = AlgorithmRegistry.create(algo, model)
    solver.compute_best_path = False  # jangan ikut mengukur Best Path

    events = [(f"Event {i}", tuple(ev["target_edge"]), ev["new_weight"])
              for i, ev in enumerate(plan.get("events", []), 1)]
    events += [(f"What-if tutup {u}->{v}", (u, v), 0) for u, v in extra_closures]

    stages: List[Dict[str, Any]] = []

    def measure(label: str, call) -> None:
        n0 = len(solver.delta_logs)
        t0 = time.perf_counter()
        _, flow = call()
        ms = (time.perf_counter() - t0) * 1000.0
        counts = Counter(entry["event_type"] for entry in solver.delta_logs[n0:])
        stages.append({
            "label": label,
            "flow": float(flow),
            "oracle": oracle_max_flow(solver.graph, s, t),
            "ms": ms,
            "counts": counts,
        })

    measure("Awal", lambda: solver.run(s, t))
    for label, edge, new_w in events:
        measure(label, lambda e=edge, w=new_w: solver.handle_dynamic_event(
            {"edge": e, "new_weight": w, "start": s, "goal": t}))
    return stages


def collect(yaml_path: Path, repeats: int = 30,
            extra_closures: Optional[List[Tuple[int, int]]] = None) -> Dict[str, List[Dict[str, Any]]]:
    """Kembalikan {algo: [stage, ...]} dengan waktu = median dari `repeats` ulangan."""
    extra_closures = extra_closures or []
    result: Dict[str, List[Dict[str, Any]]] = {}
    for algo in ALGORITHMS:
        runs = [run_once(yaml_path, algo, extra_closures) for _ in range(max(1, repeats))]
        stages = runs[-1]  # flow/oracle/counts deterministik; hanya waktu yang diambil median
        for idx, stage in enumerate(stages):
            stage["ms"] = statistics.median(r[idx]["ms"] for r in runs)
        result[algo] = stages
    return result


def status(stage: Dict[str, Any]) -> str:
    if stage["flow"] != stage["oracle"]:
        return "BEDA!"
    return "INFEASIBLE" if stage["flow"] == 0 else "OK"


def build_rows(data: Dict[str, List[Dict[str, Any]]]) -> List[List[str]]:
    rows = []
    n_stages = len(next(iter(data.values())))
    for i in range(n_stages):
        for algo in ALGORITHMS:
            st = data[algo][i]
            rows.append([
                st["label"], NAMES[algo], f"{st['flow']:g}", f"{st['oracle']:g}",
                f"{st['ms']:.3f}", work_text(algo, st["counts"]), status(st),
            ])
    for algo in ALGORITHMS:
        total = sum(st["ms"] for st in data[algo])
        rows.append(["TOTAL", NAMES[algo], "", "", f"{total:.3f}", "", ""])
    return rows


HEADER = ["Tahap", "Algoritma", "Max-Flow", "NetworkX", "Waktu (ms)", "Kerja internal", "Cek"]


def render_console(rows: List[List[str]]) -> str:
    widths = [max(len(str(r[i])) for r in [HEADER] + rows) for i in range(len(HEADER))]
    line = "-" * (sum(widths) + 3 * (len(widths) - 1))
    fmt = lambda r: " | ".join(str(c).ljust(w) for c, w in zip(r, widths))
    return "\n".join([line, fmt(HEADER), line] + [fmt(r) for r in rows] + [line])


def render_markdown(rows: List[List[str]]) -> str:
    out = ["| " + " | ".join(HEADER) + " |", "|" + "|".join("---" for _ in HEADER) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


def recompute_note(data: Dict[str, List[Dict[str, Any]]]) -> str:
    full = all(st["counts"]["INITIALIZATION"] == 1 for stages in data.values() for st in stages[1:])
    if full:
        return ("Catatan: setiap event memicu INITIALIZATION ulang pada ketiga algoritma, "
                "artinya semuanya menghitung ulang dari nol (bukan inkremental).")
    return "Catatan: sebagian algoritma tidak melakukan INITIALIZATION ulang pada event (cek trace)."


def parse_close(value: str) -> Tuple[int, int]:
    u, v = value.split(",")
    return int(u), int(v)


def main(argv: Optional[List[str]] = None) -> None:
    ap = argparse.ArgumentParser(description="Bandingkan 3 algoritma Max-Flow dalam satu tabel.")
    ap.add_argument("scenario", nargs="?", default=str(DEFAULT_CASE))
    ap.add_argument("-n", "--repeats", type=int, default=30, help="jumlah ulangan untuk median waktu")
    ap.add_argument("--close", action="append", type=parse_close, default=[],
                    metavar="U,V", help="tambah event what-if: tutup total edge U->V (boleh diulang)")
    ap.add_argument("--md", default=None, help="simpan tabel sebagai Markdown ke path ini")
    args = ap.parse_args(argv)

    path = Path(args.scenario)
    data = collect(path, repeats=args.repeats, extra_closures=args.close)
    rows = build_rows(data)

    print(f"Skenario : {path.name} | ulangan waktu: {args.repeats} (median)")
    print(render_console(rows))
    print(recompute_note(data))

    if args.md:
        target = Path(args.md)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            f"# Perbandingan Max-Flow: {path.stem}\n\n{render_markdown(rows)}\n\n{recompute_note(data)}\n",
            encoding="utf-8",
        )
        print(f"Tabel Markdown disimpan ke {target}")


if __name__ == "__main__":
    main()