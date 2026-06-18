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
# QUBOPruner 类：负责计算 Jaccard 相似度并运行模拟退火求解器
# ==========================================
class QUBOPruner:
    @staticmethod
    def compute_jaccard(states1, states2):
        if not states1 or not states2: return 0.0
        s1, s2 = set(states1), set(states2)
        return len(s1 & s2) / len(s1 | s2)

    @staticmethod
    def solve(potentials, sim_matrix, k_limit):
        n = len(potentials)
        if n <= k_limit: return np.ones(n)
        
        # 惩罚系数
        A, LAMBDA = 15.0, 10.0
        Q = np.zeros((n, n))
        for i in range(n):
            Q[i, i] = -potentials[i] + A * (1 - 2 * k_limit)
            for j in range(i + 1, n):
                Q[i, j] = LAMBDA * sim_matrix[i, j] + 2 * A

        # 快速模拟退火求解
        best_sol = np.zeros(n)
        best_e = 1e9
        curr_sol = np.zeros(n)
        curr_sol[np.random.choice(n, k_limit, replace=False)] = 1
        
        for _ in range(300):
            idx_on = np.random.choice(np.where(curr_sol == 1)[0])
            idx_off = np.random.choice(np.where(curr_sol == 0)[0])
            curr_sol[idx_on], curr_sol[idx_off] = 0, 1
            energy = curr_sol.T @ Q @ curr_sol
            if energy < best_e:
                best_e, best_sol = energy, curr_sol.copy()
            elif np.random.rand() < 0.05: pass 
            else: curr_sol[idx_on], curr_sol[idx_off] = 1, 0
        return best_sol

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
        self.node_cls = TreeNode

        self.qubo_buffer = {} # 用于存储每个节点的候选路径: node_id -> [results]
        self.qubo_k = self.cfg.get('qubo_k', 4) # 最终选中的精锐路径数
        self.qubo_n = self.cfg.get('qubo_n', 32) # 凑够多少条路径触发一次优化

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
        
        # 1. 无论如何，只要任务回来了，立即平账，释放 UCB 惩罚
        # 注意：这里我们立即调用一次，保证 _num_running_jobs 正常减少
        node.complete_job(gamma=self.gamma)

        node_id = id(node)
        if node_id not in self.qubo_buffer:
            self.qubo_buffer[node_id] = []
        
        # 将本次结果存入缓冲区
        self.qubo_buffer[node_id].append(proof)
        
        # 2. 如果还没攒够，我们也必须返回一个“空结果”而不是 None
        # 这样 ConcurrentJob 才会释放插槽，让新的任务能发出来
        if len(self.qubo_buffer[node_id]) < self.qubo_n:
            # 返回一个标记为“不完整”的虚拟结果，用于释放插槽
            return dict(code=proof.cleaned_code, result={'complete': False}, is_dummy=True)

        # 3. 真正攒够了，执行 QUBO 筛选
        candidates = self.qubo_buffer.pop(node_id)
        n = len(candidates)
        potentials = np.zeros(n)
        sim_matrix = np.zeros((n, n))
        path_states = [ [seg.goal for seg in p.segmentation()] for p in candidates ]

        for i in range(n):
            # 潜力 = 新状态数量
            new_st = [s for s in path_states[i] if s not in node.children]
            potentials[i] = len(new_st)
            if candidates[i].result['complete']: potentials[i] += 100 # 完成奖励

        for i in range(n):
            for j in range(i + 1, n):
                sim_matrix[i, j] = QUBOPruner.compute_jaccard(path_states[i], path_states[j])

        # 求解选出最佳组合
        selection = QUBOPruner.solve(potentials, sim_matrix, self.qubo_k)
        
        last_info = None
        for i, selected in enumerate(selection):
            if selected:
                # 只有选中的路径才会真正更新到树里
                num_nodes_before = len(self.node_list)
                self._tree_update(candidates[i])
                # 只有选中的才给奖励
                if len(self.node_list) > num_nodes_before:
                    node.update_reward(1, gamma=self.gamma)
                #先前只看最后一条是否正确，但由于我们一次性选多条，所以改为“多条中存在一条正确”的逻辑
                current_info = dict(code=candidates[i].cleaned_code, result=candidates[i].result)
                if last_info is None or (current_info['result']['complete'] and not last_info['result']['complete']):
                    last_info = current_info
            else:
                # 没选中的，相当于 Reward 为 0 的尝试，我们也更新一下
                node.update_reward(0, gamma=self.gamma)

        return last_info # 返回最后一条选中的路径结果用于输出
    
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
