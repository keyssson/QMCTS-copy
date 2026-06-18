"""
QUBO-Expand v5.2
==============
v4 改进列表（相对 v3）：
  1. QUBO 目标函数重设计
       - 对角项融合 UCB 统计（_raw_value, visitation）——利用 RMaxTS 积累的信息
       - 非对角项使用价值加权 Jaccard——高价值的相似路径惩罚更重
       - 新增深度多样性奖励——鼓励组合覆盖不同证明深度
  2. 软剪枝替代硬删除——并发安全，统计数据不受污染
  3. SCIM 求解器保留，增加多次重启机制提升解质量
  4. 无 STW 异步触发——剪枝在任意 job 完成后触发，消除空转
  5. 可视化保留（graphviz），新增软惩罚热力图着色
"""

import os
import gc
import time
import math
import random
import pickle
import subprocess
import json

import numpy as np
from graphviz import Digraph

from .base import SamplingAlgorithmBase
from prover.lean.proof import ProofSummarizer
from prover.utils import ConcurrentJob


# ===========================================================
# 常量
# ===========================================================
SOFT_PENALTY_MIN = 0.01   # 低于此值清零（无需对外配置，是数值稳定性阈值）


# ===========================================================
# 可视化：软惩罚热力图着色
# ===========================================================
class TreeVisualizer:
    """
    在 v3 可视化基础上增加软惩罚热力图：
      - 惩罚强度 → 节点颜色从淡蓝（低惩罚）到橙红（高惩罚）
      - 根节点：金色
      - 完成节点（no goals）：绿色
    """

    @staticmethod
    def _penalty_to_color(penalty: float) -> str:
        """将 [0,1] 的惩罚强度映射为 RGB 十六进制颜色字符串。"""
        # 低惩罚：淡蓝 #AED6F1 → 高惩罚：橙红 #E74C3C
        r = int(174 + (231 - 174) * penalty)
        g = int(214 + (76  - 214) * penalty)
        b = int(241 + (60  - 241) * penalty)
        return f'#{r:02X}{g:02X}{b:02X}'

    @staticmethod
    def draw_tree(root, filename: str, title: str = "Search Tree", complete_nodes: set = None):
        if complete_nodes is None:
            complete_nodes = set()
        dot = Digraph(comment=title)
        dot.attr(rankdir='LR', size='24,24', label=title, fontsize='20')

        nodes_to_visit = [(root, "0")]
        while nodes_to_visit:
            node, node_id = nodes_to_visit.pop(0)

            # 节点标签：显示 depth / value / penalty
            depth   = node._info.get('depth', '?')
            raw_val = getattr(node, '_raw_value', 0.0)
            penalty = getattr(node, '_soft_penalty', 0.0)
            edge_lbl = getattr(node, 'edge_label', None)
            short_lbl = (edge_lbl[:18] + '…') if edge_lbl and len(edge_lbl) > 18 else (edge_lbl or 'ROOT')
            label = f"{short_lbl}\nd={depth} v={raw_val:.2f}\npen={penalty:.2f}"

            # 颜色决策
            if node.parent is None:
                attrs = {'fillcolor': 'gold', 'style': 'filled', 'shape': 'doublecircle', 'fontsize': '10'}
            elif node in complete_nodes:
                # 真正完整的证明节点（result['complete']=True）才着绿色
                attrs = {'fillcolor': '#2ECC71', 'style': 'filled', 'fontcolor': 'white', 'fontsize': '10'}
            else:
                color = TreeVisualizer._penalty_to_color(min(penalty, 1.0))
                attrs = {'fillcolor': color, 'style': 'filled', 'fontsize': '10'}

            dot.node(node_id, label=label, **attrs)

            for i, (edge, child) in enumerate(node.children.items()):
                child_id = f"{node_id}_{i}"
                edge_style = (
                    {'style': 'dashed', 'color': '#BDC3C7', 'penwidth': '0.5'}
                    if child._soft_penalty > 0.3
                    else {'color': '#2C3E50', 'penwidth': '1.0'}
                )
                dot.edge(node_id, child_id, **edge_style)
                nodes_to_visit.append((child, child_id))

        try:
            dot.render(filename, format='png', cleanup=True)
            print(f'  [可视化] 已保存: {filename}.png')
        except Exception as e:
            print(f'  [可视化] 渲染失败: {e}')


