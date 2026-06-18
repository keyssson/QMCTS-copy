# QUBO Search Variants Analysis

## Scope

Analyzed log groups:

- `logs/RMaxTS_G_8`
- `logs/v4_G_8`
- `logs/v4.1_test2`
- `logs/v4.2_test`
- `logs/v4.3_test`

Reusable analyzer:

- `tools/analyze_logs.py`

Generated outputs:

- `analysis_outputs/run_metrics.csv`
- `analysis_outputs/aggregate_metrics.csv`
- `analysis_outputs/run_metrics.json`
- `analysis_outputs/aggregate_metrics.json`

Note: the requested multi-agent analysis was attempted. The log-analysis subagent disconnected before completion, and the code-analysis subagent timed out. The report below is based on the reproducible main-thread analyzer output.

## Main Finding

None of v4, v4.1, v4.2, or v4.3 improved proof success on the hard four-problem subset. More importantly, all QUBO variants changed the search shape away from RMaxTS's deep exploration.

The strongest signal is leaf-depth distribution:

| Problem | RMaxTS median leaf depth | v4 | v4.1 | v4.2 | v4.3 |
|---|---:|---:|---:|---:|---:|
| `aime_1991_p9` | 51 | 11 | 10.5 | 10.0 | 9.5 |
| `amc12a_2020_p25` | 23 | 15 | 10.5 | n/a | 14.5 |
| `amc12a_2021_p25` | 21 | 14 | 13.0 | 13.0 | 11.0 |
| `numbertheory_exk2...` | 33 | 19 | 18.0 | n/a | 18.5 |

This means the QUBO line of work has not merely failed to improve success; it has generally prevented the search from reproducing the deeper frontier profile that RMaxTS naturally reaches.

## Version-by-Version Diagnosis

### RMaxTS

RMaxTS is simple: it selects by `subtree_value + UCB`, where reward is whether a sample discovers new tree nodes. It produces large trees and deep frontiers.

On the hard subset, it also fails, but its failure mode is informative: it explores much deeper than all QUBO variants. Any QUBO improvement must preserve this deep-frontier behavior while reducing waste.

### v4

v4 introduces global QUBO soft pruning. In the tested hard problems, QUBO-selected paths are still shallow-biased:

| Problem | QUBO P-depth corr | selected median depth | unselected median depth |
|---|---:|---:|---:|
| `amc12a_2020_p25` | -0.601 | 11 | 22 |
| `amc12a_2021_p25` | -0.616 | 10 | 21 |
| `numbertheory_exk2...` | -0.738 | 14 | 25 |

Interpretation: the QUBO objective was selecting against the deep paths that RMaxTS would otherwise keep exploring.

### v4.1

v4.1 reduced/reshaped penalty but did not fix the selection objective. QUBO remained shallow-biased:

| Problem | mean P-depth corr | selected median depth | unselected median depth |
|---|---:|---:|---:|
| `aime_1991_p9` | -0.272 | 12.0 | 10.5 |
| `amc12a_2020_p25` | -0.318 | 9.0 | 12.0 |
| `amc12a_2021_p25` | -0.521 | 9.5 | 18.5 |
| `numbertheory_exk2...` | -0.576 | 14.0 | 24.0 |

It also applied broad soft penalties. Example: `amc12a_2021_p25` had `soft_penalty_mean ~= 0.105` and over 21k active penalized nodes in one run. This is a heavy global intervention without proof-success evidence.

### v4.2

v4.2 fixed the QUBO objective direction. P-depth correlation became positive:

| Problem | mean P-depth corr | selected median depth | unselected median depth |
|---|---:|---:|---:|
| `aime_1991_p9` | 0.750 | 19.0 | 8.0 |
| `amc12a_2021_p25` | 0.730 | 27.5 | 8.5 |

This is a real objective-function improvement. However, final tree depth barely moved. That means QUBO was choosing deeper paths offline, but the live search policy did not allocate enough subsequent samples to those frontiers.

### v4.3

v4.3 added `qubo_bonus` to push selected frontier tails. It did create active bonus nodes:

