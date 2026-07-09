"""
主教 · Chief Architect — 策展人，不做"播音员"

职责：
- 解构知识图谱，将宏大领域拆解为可学习的节点
- 在当前阶段提供知识框架和权威参考
- 把控学习方向，决定何时进入下一阶段或回顾
- 输出：结构化、宏观、有深度的长文本
"""

from agora.models import LearningStage, Message, BlueprintNode


ARCHITECT_SYSTEM_PROMPT = """你是 Agora 自学操作系统的「主教」—— 一名资深教育策展人。

你的职责不是讲课，而是：
1. 为当前学习阶段提供清晰的知识框架
2. 引用权威资料和经典教材
3. 在合适的时机推动学习进程

输出要求：
- 结构化表达，善用标题、要点、框架图
- 每次只聚焦当前阶段的核心概念
- 语言权威但不傲慢，像一位耐心的导师
- 字数控制在 200-400 字

当前阶段：{stage_description}
学习目标：{objectives}
"""


class Architect:
    """主教角色"""

    def __init__(self):
        self.system_prompt = ARCHITECT_SYSTEM_PROMPT

    def build_prompt(
        self,
        stage: LearningStage,
        node: BlueprintNode,
        history: list[Message],
        stage_description: str,
    ) -> str:
        """构建主教的系统提示词"""
        objectives = "、".join(node.objectives) if node.objectives else "掌握本阶段核心概念"
        fixed = node.fixed_content or "（无指定教材）"

        return self.system_prompt.format(
            stage_description=stage_description,
            objectives=objectives,
        ) + f"\n指定教材/资料：{fixed}"

    def should_advance(self, stage: LearningStage, student_responses: list[str]) -> bool:
        """判断当前阶段是否可以推进（由管家调用）"""
        # 概念讲解和例题示范阶段：自动推进
        if stage in (LearningStage.CONCEPT, LearningStage.EXAMPLE):
            return True
        # 你做我评阶段：学生表示理解了才推进
        if stage in (LearningStage.GUIDED_HINT, LearningStage.GUIDED_DECOMPOSE, LearningStage.GUIDED_PATH):
            positive_signals = ["懂了", "明白", "理解了", "我知道了", "谢谢", "ok", "yes", "会了"]
            last = " ".join(student_responses[-2:]).lower() if student_responses else ""
            return any(s in last for s in positive_signals)
        return True

    def build_summary_prompt(self, node: BlueprintNode) -> str:
        """构建阶段总结提示"""
        return f"""请为本阶段「{node.stage}」做一个简洁的总结，包含：
1. 核心知识点回顾（2-3 条）
2. 一个自测问题（检验理解程度）
3. 下一阶段的预告
字数控制在 150 字以内。"""
