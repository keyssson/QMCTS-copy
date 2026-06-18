import os
import gc
import time
import math
import random
import pickle
import subprocess

from graphviz import Digraph
import hashlib

import numpy as np

from .base import SamplingAlgorithmBase
from prover.lean.proof import ProofSummarizer
from prover.utils import ConcurrentJob

class SCIMTreeVisualizer:
    @staticmethod
    def draw_tree(root, filename, title="Search Tree"):
        dot = Digraph(comment=title)
        dot.attr(rankdir='LR', size='20,20')
        
        # 定义节点颜色
        # 活跃节点：淡蓝色，被剪枝节点：灰色，根节点：金色
        def get_node_style(node):
            if node.parent is None:
                return {'fillcolor': 'gold', 'style': 'filled', 'shape': 'doublecircle'}
            if getattr(node, 'is_pruned', False):
                return {'fillcolor': 'lightgray', 'style': 'filled', 'fontcolor': 'gray'}
            return {'fillcolor': 'lightblue', 'style': 'filled'}

        nodes_to_visit = [(root, "0")]
        visited_count = 0
        
        while nodes_to_visit:
            node, node_id = nodes_to_visit.pop(0)
            visited_count += 1
            
            # 为了防止 Label 太长，我们只取 Tactic 状态的哈希前 6 位或简短描述
            label = "ROOT" if node.parent is None else node.edge_label[:15] + "..."
            
            # 绘制当前节点
            style = get_node_style(node)
            dot.node(node_id, label=label, **style)
            
            # 绘制子节点并连线
            for i, (edge, child) in enumerate(node.children.items()):
                child_id = f"{node_id}_{i}"
                
                # 连线样式：如果子节点被剪枝，使用虚线
                edge_style = {'style': 'dashed', 'color': 'gray'} if child.is_pruned else {'color': 'black'}
                dot.edge(node_id, child_id, **edge_style)
                
                nodes_to_visit.append((child, child_id))
        
        # 保存并渲染
        try:
            dot.render(filename, format='png', cleanup=True)
            print(f"  [可视化] 树快照已保存至: {filename}.png")
        except Exception as e:
            print(f"  [可视化] 渲染失败: {e}")

# ==========================================
# TreeNode 类：代表搜索树中的一个“节点”
# ==========================================
class TreeNode(object):
    def __init__(self, parent=None, code=None, **kwargs):
        self.edge_label = kwargs.get('edge_label', None) # 记录进入该节点的状态
        self.is_pruned = kwargs.get('is_pruned', False) # 疏伐标志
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
            is_pruned=self.is_pruned, # 增加
            edge_label=self.edge_label, # 增加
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
        node.is_pruned = dict_data.get('is_pruned', False) # 增加
        node.edge_label = dict_data.get('edge_label', None) # 增加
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
        if self.is_pruned: # 增加：如果被剪枝，分数降至最低，访问升至最高
            self.value, self.subtree_value = -1e10, -1e10
            self.visitation, self.subtree_visitation = 1e10, 1e10
            return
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

