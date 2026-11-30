from collections import deque
import time
from typing import Any, Dict, List, Tuple

import networkx as nx

from core.base_algorithm import BaseGraphAlgorithm
from core.graph_model import SpatialGraphModel
from algorithms.maxflow.best_path import find_best_path
from algorithms.maxflow.best_path import select_best_path


class FordFulkerson(BaseGraphAlgorithm):
    """Algoritma Dasar Maximum Flow (Edmonds-Karp / BFS Variant)."""

    def __init__(self, model: SpatialGraphModel):
        super().__init__(model)
        self.residual = nx.DiGraph()
        self.best_path_result = None
        self.compute_best_path  = True

    def _bfs(self, source: int, sink: int, parent: Dict[int, int]) -> bool:
        parent.clear()
        visited = {source}
        queue = deque([source])

        while queue:
            u = queue.popleft()
            for v in self.residual.neighbors(u):
                capacity = self.residual[u][v].get("capacity", 0.0)
                if v not in visited and capacity > 0:
                    queue.append(v)
                    visited.add(v)
                    parent[v] = u
                    if v == sink:
                        return True
        return False

    def run(self, source_node: int, sink_node: int) -> Tuple[List[int], float]:
        t_start = time.perf_counter()
        source_graph = getattr(self, "graph", self.model.nx_graph)

        # Inisialisasi Residual Graph
        self.residual.clear()
        self.residual.add_nodes_from(source_graph.nodes(data=True))

        for u, v, data in source_graph.edges(data=True):
            cap = float(data.get("capacity", data.get("weight", 1.0)))
            if self.residual.has_edge(u, v):
                self.residual[u][v]["capacity"] += cap
            else:
                self.residual.add_edge(u, v, capacity=cap)
            if not self.residual.has_edge(v, u):
                self.residual.add_edge(v, u, capacity=0.0)

        max_flow = 0.0
        step_count = 0
        last_path: List[int] = []
        parent: Dict[int, int] = {}

        self.log_step(
            event_type="INITIALIZATION",
            state_mutations={"source": source_node, "sink": sink_node, "max_flow": 0.0},
        )

        while self._bfs(source_node, sink_node, parent):
            path_flow = float("inf")
            s = sink_node

            # Cari bottleneck capacity sepanjang augmenting path
            while s != source_node:
                u = parent[s]
                path_flow = min(path_flow, self.residual[u][s]["capacity"])
                s = u

            # Rekonstruksi jalur
            s = sink_node
            path: List[int] = []
            while s != source_node:
                path.append(s)
                s = parent[s]
            path.append(source_node)
            path.reverse()
            last_path = path

            # Update kapasitas residual
            v = sink_node
            while v != source_node:
                u = parent[v]
                self.residual[u][v]["capacity"] -= path_flow
                self.residual[v][u]["capacity"] += path_flow
                v = u

            max_flow += path_flow
            step_count += 1

            self.log_step(
                event_type="AUGMENTING_PATH_FOUND",
                state_mutations={
                    "step": step_count,
                    "path": path,
                    "flow_added": path_flow,
                    "current_max_flow": max_flow,
                },
            )

        elapsed_ms = (time.perf_counter() - t_start) * 1000.0
        self.log_step(
            event_type="COMPLETED",
            state_mutations={
                "source": source_node,
                "sink": sink_node,
                "max_flow": max_flow,
                "augmenting_paths_count": step_count,
                "execution_time_ms": round(elapsed_ms, 4),
            },
        )

        return select_best_path(self, source_node, sink_node, last_path, max_flow)

    def handle_dynamic_event(self, event_data: Dict[str, Any]) -> Tuple[List[int], float]:
        """Menangani perubahan bobot/kapasitas edge dan menghitung ulang max-flow."""
        source_graph = getattr(self, "graph", self.model.nx_graph)
        edge = event_data.get("edge") or event_data.get("target_edge")
        new_weight = event_data.get("new_weight")
        start_node = event_data.get("start", event_data.get("source"))
        goal_node = event_data.get("goal", event_data.get("sink"))

        old_cap: Optional[float] = None
        new_cap: Optional[float] = None
        u: Optional[int] = None
        v: Optional[int] = None

        if edge and len(edge) == 2 and new_weight is not None:
            u, v = int(edge[0]), int(edge[1])
            new_cap = float(new_weight)

            if hasattr(self.model, "update_edge_weight"):
                old_cap = self.model.update_edge_weight(u, v, new_cap)
            elif source_graph.has_edge(u, v):
                old_cap = float(
                    source_graph[u][v].get("weight", source_graph[u][v].get("capacity", 1.0))
                )
                source_graph[u][v]["weight"] = new_cap
                source_graph[u][v]["capacity"] = new_cap

            if hasattr(self, "residual") and self.residual.has_edge(u, v):
                self.residual[u][v]["capacity"] = new_cap

        self.log_step(
            event_type="DYNAMIC_EVENT_APPLIED",
            state_mutations={
                "edge": [u, v] if u is not None and v is not None else None,
                "old_capacity": old_cap,
                "new_capacity": new_cap,
            },
        )

        if start_node is not None and goal_node is not None:
            return self.run(int(start_node), int(goal_node))

        return [], 0.0