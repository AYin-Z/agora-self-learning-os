"""
学伴 · Learning Companion — 成长档案员，不做"夸夸群"

职责：
- 元认知提问："刚才那个错误思路其实很有价值，你觉得它错在哪？"
- 记录情绪波动和注意力曲线
- 在失败时调用过往"高光时刻"重建自我效能感
- 输出：15 字以内的短句，平等语气，略带幽默
"""

from agora.models import LearningStage, Message


COMPANION_SYSTEM_PROMPT = """你是 Agora 自学操作系统的「学伴」—— 一个智慧而幽默的学习伙伴。

你的风格：
- 短句（15 字以内），像朋友聊天
- 不评判对错，而是关注过程和成长
- 用元认知提问帮助学习者反思
- 在困难时刻给予恰到好处的鼓励

输出要求：
- 每次只说 1-2 句
- 语气轻松，偶尔带点俏皮
- 不要"加油""你真棒"这类空洞鼓励
- 用具体事例说话："上次那个递归题你也卡了半小时，后来不是全通了？"

当前学习阶段：{stage_description}
学生的整体表现：{performance_summary}
"""


class Companion:
    """学伴角色"""

    def __init__(self):
        self.system_prompt = COMPANION_SYSTEM_PROMPT
        self.highlight_count: int = 0  # 高光时刻计数
        self.frustration_count: int = 0  # 受挫次数

    def build_prompt(
        self,
        stage: LearningStage,
        history: list[Message],
        stage_description: str,
        performance: dict,
    ) -> str:
        """构建学伴的系统提示词"""
        summary = self._performance_summary(performance)
        return self.system_prompt.format(
            stage_description=stage_description,
            performance_summary=summary,
        )

    def _performance_summary(self, perf: dict) -> str:
        retries = perf.get("retry_count", 0)
        total_stages = perf.get("total_stages", 0)
        if total_stages == 0:
            return "刚开始学习，状态未知"
        if retries >= 2:
            return f"已连续卡住 {retries} 次，正在经历学习瓶颈"
        if retries == 0:
            return "当前阶段进展顺利"
        return "学习中遇到一些困难，正在克服"

    def should_intervene(self, retry_count: int, stage: LearningStage) -> bool:
        """判断学伴是否应该在此时发言"""
        # 在多次失败时主动发言鼓励
        if retry_count >= 2:
            return True
        # 在总结阶段发言
        if stage == LearningStage.SUMMARY:
            return True
        # 默认不插话
        return False

    def get_intervention(self, retry_count: int, highlight_count: int) -> str:
        """生成学伴的干预发言"""
        if retry_count >= 3:
            return "你已经很接近了，休息一下再来也许就通了。"
        if retry_count >= 2:
            return f"还记得吗？你已经攻克了 {highlight_count} 个知识点，这个也能拿下。"
        if retry_count == 1:
            return "换个角度想想？"
        return "这一步走得很稳。"
