"""教学法状态机引擎

严格的状态流转控制，防止 AI 幻觉导致的教学流程跳跃。

流转图：
CONCEPT → EXAMPLE → GUIDED_HINT → GUIDED_DECOMPOSE → GUIDED_PATH → SUMMARY
                                    ↑ 连续3次失败后跳回
所有阶段 → SUMMARY（可由主教手动触发）

在每个阶段，模型只能生成当前阶段的话术，
阶段转换由状态机代码控制，不由模型决定。
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, Callable
from agora.models import LearningStage, ProgressionModel


def next_node_index(
    progression: ProgressionModel,
    current_idx: int,
    total_nodes: int,
    visits: Optional[list[int]] = None,
    mastery: Optional[list[float]] = None,
    days_since_last: Optional[list[int]] = None,
    knowledge_types: Optional[list[str]] = None,
) -> tuple[int, bool]:
    """决定完成当前节点后，下一个该学哪个节点。

    这是「领域异质性」落到推进层的核心：同一个教学状态机，
    读不同 progression_model，走出不同的学习节奏。

    Args:
        progression: 蓝图声明的推进模型
        current_idx: 当前节点索引
        total_nodes: 节点总数
        visits: 每个节点已被访问的次数（interleaved 用）
        mastery: 每个节点的掌握度 0-1（interleaved 按遗忘曲线插空复习用）
        days_since_last: 每个节点距上次复习的天数（可选，interleaved 的
            间隔复习感知用；缺省 None 时行为与旧版完全一致，向后兼容）
        knowledge_types: 每个节点的知识类型（可选，配合 days_since_last
            决定各节点的复习间隔；缺省按 CONCEPT 兜底）

    Returns:
        (下一个节点索引, 是否整体完成)
    """
    if progression == ProgressionModel.LINEAR:
        # 层垒式：掌握当前才解锁下一个，走完即完成（数学）
        nxt = current_idx + 1
        return (nxt, nxt >= total_nodes)

    if progression == ProgressionModel.INTERLEAVED:
        # 浸泡式：多主题轮转复现，不通关。优先复习掌握度最低的主题，
        # 直到所有主题都达到掌握阈值（模拟高频复现+遗忘曲线插空）。
        visits = visits or [0] * total_nodes
        mastery = mastery or [0.0] * total_nodes
        MASTERY_THRESHOLD = 0.85
        MIN_VISITS = 2  # 每个主题至少复现两次才算"浸泡过"
        # 完成条件：所有节点都达到阈值且访问够次数
        done = all(
            m >= MASTERY_THRESHOLD and v >= MIN_VISITS
            for m, v in zip(mastery, visits)
        )
        if done:
            return (total_nodes, True)

        # 间隔复习感知（借鉴 DeepTutor）：传入 days_since_last 时启用。
        # 先过滤「已到期」的节点（is_due，按知识类型取间隔），
        # 到期节点里选掌握度最低的；全部未到期则选最接近到期的
        # （剩余天数最少），并列时按掌握度低/访问少兜底，保持轮转。
        if days_since_last is not None:
            from agora.kernel.scheduler import SpacedRepetitionScheduler
            scheduler = SpacedRepetitionScheduler()
            # 参数可能短于节点数：缺失部分按 0 处理（从未复习 → 立即到期）
            kts = knowledge_types or [None] * total_nodes
            dsl = days_since_last + [0] * max(0, total_nodes - len(days_since_last))

            def _kt(i):
                return kts[i] if i < len(kts) else None

            due = [
                i for i in range(total_nodes)
                if scheduler.is_due(visits[i], dsl[i], _kt(i))
            ]
            if due:
                # 到期节点里选掌握度最低的（并列时访问最少）
                candidates = sorted(due, key=lambda i: (mastery[i], visits[i]))
                return (candidates[0], False)

            # 全部未到期：选剩余天数最少的（最接近到期）
            def slack(i):
                interval = scheduler.next_interval_days(visits[i], _kt(i))
                return max(0, interval - dsl[i])

            candidates = sorted(
                range(total_nodes),
                key=lambda i: (slack(i), mastery[i], visits[i]),
            )
            return (candidates[0], False)

        # 无时间参数（旧调用方式）：选掌握度最低的节点（并列时选访问次数最少的），实现轮转
        candidates = sorted(
            range(total_nodes),
            key=lambda i: (mastery[i], visits[i]),
        )
        return (candidates[0], False)

    if progression == ProgressionModel.ITERATIVE:
        # 迭代式：允许回退重做（写作）。此处先做线性推进的占位，
        # 真正的"回退重选题"逻辑留待后续实验。
        nxt = current_idx + 1
        return (nxt, nxt >= total_nodes)

    # NETWORKED 及未知：暂按线性兜底
    nxt = current_idx + 1
    return (nxt, nxt >= total_nodes)


class StateMachine:
    """教学法状态机"""

    # 标准流转顺序
    FLOW = [
        LearningStage.CONCEPT,
        LearningStage.EXAMPLE,
        LearningStage.GUIDED_HINT,
        LearningStage.GUIDED_DECOMPOSE,
        LearningStage.GUIDED_PATH,
        LearningStage.SUMMARY,
    ]

    # "你做我评"三个子阶段的连续失败上限
    MAX_RETRIES = 3

    # 每个阶段的描述（供提示词使用）
    STAGE_DESCRIPTIONS = {
        LearningStage.CONCEPT: "概念讲解 — 介绍新知识，建立认知框架",
        LearningStage.EXAMPLE: "例题示范 — 通过具体例子展示知识应用",
        LearningStage.GUIDED_HINT: "你做我评·提示 — 学生尝试解题，卡住时给简短提示",
        LearningStage.GUIDED_DECOMPOSE: "你做我评·拆解 — 提示无效，将问题拆解为子问题",
        LearningStage.GUIDED_PATH: "你做我评·给思路 — 拆解后仍卡住，给出完整解题思路框架",
        LearningStage.SUMMARY: "总结 — 回顾本阶段知识点和常见误区",
    }

    def __init__(self, max_retries: int = MAX_RETRIES):
        self.current: LearningStage = LearningStage.CONCEPT
        self.retry_count: int = 0
        self.max_retries: int = max_retries
        self.on_stage_change: Optional[Callable] = None

    def advance(self, success: bool = True) -> LearningStage:
        """
        推进状态机。
        - 概念讲解和例题示范阶段：直接进入下一阶段
        - "你做我评"阶段：学生做对(success=True)则前进，做错则累加重试
          - 3次失败后自动回退到 EXAMPLE 阶段复习
        """
        current_idx = self.FLOW.index(self.current)

        if self.current in (LearningStage.CONCEPT, LearningStage.EXAMPLE, LearningStage.SUMMARY):
            # 这些阶段直接前进
            next_idx = min(current_idx + 1, len(self.FLOW) - 1)
            self.current = self.FLOW[next_idx]
            self.retry_count = 0
        elif self.current in (LearningStage.GUIDED_HINT, LearningStage.GUIDED_DECOMPOSE, LearningStage.GUIDED_PATH):
            if success:
                # 做对了：跳到 SUMMARY
                self.current = LearningStage.SUMMARY
                self.retry_count = 0
            else:
                self.retry_count += 1
                if self.retry_count >= self.max_retries:
                    # 连续失败：回退复习
                    self.current = LearningStage.EXAMPLE
                    self.retry_count = 0
                else:
                    # 逐步升级引导强度
                    guided_order = [LearningStage.GUIDED_HINT, LearningStage.GUIDED_DECOMPOSE, LearningStage.GUIDED_PATH]
                    current_guided_idx = guided_order.index(self.current) if self.current in guided_order else 0
                    next_guided_idx = min(current_guided_idx + 1, len(guided_order) - 1)
                    self.current = guided_order[next_guided_idx]

        if self.on_stage_change:
            self.on_stage_change(self.current)

        return self.current

    def force_stage(self, stage: LearningStage):
        """强制跳转到指定阶段（如主教手动触发总结）"""
        self.current = stage
        self.retry_count = 0
        if self.on_stage_change:
            self.on_stage_change(self.current)

    def stage_description(self) -> str:
        return self.STAGE_DESCRIPTIONS.get(self.current, "")

    def is_guided(self) -> bool:
        """是否在"你做我评"引导阶段"""
        return self.current in (LearningStage.GUIDED_HINT, LearningStage.GUIDED_DECOMPOSE, LearningStage.GUIDED_PATH)

    def to_dict(self) -> dict:
        return {
            "current": self.current.value,
            "retry_count": self.retry_count,
            "description": self.stage_description(),
        }
