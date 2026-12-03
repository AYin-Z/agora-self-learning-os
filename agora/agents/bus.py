"""
MessageBus v2 — 事件驱动的 Agent 通信中枢

职责：
- 管理事件队列（Event）
- TurnToken 仲裁：同一时刻只有一个 Agent 持有发言权
- 优先级：USER > ARCHITECT > COACH > COMPANION
- 超时与中断处理
- run_turn()：编排一个完整的教学回合
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional
import time

from agora.agents.base import (
    Agent, AgentRole, AgentState, Event, EventType, Action, TurnToken,
)


# 发言优先级（数字越小优先级越高）
ROLE_PRIORITY = {
    AgentRole.ARCHITECT: 1,
    AgentRole.COACH: 2,
    AgentRole.COMPANION: 3,
}


@dataclass
class MessageBus:
    """事件驱动的 Agent 消息总线"""

    agents: dict[AgentRole, Agent] = field(default_factory=dict)
    token: TurnToken = field(default_factory=TurnToken)
    history: list[Event] = field(default_factory=list)
    verbose: bool = False
    turn_timeout: float = 30.0   # 单轮超时（秒）
    agent_step_timeout: float = 5.0  # 单个 Agent 步骤超时

    def register(self, agent: Agent):
        agent.bus = self
        self.agents[agent.role] = agent

    # ═══════════════════════════════════════════════
    # Public API
    # ═══════════════════════════════════════════════

    def run_turn(self, user_message: str, context: dict) -> TurnResult:
        """
        运行一个完整的教学回合。

        流程：
        1. 广播 USER_MESSAGE 事件
        2. 所有 Agent 收到事件，进入 OBSERVING
        3. 按优先级仲裁：谁先发言
        4. 持有 Token 的 Agent 执行 step() 循环
        5. Agent 发言后广播 AGENT_SPEECH 事件给其他 Agent
        6. 循环直到所有 Agent 都 DONE
        7. 收集所有 Action 返回
        """
        turn_start = time.time()
        all_actions: list[Action] = []

        # 重置所有 Agent
        for agent in self.agents.values():
            agent.reset_for_turn()
            agent.current_context = context

        # 1. 广播用户消息
        user_event = Event(
            type=EventType.USER_MESSAGE,
            source="user",
            content=user_message,
        )
        self.history.append(user_event)
        self._broadcast(user_event)

        # 2. 主循环：直到所有 Agent 都 DONE
        max_iterations = 30  # 安全上限（3个Agent × 每轮最多3步 × 3次工具往返）
        iteration = 0

        while iteration < max_iterations:
            iteration += 1

            # 检查超时
            if time.time() - turn_start > self.turn_timeout:
                if self.verbose:
                    print("[Bus] turn timeout, forcing end")
                break

            # 找下一个应该执行的 Agent
            agent = self._next_agent()
            if agent is None:
                break  # 所有 Agent 都 DONE

            # 3. 授予 Token
            self.token.holder = agent.role

            # 4. 让 Agent 执行一步
            action = agent.step()
            if action is None:
                continue  # Agent 还在思考/等待

            # 5. 处理 Action
            # 标记该 action 由哪个 agent 发起，供下游按角色区分（architect/coach/companion）
            action.role = agent.role.value
            if action.type == "speak":
                all_actions.append(action)
                speech_event = Event(
                    type=EventType.AGENT_SPEECH,
                    source=agent.role.value,
                    content=action.content,
                    metadata={"reasoning": action.reasoning},
                )
                self.history.append(speech_event)

                # 广播给其他 Agent
                for other_role, other_agent in self.agents.items():
                    if other_role != agent.role:
                        other_agent.on_event(speech_event)

                # 发言后释放 Token
                self.token.holder = None

            elif action.type == "tool_call":
                all_actions.append(action)
                # 工具调用后 Agent 继续持有 Token 处理结果
                follow_up = agent.step()  # process tool result → re-think
                if follow_up is not None and follow_up.type == "speak":
                    follow_up.role = agent.role.value
                    all_actions.append(follow_up)
                    speech_event = Event(
                        type=EventType.AGENT_SPEECH,
                        source=agent.role.value,
                        content=follow_up.content,
                        metadata={"reasoning": follow_up.reasoning},
                    )
                    self.history.append(speech_event)
                    for other_role, other_agent in self.agents.items():
                        if other_role != agent.role:
                            other_agent.on_event(speech_event)

            elif action.type == "done":
                self.token.holder = None

            elif action.type == "wait":
                self.token.holder = None

        # 6. 广播回合结束
        end_event = Event(type=EventType.TURN_END, source="system")
        self._broadcast(end_event)

        return TurnResult(
            actions=all_actions,
            turn_count=iteration,
            elapsed=time.time() - turn_start,
            agent_states={role: agent.state for role, agent in self.agents.items()},
        )

    def interrupt(self):
        """用户打断当前回合"""
        interrupt_event = Event(type=EventType.INTERRUPT, source="user")
        self._broadcast(interrupt_event)
        self.token.holder = None
        self.token.locked = False

    # ═══════════════════════════════════════════════
    # Internal
    # ═══════════════════════════════════════════════

    def _broadcast(self, event: Event):
        """向所有 Agent 广播事件"""
        for agent in self.agents.values():
            agent.on_event(event)

    def _next_agent(self) -> Optional[Agent]:
        """确定下一个应该执行的 Agent（优先级仲裁）"""
        candidates = []

        for role, agent in self.agents.items():
            if agent.has_work() and agent.state not in (AgentState.DONE, AgentState.INTERRUPTED):
                candidates.append((ROLE_PRIORITY.get(role, 99), role, agent))

        if not candidates:
            return None

        # 按优先级排序
        candidates.sort(key=lambda x: x[0])
        return candidates[0][2]


@dataclass
class TurnResult:
    """一个回合的结果"""
    actions: list[Action]
    turn_count: int          # 消耗的迭代次数
    elapsed: float           # 耗时（秒）
    agent_states: dict[AgentRole, AgentState]

    @property
    def speeches(self) -> list[Action]:
        return [a for a in self.actions if a.type == "speak"]

    @property
    def tool_calls(self) -> list[Action]:
        return [a for a in self.actions if a.type == "tool_call"]
