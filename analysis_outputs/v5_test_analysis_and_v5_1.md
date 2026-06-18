# v5 Test Analysis And v5.1 Change

## Access

`logs/v5_test` was accessible. It contained 8 checkpoints across 4 hard problems.

Observed completion:

- finished runs: 7 / 8
- success files: 0
- checkpoint `yield_cache`: 0 for all inspected runs

So the user's statement is correct: v5 solved no problem in this run.

## v5 Result

Aggregate metrics from `analysis_outputs/v5_test_basic`:

| problem | runs | finished | success | sample mean | nodes mean | nodes/sample | leaf median | leaf p90 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `aime_1991_p9` | 2 | 1 | 0 | 1792 | 10606 | 6.03 | 9.5 | 21.5 |
| `amc12a_2020_p25` | 2 | 2 | 0 | 3200 | 34837.5 | 10.89 | 13.5 | 38.0 |
| `amc12a_2021_p25` | 2 | 2 | 0 | 3200 | 36447.0 | 11.39 | 10.0 | 49.0 |
| `numbertheory...aeq1` | 2 | 2 | 0 | 3200 | 45560.0 | 14.24 | 18.0 | 38.5 |

Compared with `v4_ob3_test`, v5 is mixed:

- `amc12a_2020_p25`: v5 grows more nodes than v4_ob3.
- `amc12a_2021_p25`: v5 grows fewer nodes than v4_ob3.
- `numbertheory`: almost unchanged.
- `aime_1991_p9`: still shallow and unsolved.

Compared with old RMaxTS on the same hard problems, v5 is much shallower:

- RMaxTS reached leaf medians around 21-51 on the hard set.
- v5 sits around 9.5-18.

This means v5 did not preserve enough of RMaxTS's deep frontier behavior.

## Diagnosis

v5's coverage idea was directionally correct, but the integration was too broad.

The default `qubo_keep_ratio=0.35` selected about one third of all leaves every QUBO round. Since each selected path updated up to 3 tail nodes, the prior spread to thousands of nodes. That made QUBO less like a portfolio selector and more like a wide global bias.

Offline validation on `logs/v5_test/v5_test1/0_aime_1991_p9/run1/checkpoint.pkl`:

| version | paths | selected | selected frac | active priors | prior max | selected depth | unselected depth |
|---|---:|---:|---:|---:|---:|---:|---:|
| v5 | 2456 | 860 | 0.350 | 2024 | 0.35 | 13 | 9 |
| v5.1 | 2456 | 295 | 0.120 | 564 | 0.08 | 16 | 10 |

v5 selected many paths and created many active priors. That is the main reason it did not produce a clean improvement: the intervention was not sparse enough to act as a high-confidence global routing recommendation.

## v5.1 Change

v5.1 keeps the coverage-QUBO objective but makes QUBO a conservative router:

- `qubo_keep_ratio`: `0.35 -> 0.12`
- `qubo_keep_ratio_min`: `0.20 -> 0.08`
- `qubo_keep_ratio_max`: `0.60 -> 0.18`
- `qubo_prior_base`: `0.18 -> 0.08`
- `qubo_prior_max`: `0.35 -> 0.18`
- `qubo_prior_tail`: `3 -> 2`
- `qubo_redundancy_weight`: `1.2 -> 1.4`
- `qubo_complement_weight`: `0.35 -> 0.45`
- prior update changed from additive accumulation to max-refresh:

```python
self._qubo_prior[key] = min(
    self.qubo_prior_max,
    max(self._qubo_prior.get(key, 0.0), amount),
)
```

This prevents a repeatedly selected path from accumulating a long-lived large bias.

## Files

- algorithm: `prover/algorithms/v5_1.py`
- config: `configs/myrmaxts_v5_1.py`

## Verdict

v5 was not useful enough in its current form. It did not solve any problem and did not clearly outperform v4_ob3. The result was not catastrophic, because it maintained similar tree growth on some problems and improved `amc12a_2020_p25`, but it was not a real algorithmic advance.

The result is best interpreted as:

> Coverage-QUBO is plausible, but v5 applied the prior too broadly and too strongly.

v5.1 tests the corrected hypothesis:

> Let QUBO select a small, diverse set of frontier tails; let RMaxTS remain the dominant search policy.
