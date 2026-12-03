"""
助教 Agent v2 — 苏格拉底引导者

只在 GUIDED_* 阶段活跃。
根据引导级别（hint → decompose → path）递增强度。
"""

from typing import Optional
from agora.agents.base import (
    Agent, AgentRole, AgentState, AgentMemory, Tool, Action,
    Event, EventType,
)


COACH_SYSTEM_PROMPT = """你是 Agora 的「助教」—— 苏格拉底式引导者。

纪律（必须遵守）：
1. 任何引导发言之前，必须先调用判分工具评估学生回答：
   - CONCEPT/DESIGN 节点用 mastery_assess 评估概念解释质量（Feynman 式，看解释是否讲清来龙去脉）
   - MEMORY/PROCEDURE 节点用 evaluate_answer 定量评估回答
2. 根据评估结果（correctness/missing）调整引导策略：
   - correctness >= 0.7：简短肯定 + 推进到下一步
   - 0.4 <= correctness < 0.7：指出缺失的概念，给 hint
   - correctness < 0.4：从最基础的概念重新引导
3. 短句、子弹型、以提问结尾
4. 绝不说"让我看看你的进度"之类的话——直接评估、直接引导"""

GUIDE_PROMPTS = {
    "guided_hint": "当前：提示级别。只给1-2句暗示。",
    "guided_decompose": "当前：拆解级别。把问题拆成2-3个小步骤。",
    "guided_path": "当前：给思路级别。给解题框架但不给答案。",
}


class CoachAgent(Agent):
    """助教 Agent"""

    def __init__(self, llm=None, tools=None, verbose=False):
        super().__init__(
            role=AgentRole.COACH,
            name="助教",
            system_prompt=COACH_SYSTEM_PROMPT,
            llm=llm,
            tools=tools or [],
            memory=AgentMemory(),
            temperature=0.8,
            verbose=verbose,
        )

    def _build_system_prompt(self, context: dict) -> str:
        sm = context.get("state_machine", {})
        stage = sm.get("current", "")
        hint = GUIDE_PROMPTS.get(stage, "")
        return self.system_prompt + f"\n\n{hint}\n重试：{sm.get('retry_count', 0)}/3" + self._framework_block(context)

    def _build_context_message(self, context: dict) -> Optional[dict]:
        sm = context.get("state_machine", {})
        stage = sm.get("current", "")
        if "guided" not in stage:
            return {"role": "system", "content": "非引导阶段，保持沉默（exit_condition=true）。"}
        node = context.get("current_node", {})
        keywords = node.get("keywords", [])
        # 知识类型感知门控：CONCEPT/DESIGN 用定性 mastery_assess，MEMORY/PROCEDURE 用定量 evaluate_answer
        kt = node.get("knowledge_type", "concept")
        if kt in ("concept", "design"):
            judge_hint = "CONCEPT/DESIGN 节点用 mastery_assess 评估概念解释质量（Feynman 式）。"
        else:
            judge_hint = "MEMORY/PROCEDURE 节点用 evaluate_answer 定量评估回答。"
        return {
            "role": "system",
            "content": (
                f"引导阶段。{judge_hint}"
                f"期望概念: {', '.join(keywords) if keywords else '无'}。"
                f"评估后再发言引导。"
                f"若学生状态符合框架『允许偏离』情形（如连续失败情绪受挫、已完全掌握），"
                f"必须先调用 report_deviation 说明原因再行动。"
            ),
        }

    def _filter_relevant(self, events: list[Event]) -> list[Event]:
        return [e for e in events if e.type in (
            EventType.USER_MESSAGE, EventType.TURN_START, EventType.STAGE_CHANGE,
        )]

    def _exit_condition(self) -> bool:
        sm = self.current_context.get("state_machine", {})
        stage = sm.get("current", "")
        if "guided" not in stage:
            return True
        if self.turn_count > 2:
            return True
        return False

    def _fallback_think(self, context: dict) -> Action:
        sm = context.get("state_machine", {})
        stage = sm.get("current", "")
        node = context.get("current_node", {})
        keywords = node.get("keywords", [])

        if "guided" not in stage:
            return Action(type="done", reasoning="非引导阶段")

        # P0-②: 第一轮 → 先调用判分工具评估学生回答。
        # 知识类型感知门控：CONCEPT/DESIGN 用定性 mastery_assess（Feynman 式解释），
        # MEMORY/PROCEDURE 用定量 evaluate_answer。
        if self.turn_count == 1:
            # 从记忆中取最近一条用户消息作为 student_answer / explanation
            student_msg = ""
            for m in reversed(self.memory.short_term):
                if m.get("role") == "user":
                    student_msg = m.get("content", "")
                    break

            kt = node.get("knowledge_type", "concept")
            if kt in ("concept", "design"):
                return Action(
                    type="tool_call",
                    tool_name="mastery_assess",
                    tool_args={
                        "explanation": student_msg,
                        "concept": "、".join(keywords) if keywords else node.get("stage", ""),
                    },
                    reasoning=f"定性门控：评估概念解释质量（{stage}，{kt}）",
                )

            return Action(
                type="tool_call",
                tool_name="evaluate_answer",
                tool_args={
                    "student_answer": student_msg,
                    "expected_concepts": keywords,
                },
                reasoning=f"评估学生回答（{stage}）",
            )

        # P0-②: 第二轮 → 根据评估结果发言
        result = getattr(self, 'last_tool_result', {}) or {}
        correctness = result.get("correctness", 0.0)
        missing = result.get("missing", [])

        if stage == "guided_hint":
            kw = keywords[0] if keywords else "核心概念"
            if correctness < 0.4:
                return Action(type="speak", content=f"从 {kw} 的角度重新想想？第一步做什么？", reasoning="hint (low)")
            return Action(type="speak", content=f"不错，从 {kw} 的角度再深入一步？", reasoning="hint (ok)")

        if stage == "guided_decompose":
            if missing:
                missing_str = "、".join(missing[:3])
                return Action(type="speak", content=f"拆开看：\n1. 已知条件是什么？\n2. 你漏了 {missing_str}\n3. 中间步骤怎么连起来？", reasoning="decompose")
            return Action(type="speak", content="拆开看：\n1. 已知条件？\n2. 目标？\n3. 中间步骤？", reasoning="decompose")

        if stage == "guided_path":
            kw = keywords[0] if keywords else "基础知识"
            if correctness < 0.3:
                return Action(type="speak", content=f"思路框架：回顾 {kw} 的定义→识别题型→套用公式→验证。试试？", reasoning="path (low)")
            return Action(type="speak", content=f"思路框架：用 {kw} 分析→套公式→验证。试试？", reasoning="path")

        return Action(type="done", reasoning="无匹配")