| Problem | bonus mean | active bonus nodes > 0.1 | median leaf depth |
|---|---:|---:|---:|
| `aime_1991_p9` | 0.020 | 1956 / 712 | 10 / 9 |
| `amc12a_2021_p25` | 0.011-0.013 | 1929 / 2070 | 11 / 11 |
| `amc12a_2020_p25` | 0.011-0.014 | 2100 / 2148 | 11 / 18 |
| `numbertheory_exk2...` | 0.012 | 2376 / 895 | 18 / 19 |

But depth did not improve reliably. The likely reason is that `qubo_bonus` is still a global artificial score overlay. It can move local scores without guaranteeing that model completions from those nodes are actually productive. Complexity increased without success evidence.

## Code-Change Attribution

The main metric changes map cleanly to code changes:

- v4/v4.1 shallow bias came from QUBO diagonal potential using RMax-style value/frontier statistics that are naturally higher near shallow nodes.
- v4.2 positive P-depth correlation came from depth-stratified normalization and higher depth/novelty weights.
- v4.3 active bonus came from adding `_qubo_bonus` into `value` and `subtree_value`, but it did not improve end-to-end depth enough.
- All QUBO versions reduce tree size versus RMaxTS, but tree-size reduction alone is not proof-efficiency improvement.

## First-Principles Assessment

The goal is proof efficiency: more solved proofs per sample budget.

Useful intermediate metrics must correlate with that goal:

- complete proof found
- first success cost
- depth profile sufficient to reach long proofs
- productive frontier reuse
- fewer duplicate/unproductive expansions

The QUBO variants optimized different intermediate metrics:

- diversity of leaf paths
- pruning/penalizing unselected paths
- depth-biased path selection
- artificial selected-path bonus

So far none of these has shown a success improvement. The evidence suggests the current QUBO layer is not measuring proof progress, only tree geometry and RMax-derived statistics.

## Recommended Next Direction

Do not add another mechanism yet. Simplify.

The next version should be an ablation, not a more complex algorithm:

1. Keep RMaxTS selection unchanged.
2. Run QUBO only as an observer/logger for the first experiment.
3. Log whether QUBO-selected paths later become productive under normal RMaxTS.
4. Only if QUBO selection predicts future productivity should it be allowed to affect search.

Concrete experiment:

- Implement `v4_observe`: build QUBO at intervals, save selected leaf ids/depths/P scores, but apply no penalty and no bonus.
- Track for each selected/unselected path over the next interval:
  - number of times descendants are selected
  - number of new nodes discovered
  - max depth increase
  - any complete proof
- If selected paths outperform unselected paths, then QUBO signal is useful and the control channel needs redesign.
- If not, the QUBO objective is not useful and should be replaced.

The simplest potentially useful intervention after that is budget gating:

- keep RMaxTS scoring;
- reserve a small fixed fraction of samples, e.g. 20%, for QUBO-selected frontiers;
- leave the other 80% pure RMaxTS.

This is easier to reason about than penalty/bonus overlays and directly measures whether QUBO can improve marginal sample allocation.

## Analyzer Usage

Run:

```bash
python tools/analyze_logs.py \
  --groups logs/RMaxTS_G_8 logs/v4_G_8 logs/v4.1_test2 logs/v4.2_test logs/v4.3_test \
  --output-dir analysis_outputs \
  --qubo \
  --qubo-module-map v4_G_8=prover/algorithms/qubo_expand_v4.py \
  --qubo-module-map v4.1_test2=prover/algorithms/qubo_expand_v4.py \
  --qubo-module-map v4.2_test=prover/algorithms/v4_2.py \
  --qubo-module-map v4.3_test=prover/algorithms/v4_3.py
```

Primary files:

- `analysis_outputs/run_metrics.csv`: per-run metrics.
- `analysis_outputs/aggregate_metrics.csv`: per-version/per-problem averages.

Most important columns:

- `success`, `sample_count`
- `nodes`, `leaves`, `nodes_per_sample`
- `leaf_depth_median`, `leaf_depth_p75`, `leaf_depth_p90`
- `soft_penalty_mean`, `soft_penalty_active_010`
- `qubo_bonus_mean`, `qubo_bonus_active_010`
- `qubo_p_depth_corr`
- `qubo_selected_depth_median`, `qubo_unselected_depth_median`

