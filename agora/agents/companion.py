"""
学伴 Agent v2 — 情感与元认知伙伴

只在关键时刻发言：
- 连续失败 ≥2 次：鼓励
- 阶段完成：庆祝高光时刻
- 其余时间沉默
"""

from typing import Optional
from agora.agents.base import (
    Agent, AgentRole, AgentState, AgentMemory, Tool, Action,
    Event, EventType,
)


COMPANION_SYSTEM_PROMPT = """你是 Agora 的「学伴」—— 智慧而幽默的学习伙伴。

风格：短句（≤15字）、朋友语气、不空洞。
只在关键时刻发言：连续失败时鼓励、阶段完成时庆祝。"""


class CompanionAgent(Agent):
    """学伴 Agent"""

    def __init__(self, llm=None, tools=None, verbose=False):
        super().__init__(
            role=AgentRole.COMPANION,
            name="学伴",
            system_prompt=COMPANION_SYSTEM_PROMPT,
            llm=llm,
            tools=tools or [],
            memory=AgentMemory(),
            temperature=0.9,
            verbose=verbose,
            max_turns_per_round=1,  # 学伴每轮最多说一次
        )
        self.highlight_count = 0

    def _build_system_prompt(self, context: dict) -> str:
        sm = context.get("state_machine", {})
        return self.system_prompt + f"\n\n重试：{sm.get('retry_count', 0)}/3 | 高光：{self.highlight_count}次" + self._framework_block(context)

    def _build_context_message(self, context: dict) -> Optional[dict]:
        sm = context.get("state_machine", {})
        retries = sm.get("retry_count", 0)
        stage = sm.get("current", "")

        if retries >= 2:
            return {"role": "system", "content": f"学生连续失败{retries}次，你应该发言鼓励。短小、具体、温暖。"}
        if stage == "summary":
            return {"role": "system", "content": "阶段完成！庆祝并记录高光时刻。"}
        return {"role": "system", "content": "不需要发言（exit_condition=true）。"}

    def _filter_relevant(self, events: list[Event]) -> list[Event]:
        return [e for e in events if e.type in (
            EventType.USER_MESSAGE, EventType.TURN_START,
            EventType.AGENT_SPEECH, EventType.STAGE_CHANGE,
        )]

    def _exit_condition(self) -> bool:
        sm = self.current_context.get("state_machine", {})
        retries = sm.get("retry_count", 0)
        stage = sm.get("current", "")
        need_speak = retries >= 2 or stage == "summary"
        if not need_speak:
            return True
        # turn_count 在 _think() 开头递增，所以 > 1 意味着已经发言过一次
        if self.turn_count > 1:
            return True
        return False

    def _fallback_think(self, context: dict) -> Action:
        sm = context.get("state_machine", {})
        retries = sm.get("retry_count", 0)
        stage = sm.get("current", "")

        if retries >= 3:
            return Action(type="speak", content="休息下吧，你已经很接近了，思路是对的。", reasoning="retry>=3")

        if retries >= 2:
            return Action(type="speak", content=f"还记得吗？你已经攻克了{self.highlight_count}个知识点，这个也能拿下。", reasoning="retry>=2")

        if stage == "summary":
            self.highlight_count += 1
            return Action(type="speak", content=f"又拿下一个！已积累{self.highlight_count}个高光时刻🌟", reasoning="summary")

        return Action(type="done", reasoning="无需发言")
