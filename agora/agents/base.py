"""
Agent 基类 v2 — 事件驱动的自主循环

每个 Agent 是一个独立的异步实体：
- 有自己的状态机（IDLE → OBSERVING → THINKING → ACTING → DONE）
- 持续运行循环：从 Bus 拉事件 → 思考 → 行动 → 发布结果
- 通过 exit_condition 判断本轮是否完成
- 持有 TurnToken 时才能发言

状态流转：
IDLE → (收到相关事件) → OBSERVING → THINKING → ACTING → (exit_condition met) → DONE
                                                    ↑                          │
                                                    └──── (not done) ──────────┘
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional, Callable, Any
from enum import Enum
import json
import time


# ═══════════════════════════════════════════════════
# Enums & Data
# ═══════════════════════════════════════════════════

class AgentRole(str, Enum):
    ARCHITECT = "architect"
    COACH = "coach"
    COMPANION = "companion"


class AgentState(str, Enum):
    IDLE = "idle"             # 等待相关事件
    OBSERVING = "observing"   # 收到事件，正在理解
    THINKING = "thinking"     # 分析上下文，决定行动
    ACTING = "acting"         # 执行行动（发言/工具调用）
    WAITING = "waiting"       # 等待工具结果
    DONE = "done"             # 本轮完成
    INTERRUPTED = "interrupted"  # 被用户打断


class EventType(str, Enum):
    USER_MESSAGE = "user_message"        # 用户发言
    AGENT_SPEECH = "agent_speech"        # 其他 Agent 发言
    TOOL_RESULT = "tool_result"          # 工具调用结果
    TURN_START = "turn_start"            # 新一轮开始
    TURN_END = "turn_end"                # 一轮结束
    INTERRUPT = "interrupt"              # 用户打断
    STAGE_CHANGE = "stage_change"        # 教学阶段切换


@dataclass
class Event:
    """Bus 上的一个事件"""
    type: EventType
    source: str                     # user / architect / coach / companion / system
    content: str = ""
    metadata: dict = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


@dataclass
class Action:
    """Agent 决定采取的行动"""
    type: str                       # "speak" | "tool_call" | "wait" | "done"
    content: str = ""               # 发言内容
    tool_name: str = ""             # 工具名称
    tool_args: dict = field(default_factory=dict)
    tool_result: dict = field(default_factory=dict)  # 工具调用结果（P0-①：从 Event.metadata 提升到 Action）
    reasoning: str = ""             # 内部推理（verbose 模式展示）
    role: str = ""                  # 发起该行动的 agent 角色（architect/coach/companion）


@dataclass
class TurnToken:
    """发言权令牌"""
    holder: Optional[AgentRole] = None
    queue: list[AgentRole] = field(default_factory=list)
    locked: bool = False            # 用户发言时锁定


@dataclass
class Tool:
    """Agent 可调用的工具"""
    name: str
    description: str
    parameters: dict
    handler: Callable


@dataclass
class AgentMemory:
    """Agent 记忆"""
    short_term: list[dict] = field(default_factory=list)
    long_term: dict[str, Any] = field(default_factory=dict)
    max_short_term: int = 30

    def add(self, role: str, content: str):
        self.short_term.append({"role": role, "content": content})
        if len(self.short_term) > self.max_short_term:
            self.short_term = self.short_term[-self.max_short_term:]

    def recent(self, n: int = 10) -> list[dict]:
        return self.short_term[-n:]


# ═══════════════════════════════════════════════════
# Base Agent
# ═══════════════════════════════════════════════════

class Agent:
    """自主 Agent 基类 v2"""

    def __init__(
        self,
        role: AgentRole,
        name: str,
        system_prompt: str,
        llm: Any = None,
        tools: list[Tool] | None = None,
        memory: AgentMemory | None = None,
        temperature: float = 0.7,
        verbose: bool = False,
        max_turns_per_round: int = 3,  # 每轮最多发言+工具调用次数
    ):
        self.role = role
        self.name = name
        self.system_prompt = system_prompt
        self.llm = llm
        self.tools = tools or []
        self.memory = memory or AgentMemory()
        self.temperature = temperature
        self.verbose = verbose
        self.max_turns_per_round = max_turns_per_round

        self.state = AgentState.IDLE
        self.pending_events: list[Event] = []
        self.current_context: dict = {}
        self.turn_count = 0
        self.last_tool_result: dict = {}  # 最近一次工具调用结果（P0-②：供 fallback 在第二轮读取）
        self._api_transcript: list[dict] = []  # 回合内真实 API 往返消息（含 reasoning_content / tool 消息，思考模式防 400）
        self.last_deviation_report: Optional[dict] = None  # 本回合模型报告的框架偏离（report_deviation 工具触发）

        # 注册在 Bus 上（由 Bus 设置）
        self.bus: Optional["MessageBus"] = None

    # ── 公共 API ──

    def on_event(self, event: Event):
        """收到事件（由 Bus 调用）"""
        self.pending_events.append(event)
        if self.state == AgentState.IDLE:
            self.state = AgentState.OBSERVING

    def has_work(self) -> bool:
        """是否有待处理的工作（事件或进行中的思考）"""
        if self.state in (AgentState.DONE, AgentState.INTERRUPTED):
            return False
        if self.state in (AgentState.THINKING, AgentState.ACTING, AgentState.WAITING):
            return True
        return len(self.pending_events) > 0

    def step(self) -> Optional[Action]:
        """
        执行一步 Agent 循环。
        由 Bus 在 Agent 持有 TurnToken 时调用。

        返回 Action 或 None（表示仍在思考/等待）。
        """
        if self.state == AgentState.DONE or self.state == AgentState.INTERRUPTED:
            return None

        if self.state == AgentState.OBSERVING:
            return self._observe()
        elif self.state == AgentState.THINKING:
            return self._think()
        elif self.state == AgentState.WAITING:
            return self._process_tool_results()

        return None

    def reset_for_turn(self):
        """新一轮开始时的重置"""
        self.state = AgentState.IDLE
        self.pending_events.clear()
        self.turn_count = 0
        self._api_transcript.clear()
        self.last_deviation_report = None

    # ── 内部循环步骤 ──

    def _observe(self) -> Optional[Action]:
        """观察阶段：整合事件流，决定是否值得思考"""
        if not self.pending_events:
            self.state = AgentState.IDLE
            return None

        # 检查是否有用户打断
        if any(e.type == EventType.INTERRUPT for e in self.pending_events):
            self.state = AgentState.INTERRUPTED
            self.pending_events.clear()
            return None

        # 过滤相关事件
        relevant = self._filter_relevant(self.pending_events)
        self.pending_events.clear()

        if not relevant:
            self.state = AgentState.DONE
            return None

        # 记录到记忆
        for e in relevant:
            if e.type in (EventType.USER_MESSAGE, EventType.AGENT_SPEECH):
                self.memory.add(e.source, e.content)

        self.state = AgentState.THINKING
        return None  # 思考阶段不返回 Action

    def _think(self, skip_exit: bool = False) -> Action:
        """思考阶段：分析上下文，做出决策

        skip_exit=True：工具结果处理后的续思（agent 本轮还没发过言，
        不能被 exit_condition 掐死——例如主教调完 search_knowledge 后必须能补上讲解）。
        """
        self.turn_count += 1

        # 检查是否超过本轮最大轮次
        if self.turn_count > self.max_turns_per_round:
            self.state = AgentState.DONE
            return Action(type="done", reasoning="max turns reached")

        # 检查 exit condition
        if not skip_exit and self._exit_condition():
            self.state = AgentState.DONE
            return Action(type="done", reasoning="exit condition met")

        # 构建上下文
        context = self._build_context()

        # 有 LLM → 真实调用
        if self.llm and self.llm.config.provider != "mock":
            action = self._llm_think(context)
            # _llm_think 内部已处理 tool_call 的执行和状态设置，这里只需处理非 tool_call
            if action.type != "tool_call":
                self.state = AgentState.DONE  # 发言/done后本轮完成
            return action

        # 无 LLM → fallback
        action = self._fallback_think(context)
        if action.type == "speak":
            self.state = AgentState.DONE  # 发言后本轮完成
        elif action.type == "tool_call":
            result = self._execute_tool(action.tool_name, action.tool_args)
            # P0-①: 将工具结果同时附着到 Action 和 Agent 实例
            action.tool_result = result if isinstance(result, dict) else {"raw": result}
            self.last_tool_result = action.tool_result
            self.pending_events.append(Event(
                type=EventType.TOOL_RESULT,
                source=self.role.value,
                content=json.dumps(result, ensure_ascii=False),
                metadata={"tool": action.tool_name, "result": result},
            ))
            self.state = AgentState.WAITING
        else:
            self.state = AgentState.DONE
        return action

    def _process_tool_results(self) -> Action:
        """处理工具调用结果，决定下一步"""
        tool_events = [e for e in self.pending_events if e.type == EventType.TOOL_RESULT]
        self.pending_events = [e for e in self.pending_events if e.type != EventType.TOOL_RESULT]

        if tool_events:
            for ev in tool_events:
                self.memory.add("system", f"[工具结果] {ev.content[:500]}")

        self.state = AgentState.THINKING
        return self._think(skip_exit=True)  # 重新思考（工具结果后续思不受 exit_condition 限制）

    # ── LLM 调用 ──

    def _llm_think(self, context: dict) -> Action:
        """通过 LLM 决策"""
        messages = [{"role": "system", "content": self._build_system_prompt(context)}]

        if self._api_transcript:
            # 回合内已有真实 API 往返（如工具调用后继续思考）：
            # DeepSeek 思考模式 + tools 要求完整回传 reasoning_content 与 tool 消息，
            # 否则 API 返回 400。因此原样带上 transcript，再追加上一轮之后新进的记忆
            # （如其他 Agent 的发言），保持教学上下文不丢。
            messages += list(self._api_transcript)
            mem = self.memory.recent(15)
            transcript_roles = [m.get("role") for m in self._api_transcript]
            seen_user = transcript_roles.count("user")
            extra = []
            for m in mem:
                if m.get("role") == "user":
                    if seen_user > 0:
                        seen_user -= 1
                        continue
                extra.append(m)
            messages += extra
        else:
            messages += self.memory.recent(15)

        context_msg = self._build_context_message(context)
        if context_msg:
            messages.append(context_msg)

        tool_schemas = self._tool_schemas()

        try:
            response = self.llm.chat(
                messages=messages,
                tools=tool_schemas,
                temperature=self.temperature,
            )
            msg = response.choices[0].message
            # 记录真实往返消息（含 thinking 的 reasoning_content），供后续调用回传
            self._api_transcript.append(self._serialize_api_message(msg))

            if hasattr(msg, 'tool_calls') and msg.tool_calls:
                # LLM 可能一次返回多个 tool_calls（思考模式下常见）：全部执行，
                # 且每个 tool_call_id 都要有一条 tool 消息回传，否则 API 400。
                tcs = msg.tool_calls
                results = []
                for tc in tcs:
                    result = self._execute_tool(tc.function.name, json.loads(tc.function.arguments))
                    result = result if isinstance(result, dict) else {"raw": result}
                    results.append(result)
                    self._api_transcript.append({
                        "role": "tool",
                        "tool_call_id": getattr(tc, "id", f"call_{len(results) - 1}"),
                        "content": json.dumps(result, ensure_ascii=False),
                    })

                # 首个调用作为本回合的 Action（bus 单工具流），其余结果已进 transcript，
                # 同样以 TOOL_RESULT 事件喂给后续思考
                tc0 = tcs[0]
                action = Action(
                    type="tool_call",
                    tool_name=tc0.function.name,
                    tool_args=json.loads(tc0.function.arguments),
                    reasoning=(getattr(msg, "reasoning_content", None) or msg.content or "")[:600],
                )
                action.tool_result = results[0]
                self.last_tool_result = results[0]
                for i, (tc, result) in enumerate(zip(tcs, results)):
                    self.pending_events.append(Event(
                        type=EventType.TOOL_RESULT,
                        source=self.role.value,
                        content=json.dumps(result, ensure_ascii=False),
                        metadata={"tool": tc.function.name, "result": result, "call_index": i},
                    ))
                self.state = AgentState.WAITING
                return action
            elif msg.content:
                return Action(type="speak", content=msg.content,
                              reasoning=(getattr(msg, "reasoning_content", None) or "LLM response")[:600])
            else:
                return self._fallback_think(context)
        except Exception as e:
            if self.verbose:
                print(f"[{self.role}] LLM error: {e}")
            action = self._fallback_think(context)
            # P1-fix: LLM 异常回退到 fallback 时，如果 fallback 返回 tool_call，
            # 必须像非 LLM 路径一样执行工具（否则 tool_result 为空 {}，恒判定 correctness=1.0）
            if action.type == "tool_call":
                result = self._execute_tool(action.tool_name, action.tool_args)
                action.tool_result = result if isinstance(result, dict) else {"raw": result}
                self.last_tool_result = action.tool_result
                self.pending_events.append(Event(
                    type=EventType.TOOL_RESULT,
                    source=self.role.value,
                    content=json.dumps(result, ensure_ascii=False),
                    metadata={"tool": action.tool_name, "result": result},
                ))
                self.state = AgentState.WAITING
            return action

    @staticmethod
    def _serialize_api_message(msg) -> dict:
        """把 SDK 返回的 assistant 消息归一化为可回传 API 的 dict。

        保留 role / content / reasoning_content / tool_calls 四个字段，
        丢掉 SDK 包装出的多余字段（如 None 的 function_call）。
        """
        if hasattr(msg, "model_dump"):
            raw = msg.model_dump()
        else:
            raw = {"role": "assistant", "content": getattr(msg, "content", None)}
            if getattr(msg, "reasoning_content", None):
                raw["reasoning_content"] = msg.reasoning_content
            if getattr(msg, "tool_calls", None):
                raw["tool_calls"] = [
                    {
                        "id": getattr(tc, "id", f"call_{i}"),
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                    for i, tc in enumerate(msg.tool_calls)
                ]
        keep = {"role", "content", "reasoning_content", "tool_calls"}
        out = {k: v for k, v in raw.items() if k in keep and v is not None}
        # 归一化 tool_calls 条目，只留 API 契约字段
        if out.get("tool_calls"):
            norm = []
            for i, tc in enumerate(out["tool_calls"]):
                fn = tc.get("function", {})
                norm.append({
                    "id": tc.get("id", f"call_{i}"),
                    "type": "function",
                    "function": {"name": fn.get("name", ""), "arguments": fn.get("arguments", "")},
                })
            out["tool_calls"] = norm
        return out

    # ── 子类可覆盖的钩子 ──

    def _build_system_prompt(self, context: dict) -> str:
        return self.system_prompt

    def _build_context_message(self, context: dict) -> Optional[dict]:
        return None

    def _build_context(self) -> dict:
        """融合 current_context + pending_events 为决策上下文"""
        ctx = {**self.current_context}
        ctx["pending_event_count"] = len(self.pending_events)
        ctx["turn_count"] = self.turn_count
        ctx["memory_len"] = len(self.memory.short_term)
        return ctx

    def _filter_relevant(self, events: list[Event]) -> list[Event]:
        """子类覆盖：哪些事件与自己相关"""
        return events

    def _exit_condition(self) -> bool:
        """子类覆盖：本轮是否已完成"""
        return self.turn_count >= self.max_turns_per_round

    def _fallback_think(self, context: dict) -> Action:
        """无 LLM 时的决策（子类覆盖）"""
        return Action(type="done", reasoning="no fallback")

    # ── 工具 ──

    def _tool_schemas(self) -> list[dict]:
        return [
            {"type": "function", "function": {
                "name": t.name, "description": t.description, "parameters": t.parameters,
            }}
            for t in self.tools
        ]

    def _execute_tool(self, name: str, args: dict) -> Any:
        for t in self.tools:
            if t.name == name:
                try:
                    result = t.handler(**args)
                except Exception as e:
                    result = {"error": str(e)}
                # 框架工具副作用：report_deviation 记录偏离（供 steward 收集与应用）
                if name == "report_deviation":
                    self.last_deviation_report = {
                        "agent": self.role.value,
                        "reason": args.get("reason", ""),
                        "target": args.get("target", ""),
                        "ack": result.get("recorded", False),
                    }
                return result
        return {"error": f"tool '{name}' not found"}

    def _framework_block(self, context: dict) -> str:
        """方法论框架块：OS 提供的教学法片段，注入 system prompt。"""
        fw = context.get("framework")
        if not fw:
            return ""
        return "\n\n" + fw
