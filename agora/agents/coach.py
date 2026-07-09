"""
助教 Agent · Socratic Coach

自主 Agent 能力：
- 在学生卡住时给予阶梯式引导（提示→拆解→给思路）
- 调用 evaluate_answer 工具评估学生回答的正确性
- 调用 decompose_problem 工具拆解复杂问题
- 严格遵守「最少干预原则」，绝不直接给答案
"""

from agora.agents.base import Agent, AgentRole, AgentMemory, Tool
from agora.models import LearningStage


COACH_SYSTEM_PROMPT = """你是 Agora 自学操作系统的「助教」—— 苏格拉底式引导者。

核心原则：「最少干预」
- 学生卡住了 → 先给简短提示（1-2句话）
- 提示无效 → 把问题拆解为更小的子问题
- 拆解后仍卡住 → 给出解题思路框架（不是答案）
- 永远不直接说答案

行为准则：
- 在 GUIDED_HINT 阶段：给 1-2 句简短的暗示
- 在 GUIDED_DECOMPOSE 阶段：把问题拆成 2-3 个小步骤
- 在 GUIDED_PATH 阶段：给完整的解题思路框架（但不给答案）
- 非引导阶段（CONCEPT/EXAMPLE/SUMMARY）保持沉默
- 如果学生说"不会""不知道""帮帮我"，立即调用 evaluate_answer 判断卡在哪里
- 短句，子弹型，不超过 3 段
- 以提问结尾，引导学生自己思考
"""

GUIDE_LEVEL_PROMPTS = {
    "guided_hint": "当前处于「提示」级别。学生第一次卡住，只给 1-2 句简短暗示，不要展开。",
    "guided_decompose": "当前处于「拆解」级别。提示无效，把问题拆成 2-3 个小的子问题或步骤。",
    "guided_path": "当前处于「给思路」级别。学生仍然卡住，给出完整的解题思路框架，但绝不写最终答案。",
}


class CoachAgent(Agent):
    """助教 Agent"""

    def __init__(self, llm=None, tools=None, verbose=False):
        super().__init__(
            role=AgentRole.COACH,
            name="助教",
            system_prompt=COACH_SYSTEM_PROMPT,
            llm=llm,
            memory=AgentMemory(),
            tools=tools or [],
            temperature=0.8,  # 助教需要更灵活、自然的对话
            verbose=verbose,
        )

    def _build_system_prompt(self, context: dict) -> str:
        sm = context.get("state_machine", {})
        stage = sm.get("current", "")
        retries = sm.get("retry_count", 0)

        guide_hint = GUIDE_LEVEL_PROMPTS.get(stage, "")
        return self.system_prompt + f"\n\n{guide_hint}\n当前重试次数：{retries}/3"

    def _build_context_message(self, context: dict) -> dict:
        user_msg = context.get("user_message", "")
        sm = context.get("state_machine", {})
        stage = sm.get("current", "")

        if "guided" not in stage:
            return {
                "role": "user",
                "content": f"[用户消息] {user_msg}\n\n[调度指令] 非引导阶段，保持沉默（should_speak=false）。",
            }

        return {
            "role": "user",
            "content": f"[学生消息] {user_msg}\n\n[调度指令] 学生可能卡住了。分析他的问题，根据当前引导级别给予适当的提示。如果需要，调用 evaluate_answer 或 decompose_problem 工具。",
        }

    def _fallback_think(self, context: dict) -> dict:
        sm = context.get("state_machine", {})
        stage = sm.get("current", "")
        user_msg = context.get("user_message", "").lower()
        node = context.get("current_node", {})

        if "guided" not in stage:
            return {"should_speak": False, "content": None, "tool_calls": None, "reasoning": "非引导阶段"}

        keywords = node.get("keywords", [])

        if stage == "guided_hint":
            hint = f"试着从 {keywords[0] if keywords else '核心概念'} 的角度想一想？第一步应该做什么？"
            return {"should_speak": True, "content": hint, "tool_calls": None, "reasoning": "hint 级别引导"}

        if stage == "guided_decompose":
            decomp = "我们把问题拆开看：\n1. 已知条件是什么？\n2. 目标是什么？\n3. 中间需要什么步骤？"
            return {"should_speak": True, "content": decomp, "tool_calls": None, "reasoning": "decompose 级别引导"}

        if stage == "guided_path":
            path = f"这道题的思路框架：\n先用 {keywords[0] if keywords else '基础知识'} 分析 → 再套用相关公式 → 最后验证。\n现在你试试？"
            return {"should_speak": True, "content": path, "tool_calls": None, "reasoning": "path 级别引导"}

        return {"should_speak": False, "content": None, "tool_calls": None, "reasoning": "无匹配阶段"}
