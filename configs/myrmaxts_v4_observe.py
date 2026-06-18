from prover.utils import AttrDict
from prover.algorithms.v4_observe import RMaxTS


# dataset
data_path = 'datasets/minif2f_test.jsonl'
data_split = 'test'
data_repeat = 1

# verifier
lean_max_concurrent_requests = 8
lean_memory_limit = -1
lean_timeout = 300

# model
batch_size = 128
model_path = '/autodl-fs/data/dpsk-prover1.5-rl/'
model_args = AttrDict(
    mode='cot',
    temperature=1,
    max_tokens=2048,
    top_p=0.95,
)

# algorithm
n_search_procs = 4
sampler = dict(
    algorithm=RMaxTS,

    # Same base search budget as RMaxTS/v4 experiments.
    gamma=0.99,
    sample_num=3200,
    concurrent_num=32,
    tactic_state_comment=True,
    ckpt_interval=128,
    log_interval=32,

    # QUBO is computed and logged, but never used to change search.
    pruning_interval=128,
    qubo_lambda=20.0,
    qubo_value_weight=2.0,
    qubo_min_k=8,
    scim_restarts=6,
    qubo_keep_ratio=0.35,
    qubo_keep_ratio_min=0.20,
    qubo_keep_ratio_max=0.60,
    qubo_cardinality_weight=0.0,
    qubo_depth_bins=5,

    # Observe-only settings.
    enable_tree_viz=False,
    observe_top_examples=12,

    # Compatibility only: observe mode applies no soft penalty.
    penalty_scale=0.0,
    penalty_decay=1.0,
    penalty_max=0.0,
)
