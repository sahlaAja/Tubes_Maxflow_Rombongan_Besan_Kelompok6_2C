
from collections import deque
import time
from typing import Any, Dict, List, Tuple

import networkx as nx

from core.base_algorithm import BaseGraphAlgorithm
from core.graph_model import SpatialGraphModel
from algorithms.maxflow.best_path import select_best_path



class Dinic(BaseGraphAlgorithm):
    """
    Algoritma Dinic untuk menyelesaikan masalah Maximum Flow.

    Tahapan utama:
    1. Membentuk Residual Graph.
    2. BFS untuk membentuk Level Graph.
    3. DFS untuk mencari Blocking Flow.
    4. Memperbarui kapasitas Residual Graph.
    5. Mengulangi proses sampai tidak ada jalur
       dari Source menuju Sink.
    """

    EPSILON = 1e-12

    def __init__(self, model: SpatialGraphModel):
        super().__init__(model)

        self.residual = nx.DiGraph()
        self.level: Dict[int, int] = {}
        self.ptr: Dict[int, int] = {}
        self.best_path_result = None
        self.compute_best_path = True

        self.bfs_count = 0
        self.dfs_count = 0
        self.augmenting_path_count = 0

    # =====================================================
    # 1. MEMBENTUK RESIDUAL GRAPH
    # =====================================================

    def _build_residual_graph(self, source_graph: nx.DiGraph):
        """
        Membentuk residual graph berdasarkan kapasitas
        setiap edge pada graf asli.
        """

        self.residual.clear()

        self.residual.add_nodes_from(
            source_graph.nodes(data=True)
        )

        for u, v, data in source_graph.edges(data=True):

            capacity = float(
                data.get("capacity", data.get("weight", 1.0))
            )

            if capacity < 0:
                raise ValueError(
                    f"Kapasitas edge {u} -> {v} tidak boleh negatif."
                )

            if self.residual.has_edge(u, v):
                self.residual[u][v]["capacity"] += capacity
            else:
                self.residual.add_edge(
                    u, v, capacity=capacity
                )

            if not self.residual.has_edge(v, u):
                self.residual.add_edge(
                    v, u, capacity=0.0
                )

    # =====================================================
    # 2. BFS - MEMBENTUK LEVEL GRAPH
    # =====================================================

    def _build_level_graph(self, source: int, sink: int) -> bool:
        """
        BFS menentukan level setiap vertex yang dapat
        dijangkau melalui edge dengan residual capacity positif.
        """

        self.level = {
            node: -1 for node in self.residual.nodes
        }

        self.level[source] = 0

        queue = deque([source])

        while queue:

            u = queue.popleft()

            for v in self.residual.successors(u):

                residual_capacity = self.residual[u][v].get(
                    "capacity", 0.0
                )

                if (
                    residual_capacity > self.EPSILON
                    and self.level[v] == -1
                ):

                    self.level[v] = self.level[u] + 1
                    queue.append(v)

        self.bfs_count += 1

        reachable = self.level.get(sink, -1) != -1

        self.log_step(
            event_type="LEVEL_GRAPH_BUILT",
            state_mutations={
                "bfs_iteration": self.bfs_count,
                "source": source,
                "sink": sink,
                "levels": {
                    str(node): level
                    for node, level in self.level.items()
                },
                "sink_reachable": reachable,
            },
        )

        return reachable

    # =====================================================
    # 3. DFS - MENCARI BLOCKING FLOW
    # =====================================================

    def _send_flow(
        self,
        u: int,
        sink: int,
        flow: float
    ) -> float:

        """
        DFS mengirimkan flow melalui edge yang mengikuti
        urutan level pada Level Graph.
        """

        if u == sink:
            return flow

        neighbors = list(
            self.residual.successors(u)
        )

        while self.ptr[u] < len(neighbors):

            v = neighbors[self.ptr[u]]

            residual_capacity = self.residual[u][v].get(
                "capacity", 0.0
            )

            if (
                residual_capacity > self.EPSILON
                and self.level.get(v, -1)
                == self.level.get(u, -1) + 1
            ):

                pushed = self._send_flow(
                    v,
                    sink,
                    min(flow, residual_capacity)
                )

                if pushed > self.EPSILON:

                    self.residual[u][v]["capacity"] -= pushed

                    self.residual[v][u]["capacity"] += pushed

                    return pushed

            self.ptr[u] += 1

        return 0.0

    # =====================================================
    # 4. MENCARI JALUR ALIRAN UNTUK OUTPUT
    # =====================================================

    def _find_last_path(
        self,
        source: int,
        sink: int
    ) -> List[int]:

        """
        Mengambil jalur yang memiliki aliran positif.
        Digunakan untuk memenuhi format output program
        SimulationRunner.
        """

        parent: Dict[int, int] = {}

        visited = {source}
        queue = deque([source])

        while queue:

            u = queue.popleft()

            if u == sink:
                break

            for v in self.residual.successors(u):

                reverse_capacity = self.residual[v][u].get(
                    "capacity", 0.0
                )

                if (
                    v not in visited
                    and reverse_capacity > self.EPSILON
                ):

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

        path.reverse()

        return path

    # =====================================================
    # 5. ALGORITMA UTAMA DINIC
    # =====================================================

    def run(
        self,
        source_node: int,
        sink_node: int
    ) -> Tuple[List[int], float]:

        t_start = time.perf_counter()

        source_graph = getattr(
            self, "graph", self.model.nx_graph
        )

        if source_node not in source_graph:
            raise ValueError(
                f"Source node {source_node} tidak ditemukan."
            )

        if sink_node not in source_graph:
            raise ValueError(
                f"Sink node {sink_node} tidak ditemukan."
            )

        if source_node == sink_node:
            raise ValueError(
                "Source dan sink tidak boleh sama."
            )

        self._build_residual_graph(source_graph)

        self.level = {}
        self.ptr = {}

        self.bfs_count = 0
        self.dfs_count = 0
        self.augmenting_path_count = 0

        max_flow = 0.0
        last_path: List[int] = []

        self.log_step(
            event_type="INITIALIZATION",
            state_mutations={
                "algorithm": "Dinic",
                "source": source_node,
                "sink": sink_node,
                "vertex_count": source_graph.number_of_nodes(),
                "edge_count": source_graph.number_of_edges(),
                "max_flow": 0.0,
            },
        )

        while self._build_level_graph(
            source_node, sink_node
        ):

            self.ptr = {
                node: 0 for node in self.residual.nodes
            }

            blocking_flow = 0.0

            while True:

                self.dfs_count += 1

                pushed = self._send_flow(
                    source_node,
                    sink_node,
                    float("inf")
                )

                if pushed <= self.EPSILON:
                    break

                max_flow += pushed
                blocking_flow += pushed

                self.augmenting_path_count += 1

                last_path = self._find_last_path(
                    source_node,
                    sink_node
                )

                self.log_step(
                    event_type="FLOW_PUSHED",
                    state_mutations={
                        "push_number": self.augmenting_path_count,
                        "flow_added": pushed,
                        "blocking_flow": blocking_flow,
                        "current_max_flow": max_flow,
                        "dfs_calls": self.dfs_count,
                    },
                )

            self.log_step(
                event_type="BLOCKING_FLOW_COMPLETED",
                state_mutations={
                    "bfs_iteration": self.bfs_count,
                    "blocking_flow": blocking_flow,
                    "current_max_flow": max_flow,
                },
            )

        elapsed_ms = (
            time.perf_counter() - t_start
        ) * 1000.0

        if abs(max_flow - round(max_flow)) <= self.EPSILON:
            max_flow = int(round(max_flow))

        self.log_step(
            event_type="COMPLETED",
            state_mutations={
                "algorithm": "Dinic",
                "source": source_node,
                "sink": sink_node,
                "max_flow": max_flow,
                "bfs_iterations": self.bfs_count,
                "dfs_calls": self.dfs_count,
                "augmenting_pushes": self.augmenting_path_count,
                "execution_time_ms": round(elapsed_ms, 4),
            },
        )

        return select_best_path(self, source_node, sink_node, last_path, max_flow)

    # =====================================================
    # 6. PENANGANAN PERUBAHAN GRAF DINAMIS
    # =====================================================

    def handle_dynamic_event(
        self,
        event_data: Dict[str, Any]
    ) -> Tuple[List[int], float]:

        """
        Memperbarui kapasitas edge akibat gangguan jalan,
        kemudian menghitung ulang maximum flow.
        """

        source_graph = getattr(
            self, "graph", self.model.nx_graph
        )

        edge = (
            event_data.get("edge")
            or event_data.get("target_edge")
        )

        new_weight = event_data.get("new_weight")

        start_node = event_data.get(
            "start", event_data.get("source")
        )

        goal_node = event_data.get(
            "goal", event_data.get("sink")
        )

        if not edge or len(edge) != 2:
            raise ValueError(
                "event_data harus memiliki edge berisi [u, v]."
            )

        if new_weight is None:
            raise ValueError(
                "event_data harus memiliki new_weight."
            )

        u, v = int(edge[0]), int(edge[1])

        new_capacity = float(new_weight)

        if new_capacity < 0:
            raise ValueError(
                "Kapasitas baru tidak boleh negatif."
            )

        if not source_graph.has_edge(u, v):
            raise KeyError(
                f"Edge ({u}, {v}) tidak ditemukan dalam graf."
            )

        old_capacity = float(
            source_graph[u][v].get(
                "capacity",
                source_graph[u][v].get("weight", 1.0)
            )
        )

        source_graph[u][v]["weight"] = new_capacity
        source_graph[u][v]["capacity"] = new_capacity

        self.log_step(
            event_type="DYNAMIC_EVENT_APPLIED",
            state_mutations={
                "edge": [u, v],
                "old_capacity": old_capacity,
                "new_capacity": new_capacity,
            },
        )

        if start_node is None or goal_node is None:
            return [], 0.0

        return self.run(
            int(start_node),
            int(goal_node)
        )
