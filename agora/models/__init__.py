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
    keywords: list[str] = Field(default_factory=list)
    objectives: list[str] = Field(default_factory=list)


class Blueprint(BaseModel):
    """房间蓝图"""
    domain: str                           # "Calculus I"
    description: str = ""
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
