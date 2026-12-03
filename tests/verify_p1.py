"""
P1 验证脚本：用 DeepSeek 真 LLM 驱动微积分教学，跑 20 轮并打印完整 transcript。

目的：
- 首次在真实 LLM 下运行完整教学链路
- 逐字读 transcript，验证 prompt 设计和 Agent 分工假设
- 发现实际行为与预期之间的差距
"""

import os
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

# 强制使用 DeepSeek
os.environ["AGORA_LLM_PROVIDER"] = "deepseek"
os.environ["AGORA_LLM_MODEL"] = "deepseek-chat"

from agora.steward import Steward
from agora.testing import SimulatedStudent, StudentProfile


def main():
    steward = Steward(
        blueprints_dir=Path(__file__).parent.parent / "blueprints",
        llm_provider="deepseek",
        llm_model="deepseek-chat",
        verbose=False,
    )
    # 用 beginner 画像，答对率 0.35，不至于像 struggling 那样完全无法推进
    student = SimulatedStudent(profile=StudentProfile.BEGINNER, seed=123)

    room = steward.create_room("calculus")
    print(f"# 房间: {room.id}")
    print(f"# LLM: deepseek-chat")
    print(f"# 学生画像: beginner (correct_rate=0.35)")
    print()

    ctx = steward.start_learning(room.id)

    for turn_idx in range(20):
        if ctx.get("status") == "completed":
            print(f"\n## 第 {turn_idx} 轮后课程完成！")
            break

        sm = ctx.get("state_machine", {})
        stage = sm.get("current", "concept")
        node = ctx.get("current_node", {})
        node_name = node.get("stage", "?")

        student_msg = student.respond(f"Stage: {stage}", stage=stage)

        print(f"--- 第 {turn_idx + 1} 轮 [{stage}] {node_name} ---")
        print(f"👤 学生: {student_msg}")

        try:
            result = steward.learn_step(room.id, student_msg)
        except Exception as e:
            print(f"❌ learn_step 异常: {e}")
            import traceback
            traceback.print_exc()
            break

        msgs = result.get("messages", [])
        for m in msgs:
            role = m.get("role", "?")
            if m.get("type") == "speak":
                content = m.get("content", "")
                reasoning = m.get("reasoning", "")
                print(f"🤖 {role}: {content[:300]}")
                if reasoning:
                    print(f"   [reasoning: {reasoning[:150]}]")
            elif m.get("type") == "tool_call":
                tool = m.get("tool", "?")
                try:
                    args = json.loads(m.get("content", "{}"))
                except json.JSONDecodeError:
                    args = {}
                print(f"🔧 {role} → {tool}({json.dumps(args, ensure_ascii=False)[:200]})")

        bkt = result.get("bkt", {})
        new_stage = result.get("state_machine", {}).get("current", "?")
        print(f"   → 下一阶段: {new_stage} | BKT: {bkt.get('overall_mastery', 0):.3f}")
        print()

        ctx = {
            "status": "completed" if result.get("room", {}).get("status") == "completed" else "active",
            "room": result.get("room", {}),
            "state_machine": result.get("state_machine", {}),
            "current_node": result.get("current_node", {}),
            "total_stages": result.get("total_stages", ctx.get("total_stages", 1)),
        }

    # 最终总结
    final_room = steward.get_room(room.id)
    print("=" * 60)
    print(f"最终状态: {final_room.status.value if final_room else 'unknown'}")
    print(f"当前阶段索引: {final_room.current_stage if final_room else '?'}")
    print(f"BKT 终值: {final_room.bkt_scores if final_room else {}}")
    print(f"学生统计: {student.stats}")


if __name__ == "__main__":
    main()
