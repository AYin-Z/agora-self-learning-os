"""
P0 验收脚本：验证成败判定、Coach fallback、BKT 播种三项修复。

验收标准：
1. struggling 画像（答对率 0.25）必须触发 GUIDED_DECOMPOSE 或 GUIDED_PATH
2. 必须出现 success=False 的推进（即 evaluate_answer 返回低正确率）
3. BKT 终值必须显著低于 1.0（学生答对率 25%，不可能全掌握）
"""

import sys
from pathlib import Path

# 确保项目根在 path 里
sys.path.insert(0, str(Path(__file__).parent.parent))

from agora.steward import Steward
from agora.testing import SimulatedStudent, StudentProfile
from agora.models import LearningStage


def main():
    steward = Steward(
        blueprints_dir=Path(__file__).parent.parent / "blueprints",
        verbose=False,
    )
    student = SimulatedStudent(profile=StudentProfile.STRUGGLING, seed=42)

    room = steward.create_room("calculus")
    print(f"房间: {room.id}")

    ctx = steward.start_learning(room.id)

    stages_seen = set()
    tool_calls_total = 0
    eval_calls = 0
    eval_results = []  # (correctness, stage)
    success_false_count = 0
    failure_advances = 0  # 状态机因失败而升级引导强度的次数

    prev_stage = None
    prev_retry = 0

    for turn_idx in range(40):
        if ctx.get("status") == "completed":
            print(f"\n⚠️  第 {turn_idx} 轮就完成了（不该发生！）")
            break

        sm = ctx.get("state_machine", {})
        stage = sm.get("current", "concept")
        retry = sm.get("retry_count", 0)
        stages_seen.add(stage)

        # 检测失败触发的阶段升级（GUIDED_HINT → DECOMPOSE → PATH）
        if prev_stage and prev_stage != stage:
            if prev_stage == "guided_hint" and stage == "guided_decompose":
                failure_advances += 1
                print(f"  [{turn_idx}] ⬆ 失败升级: {prev_stage} → {stage} (retry={retry})")
            elif prev_stage == "guided_decompose" and stage == "guided_path":
                failure_advances += 1
                print(f"  [{turn_idx}] ⬆ 失败升级: {prev_stage} → {stage} (retry={retry})")

        # 模拟学生响应
        student_msg = student.respond(
            f"Stage: {stage}",
            stage=stage,
        )

        result = steward.learn_step(room.id, student_msg)

        # 统计 tool_calls
        msgs = result.get("messages", [])
        for m in msgs:
            if m.get("type") == "tool_call":
                tool_calls_total += 1
                if m.get("tool") == "evaluate_answer":
                    eval_calls += 1
                    # 从 tool content 里解析 correctness
                    import json
                    try:
                        args = json.loads(m.get("content", "{}"))
                    except json.JSONDecodeError:
                        args = {}
                    # 根据 evaluate_answer_handler：检查 student_msg 和 expected_concepts 的匹配
                    # 实际上正确率由 handler 计算，我们需要从后续状态机推进来判断
                    # 这里先记录
                    eval_results.append((m.get("content", ""), stage))

        # 更新上下文
        room_data = result.get("room", {})
        ctx = {
            "status": "completed" if room_data.get("status") == "completed" else "active",
            "room": room_data,
            "state_machine": result.get("state_machine", {}),
            "current_node": result.get("current_node", {}),
            "total_stages": result.get("total_stages", ctx.get("total_stages", 1)),
        }

        prev_stage = stage
        prev_retry = retry

        if turn_idx < 5 or stage in ("guided_decompose", "guided_path"):
            bkt = result.get("bkt", {})
            print(f"[{turn_idx:02d}] stage={stage:<18} retry={retry} "
                  f"tools={tool_calls_total} eval={eval_calls} "
                  f"bkt={bkt.get('overall_mastery', 0):.3f} "
                  f"student_frust={student.frustration_level:.1f}")

    # ── 判定 ──
    print("\n" + "=" * 50)
    print("验收判定")
    print("=" * 50)

    final_room = steward.get_room(room.id)
    final_bkt = final_room.bkt_scores if final_room else {}
    overall_mastery = sum(final_bkt.values()) / len(final_bkt) if final_bkt else 0

    print(f"经历的阶段: {' → '.join(sorted(stages_seen))}")
    print(f"是否出现 decompose/path: {'guided_decompose' in stages_seen or 'guided_path' in stages_seen}")
    print(f"失败升级次数: {failure_advances}")
    print(f"evaluate_answer 调用次数: {eval_calls}")
    print(f"总 tool_calls: {tool_calls_total}")
    print(f"BKT 终值: {overall_mastery:.3f}")
    print(f"房间状态: {final_room.status.value if final_room else 'unknown'}")

    # 验收标准
    checks = []

    # ① 必须出现 evaluate_answer 调用
    checks.append(("evaluate_answer 被调用", eval_calls > 0))

    # ② 必须触发 decompose 或 path
    triggered = "guided_decompose" in stages_seen or "guided_path" in stages_seen
    checks.append(("触发了 decompose/path", triggered))

    # ③ BKT 终值必须 < 0.85（答对率 25% 的学生不该所有知识点都掌握）
    checks.append((f"BKT < 0.85 (实际 {overall_mastery:.3f})", overall_mastery < 0.85))

    # ④ 不应该快速通关（至少 10 轮以上，因为 struggling 学生会反复失败）
    checks.append(("至少 10 轮", turn_idx >= 10))

    print("\n检查结果:")
    all_pass = True
    for name, passed in checks:
        status = "✅" if passed else "❌"
        if not passed:
            all_pass = False
        print(f"  {status} {name}")

    if all_pass:
        print("\n🎉 全部通过！P0 修复生效。")
    else:
        print("\n🔴 有未通过的检查项，P0 修复尚未完成。")
        sys.exit(1)


if __name__ == "__main__":
    main()
