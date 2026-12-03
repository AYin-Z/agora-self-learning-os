"""
模拟学生 Agent — 用于自动化评测教学系统

提供 4 种学生画像：
- Beginner: 经常犯错，需要多次引导
- FastLearner: 快速掌握，错误少
- Struggling: 频繁求助，容易受挫
- Overconfident: 自认为懂了，但实际理解不深

每种画像定义行为模式：
- 对主教发言的响应模式
- 对助教引导的响应模式
- 错误概率曲线
- 受挫信号频率
"""

import random
from dataclasses import dataclass, field
from enum import Enum


class StudentProfile(str, Enum):
    BEGINNER = "beginner"
    FAST_LEARNER = "fast_learner"
    STRUGGLING = "struggling"
    OVERCONFIDENT = "overconfident"


@dataclass
class StudentBehavior:
    """学生行为参数"""
    profile: StudentProfile
    correct_rate: float = 0.5         # 首次回答正确概率
    help_frequency: float = 0.3       # 主动求助频率
    frustration_threshold: int = 3    # 连续失败几次开始表达挫败
    signal_understanding: bool = True # 是否会正确反馈"我理解了"

    # 响应模板库
    concept_responses: list[str] = field(default_factory=list)
    hint_success_responses: list[str] = field(default_factory=list)
    hint_fail_responses: list[str] = field(default_factory=list)
    frustration_signals: list[str] = field(default_factory=list)


# 预定义画像
PROFILES: dict[StudentProfile, StudentBehavior] = {
    StudentProfile.BEGINNER: StudentBehavior(
        profile=StudentProfile.BEGINNER,
        correct_rate=0.35,
        help_frequency=0.5,
        frustration_threshold=2,
        concept_responses=["好的，我大概理解了", "能再解释一下吗？", "这个有点抽象..."],
        hint_success_responses=["哦！我明白了", "原来是这样", "懂了，我试试"],
        hint_fail_responses=["还是不太懂...", "能再提示一下吗？", "这一步我不太确定"],
        frustration_signals=["好难啊", "我是不是不适合学这个", "完全看不懂"],
    ),
    StudentProfile.FAST_LEARNER: StudentBehavior(
        profile=StudentProfile.FAST_LEARNER,
        correct_rate=0.85,
        help_frequency=0.1,
        frustration_threshold=4,
        concept_responses=["明白了，继续吧", "很清楚", "理解了"],
        hint_success_responses=["懂了！", "原来如此", "明白了，下一步？"],
        hint_fail_responses=["嗯...再想想", "这里有点疑惑"],
        frustration_signals=["这个有点绕"],
    ),
    StudentProfile.STRUGGLING: StudentBehavior(
        profile=StudentProfile.STRUGGLING,
        correct_rate=0.25,
        help_frequency=0.7,
        frustration_threshold=2,
        concept_responses=["嗯...好", "我再看看", "不太确定"],
        hint_success_responses=["好像懂了", "大概...明白了吧"],
        hint_fail_responses=["不会", "不知道怎么做", "帮帮我", "太难了"],
        frustration_signals=["我真的不行", "放弃吧", "学不会了", "好累"],
    ),
    StudentProfile.OVERCONFIDENT: StudentBehavior(
        profile=StudentProfile.OVERCONFIDENT,
        correct_rate=0.55,  # 实际正确率不高
        help_frequency=0.05,  # 很少求助
        frustration_threshold=5,
        concept_responses=["简单", "懂了懂了", "这有什么难的"],
        hint_success_responses=["早说嘛", "明白了", "就这样？"],
        hint_fail_responses=["嗯知道了", "我会了"],  # 明明不会但说会了
        frustration_signals=[],
    ),
}


class SimulatedStudent:
    """模拟学生"""

    def __init__(self, profile: StudentProfile = StudentProfile.BEGINNER, seed: int = 42):
        self.profile = profile
        self.behavior = PROFILES[profile]
        self.rng = random.Random(seed)
        self.consecutive_failures = 0
        self.consecutive_successes = 0
        self.total_turns = 0
        self.total_failures = 0
        self.frustration_level = 0.0
        self.last_was_correct: bool = False  # P2: 暴露上一次回答的真实对错
        self.last_correctness: float = 0.0   # P2: 上一次评估的连续值

    def respond(self, agent_message: str, stage: str = "concept") -> str:
        """
        根据 Agent 发言生成学生响应。

        stage 告知当前教学阶段：
        - concept/example: 学生回应主教的知识讲解
        - guided_*: 学生回应对引导
        """
        self.total_turns += 1

        if "guided" in stage:
            return self._respond_to_guidance(agent_message)
        else:
            return self._respond_to_lecture(agent_message)

    def _respond_to_lecture(self, message: str) -> str:
        """回应主教的讲解"""
        msg_lower = message.lower()
        b = self.behavior

        # 如果内容包含教学目标关键词，有一定概率表示理解
        if any(w in msg_lower for w in ["目标", "学习", "框架", "概念", "欢迎"]):
            return self.rng.choice(b.concept_responses)

        # 检查是否需要帮助
        if self.rng.random() < b.help_frequency:
            return self.rng.choice(b.hint_fail_responses)

        return self.rng.choice(b.concept_responses)

    def _respond_to_guidance(self, message: str) -> str:
        """回应助教的引导"""
        b = self.behavior

        # 决定这次回答正确还是错误
        is_correct = self.rng.random() < b.correct_rate

        # 挫败感加成：连续失败越多，正确率越低
        frustration_penalty = min(0.3, self.consecutive_failures * 0.08)
        if is_correct:
            actual_correct = self.rng.random() < (b.correct_rate - frustration_penalty)
        else:
            actual_correct = False

        # P2: 暴露真实对错供 Harness 使用
        self.last_was_correct = actual_correct
        self.last_correctness = 1.0 if actual_correct else 0.0

        if actual_correct:
            self.consecutive_successes += 1
            self.consecutive_failures = 0
            self.frustration_level = max(0, self.frustration_level - 0.3)
            return self.rng.choice(b.hint_success_responses)
        else:
            self.consecutive_failures += 1
            self.consecutive_successes = 0
            self.total_failures += 1
            self.frustration_level = min(1.0, self.frustration_level + 0.2)

            # 挫败信号
            if self.consecutive_failures >= b.frustration_threshold and self.rng.random() < 0.6:
                return self.rng.choice(b.frustration_signals)

            return self.rng.choice(b.hint_fail_responses)

    @property
    def is_frustrated(self) -> bool:
        return self.frustration_level >= 0.6

    @property
    def stats(self) -> dict:
        return {
            "profile": self.profile.value,
            "total_turns": self.total_turns,
            "total_failures": self.total_failures,
            "consecutive_failures": self.consecutive_failures,
            "frustration_level": round(self.frustration_level, 2),
            "effective_correct_rate": (
                round(1 - self.total_failures / max(1, self.total_turns), 2)
            ),
        }
