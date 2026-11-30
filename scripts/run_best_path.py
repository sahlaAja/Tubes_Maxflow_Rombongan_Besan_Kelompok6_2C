import argparse
from pathlib import Path

from algorithms.maxflow.best_path import find_best_path, rank_paths
from algorithms.registry import AlgorithmRegistry
from cases.scenario_loader import ScenarioLoader
from config.settings import CASES_DIR

DEFAULT_CASE = CASES_DIR / "case_25_rombongan_besan.yaml"


def show_stage(title, solver, model, max_flow, s, t, alpha):
    print(f"\n=== {title} ===")
    print(f"Max-flow : {max_flow:g}")
    res = find_best_path(model.nx_graph, s, t, alpha=alpha)
    if res is None:
        print("Best path: TIDAK ADA (sink tidak terjangkau)")
        return
    b = res.best
    u, v = b.bottleneck_edge
    waktu = f"{b.travel_time:.1f} mnt" if b.travel_time is not None else f"{b.hops} edge"
    print(f"Best path: {' -> '.join(map(str, b.path))}")
    print(f"  Kapasitas bottleneck : {b.bottleneck:g} di edge ({u}->{v})"
          f"  = {100 * b.bottleneck / max_flow:.0f}% dari max-flow" if max_flow else "")
    print(f"  Waktu tempuh         : {waktu}")
    print(f"  Jalur terlebar (W*)  : {res.widest_value:g} | ambang alpha*W* = {res.threshold:g}")
    print("  Alternatif (urut kapasitas, lalu waktu):")
    for i, alt in enumerate(rank_paths(model.nx_graph, s, t, top_k=3), 1):
        w = f"{alt.travel_time:.1f} mnt" if alt.travel_time is not None else f"{alt.hops} edge"
        print(f"    {i}. kap={alt.bottleneck:g}, {w}, {alt.path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario", nargs="?", default=str(DEFAULT_CASE))
    ap.add_argument("-a", "--algorithm", default="ford_fulkerson")
    ap.add_argument("--alpha", type=float, default=0.8)
    args = ap.parse_args()

    loader = ScenarioLoader(Path(args.scenario))
    model, plan = loader.build_graph_model(), loader.get_execution_plan()
    s, t = plan["start_node"], plan["goal_node"]
    solver = AlgorithmRegistry.create(args.algorithm, model)

    _, max_flow = solver.run(s, t)
    print(f"{loader.get_metadata()['title']}  |  algoritma: {solver.__class__.__name__}")
    show_stage("KONDISI NORMAL", solver, model, max_flow, s, t, args.alpha)

    for ev in plan.get("events", []):
        _, max_flow = solver.handle_dynamic_event(
            {"edge": tuple(ev["target_edge"]), "new_weight": ev["new_weight"], "start": s, "goal": t}
        )
        name = ev.get("description") or ev.get("name", "event")
        show_stage(f"EVENT: {name} (edge {ev['target_edge']} -> kapasitas {ev['new_weight']})",
                   solver, model, max_flow, s, t, args.alpha)


if __name__ == "__main__":
    main()