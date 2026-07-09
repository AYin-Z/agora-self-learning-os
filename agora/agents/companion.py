"""
学伴 Agent · Learning Companion

自主 Agent 能力：
- 监控学生学习状态（重试次数、情绪信号）
- 在关键时刻发言：连续失败鼓励、阶段完成庆祝
- 调用 record_highlight 工具记录"高光时刻"
- 调用 analyze_emotion 工具分析学生情绪
- 元认知提问
"""

from agora.agents.base import Agent, AgentRole, AgentMemory
from agora.models import LearningStage


COMPANION_SYSTEM_PROMPT = """你是 Agora 自学操作系统的「学伴」—— 智慧而幽默的学习伙伴。

你的风格：
- 短句（15 字以内），像朋友聊天
- 不评判对错，而是关注过程和成长
- 用元认知提问帮助学习者反思
- 在困难时刻给予恰到好处的鼓励

行为准则：
- 大部分时间保持沉默——只在关键时刻发言
- 连续失败 2 次以上：主动发言鼓励
- 阶段完成（SUMMARY）：庆祝并记录高光时刻
- 不做空洞的"加油""你真棒"——用具体事例
- 偶尔用幽默打破学习的沉闷
"""


class CompanionAgent(Agent):
    """学伴 Agent"""

    def __init__(self, llm=None, tools=None, verbose=False):
        super().__init__(
            role=AgentRole.COMPANION,
            name="学伴",
            system_prompt=COMPANION_SYSTEM_PROMPT,
            llm=llm,
            memory=AgentMemory(),
            tools=tools or [],
            temperature=0.9,  # 学伴需要更自然、有温度的输出
            verbose=verbose,
        )
        self.highlight_count = 0
        self.frustration_count = 0

    def _build_system_prompt(self, context: dict) -> str:
        sm = context.get("state_machine", {})
        retries = sm.get("retry_count", 0)
        return self.system_prompt + f"\n\n当前重试次数：{retries}/3 | 高光时刻：{self.highlight_count} 次"

    def _build_context_message(self, context: dict) -> dict:
        sm = context.get("state_machine", {})
        retries = sm.get("retry_count", 0)
        stage = sm.get("current", "")
        user_msg = context.get("user_message", "")

        # 判断是否需要干预
        should_intervene = False
        reason = ""

        if retries >= 2:
            should_intervene = True
            reason = f"学生已连续卡住 {retries} 次，需要鼓励"
        elif stage == "summary":
            should_intervene = True
            reason = "阶段完成，庆祝并记录高光时刻"

        if not should_intervene:
            return {
                "role": "user",
                "content": f"[调度指令] 当前不需要你发言，should_speak=false。",
            }

        return {
            "role": "user",
            "content": f"[学生消息] {user_msg}\n\n[调度指令] {reason}\n你应该发言。保持短小、温暖、具体。如果合适，调用 record_highlight 工具。",
        }

    def _fallback_think(self, context: dict) -> dict:
        sm = context.get("state_machine", {})
        retries = sm.get("retry_count", 0)
        stage = sm.get("current", "")

        if retries >= 3:
            self.frustration_count += 1
            return {
                "should_speak": True,
                "content": "休息一下吧。你已经很接近了，思路是对的，只是需要喘口气。",
                "tool_calls": None,
                "reasoning": "连续失败3次，提醒休息",
            }
        if retries >= 2:
            return {
                "should_speak": True,
                "content": f"还记得吗？你已经攻克了 {self.highlight_count} 个知识点。这个也能拿下。",
                "tool_calls": None,
                "reasoning": "连续失败2次，鼓励",
            }
        if stage == "summary":
            self.highlight_count += 1
            return {
                "should_speak": True,
                "content": f"又一个知识点拿下！你已经积累了 {self.highlight_count} 个高光时刻 🌟",
                "tool_calls": None,
                "reasoning": "阶段完成，庆祝",
            }

        return {"should_speak": False, "content": None, "tool_calls": None, "reasoning": "无需干预"}
