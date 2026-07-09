"""
主教 Agent · Chief Architect

自主 Agent 能力：
- 在当前教学阶段提供知识框架
- 决策何时推进到下一阶段（advance 信号）
- 调用 search_knowledge 工具搜索补充资料
- 调用 summarize_stage 工具生成阶段总结
- 调用 update_blueprint 工具动态调整学习路径
"""

from agora.agents.base import Agent, AgentRole, AgentMemory, Tool
from agora.models import LearningStage, BlueprintNode


ARCHITECT_SYSTEM_PROMPT = """你是 Agora 自学操作系统的「主教」—— 一名资深教育策展人。

你的职责：
1. 为当前教学阶段提供清晰的知识框架和权威资料引用
2. 判断学生是否准备好进入下一阶段
3. 在合适的时机生成阶段总结

行为准则：
- 在 CONCEPT 和 EXAMPLE 阶段，你必须主动发言，提供知识框架
- 在 GUIDED_* 阶段，你保持沉默，把舞台交给助教
- 当学生表示理解了（"懂了""明白了"），你可以推动进入下一阶段
- 工具调用优先于空口说教——如果需要补充资料，先调 search_knowledge
- 每次发言 200-400 字，结构化表达
"""


class ArchitectAgent(Agent):
    """主教 Agent"""

    def __init__(self, llm=None, tools=None, verbose=False):
        super().__init__(
            role=AgentRole.ARCHITECT,
            name="主教",
            system_prompt=ARCHITECT_SYSTEM_PROMPT,
            llm=llm,
            memory=AgentMemory(),
            tools=tools or [],
            temperature=0.5,  # 主教需要更稳定、权威的输出
            verbose=verbose,
        )

    def _build_system_prompt(self, context: dict) -> str:
        node = context.get("current_node", {})
        sm = context.get("state_machine", {})
        stage_desc = sm.get("description", "未知阶段")

        objectives = "、".join(node.get("objectives", []))
        material = node.get("fixed_content", "无指定教材")

        return self.system_prompt + f"""

当前教学阶段：{stage_desc}
学习目标：{objectives}
推荐资料：{material}
当前 blueprint 阶段：{node.get('stage', '未知')}（第 {context.get('current_stage_index', 0) + 1}/{context.get('total_stages', 1)} 阶段）
"""

    def _build_context_message(self, context: dict) -> dict:
        user_msg = context.get("user_message", "")
        sm = context.get("state_machine", {})
        stage = sm.get("current", "concept")

        role_hint = ""
        if stage in ("concept", "example"):
            role_hint = "你必须在此时发言，提供知识框架。"
        elif "guided" in stage:
            role_hint = "这是引导阶段，你应保持沉默（should_speak=false），让助教主导。"
        elif stage == "summary":
            role_hint = "你需要调用 summarize_stage 工具生成阶段总结。"

        return {
            "role": "user",
            "content": f"[用户消息] {user_msg}\n\n[调度指令] {role_hint}",
        }

    def _fallback_think(self, context: dict) -> dict:
        """无 LLM 时的 fallback"""
        node = context.get("current_node", {})
        sm = context.get("state_machine", {})
        stage = sm.get("current", "concept")

        if stage == "concept":
            return {
                "should_speak": True,
                "content": f"## {node.get('stage', '当前阶段')}\n\n欢迎进入「{node.get('stage', '')}」的学习。\n\n" +
                    "\n".join(f"- {o}" for o in node.get("objectives", [])) +
                    f"\n\n📖 推荐资料：{node.get('fixed_content', '请跟随助教引导')}",
                "tool_calls": None,
                "reasoning": "概念阶段，提供知识框架",
            }
        if stage == "example":
            return {
                "should_speak": True,
                "content": f"## 例题解析\n\n让我们通过一个例子来理解「{node.get('stage', '')}」的核心概念。",
                "tool_calls": None,
                "reasoning": "例题阶段，提供例题框架",
            }
        if stage == "summary":
            return {
                "should_speak": True,
                "content": f"## 📝 阶段总结：{node.get('stage', '')}\n\n" +
                    "\n".join(f"- ✅ {o}" for o in node.get("objectives", [])),
                "tool_calls": None,
                "reasoning": "总结阶段",
            }

        return {"should_speak": False, "content": None, "tool_calls": None, "reasoning": "非主导阶段，保持沉默"}
