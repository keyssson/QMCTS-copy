import os
import gc
import time
import math
import random
import pickle
import subprocess

import numpy as np

from .base import SamplingAlgorithmBase
from prover.lean.proof import ProofSummarizer
from prover.utils import ConcurrentJob

# ==========================================
# TreeNode 类：代表搜索树中的一个“节点”
# ==========================================
class TreeNode(object):
    def __init__(self, parent=None, code=None, **kwargs):
        self.parent = parent          # 父节点
        self.children = dict()        # 子节点，Key 通常是证明的状态描述
        self._info = {key: val for key, val in kwargs.items()} # 存储统计信息（奖励、访问次数等）
        if code is not None:
            self.update_code(code)    # 存储到达这个状态所用的代码
        
        # 初始化统计指标
        if '_discounted_rewards' not in self._info:
            self._info['_discounted_rewards'] = 0.0      # 当前节点获得的折现奖励
        if '_discounted_visitation' not in self._info:
            self._info['_discounted_visitation'] = 0.0   # 当前节点的折现访问次数
        if '_subtree_discounted_rewards' not in self._info:
            self._info['_subtree_discounted_rewards'] = 0.0 # 整个子树的折现奖励
        if '_subtree_discounted_visitation' not in self._info:
            self._info['_subtree_discounted_visitation'] = 0.0 # 整个子树的折现访问次数
            
        self._num_running_jobs = 0            # 当前节点正在进行的任务数
        self._subtree_num_running_jobs = 0    # 整个子树正在进行的任务数
        self._update_value(gamma=0.0)         # 计算节点的初始评估值

    @property
    def code(self):
        # 如果这个状态有多种代码表达方式，随机选一个
        return random.choice(self._info['_code_list'])

    def update_code(self, code):
        # 记录能到达这个证明状态的代码（可能有多种写法）
        if '_code_list' not in self._info:
            self._info['_code_list'] = []
        if code not in self._info['_code_list']:
            self._info['_code_list'].append(code)
    
    def __getitem__(self, key):
        return self._info[key]
    
    def to_node_list(self):
        # 递归地把树上的所有节点变成一个列表，方便遍历
        return sum([child.to_node_list() for _, child in self.children.items()], start=[self])
    
    def to_dict(self):
        # 将树结构转化为字典，方便存入硬盘（序列化）
        return dict(
            info=self._info,
            children={
                edge: child_node.to_dict()
                for edge, child_node in self.children.items()
            }
        )
    
    @classmethod
    # 从字典中恢复树结构（反序列化）
    def from_dict(cls, dict_data, parent=None):
        node = cls(
            parent=parent,
            **dict_data['info'],
        )
        node.children = {
            edge: cls.from_dict(child_dict, parent=node)
            for edge, child_dict in dict_data['children'].items()
        }
        return node
    
    # algorithm supports
    def update_reward(self, reward, gamma, first_node=True):
        # 当某次尝试结束时，把奖励（是否发现了新知识）沿着树向上回传
        if first_node:
            # 更新当前节点的奖励
            self._info['_discounted_rewards'] = self._info['_discounted_rewards'] * gamma + reward
            self._info['_discounted_visitation'] = self._info['_discounted_visitation'] * gamma + 1.0
        # 更新包含子树的整体奖励
        self._info['_subtree_discounted_rewards'] = self._info['_subtree_discounted_rewards'] * gamma + reward
        self._info['_subtree_discounted_visitation'] = self._info['_subtree_discounted_visitation'] * gamma + 1.0
        self._update_value(gamma)
        if self.parent is not None:
            # 递归向上通知父节点
            self.parent.update_reward(reward, gamma, first_node=False)
    
    # 记录该节点开始了一个异步任务
    def start_new_job(self, gamma, first_node=True):
        if first_node:
            self._num_running_jobs += 1
        self._subtree_num_running_jobs += 1
        self._update_value(gamma)
        if self.parent is not None:
            self.parent.start_new_job(gamma, first_node=False)
    
    # 记录该节点的一个异步任务完成了
    def complete_job(self, gamma, first_node=True):
        if first_node:
            self._num_running_jobs -= 1
        self._subtree_num_running_jobs -= 1
        self._update_value(gamma)
        if self.parent is not None:
            self.parent.complete_job(gamma, first_node=False)
    
    def _update_value(self, gamma):
        # 核心：计算当前节点的“胜率”或“评估值”
        # 使用了虚拟折现，考虑到并行任务还没回来，需要给它一点占位
        discounted_rewards = self._info['_discounted_rewards'] * (gamma ** self._num_running_jobs)
        discounted_visitation = \
            self._info['_discounted_visitation'] * (gamma ** self._num_running_jobs) \
            + (1.0 - (gamma ** self._num_running_jobs)) / (1.0 - gamma)
        self.value = discounted_rewards / max(discounted_visitation, 1e-2)
        self.visitation = discounted_visitation

        # 计算子树整体的价值
        subtree_discounted_rewards = self._info['_subtree_discounted_rewards'] * (gamma ** self._subtree_num_running_jobs)
        subtree_discounted_visitation = \
            self._info['_subtree_discounted_visitation'] * (gamma ** self._subtree_num_running_jobs) \
            + (1.0 - (gamma ** self._subtree_num_running_jobs)) / (1.0 - gamma)
        self.subtree_value = subtree_discounted_rewards / max(subtree_discounted_visitation, 1e-2)
        self.subtree_visitation = subtree_discounted_visitation


