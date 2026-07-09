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

最少干预原则：
- GUIDED_HINT：简短暗示（1-2句）
- GUIDED_DECOMPOSE：拆解为子问题（2-3步）
- GUIDED_PATH：给思路框架（不给答案）

短句、子弹型、以提问结尾。"""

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
        return self.system_prompt + f"\n\n{hint}\n重试：{sm.get('retry_count', 0)}/3"

    def _build_context_message(self, context: dict) -> Optional[dict]:
        sm = context.get("state_machine", {})
        stage = sm.get("current", "")
        if "guided" not in stage:
            return {"role": "system", "content": "非引导阶段，保持沉默（exit_condition=true）。"}
        return {"role": "system", "content": "学生可能卡住了。分析他的问题，给予适当引导。如果需要，调用 evaluate_answer。"}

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

        if stage == "guided_hint":
            kw = keywords[0] if keywords else "核心概念"
            return Action(type="speak", content=f"从 {kw} 的角度想想？第一步做什么？", reasoning="hint")

        if stage == "guided_decompose":
            return Action(type="speak", content="拆开看：\n1. 已知条件？\n2. 目标？\n3. 中间步骤？", reasoning="decompose")

        if stage == "guided_path":
            kw = keywords[0] if keywords else "基础知识"
            return Action(type="speak", content=f"思路框架：用 {kw} 分析→套公式→验证。试试？", reasoning="path")

        return Action(type="done", reasoning="无匹配")
