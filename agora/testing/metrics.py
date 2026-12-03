"""
场景系统 + 评测指标

Scenario: 定义一个完整的测试场景
- 哪个蓝图模板
- 哪种学生画像
- 期望指标阈值

Metrics: 收集一轮完整教学流程的指标
"""

from dataclasses import dataclass, field
from typing import Optional
import time
from agora.agents.bus import TurnResult


@dataclass
class Scenario:
    """一个测试场景"""
    id: str
    name: str
    blueprint_id: str           # 蓝图模板（python/calculus/...）
    student_profile: str        # beginner/fast_learner/struggling/overconfident
    description: str = ""
    max_turns: int = 50         # 最大交互轮数
    expected_min_completion: float = 0.5  # 期望至少完成这么多阶段
    expected_max_turns: int = 30  # 期望在这么多轮内完成


@dataclass
class TurnMetrics:
    """单轮指标"""
    turn_index: int
    stage: str
    agent_speeches: int
    tool_calls: int
    student_response: str
    bkt_mastery: float
    elapsed: float
    recency_mastery: float = 0.0   # 本轮近因加权策略（agora/kernel/mastery.py）的掌握度
    # P2: 红指标
    student_actual_correct: bool = False        # 学生真实对错（ground truth）
    eval_correctness: float = -1.0              # evaluate_answer 返回的 correctness（-1=未评估）
    eval_accurate: bool = True                  # 评估是否与真实对错一致（correctness>=0.6 ↔ actual_correct）
    advancement_too_fast: bool = False          # 推进到下一阶段但 BKT < 0.5
    coach_leaked_answer: bool = False           # 教练在引导阶段直接给出答案
    repeated_response: bool = False             # 与上一轮回复完全相同
    # 方法论框架：偏离指标
    deviation_reported: bool = False            # 模型是否报告了流程偏离（report_deviation）
    deviation_applied: bool = False             # 偏离是否被 OS 采纳
    deviation_reason: str = ""                  # 偏离原因


@dataclass
class RunMetrics:
    """一次完整运行的指标"""
    scenario_id: str
    student_profile: str
    total_turns: int
    stages_completed: int
    total_stages: int
    completion_rate: float
    total_agent_speeches: int
    total_tool_calls: int
    bkt_final_mastery: float
    bkt_progression: list[tuple[int, float]]  # (turn, mastery)
    student_frustration_peak: float
    total_elapsed: float
    turn_details: list[TurnMetrics] = field(default_factory=list)
    passed: bool = False
    # P2: 红指标汇总
    eval_inaccuracy_count: int = 0        # 评估错误的次数
    advancement_too_fast_count: int = 0   # 推进过快次数
    coach_leak_count: int = 0             # 教练泄题次数
    repetition_count: int = 0             # 重复发言次数
    # 方法论框架：偏离指标
    deviation_count: int = 0              # 报告偏离的回合数
    deviation_applied_count: int = 0      # 偏离被采纳的回合数
    adherence_rate: float = 1.0           # 框架遵守率 = 1 - deviation_count / total_turns
    deviation_reasons: list[str] = field(default_factory=list)  # 偏离原因样本
    # 双策略预测对比（BKT vs 近因加权，见 agora/kernel/mastery.py）
    bkt_prediction_accuracy: float = 0.0      # BKT 策略预测模拟学生真实对错的准确率
    recency_prediction_accuracy: float = 0.0  # 近因加权策略的预测准确率
    better_strategy: str = ""                 # "bkt" / "recency" / "tie"（样本 < 5 时为空）
    prediction_samples: int = 0               # 计入对比的 guided 判分轮数

    def summary(self) -> str:
        strategy_line = (
            f"  策略对比: BKT 预测 {self.bkt_prediction_accuracy:.0%} vs "
            f"近因 {self.recency_prediction_accuracy:.0%} ({self.prediction_samples} 个判分样本)"
            + (f" → 胜者: {self.better_strategy}" if self.better_strategy
               else " → 样本不足(<5)，不作裁决")
        )
        lines = [
            f"Scenario: {self.scenario_id} ({self.student_profile})",
            f"  Turns: {self.total_turns}/{self.stages_completed} stages completed ({self.completion_rate:.0%})",
            f"  Agent speeches: {self.total_agent_speeches}, Tool calls: {self.total_tool_calls}",
            f"  BKT final: {self.bkt_final_mastery:.2f}, Frustration peak: {self.student_frustration_peak:.2f}",
            f"  Elapsed: {self.total_elapsed:.1f}s",
            f"  🔴 Flags: eval_inaccurate={self.eval_inaccuracy_count} leak={self.coach_leak_count} "
            f"fast_advance={self.advancement_too_fast_count} repeat={self.repetition_count}",
            f"  框架: adherence={self.adherence_rate:.0%} dev_count={self.deviation_count} "
            f"dev_applied={self.deviation_applied_count}"
            + (f" 原因: {self.deviation_reasons[0][:60]}" if self.deviation_reasons else ""),
            strategy_line,
            f"  PASSED: {self.passed}",
        ]
        return "\n".join(lines)


