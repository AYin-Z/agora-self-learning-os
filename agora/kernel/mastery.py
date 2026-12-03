"""
近因加权掌握度（Recency-Weighted Mastery）

设计来源：借鉴 DeepTutor（HKUDS/DeepTutor，Apache-2.0）`learning/mastery.py` 的
`compute_mastery` 思路——用「近因加权正确率 + 置信上限」估计掌握程度，
而不是贝叶斯推断。本模块为独立实现，仅借鉴其设计思想，代码为 Agora 原创。

设计意图
--------
这是 Agora「教学法数学可替换、可证伪」的第一步：
- 策略 A：BKT（`agora/kernel/bkt.py`）—— 标准四参数贝叶斯知识追踪；
- 策略 B：本模块 —— 近因加权正确率 + 置信上限。

两者是并列、可替换的掌握度策略：steward 后续可在「二选一」或「并用」之间
切换，本模块不依赖任何 LLM，保持 L1 内核「零依赖、纯代码逻辑」的铁律。

谁更能预测模拟学生的真实对错，由 Test Harness 用数据裁决：
`agora/testing/runner.py` 汇总 `bkt_prediction_accuracy` /
`recency_prediction_accuracy` / `better_strategy`（样本 ≥ 5 才作比较）。

核心思想
--------
- 近因加权：越近的尝试越能反映当前掌握状态。最近 5 次尝试按
  (0.5, 0.7, 0.85, 0.95, 1.0) 加权，越近越重，并按权重和归一；
- 置信上限：证据不足时「运气不能掌握」——只有 1 次尝试时掌握度封顶 0.5，
  只有 2 次时封顶 0.8，防止个别蒙对的尝试被误判为掌握。
"""

from dataclasses import dataclass, field
from typing import Optional

# 最近尝试的权重（按时间从旧到新排列），越近越重
RECENCY_WEIGHTS: tuple[float, ...] = (0.5, 0.7, 0.85, 0.95, 1.0)

# 置信上限：尝试次数 → 掌握度上限（证据不足时封顶，"运气不能掌握"）。
# 3 次及以上不封顶（即上限 1.0）。
CONFIDENCE_CAP: dict[int, float] = {1: 0.5, 2: 0.8}

# 掌握阈值：与 BKT 的 0.85 对齐，方便双策略横向对比
MASTERY_THRESHOLD: float = 0.85


def compute_mastery(correctness: list[bool]) -> float:
    """近因加权掌握度。

    参数
    ----
    correctness : list[bool]
        该知识点的尝试结果历史（True=答对，False=答错），按时间从旧到新。

    返回
    ----
    float
        [0, 1] 的掌握度估计：
        - 空历史返回 0.0；
        - 只取最近 `len(RECENCY_WEIGHTS)` 次尝试做近因加权（越近越重）；
        - 证据不足（1 次 / 2 次尝试）时按 `CONFIDENCE_CAP` 封顶。
    """
    if not correctness:
        return 0.0

    # 只取最近 len(RECENCY_WEIGHTS) 次尝试，权重按旧→新对齐
    recent = correctness[-len(RECENCY_WEIGHTS):]
    weights = RECENCY_WEIGHTS[-len(recent):]

    # 近因加权正确率（按权重和归一，保证 ∈ [0, 1]）
    total_weight = sum(weights)
    score = (
        sum(w * (1.0 if c else 0.0) for c, w in zip(recent, weights))
        / total_weight
    )

    # 置信上限：证据不足时封顶（"运气不能掌握"）
    cap = CONFIDENCE_CAP.get(len(recent), 1.0)
    score = min(score, cap)

    return round(score, 4)


@dataclass
class RecencyMasteryTracker:
    """近因加权掌握度追踪器。

    按知识点名维护 correctness 历史列表，接口对齐 `BKTTracker`
    （`agora/kernel/bkt.py`）：`ensure_point` / `update` / `batch_update` /
    `mastery_level` / `is_mastered` / `overall_mastery` / `summary`，
    方便 steward 后续在 BKT 与本策略之间二选一或并用。
    """

    histories: dict[str, list[bool]] = field(default_factory=dict)

    def ensure_point(self, name: str) -> list[bool]:
        """确保知识点历史存在（未追踪则初始化为空列表）。"""
        if name not in self.histories:
            self.histories[name] = []
        return self.histories[name]

    def update(self, name: str, correct: bool) -> float:
        """为知识点追加一次尝试结果，返回更新后的掌握度。"""
        hist = self.ensure_point(name)
        hist.append(bool(correct))
        return self.mastery_level(name)

    def batch_update(self, results: dict[str, bool]):
        """批量更新多个知识点。"""
        for name, correct in results.items():
            self.update(name, correct)

    def mastery_level(self, name: str) -> float:
        """获取知识点掌握度；未追踪的知识点返回 0.0。"""
        hist = self.histories.get(name)
        return compute_mastery(hist) if hist else 0.0

    def is_mastered(self, name: str, threshold: float = MASTERY_THRESHOLD) -> bool:
        """判断知识点是否已掌握（默认阈值 0.85，与 BKT 一致）。"""
        return self.mastery_level(name) >= threshold

    def overall_mastery(self) -> float:
        """整体掌握度（所有知识点的平均）。"""
        if not self.histories:
            return 0.0
        return sum(self.mastery_level(name) for name in self.histories) / len(self.histories)

    def summary(self) -> dict:
        """生成追踪摘要（与 BKTTracker.summary 同构）。"""
        return {
            "total_points": len(self.histories),
            "mastered": sum(1 for name in self.histories if self.is_mastered(name)),
            "overall_mastery": round(self.overall_mastery(), 3),
            "points": {
                name: {
                    "mastery": self.mastery_level(name),
                    "history_len": len(hist),
                }
                for name, hist in self.histories.items()
            },
        }