# ==========================================
# RMaxTS 类：主算法逻辑
# ==========================================
class RMaxTS(SamplingAlgorithmBase):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.gamma = self.cfg.get('gamma', 0.99)       # 折现因子
        self.sample_num = self.cfg.get('sample_num', 6400) # 最大尝试次数
        self.concurrent_num = self.cfg.get('concurrent_num', 32) # 同时进行的并行任务数
        self.tactic_state_comment = self.cfg.get('tactic_state_comment', True) # 是否在提示词中加入状态注释
        self.ckpt_interval = self.cfg.get('ckpt_interval', 128) # 每隔多少次保存一次进度
        self.ckpt_filename = 'checkpoint.pkl'

        # --- 新增 QUBO 配置 ---
        self.qubo_interval = self.cfg.get('qubo_interval', 10) # 每 10 次普通采样触发一次 QUBO
        self.qubo_n = self.cfg.get('qubo_n', 8)               # 第一层候选数量 (x_i)
        self.qubo_m = self.cfg.get('qubo_m', 4)               # 第二层候选数量 (y_ij)
        self.qubo_a = self.cfg.get('qubo_a', 10.0)            # 约束 A (One-hot)
        self.qubo_b = self.cfg.get('qubo_b', 10.0)            # 约束 B (一致性)
        self.expand_counter = 0

        self.node_cls = TreeNode
        # 算法的三个步骤：1. 生成代码 -> 2. 解析代码 -> 3. 总结结果并更新树
        self.algorithm_pipeline = [
            self._tactic_tree_generate_proof,
            self._tactic_tree_parse_proof,
            self._rmax_exploration_summarize_results,
        ]
    
    # basic supports
    def _save_ckpt(self, ckpt_dict: dict):
        # 保存搜素树的进度，防止程序崩溃或为了断点续传
        if os.path.exists(self.ckpt_path):
            subprocess.run(['cp', self.ckpt_path, self.ckpt_path + '.backup']) # 先备份
        with open(self.ckpt_path, 'wb') as pkl_f:
            pickle.dump(ckpt_dict, pkl_f)
    
    # tree structure supports
    def _tree_setup(self, data):
        # initialize tree
        ckpt_info = None
        for _ckpt_path in [self.ckpt_path, self.ckpt_path + '.backup']:
            if os.path.exists(_ckpt_path):
                try:
                    with open(_ckpt_path, 'rb') as pkl_f:
                        ckpt_info = pickle.load(pkl_f)
                except:
                    self.process_print(f'Checkpoint saved at {_ckpt_path} is broken.')
        if ckpt_info is not None:
            root = self.node_cls.from_dict(ckpt_info['root'])
            sample_count = ckpt_info['sample_count']
            yield_cache = ckpt_info['yield_cache']
            self.process_print(f'Load checkpoint from sample_count={sample_count}')
        else:
            # 零基础开始，建立根节点
            root = self.node_cls(code=dict(tactic_code=str(), state_comment=str()), depth=0)
            sample_count = 0
            yield_cache = []
        
        # compile the root node with `sorry`
        self.proof_summarizer = ProofSummarizer(data=data, scheduler=self.scheduler)
        root_sorry = self.proof_summarizer.analyze('  sorry', require_verification=True)
        assert root_sorry.result['pass'], "Cannot parse a `sorry` tactic on root."
        self.root_goal = root_sorry.result['sorries'][-1]['goal']

        # other initialization
        self._last_selected_node = root
        
        return root, sample_count, yield_cache
    
    def _tree_new_child(self, parent):
        return self.node_cls(
            parent=parent,
            depth=parent['depth'] + 1,
        )
    
    def _tree_step(self, node, edge, code):
        # 走一步：如果在当前状态下写了某段代码，产生了新状态，就建立新节点
        if edge not in node.children:
            new_node = self._tree_new_child(node)
            node.children[edge] = new_node
            self.node_list.append(new_node)
        child_node = node.children[edge]
        child_node.update_code(code)
        return child_node
    
    def _tree_update(self, proof):
        # 根据 Lean 裁判返回的证明轨迹，更新树结构
        node_walk, partial_code = self.root, str()
        # node_walk 是一个“游标”，初始指向本次搜索开始的那个节点
        segments = proof.segmentation()
        # segmentation将全量证明切分为多个info对象（每个info代表一个tactic及其产生的goal）
        prev_goal = self.root_goal
        for info in segments:
            partial_code += info.tactic_code
            code = partial_code + info.state_comment if self.tactic_state_comment else partial_code
            # 如果代码没超过模型长度限制，就顺着树往下走或添加新分支
            if self._encode_length(code) < self.max_tokens:
                if info.goal != prev_goal: # 如果这个 Tactic 改变了数学状态
                    node_walk = self._tree_step(
                        node=node_walk, edge=info.goal,
                        code=dict(tactic_code=partial_code, state_comment=info.state_comment)
                    )# 在当前node_walk下方创建一个子节点，当前节点作为父节点，状态作为连接边
                    prev_goal = info.goal
        return node_walk # 返回最终到达的节点
    
    # algorithm pipeline
    def _select_node(self):
        # 核心逻辑：在树中选择一个最有潜力的节点进行下一步尝试
        # 这就是 MCTS 中的“选择”步骤，使用了 UCB 算法平衡“探索未知”与“利用已知”
        node = self.root
        while len(node.children) > 0:
            num_choice = 1 + len(node.children)
            total_visitation = node.visitation + np.sum([child.subtree_visitation for _, child in node.children.items()])
            
            # 霍夫丁不等式 UCB 公式
            def hoeffding_ucb(node_visitation):
                return math.sqrt(2.0 * math.log(max(total_visitation, 2)) / max(node_visitation, 1e-2))
            
            # 计算候选列表：要么留在当前节点继续写，要么跳到某个子节点
            choice_list = [(node.value + hoeffding_ucb(node.visitation), None)]
            for _, child in node.children.items():
                choice_list.append((child.subtree_value + hoeffding_ucb(child.subtree_visitation), child))
            choice_list.sort(reverse=True, key=lambda x: x[0])
            if choice_list[0][1] is None:
                # 得分最高的是留在当前节点
                node.start_new_job(gamma=self.gamma)
                return node
            else:
                # 得分最高的是深入子节点
                node = choice_list[0][1]
        node.start_new_job(gamma=self.gamma)
        return node
    
    # --- 步骤 1: 让模型写代码 ---
    def _tactic_tree_generate_proof(self, data, node):
        code_prefix = node.code
        extra_prompt = code_prefix['tactic_code']
        if self.tactic_state_comment:
            extra_prompt += code_prefix['state_comment'] # 把当前状态作为上下文给 AI
        return dict(
            node=node,
            code_prefix=code_prefix,
            generator_request_id=self.scheduler.generator_submit_request(
                self._preprocess_data({**data, '_extra_prompt': extra_prompt}),
            ),
        )
    
    # --- 步骤 2: 把代码交给 Lean 裁判 ---
    def _tactic_tree_parse_proof(self, node, code_prefix, generator_request_id):
        code = self.scheduler.generator_get_request_status(generator_request_id)
        if code is None:
            return None
        code = code_prefix['tactic_code'] + code
        proof = self.proof_summarizer.analyze(code, require_verification=True)
        return dict(node=node, proof=proof)
    
    # --- 步骤 3: 收集奖励并更新搜索树 ---
    def _rmax_exploration_summarize_results(self, node, proof):
        if not proof.is_result_ready():
            return None
        
        num_nodes_before = len(self.node_list)
        self._tree_update(proof) # 把新跑通的路径加到树里
        
        # RMax 奖励的核心：如果这次尝试发现了新节点（新状态），就给 1 分奖励
        node.update_reward(int(len(self.node_list) > num_nodes_before), gamma=self.gamma)
        node.complete_job(gamma=self.gamma)
        
        return dict(
            code=proof.cleaned_code,
            result=proof.result,
        )
    
    
        """真正的 QUBO 扩展逻辑"""
        n, m = self.qubo_n, self.qubo_m
        self.process_print(f"QUBO-Expand: 对节点 {node['depth']} 进行两层前瞻...")

        # --- 第一层：x_i ---
        # 我们一次性提交 n 个请求，利用 vLLM 的 Batch 推理
        req_ids_x = [self.scheduler.generator_submit_request(self._preprocess_data({**data, '_extra_prompt': node.code['tactic_code'] + node.code['state_comment']})) for _ in range(n)]
        x_gen_codes = self.scheduler.get_all_request_outputs(req_ids_x)
        
        # 验证 x_i
        x_proofs = [self.proof_summarizer.analyze(node.code['tactic_code'] + code, require_verification=True) for code in x_gen_codes]
        x_results = [self.scheduler.verifier_get_request_outputs(p._verifier_request_id) for p in x_proofs]
        
        # 筛选有效的 x
        valid_x_info = [] # 存储 (index, proof, next_state_prompt)
        for i, res in enumerate(x_results):
            if res['pass']:
                # 提取这一步产生的 tactic 状态作为下一层的 Prompt
                segments = x_proofs[i].segmentation(res)
                if segments:
                    next_prompt = node.code['tactic_code'] + segments[0].tactic_code + segments[0].state_comment
                    valid_x_info.append({'idx': i, 'proof': x_proofs[i], 'prompt': next_prompt, 'val': 0.1})

        if not valid_x_info: return None

        # --- 第二层：y_ij ---
        all_y_results = [] # 存储 y 的表现
        m_list = []
        
        for x_item in valid_x_info:
            req_ids_y = [self.scheduler.generator_submit_request(self._preprocess_data({**data, '_extra_prompt': x_item['prompt']})) for _ in range(m)]
            y_gen_codes = self.scheduler.get_all_request_outputs(req_ids_y)
            
            y_proofs = [self.proof_summarizer.analyze(x_item['prompt'] + code, require_verification=True) for code in y_gen_codes]
            y_res_list = [self.scheduler.verifier_get_request_outputs(p._verifier_request_id) for p in y_proofs]
            
            # 记录有效的 y 数量
            valid_y_count = sum([1 for r in y_res_list if r['pass']])
            all_y_results.append({'count': valid_y_count, 'results': y_res_list})
            m_list.append(len(y_res_list))

        # --- 构建 Q 矩阵 ---
        num_x = len(valid_x_info)
        x_idx, y_idx_groups, total_dim = get_qubo_indices(num_x, m_list)
        Q = np.zeros((total_dim, total_dim))

        # 惩罚项 A: (sum x_i - 1)^2
        A = self.qubo_a
        for i in range(num_x):
            Q[i, i] -= A
            for j in range(i + 1, num_x):
                Q[i, j] += 2 * A

        # 奖励项
        for i in range(num_x):
            # x_i 的基础奖励
            Q[i, i] -= valid_x_info[i]['val']
            
            # y_ij 的贡献
            y_group = y_idx_groups[i]
            success_rate = all_y_results[i]['count'] / m
            for y_j in y_group:
                Q[y_j, y_j] -= 0.5 * success_rate # y 节点的潜力奖励
                Q[i, y_j] -= 0.3 * success_rate   # x-y 耦合奖励

        # --- 求解 ---
        sol = self._qubo_solve(Q)
        
        # 选出被选中的 x_i
        selected_x_idx = 0
        max_val = -1e9
        for i in range(num_x):
            if sol[i] > 0.5:
                selected_x_idx = i
                break
        else: # 如果没解出来，选 y 成功率最高的
            selected_x_idx = np.argmax([item['count'] for item in all_y_results])

        self.process_print(f"QUBO-Expand 决策完成：选择了第 {selected_x_idx} 个分支")
        return {'node': node, 'proof': valid_x_info[selected_x_idx]['proof']}

    def _solve_qubo(self, Q: np.ndarray) -> np.ndarray:
        """
        求解 QUBO 问题。由于变量数通常 < 50，模拟退火非常快。
        """
        n_vars = Q.shape[0]
        # 初始随机解
        best_s = np.random.randint(2, size=n_vars)
        def energy(s):
            return s.T @ Q @ s
        
        best_e = energy(best_s)
        current_s, current_e = best_s.copy(), best_e
        
        # 简单模拟退火
        temp = 1.0
        for _ in range(1000):
            idx = np.random.randint(n_vars)
            next_s = current_s.copy()
            next_s[idx] = 1 - next_s[idx]
            next_e = energy(next_s)
            
            if next_e < current_e or np.random.rand() < np.exp((current_e - next_e) / temp):
                current_s, current_e = next_s, next_e
                if current_e < best_e:
                    best_s, best_e = current_s.copy(), current_e
            temp *= 0.99
            
        return best_s

    def _run_qubo_expansion(self, data: dict, node: TreeNode) -> dict:
        """
        执行基于 QUBO 的两步扩展决策。
        """
        self.process_print(f"触发 QUBO-Expand 在节点深度 {node['depth']}")
        
        # --- Step 1: 获取第一层候选 (x_i) ---
        # 提交批量请求给 LLM
        req_ids_l1 = [
            self.scheduler.generator_submit_request(self._preprocess_data({**data, '_extra_prompt': node.code['tactic_code']}))
            for _ in range(self.qubo_n)
        ]
        t1_raw_outputs = self.scheduler.get_all_request_outputs(req_ids_l1)
        
        first_layer_candidates = [] # List of (tactic, proof_obj, value)
        
        # 批量验证第一层
        verifier_req_ids_l1 = []
        for raw_t in t1_raw_outputs:
            full_code = node.code['tactic_code'] + raw_t
            proof = self.proof_summarizer.analyze(full_code, require_verification=True)
            verifier_req_ids_l1.append(proof._verifier_request_id)
            first_layer_candidates.append({'tactic': raw_t, 'proof': proof})

        # 等待第一层验证结果
        l1_results = self.scheduler.verifier_get_all_request_outputs(verifier_req_ids_l1)
        
        # 过滤有效的并准备第二层
        valid_l1 = []
        for i, res in enumerate(l1_results):
            if res['pass']:
                # 获取该分支在树中对应的节点值（如果已存在）或默认奖励
                # 这里简单模拟：如果有子节点用子节点值，否则给基础分
                v_i = 0.5 # 默认值
                valid_l1.append({**first_layer_candidates[i], 'res': res, 'v_i': v_i})

        if not valid_l1:
            return None # 降级回普通搜索

        # --- Step 2: 获取第二层候选 (y_ij) ---
        all_l2_data = [] # (i, j, tactic, proof, value)
        success_counts = [0] * len(valid_l1)
        
        for i, l1_item in enumerate(valid_l1):
            # 基于第一层之后的状态，生成第二层候选
            l1_final_tactic = l1_item['tactic']
            req_ids_l2 = [
                self.scheduler.generator_submit_request(self._preprocess_data({**data, '_extra_prompt': node.code['tactic_code'] + l1_final_tactic}))
                for _ in range(self.qubo_m)
            ]
            t2_raw_outputs = self.scheduler.get_all_request_outputs(req_ids_l2)
            
            l2_verifier_reqs = []
            l2_candidate_proofs = []
            for raw_t2 in t2_raw_outputs:
                full_code_l2 = node.code['tactic_code'] + l1_final_tactic + raw_t2
                p2 = self.proof_summarizer.analyze(full_code_l2, require_verification=True)
                l2_verifier_reqs.append(p2._verifier_request_id)
                l2_candidate_proofs.append({'tactic': raw_t2, 'proof': p2})
            
            l2_results = self.scheduler.verifier_get_all_request_outputs(l2_verifier_reqs)
            
            l1_item['l2_candidates'] = []
            for j, res2 in enumerate(l2_results):
                if res2['pass']:
                    v_ij = 0.8 # 默认值
                    l1_item['l2_candidates'].append({'tactic': t2_raw_outputs[j], 'v_ij': v_ij})
                    success_counts[i] += 1

        # --- Step 3: 构建 Q 矩阵 ---
        # 索引计算
        n_l1 = len(valid_l1)
        # 总变量数 = n_l1 (x_i) + sum(m_i) (y_ij)
        y_offsets = []
        curr_idx = n_l1
        for item in valid_l1:
            y_offsets.append(curr_idx)
            curr_idx += len(item['l2_candidates'])
        
        total_vars = curr_idx
        Q = np.zeros((total_vars, total_vars))

        # 约束 A: sum(x_i) = 1  => A(sum x_i - 1)^2
        for i in range(n_l1):
            Q[i, i] -= self.qubo_a
            for j in range(i + 1, n_l1):
                Q[i, j] += 2 * self.qubo_a

        # 约束 B: sum(y_ij) = x_i => B(sum y_ij - x_i)^2
        for i in range(n_l1):
            xi = i
            l2_cands = valid_l1[i]['l2_candidates']
            y_start = y_offsets[i]
            # (sum y - x)^2 = (sum y)^2 + x^2 - 2x sum y
            Q[xi, xi] += self.qubo_b # x^2
            for j in range(len(l2_cands)):
                yj = y_start + j
                Q[yj, yj] += self.qubo_b # y^2
                Q[xi, yj] -= 2 * self.qubo_b # -2xy
                for k in range(j + 1, len(l2_cands)):
                    yk = y_start + k
                    Q[yj, yk] += 2 * self.qubo_b # 2y_j y_k

        # 目标项: -V_i * x_i - V_ij * y_ij + w_i * x_i * y_ij
        for i in range(n_l1):
            Q[i, i] -= valid_l1[i]['v_i']
            w_i = -success_counts[i]
            y_start = y_offsets[i]
            for j, cand2 in enumerate(valid_l1[i]['l2_candidates']):
                yj = y_start + j
                Q[yj, yj] -= cand2['v_ij']
                Q[i, yj] += w_i

        # --- Step 4: 求解并返回 ---
        sol = self._solve_qubo(Q)
        
        # 寻找选中的 x_i
        chosen_x = -1
        for i in range(n_l1):
            if sol[i] > 0.5:
                chosen_x = i
                break
        
        if chosen_x == -1: # 如果没解出来（约束太硬），选价值最高的
            chosen_x = np.argmax([item['v_i'] for item in valid_l1])

        return {
            'node': node,
            'proof': valid_l1[chosen_x]['proof']
        }

    # --- 外部调用接口：开始采样 ---
    def sample(self, data, prob_log_dir, **kwargs):
        self.ckpt_path = os.path.join(prob_log_dir, self.ckpt_filename)
        self.root, sample_count, yield_cache = self._tree_setup(data)
        self.node_list = self.root.to_node_list()
        
        # 如果之前已经找到了成功的证明，先吐出来
        for _proposal, _sample_info in yield_cache:
            yield _proposal, _sample_info
        gc.collect()

        # 初始化 32 个并行执行的“任务插槽”
        job_slots = [
            ConcurrentJob(self.algorithm_pipeline)
            for _ in range(self.concurrent_num)
        ]

        sample_budget = self.sample_num - sample_count if len(yield_cache) == 0 else 0
        while (sample_budget > 0) or any([not job.is_idle() for job in job_slots]):
            for job in job_slots:
                # 如果插槽空了且还有预算，就选个节点开始新任务
                if job.is_idle() and sample_budget > 0:
                    node = self._select_node()
                    self._last_selected_node = node
                    job.start(data=data, node=node)
                    sample_budget -= 1
                
                # 如果插槽里的任务有进展，处理它
                if not job.is_idle():
                    info = job.get_status()
                    if info is not None:
                        # output samples
                        sample_count += 1
                        # 如果整个证明都写完了（complete），保存并返回
                        if info['result']['complete']:
                            _proposal, _sample_info = info['code'], self._post_sample_info(
                                cost=sample_count, tree_size=len(self.node_list),
                            )
                            yield_cache.append((_proposal, _sample_info))
                            yield _proposal, _sample_info
                        
                        # 打印进度
                        if sample_count % self.log_interval == 0:
                            self.process_print('Progress: {} / {}    Tree Size: {}'.format(
                                sample_count, self.sample_num, len(self.node_list),
                            ))
                        # saving checkpoints
                        if sample_count % self.ckpt_interval == 0:
                            self._save_ckpt(dict(
                                root=self.root.to_dict(),
                                sample_count=sample_count,
                                yield_cache=yield_cache,
                            ))
                            if len(yield_cache) > 0:
                                # return after saving the checkpoint
                                # avoid overestimation caused by interrupt-restart loop
                                sample_budget = 0
            time.sleep(0.1)
        
        # save the final tree structure
        self._save_ckpt(dict(
            root=self.root.to_dict(),
            sample_count=sample_count,
            yield_cache=yield_cache,
        ))
