import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import networkx as nx


class SimpleGraphVisualizer:

    def __init__(self, graph: nx.DiGraph):
        self.graph = graph
        raw_pos = nx.get_node_attributes(graph, "pos")
        if not raw_pos:
            raw_pos = nx.spring_layout(graph, seed=42)
        self.pos = {k: (float(v[0]), float(v[1])) for k, v in raw_pos.items()}

    def _normalize_highlighted_edges(self, highlighted_edge):
        if not highlighted_edge:
            return []
        if (
            isinstance(highlighted_edge, (tuple, list))
            and len(highlighted_edge) == 2
            and not isinstance(highlighted_edge[0], (tuple, list))
        ):
            return [tuple(highlighted_edge)]
        return [tuple(e) for e in highlighted_edge if e and len(e) == 2]

    def _extract_cost(self, title: str) -> str:
        if "(Cost:" in title and title.endswith(")"):
            return title.split("(Cost:", 1)[1][:-1].strip()
        return "-"

    def draw_snapshot(
        self, title: str, active_path=None, highlighted_edge=None
    ):
        """Menggambar snapshot graf dengan ukuran proporsional, node terurut, dan penjelasan jelas."""
        active_path = list(active_path) if active_path else []
        highlighted_edges = self._normalize_highlighted_edges(highlighted_edge)
        path_edges = (
            list(zip(active_path[:-1], active_path[1:]))
            if len(active_path) > 1
            else []
        )
        other_edges = [
            e
            for e in self.graph.edges()
            if e not in path_edges and e not in highlighted_edges
        ]

        fig = plt.figure(figsize=(13.5, 7.5), dpi=115)
        gs = fig.add_gridspec(1, 2, width_ratios=[2.2, 1.15], wspace=0.08)
        ax_graph = fig.add_subplot(gs[0])
        ax_info = fig.add_subplot(gs[1])
        ax_info.axis("off")

        node_size = 460

        # 1. Edge non-aktif
        nx.draw_networkx_edges(
            self.graph,
            self.pos,
            edgelist=other_edges,
            ax=ax_graph,
            edge_color="#B0BEC5",
            width=1.2,
            alpha=0.75,
            arrows=True,
            arrowsize=12,
            node_size=node_size,
            connectionstyle="arc3,rad=0.05",
        )

        # 2. Edge terdampak event / gangguan
        if highlighted_edges:
            nx.draw_networkx_edges(
                self.graph,
                self.pos,
                edgelist=highlighted_edges,
                ax=ax_graph,
                edge_color="#D32F2F",
                width=2.8,
                style="dashed",
                arrows=True,
                arrowsize=15,
                node_size=node_size,
                connectionstyle="arc3,rad=0.05",
            )

        # 3. Rute terpilih
        if path_edges:
            nx.draw_networkx_edges(
                self.graph,
                self.pos,
                edgelist=path_edges,
                ax=ax_graph,
                edge_color="#2E7D32",
                width=3.2,
                arrows=True,
                arrowsize=16,
                node_size=node_size,
                connectionstyle="arc3,rad=0.05",
            )

        # 4. Node & ID angka
        nodes = sorted(self.graph.nodes(), key=lambda x: int(x) if str(x).isdigit() else str(x))
        source_node = nodes[0] if nodes else None
        sink_node = nodes[-1] if nodes else None

        node_colors = []
        for n in nodes:
            if n == source_node:
                node_colors.append("#26A69A")
            elif n == sink_node:
                node_colors.append("#FFA726")
            elif n in active_path:
                node_colors.append("#81D4FA")
            else:
                node_colors.append("#ECEFF1")

        nx.draw_networkx_nodes(
            self.graph,
            self.pos,
            nodelist=nodes,
            ax=ax_graph,
            node_size=node_size,
            node_color=node_colors,
            edgecolors="#37474F",
            linewidths=1.4,
        )

        nx.draw_networkx_labels(
            self.graph,
            self.pos,
            labels={n: str(n) for n in nodes},
            ax=ax_graph,
            font_size=8.5,
            font_weight="bold",
            font_color="#111827",
        )

        # 5. Bobot / kapasitas edge
        edge_labels = {}
        for u, v, d in self.graph.edges(data=True):
            val = d.get("weight", d.get("capacity", ""))
            if isinstance(val, float):
                edge_labels[(u, v)] = f"{val:g}"
            else:
                edge_labels[(u, v)] = str(val)

        nx.draw_networkx_edge_labels(
            self.graph,
            self.pos,
            edge_labels=edge_labels,
            ax=ax_graph,
            font_size=7.5,
            font_color="#1F2937",
            label_pos=0.5,
            bbox=dict(
                boxstyle="round,pad=0.15",
                facecolor="white",
                edgecolor="#CBD5E1",
                alpha=0.92,
            ),
        )

        ax_graph.set_title(title, fontsize=11, fontweight="bold", pad=10)
        ax_graph.margins(0.08)
        ax_graph.axis("off")

        # 6. Panel kanan: Legenda, Penjelasan Jelas, dan Daftar Node Terurut
        legend_handles = [
            mpatches.Patch(color="#26A69A", label=f"Source (Awal): Node {source_node}"),
            mpatches.Patch(color="#FFA726", label=f"Sink (Tujuan): Node {sink_node}"),
            mpatches.Patch(color="#81D4FA", label="Node dilewati rute saat ini"),
            mpatches.Patch(color="#2E7D32", label="Jalur aktif / terpilih"),
            mpatches.Patch(color="#D32F2F", label="Ruas terdampak gangguan"),
            mpatches.Patch(color="#B0BEC5", label="Ruas lain / tidak aktif"),
        ]
        ax_info.legend(
            handles=legend_handles,
            loc="upper left",
            bbox_to_anchor=(0.0, 1.0),
            frameon=True,
            facecolor="#F8FAFC",
            edgecolor="#CBD5E1",
            fontsize=7.8,
            title="Legenda",
            title_fontsize=8.5,
        )

        cost_val = self._extract_cost(title)
        is_event = "event" in title.lower() or bool(highlighted_edges)
        penjelasan_lines = [
            "Penjelasan Kondisi:",
            f"• Status: {'Simulasi gangguan / perubahan kapasitas' if is_event else 'Kondisi awal / normal'}.",
            f"• Nilai Bottleneck / Cost: {cost_val} (batas kapasitas terkecil pada jalur aktif).",
            "• Garis hijau menunjukkan lintasan aliran yang sedang dievaluasi.",
        ]
        if active_path:
            penjelasan_lines.append(f"• Rute: {' -> '.join(map(str, active_path))}")

        ax_info.text(
            0.0,
            0.66,
            "\n".join(penjelasan_lines),
            transform=ax_info.transAxes,
            fontsize=7.6,
            va="top",
            wrap=True,
            bbox=dict(
                boxstyle="round,pad=0.5",
                facecolor="#F1F8E9",
                edgecolor="#AED581",
            ),
        )

        node_lines = ["Daftar Node (0 s.d. 19):"]
        for n in nodes:
            lbl = self.graph.nodes[n].get("label", "")
            node_lines.append(f"{n:>2}: {lbl}" if lbl else f"{n:>2}")

        ax_info.text(
            0.0,
            0.41,
            "\n".join(node_lines),
            transform=ax_info.transAxes,
            fontsize=6.9,
            va="top",
            family="monospace",
            bbox=dict(
                boxstyle="round,pad=0.45",
                facecolor="white",
                edgecolor="#CBD5E1",
            ),
        )

        plt.tight_layout()
        plt.show()