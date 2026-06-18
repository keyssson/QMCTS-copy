#!/usr/bin/env python
"""
Analyze theorem-prover search logs.

The script reads checkpoint.pkl files under one or more log groups and emits:
  - per-run metrics as CSV/JSON
  - per-problem/per-group aggregate metrics
  - optional QUBO-selection diagnostics when an algorithm module is supplied

Example:
  python tools/analyze_logs.py \
    --groups logs/RMaxTS_G_8 logs/v4_G_8 logs/v4.1_test2 logs/v4.2_test logs/v4.3_test \
    --output-dir analysis_outputs \
    --qubo-module-map v4_G_8=prover/algorithms/qubo_expand_v4.py \
    --qubo-module-map v4.1_test2=prover/algorithms/qubo_expand_v4.py \
    --qubo-module-map v4.2_test=prover/algorithms/v4_2.py \
    --qubo-module-map v4.3_test=prover/algorithms/v4_3.py \
    --qubo
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
import os
import pickle
import statistics
import sys
import types
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


def safe_mean(xs: List[float]) -> float:
    return float(statistics.mean(xs)) if xs else 0.0


def safe_median(xs: List[float]) -> float:
    return float(statistics.median(xs)) if xs else 0.0


def percentile(xs: List[float], q: float) -> float:
    if not xs:
        return 0.0
    ys = sorted(xs)
    idx = int(round((len(ys) - 1) * q))
    return float(ys[max(0, min(idx, len(ys) - 1))])


def tree_walk(node: Dict[str, Any], depth: int = 0, path: Optional[List[Dict[str, Any]]] = None):
    path = [] if path is None else path
    yield node, depth, path
    for child in node.get("children", {}).values():
        yield from tree_walk(child, depth + 1, path + [child])


def normalize_problem_name(group_name: str, problem_dir: str) -> str:
    # Test folders sometimes rename every selected problem to 0_*. Drop only the
    # leading numeric id so cross-version joins still work.
    parts = problem_dir.split("_", 1)
    if len(parts) == 2 and parts[0].isdigit():
        return parts[1]
    return problem_dir


def find_run_dirs(group_dir: Path) -> Iterable[Tuple[str, Path]]:
    for root, dirs, files in os.walk(group_dir):
        root_path = Path(root)
        if root_path.name.startswith("run") and "checkpoint.pkl" in files:
            problem = root_path.parent.name
            yield problem, root_path


def has_success_file(problem_dir: Path) -> bool:
    return any(p.name.startswith("success-") and p.suffix == ".pkl" for p in problem_dir.iterdir() if p.is_file())


def checkpoint_metrics(group_dir: Path, problem_dir_name: str, run_dir: Path) -> Dict[str, Any]:
    ckpt_path = run_dir / "checkpoint.pkl"
    problem_dir = run_dir.parent
    row: Dict[str, Any] = {
        "group": group_dir.name,
        "problem_dir": problem_dir_name,
        "problem": normalize_problem_name(group_dir.name, problem_dir_name),
        "run": run_dir.name,
        "run_path": str(run_dir),
        "checkpoint_path": str(ckpt_path),
        "checkpoint_bytes": ckpt_path.stat().st_size if ckpt_path.exists() else 0,
        "finished": (run_dir / "finished_running.txt").exists(),
        "success_file": has_success_file(problem_dir),
        "ok": False,
        "error": "",
    }

    try:
        with ckpt_path.open("rb") as f:
            data = pickle.load(f)
        root = data["root"]
    except Exception as exc:
        row["error"] = repr(exc)
        return row

    nodes: List[Dict[str, Any]] = []
    depths: List[int] = []
    leaf_depths: List[int] = []
    child_counts: List[int] = []
    soft_penalties: List[float] = []
    qubo_bonuses: List[float] = []
    subtree_values: List[float] = []
    node_values: List[float] = []
    no_goal_nodes = 0
    leaf_paths: List[List[Dict[str, Any]]] = []

    for node, depth, path in tree_walk(root):
        nodes.append(node)
        info = node.get("info", {})
        d = int(info.get("depth", depth))
        depths.append(d)
        children = node.get("children", {})
        child_counts.append(len(children))
        soft_penalties.append(float(node.get("soft_penalty", 0.0)))
        qubo_bonuses.append(float(node.get("qubo_bonus", 0.0)))
        if info.get("edge_label") == "no goals" or node.get("edge_label") == "no goals":
            no_goal_nodes += 1

        dv = float(info.get("_discounted_visitation", 0.0))
        dr = float(info.get("_discounted_rewards", 0.0))
        sdv = float(info.get("_subtree_discounted_visitation", 0.0))
        sdr = float(info.get("_subtree_discounted_rewards", 0.0))
        node_values.append(dr / max(dv, 1e-9) if dv > 0 else 0.0)
        subtree_values.append(sdr / max(sdv, 1e-9) if sdv > 0 else 0.0)

        if not children:
            leaf_depths.append(d)
            leaf_paths.append(path)

    sample_count = int(data.get("sample_count", 0) or 0)
    yield_cache = data.get("yield_cache", []) or []
    internal_nodes = sum(1 for c in child_counts if c > 0)
    branch_nodes = sum(1 for c in child_counts if c > 1)
    max_children = max(child_counts) if child_counts else 0
    bins = [0, 5, 10, 20, 40, 80, 160, 320, 10**9]
    leaf_hist = [sum(a < d <= b for d in leaf_depths) for a, b in zip(bins, bins[1:])]

    row.update(
        ok=True,
        sample_count=sample_count,
        yielded=len(yield_cache),
        success=bool(yield_cache) or row["success_file"],
        nodes=len(nodes),
        leaves=len(leaf_depths),
        internal_nodes=internal_nodes,
        branch_nodes=branch_nodes,
        max_children=max_children,
        avg_children_internal=safe_mean([c for c in child_counts if c > 0]),
        nodes_per_sample=(len(nodes) / sample_count) if sample_count else 0.0,
        leaves_per_sample=(len(leaf_depths) / sample_count) if sample_count else 0.0,
        node_depth_mean=safe_mean([float(d) for d in depths]),
        node_depth_median=safe_median([float(d) for d in depths]),
        node_depth_max=max(depths) if depths else 0,
        leaf_depth_mean=safe_mean([float(d) for d in leaf_depths]),
        leaf_depth_median=safe_median([float(d) for d in leaf_depths]),
        leaf_depth_p75=percentile([float(d) for d in leaf_depths], 0.75),
        leaf_depth_p90=percentile([float(d) for d in leaf_depths], 0.90),
        leaf_depth_max=max(leaf_depths) if leaf_depths else 0,
        leaf_depth_hist_json=json.dumps(leaf_hist),
        no_goal_nodes=no_goal_nodes,
        soft_penalty_mean=safe_mean(soft_penalties),
        soft_penalty_max=max(soft_penalties) if soft_penalties else 0.0,
        soft_penalty_active_001=sum(p > 0.01 for p in soft_penalties),
        soft_penalty_active_010=sum(p > 0.10 for p in soft_penalties),
        qubo_bonus_mean=safe_mean(qubo_bonuses),
        qubo_bonus_max=max(qubo_bonuses) if qubo_bonuses else 0.0,
        qubo_bonus_active_001=sum(b > 0.01 for b in qubo_bonuses),
        qubo_bonus_active_010=sum(b > 0.10 for b in qubo_bonuses),
        node_value_mean=safe_mean(node_values),
        node_value_max=max(node_values) if node_values else 0.0,
        subtree_value_mean=safe_mean(subtree_values),
        subtree_value_max=max(subtree_values) if subtree_values else 0.0,
    )
    return row


def install_import_stubs() -> None:
    """Allow loading algorithm modules without heavy runtime dependencies."""
    for name in ["prover", "prover.algorithms", "prover.lean"]:
        if name not in sys.modules:
            mod = types.ModuleType(name)
            mod.__path__ = []
            sys.modules[name] = mod

    base = types.ModuleType("prover.algorithms.base")
    base.SamplingAlgorithmBase = type("SamplingAlgorithmBase", (object,), {})
    sys.modules["prover.algorithms.base"] = base

    proof = types.ModuleType("prover.lean.proof")
    proof.ProofSummarizer = type("ProofSummarizer", (object,), {})
    sys.modules["prover.lean.proof"] = proof

    utils = types.ModuleType("prover.utils")
    utils.ConcurrentJob = type("ConcurrentJob", (object,), {})
    sys.modules["prover.utils"] = utils

    graphviz = types.ModuleType("graphviz")
    graphviz.Digraph = type(
        "Digraph",
        (object,),
        {
            "__init__": lambda self, *a, **k: None,
            "attr": lambda self, *a, **k: None,
            "node": lambda self, *a, **k: None,
            "edge": lambda self, *a, **k: None,
            "render": lambda self, *a, **k: None,
        },
    )
    sys.modules["graphviz"] = graphviz


def load_algorithm_module(path: Path):
    install_import_stubs()
    module_name = "prover.algorithms.loaded_alg_" + path.stem.replace(".", "_")
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module from {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


def qubo_metrics(row: Dict[str, Any], module_cache: Dict[str, Any], module_path: Path) -> Dict[str, Any]:
    try:
        import numpy as np
    except Exception as exc:
        return {"qubo_error": f"numpy unavailable: {exc!r}"}

    try:
        mod = module_cache.setdefault(str(module_path), load_algorithm_module(module_path))
        with Path(row["checkpoint_path"]).open("rb") as f:
            data = pickle.load(f)
        alg = object.__new__(mod.RMaxTS)
        defaults = {
            "qubo_keep_ratio": 0.35,
            "qubo_keep_ratio_min": 0.20,
            "qubo_keep_ratio_max": 0.60,
            "qubo_min_k": 8,
            "qubo_cardinality_weight": 0.0,
            "qubo_depth_bins": 5,
            "lambda_sim": 20.0,
            "lambda_value_weight": 2.0,
        }
        for key, val in defaults.items():
            setattr(alg, key, val)
        alg.root = mod.TreeNode.from_dict(data["root"])
        alg.node_list = alg.root.to_node_list()
        leaves, paths = alg._collect_leaf_paths()
        path_sets = [set(n.edge_label for n in p if n.edge_label) for p in paths]
        if len(paths) < 2:
            return {"qubo_paths": len(paths)}
        Q, P = alg._build_qubo_matrix(leaves, paths, path_sets)
        x = mod.SCIMSolver.solve(Q, n_restarts=1)
        target = alg._target_keep_count(len(paths))
        x = alg._repair_solution_to_target(Q, x, target)
        depths = np.asarray([len(p) for p in paths], dtype=float)
        selected = x == 1.0
        corr = 0.0
        if len(P) > 1 and np.std(P) > 1e-12 and np.std(depths) > 1e-12:
            corr = float(np.corrcoef(P, depths)[0, 1])
        return {
            "qubo_error": "",
            "qubo_paths": int(len(paths)),
            "qubo_target": int(target),
            "qubo_selected": int(x.sum()),
            "qubo_p_min": float(np.min(P)),
            "qubo_p_mean": float(np.mean(P)),
            "qubo_p_max": float(np.max(P)),
            "qubo_p_depth_corr": corr,
            "qubo_all_depth_median": float(np.median(depths)),
            "qubo_selected_depth_mean": float(np.mean(depths[selected])) if selected.any() else 0.0,
            "qubo_selected_depth_median": float(np.median(depths[selected])) if selected.any() else 0.0,
            "qubo_unselected_depth_mean": float(np.mean(depths[~selected])) if (~selected).any() else 0.0,
            "qubo_unselected_depth_median": float(np.median(depths[~selected])) if (~selected).any() else 0.0,
            "qubo_energy": float(x @ Q @ x),
        }
    except Exception as exc:
        return {"qubo_error": repr(exc)}


def aggregate(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for row in rows:
        if row.get("ok"):
            grouped.setdefault((row["group"], row["problem"]), []).append(row)
    out: List[Dict[str, Any]] = []
    numeric_fields = [
        "sample_count",
        "nodes",
        "leaves",
        "nodes_per_sample",
        "leaf_depth_median",
        "leaf_depth_p75",
        "leaf_depth_p90",
        "soft_penalty_mean",
        "soft_penalty_active_010",
        "qubo_bonus_mean",
        "qubo_bonus_active_010",
        "qubo_p_depth_corr",
        "qubo_selected_depth_median",
        "qubo_unselected_depth_median",
    ]
    for (group, problem), rs in sorted(grouped.items()):
        item: Dict[str, Any] = {
            "group": group,
            "problem": problem,
            "runs": len(rs),
            "finished_runs": sum(bool(r.get("finished")) for r in rs),
            "success_runs": sum(bool(r.get("success")) for r in rs),
        }
        for field in numeric_fields:
            vals = [float(r[field]) for r in rs if field in r and r[field] not in ("", None)]
            if vals:
                item[field + "_mean"] = safe_mean(vals)
                item[field + "_median"] = safe_median(vals)
        out.append(item)
    return out


def write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields: List[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def parse_module_map(items: List[str]) -> Dict[str, Path]:
    mapping: Dict[str, Path] = {}
    for item in items:
        if "=" not in item:
            raise ValueError(f"--qubo-module-map must be GROUP=PATH, got {item!r}")
        key, value = item.split("=", 1)
        mapping[key] = Path(value)
    return mapping


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groups", nargs="+", required=True, help="Log group directories to analyze.")
    parser.add_argument("--output-dir", default="analysis_outputs", help="Directory for CSV/JSON outputs.")
    parser.add_argument("--qubo", action="store_true", help="Recompute QUBO diagnostics for groups with module maps.")
    parser.add_argument("--qubo-module-map", action="append", default=[], help="GROUP_NAME=algorithm_file.py")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    module_map = parse_module_map(args.qubo_module_map)
    module_cache: Dict[str, Any] = {}

    rows: List[Dict[str, Any]] = []
    for group_arg in args.groups:
        group_dir = Path(group_arg)
        if not group_dir.exists():
            print(f"[warn] missing group dir: {group_dir}", file=sys.stderr)
            continue
        for problem_name, run_dir in find_run_dirs(group_dir):
            row = checkpoint_metrics(group_dir, problem_name, run_dir)
            if args.qubo and row.get("ok") and group_dir.name in module_map:
                row.update(qubo_metrics(row, module_cache, module_map[group_dir.name]))
            rows.append(row)

    agg = aggregate(rows)
    write_csv(output_dir / "run_metrics.csv", rows)
    write_csv(output_dir / "aggregate_metrics.csv", agg)
    (output_dir / "run_metrics.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    (output_dir / "aggregate_metrics.json").write_text(json.dumps(agg, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Wrote {len(rows)} run rows to {output_dir / 'run_metrics.csv'}")
    print(f"Wrote {len(agg)} aggregate rows to {output_dir / 'aggregate_metrics.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
