from prover.utils import AttrDict
#from prover.algorithms import RMaxTS
from prover.algorithms.qubo_expand_v2 import RMaxTS


# dataset
data_path = 'datasets/test.jsonl'
data_split = 'test'
data_repeat = 1  # n process per problem

# verifier
lean_max_concurrent_requests = 8
lean_memory_limit = -1
lean_timeout = 300

# model
batch_size = 128
model_path = '/autodl-fs/data/dpsk-prover1.5-rl/'
model_args = AttrDict(
    mode='cot', # `cot` or `non-cot`
    temperature=1,
    max_tokens=2048,
    top_p=0.95,
)

# algorithm
n_search_procs = 4
sampler = dict(
    algorithm=RMaxTS,
    gamma=0.99,
    sample_num=3200,
    concurrent_num=32,
    tactic_state_comment=True,
    ckpt_interval=64,
    log_interval=32,
)
