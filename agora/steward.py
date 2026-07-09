"""
管家 · Steward — 全局调度器

职责：
- 房间的创建、状态管理
- 教学流程编排：主教 → 助教 → 学伴的协作调度
- 状态机驱动教学过程
- 跨房间上下文联动（未来）
"""

import uuid
from pathlib import Path
from typing import Optional
from datetime import datetime

from agora.kernel.fs import AgoraFS
from agora.kernel.blueprint import parse_blueprint_str, parse_blueprint
from agora.kernel.state_machine import StateMachine
from agora.models import (
    Room, RoomStatus, Message, LearningStage,
    Blueprint, BlueprintNode, Profile,
)
from agora.roles.architect import Architect
from agora.roles.coach import Coach
from agora.roles.companion import Companion


class Steward:
    """管家"""

    def __init__(self, fs: Optional[AgoraFS] = None, blueprints_dir: Optional[Path] = None):
        self.fs = fs or AgoraFS()
        self.blueprints_dir = blueprints_dir or Path(__file__).parent.parent / "blueprints"
        self.architect = Architect()
        self.coach = Coach()
        self.companion = Companion()

    # ── 房间管理 ──

    def list_rooms(self) -> list[dict]:
        """列出所有房间"""
        rooms = []
        for rid in self.fs.list_rooms():
            state = self.fs.load_room_state(rid)
            if state:
                rooms.append(state)
        return sorted(rooms, key=lambda r: r.get("updated_at", ""), reverse=True)

    def create_room(self, template_id: str) -> Room:
        """从模板创建新房间"""
        # 读取模板
        template_path = self.blueprints_dir / f"{template_id}.yaml"
        if not template_path.exists():
            raise ValueError(f"模板 '{template_id}' 不存在")

        blueprint_yaml = template_path.read_text()
        blueprint = parse_blueprint(template_path)

        room_id = f"{template_id}_{uuid.uuid4().hex[:8]}"
        now = datetime.now().isoformat()

        room = Room(
            id=room_id,
            domain=blueprint.domain,
            current_stage=0,
        )

        # 写入文件系统
        self.fs.create_room(room_id, blueprint_yaml)
        self.fs.save_room_state(room_id, room.model_dump())

        return room

    def get_room(self, room_id: str) -> Optional[Room]:
        """获取房间状态"""
        state = self.fs.load_room_state(room_id)
        if not state:
            return None
        return Room(**state)

    def list_templates(self) -> list[dict]:
        """列出所有可用的蓝图模板"""
        return self.fs.list_templates(self.blueprints_dir)

    def get_blueprint(self, template_id: str) -> Optional[dict]:
        """获取模板详情"""
        path = self.blueprints_dir / f"{template_id}.yaml"
        if not path.exists():
            return None
        return parse_blueprint(path).model_dump()

    # ── 教学流程 ──

    def start_learning(self, room_id: str) -> dict:
        """
        开始/恢复学习会话。
        返回当前阶段的教学上下文：blueprint 节点信息 + 主教的开场白提示 + 状态机状态
        """
        room = self.get_room(room_id)
        if not room:
            raise ValueError(f"房间 '{room_id}' 不存在")

        bp = self.fs.load_blueprint(room_id)
        if not bp:
            raise ValueError("blueprint 已损坏")

        nodes = bp.get("pedagogy_flow", [])
        if room.current_stage >= len(nodes):
            return {"status": "completed", "message": "该房间所有阶段已完成！"}

        current_node_raw = nodes[room.current_stage]
        current_node = BlueprintNode(**current_node_raw)

        sm = StateMachine(max_retries=bp.get("guardrails", {}).get("max_retries", 3))
        sm.force_stage(room.current_learning_stage)

        return {
            "status": "active",
            "room": room.model_dump(),
            "current_node": current_node.model_dump(),
            "state_machine": sm.to_dict(),
            "total_stages": len(nodes),
            "current_stage_index": room.current_stage,
        }

    def learn_step(self, room_id: str, user_message: str) -> dict:
        """
        处理一步学习交互。
        组装角色响应、更新状态机、持久化状态。
        
        注：当前版本不调用真实 LLM，而是返回角色提示词 +
        基于状态机的模拟响应。接入 LLM 后，这些提示词将作为 system prompt。
        """
        room = self.get_room(room_id)
        if not room:
            raise ValueError(f"房间 '{room_id}' 不存在")

        bp = self.fs.load_blueprint(room_id)
        nodes = bp.get("pedagogy_flow", [])
        if room.current_stage >= len(nodes):
            return {"status": "completed", "message": "已完成所有阶段"}

        current_node = BlueprintNode(**nodes[room.current_stage])
        sm = StateMachine(max_retries=bp.get("guardrails", {}).get("max_retries", 3))
        sm.force_stage(room.current_learning_stage)
        sm.retry_count = room.retry_count

        history = self.fs.load_history(room_id)
        messages: list[dict] = []

        # 1. 主教：提供知识框架（仅在 CONCEPT 和 EXAMPLE 阶段主导）
        if sm.current in (LearningStage.CONCEPT, LearningStage.EXAMPLE):
            arch_prompt = self.architect.build_prompt(
                sm.current, current_node,
                [Message(**h) for h in history],
                sm.stage_description(),
            )
            arch_response = self._simulate_architect(sm.current, current_node)
            messages.append({
                "role": "architect",
                "content": arch_response,
                "stage": sm.current.value,
                "prompt": arch_prompt,  # 调试用
            })

        # 2. 助教：在"你做我评"阶段主导引导
        if sm.is_guided():
            coach_prompt = self.coach.build_prompt(
                sm.current, current_node,
                [Message(**h) for h in history],
                sm.stage_description(),
            )
            coach_response = self._simulate_coach(sm.current, current_node)
            messages.append({
                "role": "coach",
                "content": coach_response,
                "stage": sm.current.value,
                "prompt": coach_prompt,  # 调试用
            })

        # 3. 学伴：在必要时发言
        if self.companion.should_intervene(sm.retry_count, sm.current):
            companion_msg = self.companion.get_intervention(
                sm.retry_count, self.companion.highlight_count
            )
            messages.append({
                "role": "companion",
                "content": companion_msg,
                "stage": sm.current.value,
            })

        # 4. 判断学生是否做对了（你做我评阶段）
        success = self.coach.analyze_response(user_message)[0] == False

        # 5. 检查主教是否认为可以推进
        can_advance = self.architect.should_advance(
            sm.current,
            [user_message],
        )

        # 6. 推进状态机
        if can_advance:
            sm.advance(success=success)
            if sm.current == LearningStage.SUMMARY:
                summary_prompt = self.architect.build_summary_prompt(current_node)
                messages.append({
                    "role": "architect",
                    "content": self._simulate_summary(current_node),
                    "stage": "summary",
                    "prompt": summary_prompt,
                })

        # 7. 持久化
        room.current_learning_stage = sm.current
        room.retry_count = sm.retry_count
        room.updated_at = datetime.now().isoformat()

        # 如果 SUMMARY 完成，进入下一个 blueprint 节点
        if sm.current == LearningStage.SUMMARY and can_advance:
            room.current_stage += 1
            room.current_learning_stage = LearningStage.CONCEPT
            room.retry_count = 0
            if room.current_stage >= len(nodes):
                room.status = RoomStatus.COMPLETED

        self.fs.save_room_state(room_id, room.model_dump())

        # 保存交互历史
        self.fs.append_history(room_id, {
            "user": user_message,
            "messages": messages,
            "stage": sm.current.value,
            "timestamp": datetime.now().isoformat(),
        })

        return {
            "messages": messages,
            "room": room.model_dump(),
            "state_machine": sm.to_dict(),
            "current_node": current_node.model_dump(),
            "total_stages": len(nodes),
            "current_stage_index": room.current_stage,
        }

    # ── 模拟响应（LLM 接入前的占位实现） ──

    def _simulate_architect(self, stage: LearningStage, node: BlueprintNode) -> str:
        """模拟主教响应"""
        if stage == LearningStage.CONCEPT:
            return (
                f"## {node.stage}\n\n"
                f"欢迎进入「{node.stage}」的学习。这个阶段我们将聚焦以下要点：\n\n"
                + "\n".join(f"- {obj}" for obj in node.objectives)
                + f"\n\n📖 推荐资料：{node.fixed_content or '请跟随助教的引导进行探索'}\n\n"
                "准备好了吗？让我们开始吧。"
            )
        if stage == LearningStage.EXAMPLE:
            return (
                f"## 例题解析\n\n"
                f"让我们通过一个具体例子来理解「{node.stage}」：\n\n"
                f"（此处应由 LLM 根据 {node.keywords} 生成例题）\n\n"
                "请仔细阅读这个例子，然后尝试回答助教的问题。"
            )
        return "让我们继续前进。"

    def _simulate_coach(self, stage: LearningStage, node: BlueprintNode) -> str:
        """模拟助教响应"""
        if stage == LearningStage.GUIDED_HINT:
            return (
                f"试着从 {node.keywords[0] if node.keywords else '核心概念'} 的角度想一想？\n"
                "你觉得第一步应该做什么？"
            )
        if stage == LearningStage.GUIDED_DECOMPOSE:
            return (
                "我们把问题拆开看看：\n"
                "1. 已知条件是什么？\n"
                "2. 要达到什么目标？\n"
                "试着写下第一步。"
            )
        if stage == LearningStage.GUIDED_PATH:
            return (
                "这道题的思路是这样的——注意，我只说框架：\n"
                "先用 A 方法处理输入 → 再套 B 公式 → 最后验证边界。\n"
                "现在你试试看？"
            )
        return "请尝试解决这个问题。"

    def _simulate_summary(self, node: BlueprintNode) -> str:
        """模拟阶段总结"""
        return (
            f"## 📝 阶段总结：「{node.stage}」\n\n"
            f"### 核心掌握\n"
            + "\n".join(f"- ✅ {obj}" for obj in node.objectives)
            + "\n\n### 自测\n"
            "回顾刚才的学习，你能用自己的话解释这些概念吗？"
        )
