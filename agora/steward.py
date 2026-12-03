"""
管家 · Steward — Agent 系统编排器

作为多 Agent 系统的中枢：
- 注册和管理三个 Agent（Architect/Coach/Companion）
- 通过 MessageBus 调度 Agent 之间的协作
- 状态机提供 guardrail，防止 Agent 越界
- 持久化房间状态和交互历史
- BKT 追踪每个知识点的掌握概率
"""

import json
import uuid
from pathlib import Path
from typing import Optional
from datetime import datetime

from agora.kernel.fs import AgoraFS
from agora.kernel.blueprint import parse_blueprint, parse_blueprint_str
from agora.kernel.state_machine import StateMachine, next_node_index
from agora.kernel.bkt import BKTTracker
from agora.kernel.memory import MemoryStore
from agora.kernel.framework import (
    build_framework_context, render_framework, apply_deviation,
)
from agora.models import (
    Room, RoomStatus, Message, LearningStage,
    Blueprint, BlueprintNode, Profile, ProgressionModel,
)
from agora.agents.base import AgentRole
from agora.agents.bus import MessageBus
from agora.agents.architect import ArchitectAgent
from agora.agents.coach import CoachAgent
from agora.agents.companion import CompanionAgent
from agora.agents.tools import ARCHITECT_TOOLS, COACH_TOOLS, COMPANION_TOOLS
from agora.agents.llm import create_llm


