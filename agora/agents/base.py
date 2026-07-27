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

    def _think(self) -> Action:
        """思考阶段：分析上下文，做出决策"""
        self.turn_count += 1

        # 检查是否超过本轮最大轮次
        if self.turn_count > self.max_turns_per_round:
            self.state = AgentState.DONE
            return Action(type="done", reasoning="max turns reached")

        # 检查 exit condition
        if self._exit_condition():
            self.state = AgentState.DONE
            return Action(type="done", reasoning="exit condition met")

        # 构建上下文
        context = self._build_context()

        # 有 LLM → 真实调用
        if self.llm and self.llm.config.provider != "mock":
            action = self._llm_think(context)
            if action.type == "tool_call":
                self.state = AgentState.WAITING
                result = self._execute_tool(action.tool_name, action.tool_args)
                self.pending_events.append(Event(
                    type=EventType.TOOL_RESULT,
                    source=self.role.value,
                    content=json.dumps(result, ensure_ascii=False),
                    metadata={"tool": action.tool_name, "result": result},
                ))
            else:
                self.state = AgentState.DONE  # 发言/done后本轮完成
            return action

        # 无 LLM → fallback
        action = self._fallback_think(context)
        if action.type == "speak":
            self.state = AgentState.DONE  # 发言后本轮完成
        elif action.type == "tool_call":
            result = self._execute_tool(action.tool_name, action.tool_args)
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
            self.memory.add("system", f"[工具结果] {tool_events[0].content[:500]}")

        self.state = AgentState.THINKING
        return self._think()  # 重新思考

    # ── LLM 调用 ──

    def _llm_think(self, context: dict) -> Action:
        """通过 LLM 决策"""
        messages = [{"role": "system", "content": self._build_system_prompt(context)}]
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

            if hasattr(msg, 'tool_calls') and msg.tool_calls:
                tc = msg.tool_calls[0]
                return Action(
                    type="tool_call",
                    tool_name=tc.function.name,
                    tool_args=json.loads(tc.function.arguments),
                    reasoning=msg.content or "",
                )
            elif msg.content:
                return Action(type="speak", content=msg.content, reasoning="LLM response")
            else:
                return self._fallback_think(context)
        except Exception as e:
            if self.verbose:
                print(f"[{self.role}] LLM error: {e}")
            return self._fallback_think(context)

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
                    return t.handler(**args)
                except Exception as e:
                    return {"error": str(e)}
        return {"error": f"tool '{name}' not found"}