class SCIMSolver:
    @staticmethod
    def solve(Q, max_iter=500, dt=0.1):
        n = Q.shape[0]
        J = 0.25 * Q
        h = 0.5 * Q @ np.ones(n)
        c = (np.random.rand(n) - 0.5) * 0.01 # 初始振幅
        for i in range(max_iter):
            p = -1.0 + 2.0 * (i / max_iter) # 泵浦参数线性增长
            coupling = J @ c + h
            c = c + (p * c - c**3 - coupling) * dt
            c = np.clip(c, -1.5, 1.5)
        return (np.sign(c) + 1) / 2 # 返回二进制解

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

        self.pruning_interval = self.cfg.get('pruning_interval', 128)  # 每 128 次采样触发一次
        self.lambda_p = self.cfg.get('qubo_lambda', 15.0) # 惩罚系数
        self.gamma_bias = self.cfg.get('qubo_gamma', 1.0) # 生存阈值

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
            new_node = self.node_cls(parent=node, edge_label=edge, depth=node['depth'] + 1)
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
    
    def _get_all_paths(self):
        # 增加 not n.is_pruned 条件
        leaves = [n for n in self.node_list if len(n.children) == 0 and not n.is_pruned]
        paths = []
        for leaf in leaves:
            p = []
            curr = leaf
            while curr.parent is not None:
                p.append(curr)
                curr = curr.parent
            paths.append(p[::-1])
        # 核心：这里必须返回两个值
        return leaves, paths

    def _global_strategic_pruning(self):
        """ QUBO-Expand v3.1：集成 K-target 约束，解决节点饥饿 """
        # 获取叶子和路径
        leaves, paths = self._get_all_paths()
        N = len(paths)
        if N < 2: return
        
        # 1. 计算状态频率 (排除 ROOT 干扰)
        path_sets = [set([n.edge_label for n in p if n.edge_label != "ROOT"]) for p in paths]
        state_freq = {}
        for ps in path_sets:
            for s in ps:
                state_freq[s] = state_freq.get(s, 0) + 1
        
        # 2. 潜力评估 P_i (结合唯一性与深度)
        P = np.zeros(N)
        for i in range(N):
            uniqueness = sum([1.0 / state_freq[s] for s in path_sets[i]])
            depth_score = len(paths[i]) * 0.5
            finish_bonus = 50.0 if leaves[i].edge_label == 'no goals' else 0.0
            P[i] = uniqueness + depth_score + finish_bonus

        # 3. 构造 Q 矩阵 (引入 K-target 软约束)
        # K_target 代表你希望最少保留多少个“侦察兵”路径
        K_target = getattr(self.cfg, 'qubo_min_k', 8) 
        A = 10.0 # 约束强度系数
        
        Q = np.zeros((N, N))
        for i in range(N):
            # 对角线项：包含潜力奖励和 K 约束项
            Q[i, i] = -P[i] + A * (1 - 2 * K_target)
            for j in range(i + 1, N):
                # 计算 Jaccard 相似度
                intersect = len(path_sets[i] & path_sets[j])
                union_len = len(path_sets[i] | path_sets[j])
                jaccard = intersect / max(union_len, 1)
                
                # 耦合项：相似度惩罚 + 2*A (来自约束项展开)
                Q[i, j] = self.lambda_p * jaccard + 2 * A
            
        # 调用模拟 CIM 求解器
        x = SCIMSolver.solve(Q)
            
        # 执行递归软剪枝逻辑并计数
        keep_nodes = {self.root}
        paths_kept = 0
        for i in range(N):
            if x[i] == 1:
                paths_kept += 1
                keep_nodes.update(paths[i])
            
        newly_pruned_nodes = 0 # 计数器：本次新剪掉的节点数
        paths_pruned_count = 0 # 计数器：被完全放弃的路径数
            
        for i in range(N):
            if x[i] == 0:
                paths_pruned_count += 1
                # 从叶子向上回溯
                for node in reversed(paths[i]):
                    if node not in keep_nodes:
                        if not node.is_pruned: # 只有之前没被剪过的才计数
                            node.is_pruned = True
                            newly_pruned_nodes += 1
                    else:
                        # 一旦遇到属于“保留路径”的节点（干流），停止该支流的回溯
                        break
            
        # 6. 打印可视化结果
        self.process_print("="*40)
        self.process_print(f"  [QUBO-Expand v3] 全局疏伐启动")
        self.process_print(f"  分析路径总数: {N}")
        self.process_print(f"  战略放弃路径: {paths_pruned_count}")
        self.process_print(f"  保留路径: {paths_kept}/{N}")
        self.process_print(f"  本次新增屏蔽节点: {newly_pruned_nodes}")
        self.process_print(f"  剩余有效节点: {len([n for n in self.node_list if not n.is_pruned])}")
        self.process_print("="*40)

        # 7. 刷新所有节点的 UCB 评估值
        for n in self.node_list:
            n._update_value(self.gamma)

    # --- 外部调用接口：开始采样 ---
    def sample(self, data, prob_log_dir, **kwargs):
        self.ckpt_path = os.path.join(prob_log_dir, self.ckpt_filename)
        self.root, sample_count, yield_cache = self._tree_setup(data)
        self.node_list = self.root.to_node_list()
        
        # v3 新增：用于确保每个周期只触发一次剪枝的标记
        last_pruned_count = (sample_count // self.pruning_interval) * self.pruning_interval
        is_waiting_for_stw = False # 是否正在等待 Stop-the-World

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
            # 1. 检查是否该触发 STW 剪枝了
            if not is_waiting_for_stw and sample_count >= last_pruned_count + self.pruning_interval:
                is_waiting_for_stw = True
                self.process_print(f"进度达到 {sample_count}，正在等待所有 Lean 任务回收以进行全局剪枝...")

            # 2. 如果处于等待 STW 状态，且所有任务都空闲了，执行剪枝
            if is_waiting_for_stw and all([job.is_idle() for job in job_slots]):
                # 【新增】剪枝前截个图
                viz_dir = os.path.join(prob_log_dir, "tree_viz")
                os.makedirs(viz_dir, exist_ok=True)
                SCIMTreeVisualizer.draw_tree(self.root, os.path.join(viz_dir, f"tree_{sample_count}_before"), title="Before Pruning")

                self._global_strategic_pruning()
                
                 # 【新增】剪枝后截个图
                viz_dir = os.path.join(prob_log_dir, "tree_viz")
                SCIMTreeVisualizer.draw_tree(self.root, os.path.join(viz_dir, f"tree_{sample_count}_after"), title="After Pruning")
                last_pruned_count = sample_count
                is_waiting_for_stw = False
                self.process_print(f"全局剪枝完成，恢复采样。当前采样数: {sample_count}")

            for job in job_slots:
                # 如果插槽空了且还有预算，就选个节点开始新任务
                if job.is_idle() and sample_budget > 0 and not is_waiting_for_stw:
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