class Steward:
    """管家 — Agent 系统编排器"""

    def __init__(
        self,
        fs: Optional[AgoraFS] = None,
        blueprints_dir: Optional[Path] = None,
        llm_provider: str = "mock",
        llm_model: str = "",
        verbose: bool = False,
    ):
        self.fs = fs or AgoraFS()
        self.blueprints_dir = blueprints_dir or Path(__file__).parent.parent / "blueprints"
        self.verbose = verbose

        # 创建 LLM 客户端
        self.llm = create_llm(provider=llm_provider, model=llm_model)

        # 创建三个 Agent
        self.architect = ArchitectAgent(
            llm=self.llm,
            tools=[t for t in ARCHITECT_TOOLS],
            verbose=verbose,
        )
        self.coach = CoachAgent(
            llm=self.llm,
            tools=[t for t in COACH_TOOLS],
            verbose=verbose,
        )
        self.companion = CompanionAgent(
            llm=self.llm,
            tools=[t for t in COMPANION_TOOLS],
            verbose=verbose,
        )

        # 消息总线
        self.bus = MessageBus(verbose=verbose)
        self.bus.register(self.architect)
        self.bus.register(self.coach)
        self.bus.register(self.companion)
        # 真实 LLM（尤其思考模式 max）单轮思考可能远超默认 30s，放宽超时
        if llm_provider != "mock":
            self.bus.turn_timeout = 120.0

        # BKT 追踪器（每个 room 一个实例）
        self.bkt_trackers: dict[str, BKTTracker] = {}

        # 方法论框架：每个房间的偏离记录（进程内，供渲染上下文与 Harness 收集）
        self._framework_traces: dict[str, list[dict]] = {}

    def _get_memory(self, room_id: str) -> MemoryStore:
        """三层记忆（L1 事件流 / L2 节点摘要 / L3 画像），按房间懒创建"""
        store = MemoryStore(self.fs, room_id)
        store.ensure_layout()
        return store

    def _get_bkt(self, room_id: str) -> BKTTracker:
        if room_id not in self.bkt_trackers:
            self.bkt_trackers[room_id] = BKTTracker()
        return self.bkt_trackers[room_id]

    # ── 房间管理 ──

    def list_rooms(self) -> list[dict]:
        rooms = []
        for rid in self.fs.list_rooms():
            state = self.fs.load_room_state(rid)
            if not state:
                continue
            bp = self.fs.load_blueprint(rid)
            nodes = (bp or {}).get("pedagogy_flow", []) or []
            cur = state.get("current_stage", 0)
            bkt_scores = state.get("bkt_scores", {}) or {}
            values = list(bkt_scores.values())
            state["_meta"] = {
                "current_node_name": nodes[cur].get("stage", "") if cur < len(nodes) else "已完成",
                "progress_pct": round(min(cur, len(nodes)) / max(1, len(nodes)) * 100),
                "bkt_overview": {
                    "overall": round(sum(values) / len(values), 2) if values else 0.0,
                    "mastered": sum(1 for v in values if v >= 0.85),
                    "total": len(values),
                },
                "domain": (bp or {}).get("domain", state.get("domain", "")),
            }
            rooms.append(state)
        return sorted(rooms, key=lambda r: r.get("updated_at", ""), reverse=True)

    def create_room(self, template_id: str) -> Room:
        template_path = self.blueprints_dir / f"{template_id}.yaml"
        if not template_path.exists():
            raise ValueError(f"模板 '{template_id}' 不存在")

        blueprint_yaml = template_path.read_text()
        parse_blueprint(template_path)

        room_id = f"{template_id}_{uuid.uuid4().hex[:8]}"
        room = Room(id=room_id, domain=parse_blueprint(template_path).domain)

        self.fs.create_room(room_id, blueprint_yaml)
        self.fs.save_room_state(room_id, room.model_dump())
        self._get_memory(room_id)  # 初始化三层记忆目录

        return room

    def get_room(self, room_id: str) -> Optional[Room]:
        state = self.fs.load_room_state(room_id)
        return Room(**state) if state else None

    def list_templates(self) -> list[dict]:
        return self.fs.list_templates(self.blueprints_dir)

    def get_blueprint(self, template_id: str) -> Optional[dict]:
        path = self.blueprints_dir / f"{template_id}.yaml"
        if not path.exists():
            return None
        return parse_blueprint(path).model_dump()

    # ── 方法论框架（Framework Service）──

    def _serialize_framework(self, fw_ctx, extra: Optional[dict] = None) -> dict:
        """FrameworkContext → API 可消费的 dict。"""
        data = {
            "stage_protocol": {
                "stage": fw_ctx.stage_protocol.stage.value,
                "label": fw_ctx.stage_protocol.label,
                "recommended_actions": fw_ctx.stage_protocol.recommended_actions,
                "success_signals": fw_ctx.stage_protocol.success_signals,
                "allowed_deviations": fw_ctx.stage_protocol.allowed_deviations,
            },
            "domain_guide": {
                "knowledge_structure": fw_ctx.domain_guide.knowledge_structure,
                "progression_model": fw_ctx.domain_guide.progression_model,
                "teaching_notes": fw_ctx.domain_guide.teaching_notes,
                "progression_notes": fw_ctx.domain_guide.progression_notes,
            },
            "learner": {
                "node_index": fw_ctx.learner.node_index,
                "total_nodes": fw_ctx.learner.total_nodes,
                "node_stage": fw_ctx.learner.node_stage,
                "learning_stage": fw_ctx.learner.learning_stage,
                "retry_count": fw_ctx.learner.retry_count,
                "max_retries": fw_ctx.learner.max_retries,
                "mastery": fw_ctx.learner.mastery,
                "visits": fw_ctx.learner.visits,
                "next_review": fw_ctx.learner.next_review,
            },
            "deviation_history": [dict(d) for d in fw_ctx.deviation_history],
        }
        if extra:
            data.update(extra)
        return data

    def get_framework(self, room_id: str) -> Optional[dict]:
        """GET /api/rooms/{id}/framework —— 全量框架详情（页面首载用）。"""
        room = self.get_room(room_id)
        if not room:
            return None
        bp = self.fs.load_blueprint(room_id)
        nodes = bp.get("pedagogy_flow", [])
        if room.current_stage >= len(nodes):
            return None
        sm = StateMachine(max_retries=bp.get("guardrails", {}).get("max_retries", 3))
        sm.force_stage(room.current_learning_stage)
        sm.retry_count = room.retry_count
        bkt = self._get_bkt(room_id)
        if room.bkt_scores:
            for name, score in room.bkt_scores.items():
                kp = bkt.ensure_point(name)
                kp.p_mastered = score
        fw_ctx = build_framework_context(
            bp, room, sm, bkt, self._framework_traces.get(room_id, [])
        )
        return self._serialize_framework(fw_ctx)

    # ── 教学流程（Agent 驱动） ──

    def start_learning(self, room_id: str) -> dict:
        room = self.get_room(room_id)
        if not room:
            raise ValueError(f"房间 '{room_id}' 不存在")

        bp = self.fs.load_blueprint(room_id)
        if not bp:
            raise ValueError("blueprint 已损坏")

        nodes = bp.get("pedagogy_flow", [])
        if room.current_stage >= len(nodes):
            return {"status": "completed", "message": "该房间所有阶段已完成！"}

        current_node = BlueprintNode(**nodes[room.current_stage])
        sm = StateMachine(max_retries=bp.get("guardrails", {}).get("max_retries", 3))
        sm.force_stage(room.current_learning_stage)

        # 框架全量信息（页面首载，避免首屏二次请求）
        fw_ctx = build_framework_context(
            bp, room, sm, self._get_bkt(room_id), self._framework_traces.get(room_id, [])
        )

        return {
            "status": "active",
            "room": room.model_dump(),
            "current_node": current_node.model_dump(),
            "state_machine": sm.to_dict(),
            "total_stages": len(nodes),
            "current_stage_index": room.current_stage,
            "bkt": self._get_bkt(room_id).summary(),
            "framework": self._serialize_framework(fw_ctx),
        }

    def learn_step(self, room_id: str, user_message: str) -> dict:
        """
        处理一步学习交互 —— 完全由 Agent 系统驱动。
        
        1. 加载房间和状态
        2. 构建上下文
        3. 通过 Bus 调度三个 Agent 自主响应
        4. 状态机 guardrail 校验
        5. BKT 更新
        6. 持久化
        """
        room = self.get_room(room_id)
        if not room:
            raise ValueError(f"房间 '{room_id}' 不存在")

        bp = self.fs.load_blueprint(room_id)
        nodes = bp.get("pedagogy_flow", [])
        if room.current_stage >= len(nodes):
            return {"status": "completed", "message": "已完成所有阶段"}

        current_node_raw = nodes[room.current_stage]
        current_node = BlueprintNode(**current_node_raw)

        sm = StateMachine(max_retries=bp.get("guardrails", {}).get("max_retries", 3))
        sm.force_stage(room.current_learning_stage)
        sm.retry_count = room.retry_count

        bkt = self._get_bkt(room_id)

        # P0-③: 从持久化的 bkt_scores 播种，防止重启后掌握度归零
        if room.bkt_scores:
            for name, score in room.bkt_scores.items():
                kp = bkt.ensure_point(name)
                kp.p_mastered = score

        # ── 方法论框架（OS 提供）：阶段协议 + 领域指南 + 学习者状态 ──
        deviation_history = self._framework_traces.get(room_id, [])
        fw_ctx = build_framework_context(bp, room, sm, bkt, deviation_history)

        # 构建上下文
        context = {
            "room_id": room_id,
            "room": room.model_dump(),
            "current_node": current_node.model_dump(),
            "state_machine": sm.to_dict(),
            "total_stages": len(nodes),
            "current_stage_index": room.current_stage,
            "bkt_summary": bkt.summary(),
            # 模型每回合从 OS 拉取的方法论片段（注入 system prompt）
            "framework": render_framework(fw_ctx),
            "framework_data": {
                "recommended_stage": fw_ctx.stage_protocol.stage.value,
                "deviation_targets": list(fw_ctx.stage_protocol.allowed_deviations),
            },
        }

        # ── 通过 Bus 调度 Agent ──
        turn = self.bus.run_turn(user_message, context)

        # 收集响应
        all_responses = []
        # action.role 由 bus 在调度时填入（architect/coach/companion）
        for action in turn.speeches:
            all_responses.append({
                "role": action.role,
                "content": action.content,
                "type": "speak",
                "reasoning": action.reasoning,
            })
        for action in turn.tool_calls:
            resp = {
                "role": action.role,
                "type": "tool_call",
                "tool": action.tool_name,
                "content": json.dumps(action.tool_args),
            }
            # P2: 暴露 tool_result 供 Harness 计算评估准确率
            if action.tool_result:
                resp["tool_result"] = action.tool_result
            all_responses.append(resp)

        # ── 状态机 guardrail ──
        # 检查助教的判分工具结果（P0-①：现在 Action 自带 tool_result）。
        # 双通道：MEMORY/PROCEDURE 节点走 evaluate_answer（定量），
        # CONCEPT/DESIGN 节点走 mastery_assess（定性，Feynman 式解释）。
        JUDGE_TOOLS = ("evaluate_answer", "mastery_assess")
        answer_eval = None
        for action in turn.tool_calls:
            if action.tool_name in JUDGE_TOOLS and action.tool_result:
                answer_eval = action.tool_result
                break

        success = True
        if answer_eval and isinstance(answer_eval, dict):
            correctness = answer_eval.get("correctness", 1.0)
            success = correctness >= 0.6

        # BKT 更新
        if sm.is_guided():
            for kw in current_node.keywords:
                bkt.update(kw, correct=success)

        # ── 方法论框架：收集偏离并应用 ──
        # 模型可能通过 report_deviation 报告偏离（默认流程的例外），
        # 先收集（取优先级最高的一个），再决定默认推进还是按偏离调整。
        deviation = None
        for agent in self.bus.agents.values():
            if agent.last_deviation_report:
                deviation = agent.last_deviation_report
                break

        applied, target_desc = apply_deviation(sm, deviation)
        if not applied:
            # 默认流程：状态机正常推进
            sm.advance(success=success)

        # 记录框架轨迹（写历史 + 返回）—— 含协议/指南/学习者状态全量信息
        fw_trace = self._serialize_framework(fw_ctx, extra={
            "recommended_stage": fw_ctx.stage_protocol.stage.value,
            "deviation_applied": applied,
            "deviation_target": target_desc,
            "deviations": [deviation] if deviation else [],
        })
        if deviation:
            self._framework_traces.setdefault(room_id, []).append(deviation)

        # ── 持久化 ──
        # 本轮实际访问的节点（SUMMARY 分支可能推进 current_stage，先记录）
        visited_idx = room.current_stage
        room.current_learning_stage = sm.current
        room.retry_count = sm.retry_count
        room.bkt_scores = {
            name: round(kp.p_mastered, 3)
            for name, kp in bkt.points.items()
        }
        # 间隔复习天数推进：所有节点 +1 天，本轮访问的节点归 0（防完成态越界）
        n_all = len(nodes)
        if len(room.last_reviewed_days) != n_all:
            room.last_reviewed_days = [0] * n_all
        room.last_reviewed_days = [d + 1 for d in room.last_reviewed_days]
        if visited_idx < n_all:
            room.last_reviewed_days[visited_idx] = 0
        room.updated_at = datetime.now().isoformat()

        if sm.current == LearningStage.SUMMARY:
            # 一个节点学完 → 按蓝图的 progression_model 决定去哪个节点。
            # linear: +1 走到底；interleaved: 轮转复现，掌握度低的优先。
            n_nodes = len(nodes)
            # 确保 node_visits 长度对齐节点数（兼容旧房间/新建房间）
            if len(room.node_visits) != n_nodes:
                room.node_visits = [0] * n_nodes
            room.node_visits[room.current_stage] += 1

            progression = ProgressionModel(bp.get("progression_model", "linear"))
            # 各节点掌握度：取该节点 keywords 的 bkt 均值（无则 0）
            mastery = []
            for node_raw in nodes:
                kws = node_raw.get("keywords", []) or []
                vals = [room.bkt_scores.get(k, 0.0) for k in kws]
                mastery.append(sum(vals) / len(vals) if vals else 0.0)

            # 间隔复习：interleaved 按知识类型 + 距上次复习天数调度
            knowledge_types = [
                (n.get("knowledge_type") or "concept") for n in nodes
            ]
            nxt_idx, all_done = next_node_index(
                progression,
                current_idx=room.current_stage,
                total_nodes=n_nodes,
                visits=room.node_visits,
                mastery=mastery,
                days_since_last=list(room.last_reviewed_days) or None,
                knowledge_types=knowledge_types,
            )
            room.current_learning_stage = LearningStage.CONCEPT
            room.retry_count = 0
            if all_done:
                room.current_stage = n_nodes
                room.status = RoomStatus.COMPLETED
            else:
                room.current_stage = nxt_idx

            # ── 三层记忆：节点完成 → L2 摘要；全节点画像 → L3 ──
            try:
                memory = self._get_memory(room_id)
                memory.consolidate_node(current_node.stage)
                memory.synthesize_profile()
            except Exception as e:  # 记忆失败不影响教学主流程
                if self.verbose:
                    print(f"[Memory] consolidate error: {e}")

        self.fs.save_room_state(room_id, room.model_dump())

        # 保存交互历史
        self.fs.append_history(room_id, {
            "user": user_message,
            "responses": all_responses,
            "stage": sm.current.value,
            "framework": fw_trace,
            "timestamp": datetime.now().isoformat(),
        })

        return {
            "messages": all_responses,
            "room": room.model_dump(),
            "state_machine": sm.to_dict(),
            "current_node": current_node.model_dump(),
            "total_stages": len(nodes),
            "current_stage_index": room.current_stage,
            "bkt": bkt.summary(),
            "framework": fw_trace,
        }
