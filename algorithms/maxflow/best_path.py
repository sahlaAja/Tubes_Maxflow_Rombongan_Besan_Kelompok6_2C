import heapq
from dataclasses import dataclass
from itertools import islice
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx

DEFAULT_ALPHA = 0.8
DEFAULT_TIME_ATTR = "t_actual"


@dataclass
class PathInfo:
    path: List[int]
    bottleneck: float
    bottleneck_edge: Tuple[int, int]
    travel_time: Optional[float]  # None jika data waktu tempuh tidak lengkap
    hops: int


@dataclass
class BestPathResult:
    best: PathInfo
    widest_value: float  # W*
    threshold: float  # alpha * W*
    alpha: float
    criterion: str  # "travel_time" atau "hops"


def edge_capacity(data: Dict[str, Any]) -> float:
    """Aturan baca kapasitas yang SAMA dengan FordFulkerson.run()."""
    return float(data.get("capacity", data.get("weight", 1.0)))


def widest_path_value(graph: nx.DiGraph, source: int, sink: int) -> float:
    """Bottleneck terbesar source -> sink (Dijkstra varian max-min). 0.0 jika tak terhubung."""
    best: Dict[int, float] = {source: float("inf")}
    done = set()
    heap = [(-float("inf"), source)]

    while heap:
        neg_b, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        b = -neg_b
        if u == sink:
            return b
        for v, data in graph[u].items():
            nb = min(b, edge_capacity(data))
            if nb > best.get(v, 0.0):
                best[v] = nb
                heapq.heappush(heap, (-nb, v))
    return 0.0


def describe_path(graph: nx.DiGraph, path: List[int], time_attr: str = DEFAULT_TIME_ATTR) -> PathInfo:
    edges = list(zip(path[:-1], path[1:]))
    caps = [edge_capacity(graph[u][v]) for u, v in edges]
    idx = caps.index(min(caps))
    times = [graph[u][v].get(time_attr) for u, v in edges]
    total_time = None if any(t is None for t in times) else float(sum(times))
    return PathInfo(
        path=list(path),
        bottleneck=min(caps),
        bottleneck_edge=edges[idx],
        travel_time=total_time,
        hops=len(edges),
    )


def find_best_path(
    graph: nx.DiGraph,
    source: int,
    sink: int,
    alpha: float = DEFAULT_ALPHA,
    time_attr: str = DEFAULT_TIME_ATTR,
) -> Optional[BestPathResult]:
    """Kembalikan BestPathResult, atau None jika sink tidak terjangkau (semua jalur tertutup)."""
    if not 0.0 <= alpha <= 1.0:
        raise ValueError("alpha harus di antara 0.0 dan 1.0")

    widest = widest_path_value(graph, source, sink)
    if widest <= 0:
        return None
    threshold = alpha * widest

    # Subgraf: hanya edge yang cukup lebar
    feasible = nx.DiGraph()
    for u, v, data in graph.edges(data=True):
        cap = edge_capacity(data)
        if cap > 0 and cap >= threshold:
            feasible.add_edge(u, v, time=data.get(time_attr))

    use_time = all(d["time"] is not None for _, _, d in feasible.edges(data=True))
    for _, _, d in feasible.edges(data=True):
        d["cost"] = d["time"] if use_time else 1.0

    path = nx.dijkstra_path(feasible, source, sink, weight="cost")
    return BestPathResult(
        best=describe_path(graph, path, time_attr),
        widest_value=widest,
        threshold=threshold,
        alpha=alpha,
        criterion="travel_time" if use_time else "hops",
    )


def rank_paths(
    graph: nx.DiGraph,
    source: int,
    sink: int,
    top_k: int = 5,
    time_attr: str = DEFAULT_TIME_ATTR,
    max_enumerate: int = 20000,
) -> List[PathInfo]:
    """Daftar jalur alternatif (urut bottleneck menurun, lalu waktu/hop menaik).

    Memakai enumerasi semua jalur sederhana, jadi hanya cocok untuk graf kecil (V ~ 20).
    Dipakai untuk tabel perbandingan/analisis, bukan untuk menentukan best path.
    """
    paths = islice(nx.all_simple_paths(graph, source, sink), max_enumerate)
    infos = [describe_path(graph, p, time_attr) for p in paths if min(
        edge_capacity(graph[u][v]) for u, v in zip(p[:-1], p[1:])) > 0]
    infos.sort(key=lambda i: (-i.bottleneck, i.travel_time if i.travel_time is not None else i.hops))
    return infos[:top_k]


def select_best_path(solver, source: int, sink: int, fallback_path: List[int], max_flow: float):
    """Dipanggil di AKHIR run() algoritma max-flow mana pun (FF, Dinic, Push-Relabel).

    Menghitung best path dari graf saat ini, mencatatnya ke trace (BEST_PATH_SELECTED),
    lalu mengembalikan (path, max_flow) untuk menggantikan `return last_path, max_flow`.
    Set `solver.compute_best_path = False` untuk mematikannya (mis. saat benchmark waktu).
    """
    solver.best_path_result = None
    if getattr(solver, "compute_best_path", True):
        solver.best_path_result = find_best_path(solver.graph, source, sink)

    result = solver.best_path_result
    if result is None:
        return fallback_path, max_flow

    best = result.best
    solver.log_step(
        event_type="BEST_PATH_SELECTED",
        state_mutations={
            "path": best.path,
            "bottleneck": best.bottleneck,
            "bottleneck_edge": list(best.bottleneck_edge),
            "travel_time": best.travel_time,
            "widest_value": result.widest_value,
            "alpha": result.alpha,
        },
    )
    return best.path, max_flow