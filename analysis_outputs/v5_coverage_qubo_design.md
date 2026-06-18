# v5 Coverage-QUBO Design

## Joint Result From ob1/ob2/ob3

The three observe runs show that the previous QUBO line did not fail because it could not find deep paths. It failed because it treated path-level score as the main objective, while the real problem is selecting a portfolio of frontiers whose union covers productive proof-search area.

| run group | records | P-depth corr | selected depth | unselected depth | selected nodes_delta | unselected nodes_delta | nodes W/L/T |
|---|---:|---:|---:|---:|---:|---:|---:|
| `v4_ob_test` | 101 | 0.7908 | 28 | 8 | 0.0113 | 0.1856 | 6/82/13 |
| `v4_ob2_test` | 61 | 0.2970 | 17 | 10 | 0.0261 | 0.1260 | 13/34/14 |
| `v4_ob3_test` | 57 | 0.2231 | 15 | 13 | 0.1549 | 0.0798 | 27/13/17 |

The direction is clear:

- `ob1` selected very deep paths and mostly selected cold or dead frontiers.
- `ob2` reduced depth bias, but selected paths still lost on node growth.
- `ob3` won on observe metrics after depth bias and `no goals` leaves were suppressed.

The lesson is not "make paths shallower". The lesson is that QUBO must not optimize a ranked list of individual path scores. It must optimize marginal coverage of still-open frontier regions.

## First-Principles Objective

The search tree is a partially explored proof-state map. A leaf path is not valuable because it is deep or locally high-scoring by itself. It is valuable because selecting it allocates future model calls to a region that can still expand toward a proof.

The v5 objective is therefore:

> Select K frontier paths whose union covers the largest amount of productive, non-dead, non-redundant proof-search boundary.

This is a weighted maximum-coverage problem with a budget. QUBO is the right tool only when its diagonal and pairwise terms represent this portfolio objective.

## Path Coverage Atoms

Each path `p_i` is converted into a weighted set of coverage atoms:

- `goal`: proof states along the path. These get weak weight because long history is not the target.
- `transition`: adjacent proof-state transitions. These distinguish different routes through similar states.
- `tail`: the last `T` frontier states. These get the highest weight because future expansion starts there.
- `branch`: the parent-to-leaf branch identity. This protects different sibling directions.
- `depth`: a coarse depth bin. This preserves some depth diversity without making depth dominate.

The important correction is that coverage is normalized by path atom count:

```text
cover_i = sum(atom_weight[a] * local_weight_i[a]) / |C_i|^0.75
```

This makes coverage represent frontier boundary quality, not historical path length.

## Path Intrinsic Value

For each path, v5 combines coverage with RMaxTS statistics:

```text
P_i =
  0.75 * cover_i
+ 0.45 * value_i
+ 0.15 * frontier_i
+ 0.10 * exploration_i
+ 0.15 * tail_novelty_i
+ 0.08 * depth_i
+ 0.25 * selectability_i
- 0.15 * soft_penalty_i
- 0.50 * closed_i
```

Definitions:

- `cover_i`: weighted normalized coverage over frontier atoms.
- `value_i`: depth-stratified subtree value from existing RMaxTS statistics.
- `frontier_i`: max of leaf raw value and parent subtree value.
- `exploration_i`: inverse square-root of minimum path visitation.
- `tail_novelty_i`: novelty restricted to tail and branch atoms.
- `depth_i`: weak depth-rank term, kept as a diversity signal only.
- `selectability_i`: the weakest local RMaxTS margin along the path.
- `closed_i`: `1` when the leaf edge is `no goals`.

This definition keeps the successful ob3 corrections but reframes them as coverage quality rather than hand-tuned path ranking.

## Pairwise Tradeoff

The pairwise QUBO terms encode portfolio interaction:

```text
redundancy_ij =
  weighted_intersection(C_i, C_j) / weighted_union(C_i, C_j)

tail_sim_ij =
  weighted_tail_intersection(C_i, C_j) / weighted_tail_union(C_i, C_j)

complement_ij =
  sqrt(Pn_i * Pn_j)
  * (1 - redundancy_ij)
  * (0.55 * depth_gap_ij + 0.45 * (1 - tail_sim_ij))
```

The QUBO energy minimizes:

```text
Q_ii = -P_i - lambda_cover * cover_i

Q_ij = 0.5 * scale * (
    lambda_cover * redundancy_ij
  + lambda_redundancy * redundancy_ij
  - lambda_complement * complement_ij
)
```

`scale = 1 / max(N - 1, 1)` keeps pairwise terms from exploding as the number of leaves grows.

This is no longer "select top paths and punish Jaccard". It is a budgeted coverage portfolio:

- Redundant paths are expensive.
- High-quality complementary frontiers become cheaper to select together.
- Shared prefixes are not fatal; shared frontier tails are the real redundancy.

## Coupling To RMaxTS

v5 keeps RMaxTS statistics clean. QUBO does not write into `value`, `subtree_value`, rewards, or visitation.

Instead, v5 maintains an external routing prior:

```text
score(child) =
  child.subtree_value
+ UCB(child)
+ qubo_prior(child)
```

The QUBO-selected paths update only the last `T` nodes of each selected path. Priors decay every QUBO round.

This separates responsibilities:

- RMaxTS handles local bandit selection and real reward updates.
- QUBO periodically provides a global coverage portfolio prior.
- The tree statistics remain interpretable and checkpoint-compatible.

## v5 Implementation

The implementation is in:

```text
prover/algorithms/v5.py
```

Important entry points:

- `_build_qubo_matrix`: weighted maximum-coverage QUBO construction.
- `_apply_qubo_prior`: applies selected frontier-tail routing prior.
- `_global_qubo_pruning`: runs QUBO and updates priors.
- `_select_node`: adds the external prior to RMaxTS UCB scores.

## Validation Done

Syntax validation:

```powershell
python -m py_compile prover\algorithms\v5.py
```

Offline checkpoint validation on `v4_ob3_test1/aime_1991_p9/run1`:

```text
paths: 2303
selected: 807
target: 807
P-depth corr: 0.2417
selected depth median: 13
unselected depth median: 9
prior updates: 1852
active priors: 1825
```

This confirms that the new coverage objective runs, produces the target budget, updates routing priors, and avoids the extreme depth domination of ob1.

## Next Experiment

Run v5 as the main algorithm, not observe mode.

Use the same four hard problems first, with `sample_num=3200`. Compare against RMaxTS and v4_ob3 on:

- success count
- first proof cost if solved
- nodes per sample
- leaf-depth distribution
- number of active QUBO priors
- whether tree growth shifts from dead leaves to expandable frontier tails

The deciding metric is proof success or improved search efficiency, not selected/unselected observe deltas.
