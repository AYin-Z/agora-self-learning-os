"""数据模型定义 — 基于 Pydantic"""

from pydantic import BaseModel, Field
from typing import Optional, Literal
from datetime import datetime
from enum import Enum


class LearningStage(str, Enum):
    """教学法状态机阶段"""
    CONCEPT = "concept"           # 概念讲解
    EXAMPLE = "example"           # 例题示范
    GUIDED_HINT = "guided_hint"   # 你做我评·提示
    GUIDED_DECOMPOSE = "guided_decompose"  # 你做我评·拆解
    GUIDED_PATH = "guided_path"   # 你做我评·给思路
    SUMMARY = "summary"           # 总结


class InteractionMode(str, Enum):
    """交互形态"""
    TEXT = "text"                 # 纯文本对话
    CODE_SANDBOX = "code_sandbox"  # 代码沙盒
    WHITEBOARD = "whiteboard"     # 白板+LaTeX
    VIDEO_COMMENT = "video_comment"  # 视频讲解
    VOICE = "voice"               # 语音对话


class KnowledgeStructure(str, Enum):
    """领域的知识结构类型 — 决定该领域天然的组织方式"""
    LAYERED = "layered"        # 层垒式：严格前置依赖，DAG（数学、物理）
    NARRATIVE = "narrative"    # 叙事网：时间线+因果链，弱依赖（历史）
    SPIRAL = "spiral"          # 螺旋式：同概念反复回来，逐次加深（编程）
    IMMERSION = "immersion"    # 浸泡式：高频复现+技能自动化（语言口语）


class ProgressionModel(str, Enum):
    """推进模型 — 决定状态机如何在 pedagogy_flow 的节点间移动"""
    LINEAR = "linear"            # 线性：掌握当前才解锁下一个（层垒领域）
    INTERLEAVED = "interleaved"  # 交替：多主题轮转复现，按遗忘曲线插空（浸泡）
    ITERATIVE = "iterative"      # 迭代：允许回退重做，可推翻重来（写作）
    NETWORKED = "networked"      # 网状：按依赖/兴趣跳转，无固定顺序（叙事）


class KnowledgeType(str, Enum):
    """知识点类型 — 决定判分门控方式与间隔复习节奏（借鉴 DeepTutor）"""
    MEMORY = "memory"            # 记忆型：高频复现（问候语、词汇），定量门控 + 短间隔
    PROCEDURE = "procedure"      # 程序型：计算/操作步骤（求导、编程任务），定量门控
    CONCEPT = "concept"          # 概念型：Feynman 式解释质量，定性门控（默认）
    DESIGN = "design"            # 设计型：写作/方案创作，定性门控 + 长间隔


class RoomStatus(str, Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class Profile(BaseModel):
    """用户画像"""
    name: str = "Learner"
    preferred_style: str = "visual"      # visual / textual / interactive
    pace: str = "moderate"                # slow / moderate / fast
    knowledge_level: dict[str, int] = Field(default_factory=dict)  # domain→level(1-5)
    preferences: dict = Field(default_factory=dict)  # "我喜欢比喻式教学"
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())


class BlueprintNode(BaseModel):
    """blueprint.yaml 中的一个教学阶段"""
    stage: str                            # "极限概念"
    fixed_content: str = ""               # 官方必读内容
    interaction_mode: InteractionMode = InteractionMode.TEXT
    knowledge_type: KnowledgeType = KnowledgeType.CONCEPT  # 知识类型（默认 concept，旧蓝图零改动兼容）
    keywords: list[str] = Field(default_factory=list)
    objectives: list[str] = Field(default_factory=list)


class Blueprint(BaseModel):
    """房间蓝图"""
    domain: str                           # "Calculus I"
    description: str = ""
    # 领域异质性声明。默认 layered/linear → 旧蓝图零改动仍按数学式线性推进（向后兼容）
    knowledge_structure: KnowledgeStructure = KnowledgeStructure.LAYERED
    progression_model: ProgressionModel = ProgressionModel.LINEAR
    pedagogy_flow: list[BlueprintNode] = Field(default_factory=list)
    guardrails: dict = Field(default_factory=lambda: {
        "max_retries": 3,
        "min_session_time": 5,
    })


class Room(BaseModel):
    """学习房间"""
    id: str
    domain: str
    status: RoomStatus = RoomStatus.ACTIVE
    current_stage: int = 0                # blueprint.pedagogy_flow 索引
    current_learning_stage: LearningStage = LearningStage.CONCEPT
    retry_count: int = 0
    node_visits: list[int] = Field(default_factory=list)  # 每个 pedagogy_flow 节点被访问次数（interleaved 推进用）
    last_reviewed_days: list[int] = Field(default_factory=list)  # 每节点距上次复习的天数（间隔复习调度用，interleaved）
    bkt_scores: dict[str, float] = Field(default_factory=dict)  # 知识点→掌握概率
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now().isoformat())


class Message(BaseModel):
    """教学对话消息"""
    role: Literal["architect", "coach", "companion", "user", "system"]
    content: str
    stage: Optional[LearningStage] = None
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


class ComponentSpec(BaseModel):
    """社区组件规范"""
    name: str
    version: str
    description: str = ""
    interaction_mode: InteractionMode
    entry: str                           # 入口文件路径
    dependencies: list[str] = Field(default_factory=list)
