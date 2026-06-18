from prover.utils import AttrDict
from prover.algorithms.qubo_expand_v4 import RMaxTS


# dataset
data_path = 'datasets/minif2f_test.jsonl'
data_split = 'test'
data_repeat = 1  # run 16 * 6400

# verifier
lean_max_concurrent_requests = 8
lean_memory_limit = -1
lean_timeout = 300

# model
batch_size = 128
model_path = '/autodl-fs/data/dpsk-prover1.5-rl/'
model_args = AttrDict(
    mode='cot',  # `cot` or `non-cot`
    temperature=1,
    max_tokens=2048,
    top_p=0.95,
)

# algorithm
n_search_procs = 4
sampler = dict(
    algorithm=RMaxTS,

    # ---- 原始 RMaxTS 超参数（与 RMaxTS.py 保持一致）----
    gamma=0.99,
    sample_num=3200,
    concurrent_num=32,
    tactic_state_comment=True,
    ckpt_interval=128,
    log_interval=32,

# ---- QUBO 剪枝超参数 ----
    pruning_interval=128,       # 触发全局剪枝的采样间隔（自适应调整的初始值）
    qubo_lambda=20.0,           # 路径状态空间 Jaccard 相似度惩罚系数
    qubo_value_weight=2.0,      # 价值加权相似度的额外惩罚系数
    qubo_min_k=8,               # K-target 软约束下界（实际 K = max(qubo_min_k, N//3)）
    scim_restarts=6,            # SCIM 多次重启次数

    # ---- 软惩罚超参数 ----
    qubo_keep_ratio=0.35,
    qubo_keep_ratio_min=0.20,
    qubo_keep_ratio_max=0.60,
    qubo_cardinality_weight=0.0,

    penalty_scale=0.6,          # 惩罚对 UCB 分数的压低幅度：value -= penalty * scale
    penalty_decay=0.60,         # 每轮剪枝后惩罚的衰减系数（越小恢复越快）
    penalty_max=0.6,            # 单节点惩罚强度上限（防止节点被完全埋死）
    penalty_step_min=0.03,
    penalty_step_max=0.18,
)
