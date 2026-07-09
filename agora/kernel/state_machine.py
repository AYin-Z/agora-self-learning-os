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
from agora.models import LearningStage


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
