"""
Bayesian Knowledge Tracing (BKT)

基于贝叶斯推断追踪每个知识点的掌握概率。

核心公式：
P(mastered | correct) = P(correct | mastered) * P(mastered) / P(correct)
P(mastered | incorrect) = P(incorrect | mastered) * P(mastered) / P(incorrect)

其中：
- P(correct | mastered) = 1 - slip_prob   （掌握了但做错 = 粗心）
- P(incorrect | unmastered) = 1 - guess_prob  （没掌握但猜对）

默认参数（来自经典文献）：
- p_learn: 0.3   — 每次练习后从不会到会的概率
- p_slip: 0.1    — 掌握了但粗心做错的概率
- p_guess: 0.2   — 没掌握但猜对的概率
- p_initial: 0.3 — 初始掌握概率
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class KnowledgePoint:
    """单个知识点的 BKT 状态"""
    name: str
    p_mastered: float = 0.3     # 当前掌握概率
    p_learn: float = 0.3        # 学习概率
    p_slip: float = 0.1         # 粗心概率
    p_guess: float = 0.2        # 猜对概率
    history: list[dict] = field(default_factory=list)  # 练习历史


@dataclass
class BKTTracker:
    """BKT 追踪器"""

    points: dict[str, KnowledgePoint] = field(default_factory=dict)
    default_p_learn: float = 0.3
    default_p_slip: float = 0.1
    default_p_guess: float = 0.2
    default_p_initial: float = 0.3

    def ensure_point(self, name: str) -> KnowledgePoint:
        """确保知识点存在"""
        if name not in self.points:
            self.points[name] = KnowledgePoint(
                name=name,
                p_learn=self.default_p_learn,
                p_slip=self.default_p_slip,
                p_guess=self.default_p_guess,
                p_mastered=self.default_p_initial,
            )
        return self.points[name]

    def update(self, name: str, correct: bool):
        """
        更新单个知识点的掌握概率。
        correct=True 表示学生答对了。
        """
        kp = self.ensure_point(name)

        if correct:
            # 答对：可能掌握了，也可能猜对的
            p_correct_given_mastered = 1.0 - kp.p_slip         # 掌握了且答对
            p_correct_given_unmastered = kp.p_guess            # 没掌握但猜对
            likelihood_mastered = p_correct_given_mastered * kp.p_mastered
            likelihood_unmastered = p_correct_given_unmastered * (1 - kp.p_mastered)
        else:
            # 答错：可能没掌握，也可能掌握了但粗心
            p_incorrect_given_mastered = kp.p_slip             # 掌握了但答错
            p_incorrect_given_unmastered = 1.0 - kp.p_guess    # 没掌握且答错
            likelihood_mastered = p_incorrect_given_mastered * kp.p_mastered
            likelihood_unmastered = p_incorrect_given_unmastered * (1 - kp.p_mastered)

        # 贝叶斯更新
        total = likelihood_mastered + likelihood_unmastered
        if total > 0:
            kp.p_mastered = likelihood_mastered / total

        # 学习转换（每次练习后有一定概率从不会→会）
        kp.p_mastered = kp.p_mastered + (1 - kp.p_mastered) * kp.p_learn

        # 记录历史
        kp.history.append({
            "correct": correct,
            "p_mastered_after": round(kp.p_mastered, 4),
        })

        return kp.p_mastered

    def batch_update(self, results: dict[str, bool]):
        """批量更新多个知识点"""
        for name, correct in results.items():
            self.update(name, correct)

    def mastery_level(self, name: str) -> float:
        """获取知识点掌握概率"""
        kp = self.points.get(name)
        return kp.p_mastered if kp else self.default_p_initial

    def is_mastered(self, name: str, threshold: float = 0.85) -> bool:
        """判断知识点是否已掌握（默认阈值 0.85）"""
        return self.mastery_level(name) >= threshold

    def overall_mastery(self) -> float:
        """整体掌握度（所有知识点的平均）"""
        if not self.points:
            return 0.0
        return sum(kp.p_mastered for kp in self.points.values()) / len(self.points)

    def summary(self) -> dict:
        """生成追踪摘要"""
        return {
            "total_points": len(self.points),
            "mastered": sum(1 for kp in self.points.values() if self.is_mastered(kp.name)),
            "overall_mastery": round(self.overall_mastery(), 3),
            "points": {
                name: {
                    "p_mastered": round(kp.p_mastered, 3),
                    "history_len": len(kp.history),
                }
                for name, kp in self.points.items()
            },
        }