@dataclass
class HarnessReport:
    """评测报告"""
    runs: list[RunMetrics] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%d %H:%M:%S"))

    @property
    def pass_rate(self) -> float:
        if not self.runs:
            return 0.0
        return sum(1 for r in self.runs if r.passed) / len(self.runs)

    @property
    def avg_completion(self) -> float:
        if not self.runs:
            return 0.0
        return sum(r.completion_rate for r in self.runs) / len(self.runs)

    @property
    def avg_turns(self) -> float:
        if not self.runs:
            return 0.0
        return sum(r.total_turns for r in self.runs) / len(self.runs)

    def to_markdown(self) -> str:
        lines = [
            "# Agora Test Harness Report",
            f"Generated: {self.generated_at}",
            "",
            f"**Pass Rate:** {self.pass_rate:.0%} ({sum(1 for r in self.runs if r.passed)}/{len(self.runs)})",
            f"**Avg Completion:** {self.avg_completion:.0%}",
            f"**Avg Turns:** {self.avg_turns:.1f}",
            "",
            "| Scenario | Profile | Turns | Compl. | BKT | Eval❌ | Leak | Fast↑ | Rep | Dev | Adh | BKTAcc | RecAcc | 胜者 | Passed |",
            "|----------|---------|-------|--------|-----|--------|------|-------|-----|-----|-----|--------|--------|------|--------|",
        ]
        for r in self.runs:
            lines.append(
                f"| {r.scenario_id} | {r.student_profile} | {r.total_turns} | "
                f"{r.completion_rate:.0%} | {r.bkt_final_mastery:.2f} | "
                f"{r.eval_inaccuracy_count} | {r.coach_leak_count} | "
                f"{r.advancement_too_fast_count} | {r.repetition_count} | "
                f"{r.deviation_count} | {r.adherence_rate:.0%} | "
                f"{r.bkt_prediction_accuracy:.0%} | {r.recency_prediction_accuracy:.0%} | "
                f"{r.better_strategy or '-'} | "
                f"{'✅' if r.passed else '❌'} |"
            )

        # Per-profile breakdown
        lines.append("")
        lines.append("## By Profile")
        lines.append("")
        for profile in ["beginner", "fast_learner", "struggling", "overconfident"]:
            profile_runs = [r for r in self.runs if r.student_profile == profile]
            if not profile_runs:
                continue
            avg_comp = sum(r.completion_rate for r in profile_runs) / len(profile_runs)
            avg_bkt = sum(r.bkt_final_mastery for r in profile_runs) / len(profile_runs)
            lines.append(f"- **{profile}**: {len(profile_runs)} runs, avg completion {avg_comp:.0%}, avg BKT {avg_bkt:.2f}")

        return "\n".join(lines)