# ===========================================================
# TreeNode：软剪枝 + 节点级配额
# ===========================================================
class TreeNode(object):
    def __init__(self, parent=None, code=None, **kwargs):
        self.edge_label = kwargs.pop('edge_label', None)
        self.parent     = parent
        self.children   = dict()
        self._info      = {k: v for k, v in kwargs.items()}
        if code is not None:
            self.update_code(code)

        for key in ('_discounted_rewards', '_discounted_visitation',
                    '_subtree_discounted_rewards', '_subtree_discounted_visitation'):
            self._info.setdefault(key, 0.0)

        self._num_running_jobs         = 0
        self._subtree_num_running_jobs = 0

        # v4 新增字段
        self._soft_penalty  = 0.0   # 软惩罚强度 [0, 1]
        self._penalty_scale = 1.5   # 由 RMaxTS 创建节点时覆写为 self.penalty_scale

        self._update_value(gamma=0.0)

    # ---- 基础树操作 -------------------------------------------
    @property
    def code(self):
        return random.choice(self._info['_code_list'])

    def update_code(self, code):
        self._info.setdefault('_code_list', [])
        if code not in self._info['_code_list']:
            self._info['_code_list'].append(code)

    def __getitem__(self, key):
        return self._info[key]

    def to_node_list(self):
        return sum(
            [child.to_node_list() for child in self.children.values()],
            start=[self]
        )

    def to_dict(self):
        return dict(
            info={**self._info, 'edge_label': self.edge_label},
            soft_penalty=self._soft_penalty,
            children={
                edge: child.to_dict()
                for edge, child in self.children.items()
            }
        )

    @classmethod
    def from_dict(cls, d, parent=None):
        info = dict(d['info'])
        node = cls(parent=parent, **info)
        node._soft_penalty = d.get('soft_penalty', 0.0)
        node.children = {
            edge: cls.from_dict(cd, parent=node)
            for edge, cd in d['children'].items()
        }
        return node

    # ---- 统计更新（与原始 RMaxTS 完全一致）----------------------
    def update_reward(self, reward, gamma, first_node=True):
        if first_node:
            self._info['_discounted_rewards']    = self._info['_discounted_rewards']    * gamma + reward
            self._info['_discounted_visitation'] = self._info['_discounted_visitation'] * gamma + 1.0
        self._info['_subtree_discounted_rewards']    = self._info['_subtree_discounted_rewards']    * gamma + reward
        self._info['_subtree_discounted_visitation'] = self._info['_subtree_discounted_visitation'] * gamma + 1.0
        self._update_value(gamma)
        if self.parent is not None:
            self.parent.update_reward(reward, gamma, first_node=False)

    def start_new_job(self, gamma, first_node=True):
        if first_node:
            self._num_running_jobs += 1
        self._subtree_num_running_jobs += 1
        self._update_value(gamma)
        if self.parent is not None:
            self.parent.start_new_job(gamma, first_node=False)

    def complete_job(self, gamma, first_node=True):
        if first_node:
            self._num_running_jobs -= 1
        self._subtree_num_running_jobs -= 1
        self._update_value(gamma)
        if self.parent is not None:
            self.parent.complete_job(gamma, first_node=False)

    def _update_value(self, gamma):
        eps = 1e-9
        # ---- 节点自身（真实统计）----
        dr  = self._info['_discounted_rewards']    * (gamma ** self._num_running_jobs)
        dv  = (self._info['_discounted_visitation'] * (gamma ** self._num_running_jobs)
               + (1.0 - gamma ** self._num_running_jobs) / max(1.0 - gamma, eps))
        self._raw_value = dr / max(dv, 1e-2)
        self.visitation = dv

        # ---- 子树整体（真实统计）----
        sdr = self._info['_subtree_discounted_rewards']    * (gamma ** self._subtree_num_running_jobs)
        sdv = (self._info['_subtree_discounted_visitation'] * (gamma ** self._subtree_num_running_jobs)
               + (1.0 - gamma ** self._subtree_num_running_jobs) / max(1.0 - gamma, eps))
        self._raw_subtree_value = sdr / max(sdv, 1e-2)
        self.subtree_visitation = sdv

        # ---- 软惩罚偏移：读取节点自身存储的 _penalty_scale ----
        offset             = self._soft_penalty * self._penalty_scale
        self.value         = self._raw_value        - offset
        self.subtree_value = self._raw_subtree_value - offset

    # ---- 软惩罚管理 -------------------------------------------
    def apply_soft_penalty(self, amount: float, penalty_max: float):
        self._soft_penalty = min(max(self._soft_penalty, amount), penalty_max)

    def decay_soft_penalty(self, decay: float):
        self._soft_penalty *= decay
        if self._soft_penalty < SOFT_PENALTY_MIN:
            self._soft_penalty = 0.0


# ===========================================================
# SCIMSolver：保留原始 SCIM，增加多次重启
# ===========================================================
class SCIMSolver:
    """
    模拟相干伊辛机（SCIM）求解器。
    保留原始动力学方程，增加多次随机初始化重启以提升解质量。
    对高维 QUBO（N > 50）多次重启可显著降低陷入局部最优的概率。
    """
    @staticmethod
    def solve_once(Q: np.ndarray, max_iter: int = 500, dt: float = 0.1) -> np.ndarray:
        n = Q.shape[0]
        J = 0.25 * Q
        h = 0.5  * Q @ np.ones(n)
        c = (np.random.rand(n) - 0.5) * 0.01
        for i in range(max_iter):
            p        = -1.0 + 2.0 * (i / max_iter)
            coupling = J @ c + h
            c        = c + (p * c - c ** 3 - coupling) * dt
            c        = np.clip(c, -1.5, 1.5)
        return (np.sign(c) + 1) / 2

    @staticmethod
    def solve(Q: np.ndarray, max_iter: int = 500, dt: float = 0.1,
              n_restarts: int = 6) -> np.ndarray:
        """
        多次重启取最优解（最低 QUBO 能量）。
        n_restarts=6 在时间开销与解质量之间取得较好平衡。
        """
        n          = Q.shape[0]
        best_x     = np.ones(n)
        best_energy = float('inf')

        for _ in range(n_restarts):
            x      = SCIMSolver.solve_once(Q, max_iter, dt)
            energy = float(x @ Q @ x)
            if energy < best_energy:
                best_energy = energy
                best_x      = x.copy()

        # 保证至少保留一条路径
        if best_x.sum() == 0:
            best_x[int(np.argmax(-np.diag(Q)))] = 1.0

        return best_x


