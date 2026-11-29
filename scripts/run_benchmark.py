import argparse
import sys
from pathlib import Path
from typing import List, Optional

from algorithms.registry import AlgorithmRegistry, resolve_algorithm_key
from cases.scenario_loader import ScenarioLoader
from config.settings import DEFAULT_ALGORITHM
from core.simulation_runner import SimulationResult, SimulationRunner
from scripts.cli_utils import collect_scenario_paths


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scripts.run_benchmark",
        description="Benchmark runtime & step count untuk satu, beberapa, atau seluruh skenario.",
    )
    parser.add_argument(
        "scenarios",
        nargs="*",
        help="Path file YAML dan/atau folder skenario. Kosongkan untuk memakai default/batch.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Benchmark seluruh skenario di folder cases/scenarios.",
    )
    parser.add_argument(
        "-a",
        "--algorithm",
        default=None,
        help="Registry key/alias algoritma (mis. pathfinding, spanning_tree).",
    )
    return parser


def run_single(
    yaml_path: Path, algorithm_override: Optional[str] = None
):
    loader = ScenarioLoader(yaml_path)
    metadata = loader.get_metadata()
    plan = loader.get_execution_plan()
    graph_model = loader.build_graph_model()

    algorithm_key = resolve_algorithm_key(
        algorithm_override, plan, metadata, DEFAULT_ALGORITHM
    )
    solver = AlgorithmRegistry.create(algorithm_key, graph_model)

    result = SimulationRunner(solver=solver, plan=plan, metadata=metadata).execute()
    return algorithm_key, solver, result


def main(argv: Optional[List[str]] = None) -> None:
    args = build_parser().parse_args(argv)
    scenario_paths = collect_scenario_paths(args.scenarios, include_all=args.all)

    
    rows = []

    for yaml_path in scenario_paths:
        algorithm_key, solver, result = run_single(
            yaml_path, algorithm_override=args.algorithm
        )

        max_flow = result.initial_cost

        reroute_flows = [
            reroute.cost for reroute in result.reroutes
        ]

        # Mengambil statistik seluruh eksekusi Dinic
        completed_runs = [
            log["mutations"]
            for log in solver.delta_logs
            if log["event_type"] == "COMPLETED"
        ]

        if completed_runs and algorithm_key == "dinic":
            bfs_count = sum(
                run.get("bfs_iterations", 0)
                for run in completed_runs
            )
            dfs_count = sum(
                run.get("dfs_calls", 0)
                for run in completed_runs
            )
            flow_pushes = sum(
                run.get("augmenting_pushes", 0)
                for run in completed_runs
            )
        else:
            bfs_count = "-"
            dfs_count = "-"
            flow_pushes = "-"

        rows.append(
            {
                "case": result.metadata.get(
                    "case_id", yaml_path.stem
                ),
                "algorithm": result.algorithm_name,
                "max_flow": max_flow,
                "reroute_flows": reroute_flows,
                "steps": solver.step_count,
                "bfs": bfs_count,
                "dfs": dfs_count,
                "flow_pushes": flow_pushes,
                "initial_ms": result.initial_elapsed_ms,
                "reroute_ms": sum(
                    r.elapsed_ms for r in result.reroutes
                ),
            }
        )
    
    print("\n" + "=" * 125)
    print("                         MAX-FLOW BENCHMARK RESULTS")
    print("=" * 125)

    header = (
        f"{'Case':<25}"
        f"{'Algorithm':<18}"
        f"{'Max-Flow':>10}"
        f"{'Reroute Flow':>18}"
        f"{'Steps':>8}"
        f"{'BFS':>7}"
        f"{'DFS':>7}"
        f"{'Push':>7}"
        f"{'Init(ms)':>11}"
        f"{'Reroute(ms)':>13}"
    )

    print(header)
    print("-" * 125)

    for row in rows:
        reroute_text = " -> ".join(
            str(value) for value in row["reroute_flows"]
        )

        if not reroute_text:
            reroute_text = "-"

        print(
            f"{row['case']:<25}"
            f"{row['algorithm']:<18}"
            f"{row['max_flow']:>10}"
            f"{reroute_text:>18}"
            f"{row['steps']:>8}"
            f"{row['bfs']:>7}"
            f"{row['dfs']:>7}"
            f"{row['flow_pushes']:>7}"
            f"{row['initial_ms']:>11.4f}"
            f"{row['reroute_ms']:>13.4f}"
        )

    print("-" * 125)
    print(f"Total scenario: {len(rows)}")
    print("=" * 125)

if __name__ == "__main__":
    main(sys.argv[1:])
