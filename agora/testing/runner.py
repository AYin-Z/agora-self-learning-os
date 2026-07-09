"""
Scenario Runner — 自动化评测引擎

跑单个场景：创建房间 → 模拟学生 ↔ 教学 Agent 交互 → 收集指标
跑全部场景：生成 HarnessReport
"""

import time
from pathlib import Path
from typing import Optional

from agora.steward import Steward
from agora.testing import SimulatedStudent, StudentProfile
from agora.testing.metrics import (
    Scenario, RunMetrics, TurnMetrics, HarnessReport,
)
from agora.models import LearningStage


# ── 内置场景定义 ──

BUILTIN_SCENARIOS = [
    Scenario("python-beginner", "Python入门 × Beginner",
             "python", "beginner", "初学者学Python", max_turns=30),
    Scenario("python-fast", "Python入门 × FastLearner",
             "python", "fast_learner", "快速学习者学Python", max_turns=20),
    Scenario("python-struggling", "Python入门 × Struggling",
             "python", "struggling", "困难学生学Python", max_turns=40),
    Scenario("python-overconfident", "Python入门 × Overconfident",
             "python", "overconfident", "自负学生学Python", max_turns=35),

    Scenario("calculus-beginner", "微积分 × Beginner",
             "calculus", "beginner", max_turns=30),
    Scenario("calculus-fast", "微积分 × FastLearner",
             "calculus", "fast_learner", max_turns=20),
    Scenario("calculus-struggling", "微积分 × Struggling",
             "calculus", "struggling", max_turns=40),
    Scenario("calculus-overconfident", "微积分 × Overconfident",
             "calculus", "overconfident", max_turns=35),

    Scenario("english-beginner", "英语口语 × Beginner",
             "english", "beginner", max_turns=30),
    Scenario("english-fast", "英语口语 × FastLearner",
             "english", "fast_learner", max_turns=20),

    Scenario("physics-beginner", "物理 × Beginner",
             "physics", "beginner", max_turns=30),
    Scenario("physics-fast", "物理 × FastLearner",
             "physics", "fast_learner", max_turns=20),

    Scenario("writing-beginner", "写作 × Beginner",
             "writing", "beginner", max_turns=30),
    Scenario("writing-fast", "写作 × FastLearner",
             "writing", "fast_learner", max_turns=20),
]


class ScenarioRunner:
    """场景执行器"""

    def __init__(self, steward: Steward, verbose: bool = False):
        self.steward = steward
        self.verbose = verbose

    def run_scenario(self, scenario: Scenario) -> RunMetrics:
        """运行单个场景，返回指标"""
        profile = StudentProfile(scenario.student_profile)
        student = SimulatedStudent(profile=profile, seed=hash(scenario.id) % 10000)
        turn_details: list[TurnMetrics] = []
        bkt_progression: list[tuple[int, float]] = []
        total_agent_speeches = 0
        total_tool_calls = 0
        peak_frustration = 0.0
        start_time = time.time()

        # 创建房间
        room = self.steward.create_room(scenario.blueprint_id)
        if self.verbose:
            print(f"[{scenario.id}] 房间: {room.id}")

        # 开始学习
        ctx = self.steward.start_learning(room.id)
        total_stages = ctx.get("total_stages", 1)

        for turn_idx in range(scenario.max_turns):
            if ctx.get("status") == "completed":
                break

            sm = ctx.get("state_machine", {})
            stage = sm.get("current", "concept")
            node = ctx.get("current_node", {})

            # 模拟学生响应
            # 概念/例题阶段：学生回应主教
            # 引导阶段：学生回应助教
            last_agent_msg = ""
            # 从消息历史中找最后一条 Agent 发言
            if turn_idx > 0 and turn_details:
                # 使用上一轮的阶段判断
                pass

            student_msg = student.respond(
                f"Stage: {node.get('stage', '')}",
                stage=stage,
            )

            # 提交给教学系统
            t0 = time.time()
            result = self.steward.learn_step(room.id, student_msg)
            elapsed = time.time() - t0

            # 统计
            msgs = result.get("messages", [])
            speeches = sum(1 for m in msgs if m.get("type") == "speak")
            tools = sum(1 for m in msgs if m.get("type") == "tool_call")
            total_agent_speeches += speeches
            total_tool_calls += tools

            bkt = result.get("bkt", {})
            mastery = bkt.get("overall_mastery", 0.0)
            bkt_progression.append((turn_idx, mastery))

            peak_frustration = max(peak_frustration, student.frustration_level)

            turn_details.append(TurnMetrics(
                turn_index=turn_idx,
                stage=stage,
                agent_speeches=speeches,
                tool_calls=tools,
                student_response=student_msg,
                bkt_mastery=mastery,
                elapsed=elapsed,
            ))

            if self.verbose and turn_idx % 5 == 0:
                print(f"[{scenario.id}] turn {turn_idx}: stage={stage}, speeches={speeches}, bkt={mastery:.2f}")

            # 更新上下文
            room_data = result.get("room", {})
            ctx = {
                "status": "completed" if room_data.get("status") == "completed" else "active",
                "room": result.get("room", room_data),
                "state_machine": result.get("state_machine", {}),
                "current_node": result.get("current_node", {}),
                "total_stages": result.get("total_stages", total_stages),
            }

        # 汇总指标
        completed = ctx.get("status") == "completed"
        room_data = ctx.get("room", {})
        stages_done = room_data.get("current_stage", 0)
        final_bkt = bkt_progression[-1][1] if bkt_progression else 0.0

        passed = (
            completed or stages_done >= total_stages * scenario.expected_min_completion
        ) and turn_idx <= scenario.expected_max_turns

        return RunMetrics(
            scenario_id=scenario.id,
            student_profile=scenario.student_profile,
            total_turns=len(turn_details),
            stages_completed=stages_done,
            total_stages=total_stages,
            completion_rate=stages_done / max(1, total_stages),
            total_agent_speeches=total_agent_speeches,
            total_tool_calls=total_tool_calls,
            bkt_final_mastery=final_bkt,
            bkt_progression=bkt_progression,
            student_frustration_peak=peak_frustration,
            total_elapsed=time.time() - start_time,
            turn_details=turn_details,
            passed=passed,
        )

    def run_all(self, scenarios: list[Scenario] | None = None) -> HarnessReport:
        """运行所有场景，生成报告"""
        if scenarios is None:
            scenarios = BUILTIN_SCENARIOS

        report = HarnessReport()
        for i, scenario in enumerate(scenarios):
            if self.verbose:
                print(f"\n[{i + 1}/{len(scenarios)}] {scenario.name}")
            metrics = self.run_scenario(scenario)
            report.runs.append(metrics)

        return report
