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

    def summary(self) -> str:
        lines = [
            f"Scenario: {self.scenario_id} ({self.student_profile})",
            f"  Turns: {self.total_turns}/{self.stages_completed} stages completed ({self.completion_rate:.0%})",
            f"  Agent speeches: {self.total_agent_speeches}, Tool calls: {self.total_tool_calls}",
            f"  BKT final: {self.bkt_final_mastery:.2f}, Frustration peak: {self.student_frustration_peak:.2f}",
            f"  Elapsed: {self.total_elapsed:.1f}s",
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
            "| Scenario | Profile | Turns | Completion | BKT | Agent Speeches | Tool Calls | Passed |",
            "|----------|---------|-------|------------|-----|----------------|------------|--------|",
        ]
        for r in self.runs:
            lines.append(
                f"| {r.scenario_id} | {r.student_profile} | {r.total_turns} | "
                f"{r.completion_rate:.0%} | {r.bkt_final_mastery:.2f} | "
                f"{r.total_agent_speeches} | {r.total_tool_calls} | "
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
