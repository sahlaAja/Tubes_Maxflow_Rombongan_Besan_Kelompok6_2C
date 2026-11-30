
import time
from collections import deque
from typing import Any, Dict, List, Tuple

import networkx as nx

from core.base_algorithm import BaseGraphAlgorithm
from core.graph_model import SpatialGraphModel
from algorithms.maxflow.best_path import select_best_path


class PushRelabel(BaseGraphAlgorithm):
    """Algoritma Push-Relabel untuk Maximum Flow."""

    EPSILON = 1e-12

    def __init__(self, model: SpatialGraphModel):
        super().__init__(model)
        self.residual = nx.DiGraph()
        self.height = {}
        self.excess = {}
        self.push_count = 0
        self.relabel_count = 0
        self.best_path_result = None
        self.compute_best_path = True

    def _build_residual_graph(self, graph):
        self.residual.clear()
        self.residual.add_nodes_from(graph.nodes(data=True))

        for u, v, data in graph.edges(data=True):
            capacity = float(
                data.get("capacity", data.get("weight", 1.0))
            )

            if capacity < 0:
                raise ValueError("Kapasitas tidak boleh negatif.")

            if self.residual.has_edge(u, v):
                self.residual[u][v]["capacity"] += capacity
            else:
                self.residual.add_edge(u, v, capacity=capacity)

            if not self.residual.has_edge(v, u):
                self.residual.add_edge(v, u, capacity=0.0)

    def _push(self, u, v):
        amount = min(
            self.excess[u],
            self.residual[u][v]["capacity"]
        )

        self.residual[u][v]["capacity"] -= amount
        self.residual[v][u]["capacity"] += amount

        self.excess[u] -= amount
        self.excess[v] += amount

        self.push_count += 1

        self.log_step(
            event_type="PUSH",
            state_mutations={
                "from": u,
                "to": v,
                "flow": amount,
                "excess_from": self.excess[u],
                "excess_to": self.excess[v],
                "height_from": self.height[u],
                "height_to": self.height[v],
            },
        )

    def _relabel(self, u):
        valid_heights = [
            self.height[v]
            for v in self.residual.successors(u)
            if self.residual[u][v]["capacity"] > self.EPSILON
        ]

        if not valid_heights:
            raise RuntimeError(
                f"Vertex {u} memiliki excess tetapi tidak memiliki "
                "edge residual untuk relabel."
            )

        old_height = self.height[u]
        self.height[u] = min(valid_heights) + 1

        self.relabel_count += 1

        self.log_step(
            event_type="RELABEL",
            state_mutations={
                "vertex": u,
                "old_height": old_height,
                "new_height": self.height[u],
            },
        )

    def _find_last_path(self, source, sink):
        parent = {}
        visited = {source}
        queue = deque([source])

        while queue:
            u = queue.popleft()

            if u == sink:
                break

            for v in self.residual.successors(u):
                flow = self.residual[v][u]["capacity"]

                if v not in visited and flow > self.EPSILON:
                    visited.add(v)
                    parent[v] = u
                    queue.append(v)

        if sink not in visited:
            return []

        path = [sink]
        current = sink

        while current != source:
            current = parent[current]
            path.append(current)

        return list(reversed(path))

    def run(self, source_node: int, sink_node: int) -> Tuple[List[int], float]:
        start_time = time.perf_counter()
        graph = self.model.nx_graph

        if source_node not in graph or sink_node not in graph:
            raise ValueError("Source atau sink tidak ditemukan.")

        if source_node == sink_node:
            raise ValueError("Source dan sink tidak boleh sama.")

        self._build_residual_graph(graph)

        nodes = list(self.residual.nodes)

        self.height = {u: 0 for u in nodes}
        self.excess = {u: 0.0 for u in nodes}

        self.push_count = 0
        self.relabel_count = 0

        self.height[source_node] = len(nodes)

        self.log_step(
            event_type="INITIALIZATION",
            state_mutations={
                "algorithm": "PushRelabel",
                "source": source_node,
                "sink": sink_node,
                "vertex_count": len(nodes),
                "edge_count": graph.number_of_edges(),
            },
        )

        # Inisialisasi preflow: saturasi seluruh edge keluar source.
        for v in list(self.residual.successors(source_node)):
            capacity = self.residual[source_node][v]["capacity"]

            if capacity <= self.EPSILON:
                continue

            self.residual[source_node][v]["capacity"] = 0.0
            self.residual[v][source_node]["capacity"] += capacity

            self.excess[source_node] -= capacity
            self.excess[v] += capacity

            self.log_step(
                event_type="INITIAL_PREFLOW",
                state_mutations={
                    "from": source_node,
                    "to": v,
                    "flow": capacity,
                    "excess": self.excess[v],
                },
            )

        active = deque(
            u for u in nodes
            if u != source_node
            and u != sink_node
            and self.excess[u] > self.EPSILON
        )

        in_queue = set(active)

        # Proses discharge sampai tidak ada active vertex.
        while active:
            u = active.popleft()
            in_queue.discard(u)

            while self.excess[u] > self.EPSILON:
                pushed = False

                for v in list(self.residual.successors(u)):
                    capacity = self.residual[u][v]["capacity"]

                    if (
                        capacity > self.EPSILON
                        and self.height[u] == self.height[v] + 1
                    ):
                        old_excess = self.excess[v]

                        self._push(u, v)
                        pushed = True

                        if (
                            v != source_node
                            and v != sink_node
                            and old_excess <= self.EPSILON
                            and self.excess[v] > self.EPSILON
                            and v not in in_queue
                        ):
                            active.append(v)
                            in_queue.add(v)

                        if self.excess[u] <= self.EPSILON:
                            break

                if not pushed and self.excess[u] > self.EPSILON:
                    self._relabel(u)

            if (
                u != source_node
                and u != sink_node
                and self.excess[u] > self.EPSILON
                and u not in in_queue
            ):
                active.append(u)
                in_queue.add(u)

        max_flow = self.excess[sink_node]
        last_path = self._find_last_path(source_node, sink_node)

        elapsed_ms = (time.perf_counter() - start_time) * 1000

        if abs(max_flow - round(max_flow)) <= self.EPSILON:
            max_flow = int(round(max_flow))

        self.log_step(
            event_type="COMPLETED",
            state_mutations={
                "algorithm": "PushRelabel",
                "source": source_node,
                "sink": sink_node,
                "max_flow": max_flow,
                "push_count": self.push_count,
                "relabel_count": self.relabel_count,
                "execution_time_ms": round(elapsed_ms, 4),
            },
        )

        return select_best_path(self, source_node, sink_node, last_path, max_flow)

    def handle_dynamic_event(self, event_data: Dict[str, Any]):
        edge = event_data.get("edge") or event_data.get("target_edge")
        new_weight = event_data.get("new_weight")

        if not edge or len(edge) != 2 or new_weight is None:
            raise ValueError("Data perubahan edge tidak lengkap.")

        u, v = map(int, edge)
        new_capacity = float(new_weight)

        if new_capacity < 0:
            raise ValueError("Kapasitas tidak boleh negatif.")

        if not self.model.nx_graph.has_edge(u, v):
            raise KeyError(f"Edge ({u}, {v}) tidak ditemukan.")

        old_capacity = self.model.nx_graph[u][v].get(
            "weight", self.model.nx_graph[u][v].get("capacity", 1.0)
        )

        self.model.nx_graph[u][v]["weight"] = new_capacity

        self.log_step(
            event_type="DYNAMIC_EVENT_APPLIED",
            state_mutations={
                "edge": [u, v],
                "old_capacity": old_capacity,
                "new_capacity": new_capacity,
            },
        )

        return self.run(
            int(event_data["start"]),
            int(event_data["goal"])
        )