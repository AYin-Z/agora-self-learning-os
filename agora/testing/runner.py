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
from agora.kernel.mastery import RecencyMasteryTracker, MASTERY_THRESHOLD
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


# ── 双策略节点掌握度辅助函数（BKT vs 近因加权）──


def _bkt_node_mastery(bkt_summary: dict, keywords: list[str]) -> float:
    """BKT 策略对该节点的掌握度：节点 keywords 的 p_mastered 均值。"""
    points = (bkt_summary or {}).get("points", {}) or {}
    vals = [points[kw].get("p_mastered", 0.0) for kw in keywords if kw in points]
    return sum(vals) / len(vals) if vals else 0.0


def _recency_node_mastery(tracker, keywords: list[str]) -> float:
    """近因加权策略对该节点的掌握度：节点 keywords 的 mastery 均值。"""
    vals = [tracker.mastery_level(kw) for kw in keywords]
    return sum(vals) / len(vals) if vals else 0.0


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
        # 双策略对比：每场景一个近因 tracker（与 steward 的 bkt_trackers 同构，进程内）
        recency_tracker = RecencyMasteryTracker()
        # 预测对比样本：(BKT 预测, 近因预测, 学生真实对错)
        prediction_samples: list[tuple[bool, bool, bool]] = []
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

            # ── P2: 红指标收集 ──
            student_actual = student.last_was_correct
            eval_correctness = -1.0
            eval_accurate = True
            coach_leaked = False
            repeated = False

            # 提取 evaluate_answer 的 tool_result
            node_keywords = node.get("keywords", []) or []
            for m in msgs:
                if m.get("type") == "tool_call" and m.get("tool") in ("evaluate_answer", "mastery_assess"):
                    tr = m.get("tool_result", {})
                    if isinstance(tr, dict) and "correctness" in tr:
                        eval_correctness = tr["correctness"]
                        # 评估准确：student 实际对错 ↔ 系统判定 (≥0.6 = 对)
                        sys_judged_correct = eval_correctness >= 0.6
                        eval_accurate = (sys_judged_correct == student_actual)
                        break

            # ── 双策略预测对比（BKT vs 近因加权）──
            # 与 steward 的 BKT 更新节奏一致：guided 阶段且有判分时，
            # 按节点 keywords 追加一次该轮 correctness（≥0.6 视为答对）。
            # 策略预测学生答对 = 该节点掌握度 ≥ 掌握阈值 0.85。
            recency_mastery = 0.0
            if "guided" in stage and eval_correctness >= 0.0 and node_keywords:
                judged_correct = eval_correctness >= 0.6
                for kw in node_keywords:
                    recency_tracker.update(kw, judged_correct)

                bkt_node = _bkt_node_mastery(result.get("bkt", {}), node_keywords)
                rec_node = _recency_node_mastery(recency_tracker, node_keywords)
                prediction_samples.append((
                    bkt_node >= MASTERY_THRESHOLD,   # BKT 预测学生答对
                    rec_node >= MASTERY_THRESHOLD,   # 近因预测学生答对
                    student_actual,                  # 学生真实对错（ground truth）
                ))
                recency_mastery = rec_node
            elif node_keywords:
                # 非判分轮：不更新历史，只展示当前近因估计
                recency_mastery = _recency_node_mastery(recency_tracker, node_keywords)

            # 检查教练泄题：guided 阶段 coach speak 是否包含节点关键词+答案模式
            for m in msgs:
                if m.get("type") == "speak" and m.get("role") == "coach" and "guided" in stage:
                    content = m.get("content", "")
                    keyword_hits = sum(1 for kw in node_keywords if kw in content)
                    # 泄题信号：引导阶段提及 ≥2 个关键词 + 包含答案模式
                    answer_patterns = ["答案是", "正确", "就是", "等于", "= ", "所以"]
                    has_answer = any(p in content for p in answer_patterns)
                    if keyword_hits >= 2 and has_answer:
                        coach_leaked = True
                        break

            # 检查重复发言
            if turn_details:
                prev = turn_details[-1]
                if student_msg == prev.student_response:
                    repeated = True

            # 推进过快：从一个 guided 阶段直接跳到 summary 但 BKT < 0.5
            advancement_too_fast = (
                "guided" in stage
                and result.get("state_machine", {}).get("current") == "summary"
                and mastery < 0.5
            )

            # 方法论框架：偏离指标
            fw = result.get("framework", {})
            fw_deviations = fw.get("deviations", []) or []
            deviation_reported = len(fw_deviations) > 0
            deviation_applied = fw.get("deviation_applied", False)
            deviation_reason = fw_deviations[0].get("reason", "") if fw_deviations else ""

            turn_details.append(TurnMetrics(
                turn_index=turn_idx,
                stage=stage,
                agent_speeches=speeches,
                tool_calls=tools,
                student_response=student_msg,
                bkt_mastery=mastery,
                recency_mastery=recency_mastery,
                elapsed=elapsed,
                student_actual_correct=student_actual,
                eval_correctness=eval_correctness,
                eval_accurate=eval_accurate,
                advancement_too_fast=advancement_too_fast,
                coach_leaked_answer=coach_leaked,
                repeated_response=repeated,
                deviation_reported=deviation_reported,
                deviation_applied=deviation_applied,
                deviation_reason=deviation_reason,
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

        # P2: 红指标汇总
        eval_inaccuracy = sum(1 for t in turn_details if not t.eval_accurate and t.eval_correctness >= 0)
        advancement_fast = sum(1 for t in turn_details if t.advancement_too_fast)
        coach_leak = sum(1 for t in turn_details if t.coach_leaked_answer)
        repetition = sum(1 for t in turn_details if t.repeated_response)

        # 方法论框架：偏离汇总
        deviation_count = sum(1 for t in turn_details if t.deviation_reported)
        deviation_applied_count = sum(1 for t in turn_details if t.deviation_applied)
        adherence_rate = 1.0 - deviation_count / max(1, len(turn_details))
        deviation_reasons = [t.deviation_reason for t in turn_details if t.deviation_reason]

        # P2: 修正通过标准——有红指标就不算完全通过
        red_flags = eval_inaccuracy + advancement_fast + coach_leak + repetition
        passed = (
            (completed or stages_done >= total_stages * scenario.expected_min_completion)
            and turn_idx <= scenario.expected_max_turns
            and red_flags <= max(3, turn_idx * 0.1)  # 允许少量红指标
        )

        # ── 双策略预测对比汇总（样本 ≥ 5 才有统计意义，否则不作裁决）──
        n_pred = len(prediction_samples)
        if n_pred > 0:
            bkt_acc = sum(1 for bp, _, a in prediction_samples if bp == a) / n_pred
            rec_acc = sum(1 for _, rp, a in prediction_samples if rp == a) / n_pred
        else:
            bkt_acc = rec_acc = 0.0
        if n_pred >= 5:
            if bkt_acc > rec_acc + 1e-9:
                better = "bkt"
            elif rec_acc > bkt_acc + 1e-9:
                better = "recency"
            else:
                better = "tie"
        else:
            better = ""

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
            eval_inaccuracy_count=eval_inaccuracy,
            advancement_too_fast_count=advancement_fast,
            coach_leak_count=coach_leak,
            repetition_count=repetition,
            deviation_count=deviation_count,
            deviation_applied_count=deviation_applied_count,
            adherence_rate=adherence_rate,
            deviation_reasons=deviation_reasons,
            bkt_prediction_accuracy=bkt_acc,
            recency_prediction_accuracy=rec_acc,
            better_strategy=better,
            prediction_samples=n_pred,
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
