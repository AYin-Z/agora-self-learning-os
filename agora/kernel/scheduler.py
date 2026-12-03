"""间隔复习调度器（Spaced Repetition Scheduler）

设计借鉴自 DeepTutor（Apache-2.0 开源项目）的 learning/ 模块：
知识点按 KnowledgeType 分为 MEMORY / PROCEDURE / CONCEPT / DESIGN 四类，
每类使用不同的复习间隔序列 —— 记忆型高频短间隔，概念/程序型中等，
设计型低频长间隔（创作需要沉淀时间）。

本模块是纯逻辑、零依赖，可独立单测（tests/test_scheduler.py）。
状态机（next_node_index 的 INTERLEAVED 分支）与框架服务（next_review）
都从这里取间隔；数据来源（days_since_last 等）由上层接线提供。
"""

from typing import Optional, Union

from agora.models import KnowledgeType


# ═══════════════════════════════════════════════════
# 间隔序列：知识类型 → 每次复习后的间隔天数
# ═══════════════════════════════════════════════════
# 语义：visits = 已完成复习次数（含首次学习）。
#   next_interval_days(visits) = 序列第 (visits-1) 个元素 —— 即
#   上次复习后要等多少天再做下一次复习；visits=0（从未复习）视为立即到期。
#   MEMORY:   学完当天复现(0) → 1 → 3 → 7 → 14 → 30 → 60 天（高频浸泡）
#   CONCEPT:  3 → 7 → 14 → 30 天（概念需要间隔沉淀再回顾）
#   PROCEDURE: 3 → 7 → 14 天（程序性技能中等间隔）
#   DESIGN:   14 → 28 天（创作/写作需要更长酝酿期）
INTERVAL_SEQUENCES: dict[KnowledgeType, list[int]] = {
    KnowledgeType.MEMORY: [0, 1, 3, 7, 14, 30, 60],
    KnowledgeType.CONCEPT: [3, 7, 14, 30],
    KnowledgeType.PROCEDURE: [3, 7, 14],
    KnowledgeType.DESIGN: [14, 28],
}

# 未知/缺失类型时的兜底（与 BlueprintNode 默认一致）
DEFAULT_KNOWLEDGE_TYPE = KnowledgeType.CONCEPT


def _normalize_type(knowledge_type: Optional[Union[str, KnowledgeType]]) -> KnowledgeType:
    """把 str / 枚举 / None 归一化为 KnowledgeType，未知值兜底为 CONCEPT。"""
    if isinstance(knowledge_type, KnowledgeType):
        return knowledge_type
    if isinstance(knowledge_type, str):
        try:
            return KnowledgeType(knowledge_type)
        except ValueError:
            pass
    return DEFAULT_KNOWLEDGE_TYPE


class SpacedRepetitionScheduler:
    """间隔复习调度器（纯逻辑）。

    核心方法：
      - next_interval_days(visits, knowledge_type) -> int
        上次复习后距下次复习的间隔天数。
      - is_due(visits, days_since_last, knowledge_type) -> bool
        给定距上次复习天数，判断该节点现在是否到期需要复习。
    """

    def __init__(self, sequences: Optional[dict] = None):
        """可用自定义间隔序列覆盖默认表（便于实验/测试）。"""
        self.sequences = dict(sequences) if sequences else dict(INTERVAL_SEQUENCES)

    def _sequence(self, knowledge_type) -> list[int]:
        kt = _normalize_type(knowledge_type)
        return self.sequences.get(kt, INTERVAL_SEQUENCES[DEFAULT_KNOWLEDGE_TYPE])

    def next_interval_days(
        self,
        visits: int,
        knowledge_type: Optional[Union[str, KnowledgeType]] = None,
    ) -> int:
        """上次复习后距下次复习的间隔天数。

        Args:
            visits: 该节点已完成复习次数（0 = 从未复习）
            knowledge_type: 知识类型（缺省按 CONCEPT 兜底）

        Returns:
            间隔天数。从未复习(visits<=0)返回 0（立即到期）；
            超过序列长度后停留在最后一个间隔（不再缩短）。
        """
        visits = max(0, int(visits or 0))
        if visits <= 0:
            return 0
        seq = self._sequence(knowledge_type)
        if not seq:
            return 0
        idx = min(visits - 1, len(seq) - 1)
        return int(seq[idx])

    def is_due(
        self,
        visits: int,
        days_since_last: int,
        knowledge_type: Optional[Union[str, KnowledgeType]] = None,
    ) -> bool:
        """判断节点是否到期需要复习。

        边界语义：
          - 首次（visits=0）：立即到期（从未复习，必须安排）。
          - 间隔内：days_since_last < 下一间隔 → 未到期。
          - 超过/恰达间隔：days_since_last >= 下一间隔 → 到期。
        """
        days_since_last = max(0, int(days_since_last or 0))
        return days_since_last >= self.next_interval_days(visits, knowledge_type)
