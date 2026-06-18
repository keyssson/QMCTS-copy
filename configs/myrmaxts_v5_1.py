from prover.utils import AttrDict
from prover.algorithms.v5_1 import RMaxTS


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

    # Same base budget used by the recent hard-case experiments.
    gamma=0.99,
    sample_num=3200,
    concurrent_num=32,
    tactic_state_comment=True,
    ckpt_interval=128,
    log_interval=32,

    # QUBO coverage portfolio.
    pruning_interval=128,
    qubo_min_k=8,
    scim_restarts=6,
    qubo_keep_ratio=0.12,
    qubo_keep_ratio_min=0.08,
    qubo_keep_ratio_max=0.18,
    qubo_cardinality_weight=0.0,
    qubo_depth_bins=5,

    # v5: QUBO acts as an external routing prior, not as soft pruning.
    qubo_prior_base=0.08,
    qubo_prior_decay=0.45,
    qubo_prior_max=0.18,
    qubo_prior_tail=2,

    # v5: weighted maximum-coverage pairwise objective.
    qubo_cover_weight=1.0,
    qubo_redundancy_weight=1.4,
    qubo_complement_weight=0.45,

    # Compatibility fields retained for TreeNode/checkpoint loading.
    penalty_scale=0.0,
    penalty_decay=1.0,
    penalty_max=0.0,
    enable_tree_viz=False,
)