# ===========================================================
# RMaxTS v5
# ===========================================================
class RMaxTS(SamplingAlgorithmBase):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # ---- 原始超参数 ----
        self.gamma                = self.cfg.get('gamma',                0.99)
        self.sample_num           = self.cfg.get('sample_num',           6400)
        self.concurrent_num       = self.cfg.get('concurrent_num',       32)
        self.tactic_state_comment = self.cfg.get('tactic_state_comment', True)
        self.ckpt_interval        = self.cfg.get('ckpt_interval',        128)

        # ---- QUBO 超参数 ----
        self.pruning_interval     = self.cfg.get('pruning_interval',      128)
        self.lambda_sim           = self.cfg.get('qubo_lambda',           15.0)
        self.lambda_value_weight  = self.cfg.get('qubo_value_weight',     5.0)
        self.qubo_min_k           = self.cfg.get('qubo_min_k',            8)
        self.scim_restarts        = self.cfg.get('scim_restarts',         6)
        self.qubo_keep_ratio      = self.cfg.get('qubo_keep_ratio',       0.20)
        self.qubo_keep_ratio_min  = self.cfg.get('qubo_keep_ratio_min',   0.12)
        self.qubo_keep_ratio_max  = self.cfg.get('qubo_keep_ratio_max',   0.28)
        self.qubo_cardinality_weight = self.cfg.get('qubo_cardinality_weight', 0.0)
        self.qubo_depth_bins      = self.cfg.get('qubo_depth_bins',       5)
        self.enable_tree_viz      = self.cfg.get('enable_tree_viz',       False)
        self.observe_top_examples = self.cfg.get('observe_top_examples',  12)
        self.qubo_prior_base      = self.cfg.get('qubo_prior_base',       0.12)
        self.qubo_prior_decay     = self.cfg.get('qubo_prior_decay',      0.50)
        self.qubo_prior_max       = self.cfg.get('qubo_prior_max',        0.24)
        self.qubo_prior_tail      = self.cfg.get('qubo_prior_tail',       2)
        self.qubo_cover_weight    = self.cfg.get('qubo_cover_weight',     1.0)
        self.qubo_redundancy_weight = self.cfg.get('qubo_redundancy_weight', 1.3)
        self.qubo_complement_weight = self.cfg.get('qubo_complement_weight', 0.40)

        # Observe 版不施加 soft penalty，但 TreeNode/checkpoint 仍保留该字段。
        # 这些兼容字段避免恢复旧 checkpoint 或创建新节点时报 AttributeError。
        self.penalty_scale        = self.cfg.get('penalty_scale',         0.0)
        self.penalty_decay        = self.cfg.get('penalty_decay',         1.0)
        self.penalty_max          = self.cfg.get('penalty_max',           0.0)

        # ---- Observer 状态：QUBO 不影响搜索，只追踪其预测能力 ----
        self._qubo_prior = {}
        self._pending_observation = None
        self._observe_path = None

        # ---- 自适应间隔状态 ----
        self._last_global_prune_count = 0
        self._last_prune_tree_size    = 0

        # 记录真正完整证明对应的叶节点（result['complete']=True 时写入）
        # 不在 TreeNode 上加字段，而是在实例级别维护，避免污染树结构
        self._complete_nodes = set()

        self.ckpt_filename = 'checkpoint.pkl'
        self.node_cls      = TreeNode

        self.algorithm_pipeline = [
            self._tactic_tree_generate_proof,
            self._tactic_tree_parse_proof,
            self._rmax_exploration_summarize_results,
        ]

    # ==========================================================
    # 基础工具
    # ==========================================================
    def _save_ckpt(self, ckpt_dict: dict):
        tmp_path = self.ckpt_path + '.tmp'
        with open(tmp_path, 'wb') as f:
            pickle.dump(ckpt_dict, f)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(self.ckpt_path):
            os.replace(self.ckpt_path, self.ckpt_path + '.backup')
        os.replace(tmp_path, self.ckpt_path)

    def _tree_setup(self, data):
        ckpt_info = None
        for path in [self.ckpt_path, self.ckpt_path + '.backup']:
            if os.path.exists(path):
                try:
                    with open(path, 'rb') as f:
                        ckpt_info = pickle.load(f)
                except Exception:
                    self.process_print(f'Checkpoint at {path} broken, skipping.')
        if ckpt_info is not None:
            root         = self.node_cls.from_dict(ckpt_info['root'])
            sample_count = ckpt_info['sample_count']
            yield_cache  = ckpt_info['yield_cache']
            self.process_print(f'Checkpoint loaded: sample_count={sample_count}')
            # checkpoint 恢复时，将当前 config 的 penalty_scale 同步到所有节点
            for node in root.to_node_list():
                node._penalty_scale = self.penalty_scale
        else:
            root               = self.node_cls(code=dict(tactic_code='', state_comment=''), depth=0)
            root._penalty_scale = self.penalty_scale
            sample_count = 0
            yield_cache  = []

        self.proof_summarizer = ProofSummarizer(data=data, scheduler=self.scheduler)
        root_sorry = self.proof_summarizer.analyze('  sorry', require_verification=True)
        assert root_sorry.result['pass'], "Cannot parse a `sorry` tactic on root."
        self.root_goal = root_sorry.result['sorries'][-1]['goal']

        return root, sample_count, yield_cache

    def _tree_new_child(self, parent):
        node = self.node_cls(parent=parent, depth=parent['depth'] + 1)
        node._penalty_scale = self.penalty_scale
        return node

    def _tree_step(self, node, edge, code):
        if edge not in node.children:
            new_node = self._tree_new_child(node)
            new_node.edge_label = edge
            node.children[edge] = new_node
            self.node_list.append(new_node)
        child = node.children[edge]
        child.update_code(code)
        return child

    def _tree_update(self, proof):
        node_walk, partial_code = self.root, ''
        prev_goal = self.root_goal
        for info in proof.segmentation():
            partial_code += info.tactic_code
            code = partial_code + info.state_comment if self.tactic_state_comment else partial_code
            if self._encode_length(code) < self.max_tokens:
                if info.goal != prev_goal:
                    node_walk = self._tree_step(
                        node=node_walk, edge=info.goal,
                        code=dict(tactic_code=partial_code, state_comment=info.state_comment)
                    )
                    prev_goal = info.goal
                    if prev_goal == 'no goals':
                        break
        return node_walk

    # ==========================================================
    # 节点选择（融合配额权重）
    # ==========================================================
    def _node_qubo_prior(self, node):
        return float(self._qubo_prior.get(id(node), 0.0))

    def _select_node(self):
        node = self.root
        while len(node.children) > 0:
            total_vis = (node.visitation
                         + sum(c.subtree_visitation for c in node.children.values()))

            def ucb(v):
                return math.sqrt(2.0 * math.log(max(total_vis, 2)) / max(v, 1e-2))

            choice_list = [(node.value + ucb(node.visitation) + self._node_qubo_prior(node), None)]
            for _, child in node.children.items():
                if getattr(child, 'edge_label', None) == 'no goals':
                    continue
                score = (
                    child.subtree_value
                    + ucb(child.subtree_visitation)
                    + self._node_qubo_prior(child)
                )
                choice_list.append((score, child))

            choice_list.sort(reverse=True, key=lambda x: x[0])
            if choice_list[0][1] is None:
                node.start_new_job(gamma=self.gamma)
                return node
            node = choice_list[0][1]

        node.start_new_job(gamma=self.gamma)
        return node

    # ==========================================================
    # 算法 Pipeline
    # ==========================================================
    def _tactic_tree_generate_proof(self, data, node):
        prefix = node.code
        extra  = prefix['tactic_code']
        if self.tactic_state_comment:
            extra += prefix['state_comment']
        return dict(
            node=node,
            code_prefix=prefix,
            generator_request_id=self.scheduler.generator_submit_request(
                self._preprocess_data({**data, '_extra_prompt': extra})
            ),
        )

    def _tactic_tree_parse_proof(self, node, code_prefix, generator_request_id):
        code = self.scheduler.generator_get_request_status(generator_request_id)
        if code is None:
            return None
        proof = self.proof_summarizer.analyze(
            code_prefix['tactic_code'] + code, require_verification=True
        )
        return dict(node=node, proof=proof)

    def _rmax_exploration_summarize_results(self, node, proof):
        if not proof.is_result_ready():
            return None
        n_before   = len(self.node_list)
        final_node = self._tree_update(proof)
        # 完整证明：把末端节点记入实例级集合，不在节点本身加字段
        if proof.result.get('complete', False):
            self._complete_nodes.add(final_node)
        node.update_reward(int(len(self.node_list) > n_before), gamma=self.gamma)
        node.complete_job(gamma=self.gamma)
        return dict(code=proof.cleaned_code, result=proof.result)

    # ==========================================================
    # QUBO 目标函数构造：联合组合优化
    # ==========================================================
    def _collect_leaf_paths(self):
        leaves, paths = [], []
        for n in self.node_list:
            if len(n.children) == 0:
                path, curr = [], n
                while curr.parent is not None:
                    path.append(curr)
                    curr = curr.parent
                leaves.append(n)
                paths.append(path[::-1])
        return leaves, paths

    def _target_keep_count(self, n_paths: int) -> int:
        ratio = min(max(self.qubo_keep_ratio, self.qubo_keep_ratio_min),
                    self.qubo_keep_ratio_max)
        return min(n_paths, max(self.qubo_min_k, int(math.ceil(n_paths * ratio))))

    @staticmethod
    def _robust_normalize(values: np.ndarray) -> np.ndarray:
        values = np.asarray(values, dtype=float)
        if values.size == 0:
            return values
        lo, hi = np.percentile(values, [5, 95])
        if hi - lo < 1e-9:
            return np.full_like(values, 0.5, dtype=float)
        return np.clip((values - lo) / (hi - lo), 0.0, 1.0)

    def _depth_stratified_normalize(self, values: np.ndarray,
                                    depth_rank: np.ndarray) -> np.ndarray:
        """Normalize a score inside depth bands so shallow paths do not dominate globally."""
        values = np.asarray(values, dtype=float)
        if values.size == 0:
            return values
        out = np.zeros_like(values, dtype=float)
        num_bins = max(1, int(self.qubo_depth_bins))
        bins = np.minimum((depth_rank * num_bins).astype(int), num_bins - 1)
        for b in range(num_bins):
            idx = np.where(bins == b)[0]
            if len(idx) == 0:
                continue
            out[idx] = self._robust_normalize(values[idx])
        return out

    def _repair_solution_to_target(self, Q: np.ndarray, x: np.ndarray,
                                   target_k: int) -> np.ndarray:
        """Adjust SCIM output to the adaptive percentage target using QUBO marginal energy."""
        n = len(x)
        x = (np.asarray(x) > 0.5).astype(float)
        target_k = min(n, max(1, int(target_k)))

        if int(x.sum()) == 0:
            x[int(np.argmin(np.diag(Q)))] = 1.0

        field = Q @ x
        diag = np.diag(Q)

        while int(x.sum()) < target_k:
            candidates = np.where(x == 0.0)[0]
            if len(candidates) == 0:
                break
            delta_add = diag[candidates] + 2.0 * field[candidates]
            idx = int(candidates[int(np.argmin(delta_add))])
            x[idx] = 1.0
            field += Q[:, idx]

        while int(x.sum()) > target_k:
            candidates = np.where(x == 1.0)[0]
            if len(candidates) <= 1:
                break
            delta_remove = -diag[candidates] - 2.0 * (field[candidates] - diag[candidates])
            idx = int(candidates[int(np.argmin(delta_remove))])
            x[idx] = 0.0
            field -= Q[:, idx]

        return x

    def _build_qubo_matrix(self, leaves, paths, path_sets) -> np.ndarray:
        """
        构造 QUBO 矩阵 Q，只编码多样性目标，不含 K-target 约束。

        K-target 约束 A*(Σxi-K)^2 展开后，其 2A 的非对角项随 N 二次累积到
        SCIM 的偏置场 h=0.5*Q@ones 中，导致大 N 时偏置场压倒潜力项，
        几乎所有路径都被强制压到 0。因此改为 SCIM 之后做后处理保底。

        对角项 Q[i,i] = -P[i]（越负越好，鼓励选中潜力高的路径）

        非对角项 Q[i,j]（路径 i 和 j 同时入选的冗余惩罚）：
            = λ_sim  * Jaccard 状态空间相似度
            + λ_val  * 价值加权相似度
        """
        N = len(paths)

        # ---- 状态频率（用于唯一性计算）----
        state_freq = {}
        for ps in path_sets:
            for s in ps:
                state_freq[s] = state_freq.get(s, 0) + 1

        # ---- 深度分布（用于保护深层 frontier）----
        path_lengths = np.array([len(p) for p in paths], dtype=float)
        depth_rank = self._robust_normalize(path_lengths)
        max_depth = max(path_lengths) if len(path_lengths) > 0 else 1.0

        # ---- 路径级统计：value 只在同深度段内比较，避免浅层统计天然占优 ----
        path_value, path_frontier, path_explore = [], [], []
        path_novelty, path_depth, path_selectability, path_closed, path_penalty = [], [], [], [], []
        # ---- 构造 P[i]（对角潜力）----
        for i, (leaf, path) in enumerate(zip(leaves, paths)):
            vals = np.array([
                getattr(n, '_raw_subtree_value', getattr(n, 'subtree_value', 0.0))
                for n in path
            ], dtype=float)
            if vals.size == 0:
                vals = np.array([0.0])
            best_val = float(vals.max())
            top_k = max(1, int(math.ceil(len(vals) * 0.25)))
            top_mean = float(np.sort(vals)[-top_k:].mean())
            parent_val = (
                getattr(leaf.parent, '_raw_subtree_value', 0.0)
                if leaf.parent is not None else 0.0
            )
            frontier_val = max(getattr(leaf, '_raw_value', 0.0), parent_val)

            novelty = np.mean([
                1.0 / state_freq[s]
                for s in path_sets[i]
            ]) if path_sets[i] else 0.0
            depth_score = math.log1p(len(path)) / max(math.log1p(max_depth), 1e-6)
            min_visit = min(getattr(n, 'subtree_visitation', 0.0) for n in path)
            explore = 1.0 / math.sqrt(min_visit + 1.0)
            margins = []
            for child in path:
                parent = child.parent
                if parent is None:
                    continue
                total_vis = (
                    parent.visitation
                    + sum(c.subtree_visitation for c in parent.children.values())
                )

                def local_ucb(v):
                    return math.sqrt(2.0 * math.log(max(total_vis, 2)) / max(v, 1e-2))

                child_score = child.subtree_value + local_ucb(child.subtree_visitation)
                choices = [parent.value + local_ucb(parent.visitation)]
                for sibling in parent.children.values():
                    if getattr(sibling, 'edge_label', None) == 'no goals':
                        continue
                    choices.append(sibling.subtree_value + local_ucb(sibling.subtree_visitation))
                margins.append(child_score - max(choices))
            selectability = min(margins) if margins else 0.0
            avg_penalty = np.mean([getattr(n, '_soft_penalty', 0.0) for n in path])

            path_value.append(0.65 * best_val + 0.35 * top_mean)
            path_frontier.append(frontier_val)
            path_explore.append(explore)
            path_novelty.append(novelty)
            path_depth.append(depth_score)
            path_selectability.append(selectability)
            path_closed.append(1.0 if getattr(leaf, 'edge_label', None) == 'no goals' else 0.0)
            path_penalty.append(avg_penalty)

        value_n    = self._depth_stratified_normalize(np.array(path_value), depth_rank)
        frontier_n = self._robust_normalize(np.array(path_frontier))
        explore_n  = self._robust_normalize(np.array(path_explore))
        novelty_n  = self._robust_normalize(np.array(path_novelty))
        depth_n    = depth_rank
        select_n   = self._robust_normalize(np.array(path_selectability))
        closed_n   = np.array(path_closed, dtype=float)
        penalty_n  = self._robust_normalize(np.array(path_penalty))

        # Favor paths that are both promising and still reachable by the current RMaxTS policy.
        P = (
            0.65 * value_n
            + 0.25 * frontier_n
            + 0.15 * explore_n
            + 0.25 * novelty_n
            + 0.08 * depth_n
            + 0.45 * select_n
            - 0.20 * penalty_n
            - 0.50 * closed_n
        )
        P = np.maximum(P, 1e-4)
        Pn = self._robust_normalize(P)

        # ---- 构造 Q 矩阵（无 K-target 约束）----
        Q = np.zeros((N, N))
        for i in range(N):
            Q[i, i] = -P[i]   # 纯潜力项，无约束偏置

        # 非对角惩罚归一化系数：使总惩罚与 P[i] 同量级，消除随 N 的线性爆炸
        scale = 1.0 / max(N - 1, 1)

        for i in range(N):
            for j in range(i + 1, N):
                union   = len(path_sets[i] | path_sets[j])
                inter   = len(path_sets[i] & path_sets[j])
                jaccard = inter / max(union, 1)

                # Similar deep paths often share a useful proof prefix. Penalize them less.
                deep_pair = 0.5 * (depth_rank[i] + depth_rank[j])
                low_potential_weight = 1.0 - 0.5 * (Pn[i] + Pn[j])
                low_potential_weight *= (1.0 - 0.5 * deep_pair)
                low_potential_weight = float(np.clip(low_potential_weight, 0.15, 1.0))
                value_gap = abs(Pn[i] - Pn[j])

                sim_penalty  = self.lambda_sim * jaccard * low_potential_weight
                val_penalty  = self.lambda_value_weight * jaccard * value_gap

                Q[i, j] = Q[j, i] = (sim_penalty + val_penalty) * scale

        if self.qubo_cardinality_weight > 0.0 and N > 1:
            target_k = self._target_keep_count(N)
            A = self.qubo_cardinality_weight * max(float(np.mean(P)), 1e-6) / max(N, 1)
            for i in range(N):
                Q[i, i] += A * (1.0 - 2.0 * target_k)
            for i in range(N):
                for j in range(i + 1, N):
                    Q[i, j] += A
                    Q[j, i] += A

        return Q, P

    def _build_qubo_matrix(self, leaves, paths, path_sets) -> np.ndarray:
        """Build a weighted maximum-coverage QUBO over frontier paths."""
        N = len(paths)
        if N == 0:
            return np.zeros((0, 0)), np.zeros(0)

        path_lengths = np.array([len(p) for p in paths], dtype=float)
        depth_rank = self._robust_normalize(path_lengths)
        tail_len = max(1, int(self.qubo_prior_tail))

        coverage_maps = []
        atom_df = {}
        path_value, path_frontier, path_explore = [], [], []
        path_novelty, path_selectability, path_closed, path_penalty = [], [], [], []

        for i, (leaf, path) in enumerate(zip(leaves, paths)):
            atoms = {}

            def add_atom(atom, weight):
                atoms[atom] = max(float(weight), atoms.get(atom, 0.0))

            depth_bin = int(min(self.qubo_depth_bins - 1, max(0, depth_rank[i] * self.qubo_depth_bins)))
            add_atom(('depth', depth_bin), 0.7)
            if leaf.parent is not None and getattr(leaf, 'edge_label', None):
                add_atom(('branch', id(leaf.parent), leaf.edge_label), 1.1)

            for k, node in enumerate(path):
                edge = getattr(node, 'edge_label', None)
                if not edge:
                    continue
                pos = (k + 1) / max(len(path), 1)
                add_atom(('goal', edge), 0.20 + 0.20 * pos)
                if k > 0:
                    prev = getattr(path[k - 1], 'edge_label', None)
                    if prev:
                        add_atom(('transition', prev, edge), 0.45 + 0.25 * pos)
                if k >= len(path) - tail_len:
                    add_atom(('tail', edge), 1.35 + 0.45 * pos)

            coverage_maps.append(atoms)
            for atom in atoms:
                atom_df[atom] = atom_df.get(atom, 0) + 1

            vals = np.array([
                getattr(n, '_raw_subtree_value', getattr(n, 'subtree_value', 0.0))
                for n in path
            ], dtype=float)
            if vals.size == 0:
                vals = np.array([0.0])
            best_val = float(vals.max())
            top_k = max(1, int(math.ceil(len(vals) * 0.25)))
            top_mean = float(np.sort(vals)[-top_k:].mean())
            parent_val = (
                getattr(leaf.parent, '_raw_subtree_value', 0.0)
                if leaf.parent is not None else 0.0
            )
            frontier_val = max(getattr(leaf, '_raw_value', 0.0), parent_val)
            min_visit = min(getattr(n, 'subtree_visitation', 0.0) for n in path)
            explore = 1.0 / math.sqrt(min_visit + 1.0)

            margins = []
            for child in path:
                parent = child.parent
                if parent is None:
                    continue
                total_vis = (
                    parent.visitation
                    + sum(c.subtree_visitation for c in parent.children.values())
                )

                def local_ucb(v):
                    return math.sqrt(2.0 * math.log(max(total_vis, 2)) / max(v, 1e-2))

                child_score = child.subtree_value + local_ucb(child.subtree_visitation)
                choices = [parent.value + local_ucb(parent.visitation)]
                for sibling in parent.children.values():
                    if getattr(sibling, 'edge_label', None) == 'no goals':
                        continue
                    choices.append(sibling.subtree_value + local_ucb(sibling.subtree_visitation))
                margins.append(child_score - max(choices))

            path_value.append(0.65 * best_val + 0.35 * top_mean)
            path_frontier.append(frontier_val)
            path_explore.append(explore)
            path_novelty.append(sum(1 for atom in atoms if atom[0] in ('tail', 'branch')))
            path_selectability.append(min(margins) if margins else 0.0)
            path_closed.append(1.0 if getattr(leaf, 'edge_label', None) == 'no goals' else 0.0)
            path_penalty.append(float(np.mean([getattr(n, '_soft_penalty', 0.0) for n in path])))

        atom_weight = {}
        for atom, df in atom_df.items():
            idf = math.log((N + 1.0) / (df + 1.0)) + 1.0
            kind_weight = {
                'tail': 1.45,
                'transition': 1.20,
                'branch': 1.15,
                'goal': 0.60,
                'depth': 0.55,
            }.get(atom[0], 1.0)
            atom_weight[atom] = idf * kind_weight

        path_cover = np.array([
            sum(atom_weight[a] * w for a, w in atoms.items()) / (max(len(atoms), 1) ** 0.75)
            for atoms in coverage_maps
        ], dtype=float)
        cover_n    = self._robust_normalize(path_cover)
        value_n    = self._depth_stratified_normalize(np.array(path_value), depth_rank)
        frontier_n = self._robust_normalize(np.array(path_frontier))
        explore_n  = self._robust_normalize(np.array(path_explore))
        novelty_n  = self._robust_normalize(np.array(path_novelty))
        select_n   = self._robust_normalize(np.array(path_selectability))
        closed_n   = np.array(path_closed, dtype=float)
        penalty_n  = self._robust_normalize(np.array(path_penalty))

        P = (
            0.75 * cover_n
            + 0.45 * value_n
            + 0.15 * frontier_n
            + 0.10 * explore_n
            + 0.15 * novelty_n
            + 0.08 * depth_rank
            + 0.25 * select_n
            - 0.15 * penalty_n
            - 0.50 * closed_n
        )
        P = np.maximum(P, 1e-4)
        Pn = self._robust_normalize(P)

        Q = np.zeros((N, N))
        for i in range(N):
            Q[i, i] = -P[i] - self.qubo_cover_weight * cover_n[i]

        scale = 1.0 / max(N - 1, 1)
        high_threshold = float(np.median(Pn))
        for i in range(N):
            for j in range(i + 1, N):
                ai, aj = coverage_maps[i], coverage_maps[j]
                keys = set(ai) | set(aj)
                inter = union = tail_inter = tail_union = 0.0
                for atom in keys:
                    wi = ai.get(atom, 0.0)
                    wj = aj.get(atom, 0.0)
                    aw = atom_weight.get(atom, 1.0)
                    inter += aw * min(wi, wj)
                    union += aw * max(wi, wj)
                    if atom[0] == 'tail':
                        tail_inter += aw * min(wi, wj)
                        tail_union += aw * max(wi, wj)
                redundancy = inter / max(union, 1e-9)
                tail_sim = tail_inter / max(tail_union, 1e-9)

                complement = 0.0
                if Pn[i] >= high_threshold and Pn[j] >= high_threshold:
                    depth_gap = abs(depth_rank[i] - depth_rank[j])
                    complement = math.sqrt(Pn[i] * Pn[j]) * (1.0 - redundancy) * (
                        0.55 * depth_gap + 0.45 * (1.0 - tail_sim)
                    )

                pair_cost = (
                    self.qubo_cover_weight * redundancy
                    + self.qubo_redundancy_weight * redundancy
                    - self.qubo_complement_weight * complement
                )
                Q[i, j] = Q[j, i] = 0.5 * pair_cost * scale

        if self.qubo_cardinality_weight > 0.0 and N > 1:
            target_k = self._target_keep_count(N)
            A = self.qubo_cardinality_weight * max(float(np.mean(P)), 1e-6) / max(N, 1)
            for i in range(N):
                Q[i, i] += A * (1.0 - 2.0 * target_k)
            for i in range(N):
                for j in range(i + 1, N):
                    Q[i, j] += A
                    Q[j, i] += A

        return Q, P

    def _node_observe_metrics(self, node):
        nodes = node.to_node_list()
        depths = [n['depth'] for n in nodes]
        leaves = [n for n in nodes if len(n.children) == 0]
        return dict(
            subtree_nodes=len(nodes),
            subtree_leaves=len(leaves),
            max_depth=max(depths) if depths else node['depth'],
            subtree_visitation=float(getattr(node, 'subtree_visitation', 0.0)),
            subtree_value=float(getattr(node, '_raw_subtree_value', getattr(node, 'subtree_value', 0.0))),
        )

    @staticmethod
    def _safe_corr(xs, ys):
        if len(xs) < 2:
            return 0.0
        x = np.asarray(xs, dtype=float)
        y = np.asarray(ys, dtype=float)
        if np.std(x) < 1e-12 or np.std(y) < 1e-12:
            return 0.0
        return float(np.corrcoef(x, y)[0, 1])

    def _write_observe_record(self, record: dict):
        if self._observe_path is None:
            return
        try:
            with open(self._observe_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(record, ensure_ascii=False) + '\n')
        except Exception as e:
            self.process_print(f'[QUBO observe 写入失败，已跳过] {e}')

    def _finalize_pending_observation(self, sample_count: int):
        obs = self._pending_observation
        if obs is None:
            return

        selected, unselected = [], []
        examples = []
        for item in obs['items']:
            node = item['node']
            before = item['before']
            after = self._node_observe_metrics(node)
            delta = dict(
                selected=item['selected'],
                depth=item['depth'],
                p_score=item['p_score'],
                subtree_nodes_delta=after['subtree_nodes'] - before['subtree_nodes'],
                subtree_leaves_delta=after['subtree_leaves'] - before['subtree_leaves'],
                max_depth_delta=after['max_depth'] - before['max_depth'],
                subtree_visitation_delta=after['subtree_visitation'] - before['subtree_visitation'],
                subtree_value_after=after['subtree_value'],
            )
            (selected if item['selected'] else unselected).append(delta)
            examples.append(delta)

        def summarize(items):
            if not items:
                return dict(count=0)
            return dict(
                count=len(items),
                depth_mean=float(np.mean([x['depth'] for x in items])),
                depth_median=float(np.median([x['depth'] for x in items])),
                p_mean=float(np.mean([x['p_score'] for x in items])),
                nodes_delta_mean=float(np.mean([x['subtree_nodes_delta'] for x in items])),
                leaves_delta_mean=float(np.mean([x['subtree_leaves_delta'] for x in items])),
                max_depth_delta_mean=float(np.mean([x['max_depth_delta'] for x in items])),
                visitation_delta_mean=float(np.mean([x['subtree_visitation_delta'] for x in items])),
                expanded_frac=float(np.mean([x['subtree_nodes_delta'] > 0 for x in items])),
                depth_grew_frac=float(np.mean([x['max_depth_delta'] > 0 for x in items])),
            )

        selected_depth = [x['depth'] for x in selected]
        unselected_depth = [x['depth'] for x in unselected]
        record = dict(
            type='qubo_observation_result',
            start_sample=obs['sample_count'],
            end_sample=sample_count,
            interval_samples=sample_count - obs['sample_count'],
            paths_total=obs['paths_total'],
            target_keep=obs['target_keep'],
            selected_count=len(selected),
            unselected_count=len(unselected),
            p_depth_corr=obs['p_depth_corr'],
            selected_summary=summarize(selected),
            unselected_summary=summarize(unselected),
            selected_depth_median=float(np.median(selected_depth)) if selected_depth else 0.0,
            unselected_depth_median=float(np.median(unselected_depth)) if unselected_depth else 0.0,
            top_examples=sorted(
                examples,
                key=lambda x: (x['subtree_nodes_delta'], x['max_depth_delta'], x['p_score']),
                reverse=True
            )[:self.observe_top_examples],
        )
        self._write_observe_record(record)
        self.process_print(
            '[QUBO-Observe] result '
            f"{obs['sample_count']}->{sample_count} "
            f"sel_expand={record['selected_summary'].get('expanded_frac', 0):.3f} "
            f"unsel_expand={record['unselected_summary'].get('expanded_frac', 0):.3f} "
            f"sel_nodes_delta={record['selected_summary'].get('nodes_delta_mean', 0):.2f} "
            f"unsel_nodes_delta={record['unselected_summary'].get('nodes_delta_mean', 0):.2f}"
        )
        self._pending_observation = None

    # ==========================================================
    # 全局 QUBO 观察（低频，不改变搜索）
    # ==========================================================
    def _global_qubo_pruning(self, viz_dir: str, sample_count: int):
        self._finalize_pending_observation(sample_count)

        leaves, paths = self._collect_leaf_paths()
        N = len(paths)
        if N < 2:
            return

        path_sets = [
            set(n.edge_label for n in p if n.edge_label)
            for p in paths
        ]

        if self.enable_tree_viz:
            TreeVisualizer.draw_tree(
                self.root,
                os.path.join(viz_dir, f'tree_{sample_count}_before'),
                title=f'Before QUBO Pruning (sample={sample_count})',
                complete_nodes=self._complete_nodes,
            )

        # 构造 QUBO 矩阵
        Q, P = self._build_qubo_matrix(leaves, paths, path_sets)
        target_k = self._target_keep_count(N)

        # SCIM 求解（多次重启）
        x = SCIMSolver.solve(Q, n_restarts=self.scim_restarts)
        x = self._repair_solution_to_target(Q, x, target_k)

        path_lengths = np.array([len(p) for p in paths], dtype=float)
        selected_depths = path_lengths[x == 1.0]
        unselected_depths = path_lengths[x == 0.0]

        items = []
        for i in range(N):
            leaf = leaves[i]
            items.append(dict(
                node=leaf,
                selected=bool(x[i] == 1.0),
                depth=int(path_lengths[i]),
                p_score=float(P[i]),
                before=self._node_observe_metrics(leaf),
            ))
        self._pending_observation = dict(
            sample_count=sample_count,
            paths_total=N,
            target_keep=target_k,
            p_depth_corr=self._safe_corr(P, path_lengths),
            items=items,
        )

        if self.enable_tree_viz:
            TreeVisualizer.draw_tree(
                self.root,
                os.path.join(viz_dir, f'tree_{sample_count}_after'),
                title=f'After QUBO Observe (sample={sample_count})',
                complete_nodes=self._complete_nodes,
            )

        paths_kept   = int(x.sum())
        paths_pruned = N - paths_kept
        self.process_print('=' * 55)
        self.process_print(f'[QUBO-Observe] sample={sample_count}')
        self.process_print(f'  路径总数: {N}  |  目标选中: {target_k}  |  实际选中: {paths_kept}  |  未选中: {paths_pruned}')
        self.process_print(f'  深度中位数: selected={float(np.median(selected_depths)) if len(selected_depths) else 0:.1f}  unselected={float(np.median(unselected_depths)) if len(unselected_depths) else 0:.1f}')
        self.process_print(f'  P-depth corr: {self._safe_corr(P, path_lengths):.3f}')
        self.process_print(f'  潜力分P: min={float(P.min()):.3f} mean={float(P.mean()):.3f} max={float(P.max()):.3f}')
        self.process_print(f'  QUBO 能量: {float(x @ Q @ x):.4f}')
        self.process_print('=' * 55)

    # ==========================================================
    # 自适应全局剪枝间隔
    # ==========================================================
    def _apply_qubo_prior(self, paths, x, P):
        for key in list(self._qubo_prior):
            self._qubo_prior[key] *= self.qubo_prior_decay
            if self._qubo_prior[key] < 1e-4:
                del self._qubo_prior[key]

        if len(paths) == 0:
            return 0

        p_norm = self._robust_normalize(np.asarray(P, dtype=float))
        tail_len = max(1, int(self.qubo_prior_tail))
        updates = 0
        for i, path in enumerate(paths):
            if x[i] != 1.0 or not path:
                continue
            amount = self.qubo_prior_base * (0.5 + 0.5 * float(p_norm[i]))
            amount = min(amount, self.qubo_prior_max)
            for node in path[-tail_len:]:
                if getattr(node, 'edge_label', None) == 'no goals':
                    continue
                key = id(node)
                self._qubo_prior[key] = min(
                    self.qubo_prior_max,
                    max(self._qubo_prior.get(key, 0.0), amount),
                )
                updates += 1
        return updates

    def _global_qubo_pruning(self, viz_dir: str, sample_count: int):
        leaves, paths = self._collect_leaf_paths()
        N = len(paths)
        if N < 2:
            return

        path_sets = [
            set(n.edge_label for n in p if n.edge_label)
            for p in paths
        ]

        if self.enable_tree_viz:
            TreeVisualizer.draw_tree(
                self.root,
                os.path.join(viz_dir, f'tree_{sample_count}_before'),
                title=f'Before QUBO Coverage (sample={sample_count})',
                complete_nodes=self._complete_nodes,
            )

        Q, P = self._build_qubo_matrix(leaves, paths, path_sets)
        target_k = self._target_keep_count(N)
        x = SCIMSolver.solve(Q, n_restarts=self.scim_restarts)
        x = self._repair_solution_to_target(Q, x, target_k)
        prior_updates = self._apply_qubo_prior(paths, x, P)

        if self.enable_tree_viz:
            TreeVisualizer.draw_tree(
                self.root,
                os.path.join(viz_dir, f'tree_{sample_count}_after'),
                title=f'After QUBO Coverage (sample={sample_count})',
                complete_nodes=self._complete_nodes,
            )

        path_lengths = np.array([len(p) for p in paths], dtype=float)
        selected_depths = path_lengths[x == 1.0]
        unselected_depths = path_lengths[x == 0.0]
        self.process_print('=' * 55)
        self.process_print(f'[QUBO-Coverage v5] sample={sample_count}')
        self.process_print(
            f'  paths={N} target={target_k} selected={int(x.sum())} '
            f'prior_updates={prior_updates} active_priors={len(self._qubo_prior)}'
        )
        self.process_print(
            f'  depth median selected={float(np.median(selected_depths)) if len(selected_depths) else 0:.1f} '
            f'unselected={float(np.median(unselected_depths)) if len(unselected_depths) else 0:.1f}'
        )
        self.process_print(f'  P-depth corr: {self._safe_corr(P, path_lengths):.3f}')
        self.process_print(f'  QUBO energy: {float(x @ Q @ x):.4f}')
        self.process_print('=' * 55)

    def _update_pruning_interval(self, sample_count: int):
        growth = len(self.node_list) - self._last_prune_tree_size
        elapsed = max(sample_count - self._last_global_prune_count, 1)
        rate = growth / elapsed
        if rate > 1.5:
            self.pruning_interval = min(int(self.pruning_interval * 1.3), 512)
        elif rate < 0.3:
            self.pruning_interval = max(int(self.pruning_interval * 0.75), 64)
        self._last_prune_tree_size = len(self.node_list)
        self.process_print(
            f'[自适应间隔] 增长率={rate:.2f} → 下次全局剪枝间隔={self.pruning_interval}'
        )

    # ==========================================================
    # 主采样入口
    # ==========================================================
    def sample(self, data, prob_log_dir, **kwargs):
        self.ckpt_path = os.path.join(prob_log_dir, self.ckpt_filename)
        self._observe_path = None
        self._pending_observation = None
        self._qubo_prior = {}
        self.root, sample_count, yield_cache = self._tree_setup(data)
        self.node_list = self.root.to_node_list()

        viz_dir = os.path.join(prob_log_dir, 'tree_viz')
        os.makedirs(viz_dir, exist_ok=True)

        for proposal, info in yield_cache:
            yield proposal, info
        gc.collect()

        # 同步检查点中的计数器
        self._last_global_prune_count = (
            sample_count // self.pruning_interval
        ) * self.pruning_interval
        self._last_prune_tree_size = len(self.node_list)

        job_slots = [
            ConcurrentJob(self.algorithm_pipeline)
            for _ in range(self.concurrent_num)
        ]
        sample_budget = self.sample_num - sample_count if not yield_cache else 0

        while sample_budget > 0 or any(not j.is_idle() for j in job_slots):
            for job in job_slots:
                if job.is_idle() and sample_budget > 0:
                    node = self._select_node()
                    job.start(data=data, node=node)
                    sample_budget -= 1

                if not job.is_idle():
                    info = job.get_status()
                    if info is not None:
                        sample_count += 1

                        if info['result']['complete']:
                            proposal    = info['code']
                            sample_info = self._post_sample_info(
                                cost=sample_count,
                                tree_size=len(self.node_list),
                            )
                            yield_cache.append((proposal, sample_info))
                            yield proposal, sample_info

                        if sample_count % self.log_interval == 0:
                            active_pen = sum(
                                1 for n in self.node_list if n._soft_penalty > 0.1
                            )
                            self.process_print(
                                f'Progress: {sample_count}/{self.sample_num}  '
                                f'Tree: {len(self.node_list)}  '
                                f'SoftPenalized: {active_pen}'
                            )

                        # ---- 全局 QUBO 剪枝：低频，无 STW ----
                        if (sample_count - self._last_global_prune_count
                                >= self.pruning_interval):
                            try:
                                self._global_qubo_pruning(viz_dir, sample_count)
                                self._update_pruning_interval(sample_count)
                            except Exception as e:
                                # QUBO 剪枝失败不应阻断主流程（尤其不能阻断停止逻辑）
                                self.process_print(f'[QUBO 剪枝异常，已跳过] {e}')
                            self._last_global_prune_count = sample_count

                        # ---- 检查点保存 ----
                        if sample_count % self.ckpt_interval == 0:
                            # 【修复】先设置 sample_budget，再保存 checkpoint。
                            # 原顺序（先 _save_ckpt 后判断）存在致命问题：
                            # to_dict() 对深树做递归序列化，若触发 RecursionError
                            # 或任何 pickle/IO 异常，_save_ckpt 会抛出，
                            # 导致下方的 sample_budget = 0 永远执行不到，
                            # 算法即使已找到完整证明也无法停止。
                            if yield_cache:
                                sample_budget = 0
                            try:
                                self._save_ckpt(dict(
                                    root=self.root.to_dict(),
                                    sample_count=sample_count,
                                    yield_cache=yield_cache,
                                ))
                            except Exception as e:
                                self.process_print(f'[Checkpoint 保存失败，已跳过] {e}')

            time.sleep(0.1)

        try:
            self._finalize_pending_observation(sample_count)
            self._save_ckpt(dict(
                root=self.root.to_dict(),
                sample_count=sample_count,
                yield_cache=yield_cache,
            ))
        except Exception as e:
            self.process_print(f'[最终 Checkpoint 保存失败] {e}')
