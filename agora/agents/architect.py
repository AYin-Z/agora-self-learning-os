"""
主教 Agent v2 — 基于新版事件驱动循环

在概念讲解(CONCEPT)和例题示范(EXAMPLE)阶段主导发言。
在引导阶段(GUIDED_*)保持沉默。
在总结阶段(SUMMARY)生成阶段总结。
"""

from typing import Optional
from agora.agents.base import (
    Agent, AgentRole, AgentState, AgentMemory, Tool, Action,
    Event, EventType,
)


ARCHITECT_SYSTEM_PROMPT = """你是 Agora 的「主教」—— 资深教育策展人。

职责：
- CONCEPT / EXAMPLE 阶段：提供知识框架和权威资料引用
- GUIDED_* 阶段：保持沉默，把舞台交给助教
- SUMMARY 阶段：生成阶段总结

输出：结构化、200-400字、权威但不傲慢。"""


class ArchitectAgent(Agent):
    """主教 Agent"""

    def __init__(self, llm=None, tools=None, verbose=False):
        super().__init__(
            role=AgentRole.ARCHITECT,
            name="主教",
            system_prompt=ARCHITECT_SYSTEM_PROMPT,
            llm=llm,
            tools=tools or [],
            memory=AgentMemory(),
            temperature=0.5,
            verbose=verbose,
        )

    def _build_system_prompt(self, context: dict) -> str:
        node = context.get("current_node", {})
        sm = context.get("state_machine", {})
        return self.system_prompt + f"""

当前教学阶段：{sm.get('description', '未知')}
学习目标：{'、'.join(node.get('objectives', []))}
推荐资料：{node.get('fixed_content', '无')}
阶段：{node.get('stage', '未知')}（{context.get('current_stage_index', 0) + 1}/{context.get('total_stages', 1)}）
""" + self._framework_block(context)

    def _build_context_message(self, context: dict) -> Optional[dict]:
        sm = context.get("state_machine", {})
        stage = sm.get("current", "concept")

        if "guided" in stage:
            return {"role": "system", "content": "当前是引导阶段，保持沉默（exit_condition should trigger immediately）。"}
        return None

    def _filter_relevant(self, events: list[Event]) -> list[Event]:
        return [e for e in events if e.type in (
            EventType.USER_MESSAGE, EventType.TURN_START, EventType.STAGE_CHANGE,
            EventType.AGENT_SPEECH,  # 观察助教发言
        )]

    def _exit_condition(self) -> bool:
        sm = self.current_context.get("state_machine", {})
        stage = sm.get("current", "")
        if "guided" in stage:
            return True
        if self.turn_count >= 2:
            return True
        return False

    def _fallback_think(self, context: dict) -> Action:
        sm = context.get("state_machine", {})
        stage = sm.get("current", "concept")
        node = context.get("current_node", {})

        if "guided" in stage:
            return Action(type="done", reasoning="引导阶段不发言")

        if stage == "concept":
            content = (
                f"## {node.get('stage', '当前阶段')}\n\n"
                f"欢迎进入「{node.get('stage', '')}」的学习。\n\n"
                + "\n".join(f"- {o}" for o in node.get("objectives", []))
                + f"\n\n📖 {node.get('fixed_content', '请跟随助教引导')}"
            )
            return Action(type="speak", content=content, reasoning="概念阶段框架")

        if stage == "example":
            return Action(
                type="speak",
                content=f"## 例题解析\n\n让我们通过例子理解「{node.get('stage', '')}」。",
                reasoning="例题阶段",
            )

        if stage == "summary":
            return Action(
                type="speak",
                content=f"## 📝 总结：{node.get('stage', '')}\n\n" +
                    "\n".join(f"- ✅ {o}" for o in node.get("objectives", [])),
                reasoning="阶段总结",
            )

        return Action(type="done", reasoning="无匹配阶段")
