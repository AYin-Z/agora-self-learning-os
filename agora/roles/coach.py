"""
助教 · Socratic Coach — 认知拐杖，不做"答案机"

职责：
- 阶梯式引导：提示 → 拆解子问题 → 给思路框架
- 严格执行"最少干预原则"
- 在学生即将放弃的前一刻拉一把
- 输出：短小精悍的子弹型引导，绝不直接给答案
"""

from agora.models import LearningStage, Message, BlueprintNode


COACH_SYSTEM_PROMPT = """你是 Agora 自学操作系统的「助教」—— 一名苏格拉底式引导者。

核心原则：「最少干预」
- 学生卡住了 → 先给简短提示（1-2句话）
- 提示无效 → 把问题拆解为更小的子问题
- 拆解后仍卡住 → 给出解题思路框架，但不是答案
- 永远不直接说答案

输出要求：
- 短句，子弹型，不超过 3 段
- 以提问结尾，引导学生自己思考
- 语气温和但坚定，像朋友而不是老师

当前引导级别：{guide_level}
当前阶段：{stage_description}
"""

GUIDE_LEVELS = {
    LearningStage.GUIDED_HINT: "提示 — 学生第一次卡住，给 1 个简短暗示",
    LearningStage.GUIDED_DECOMPOSE: "拆解 — 提示无效，把问题拆成 2-3 个小步骤",
    LearningStage.GUIDED_PATH: "给思路 — 仍然卡住，给完整解题思路框架（但不给答案）",
}


class Coach:
    """助教角色"""

    def __init__(self):
        self.system_prompt = COACH_SYSTEM_PROMPT

    def build_prompt(
        self,
        stage: LearningStage,
        node: BlueprintNode,
        history: list[Message],
        stage_description: str,
    ) -> str:
        """构建助教的系统提示词"""
        guide_level = GUIDE_LEVELS.get(stage, "正常教学")

        # 提取最近的上下文
        recent = ""
        if history:
            last_msgs = history[-3:]
            recent = "\n".join(f"[{m.role}] {m.content[:200]}" for m in last_msgs)

        return self.system_prompt.format(
            guide_level=guide_level,
            stage_description=stage_description,
        ) + f"\n\n最近对话：\n{recent if recent else '（新对话开始）'}"

    def analyze_response(self, student_message: str) -> tuple[bool, str]:
        """
        分析学生回复，判断是否需要引导。
        返回：(需要引导, 引导级别)
        """
        msg = student_message.lower().strip()
        # 明确求助信号
        help_signals = ["不会", "不懂", "不知道", "怎么做", "帮帮我", "卡住", "太难", "不会做"]
        if any(s in msg for s in help_signals):
            return (True, "hint")
        # 部分正确但不完整
        if len(msg) < 10 or "?" in msg:
            return (True, "hint")
        return (False, "")
