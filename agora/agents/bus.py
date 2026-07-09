"""
Agent 消息总线

负责：
- 接收用户消息，路由到对应 Agent
- 管理多 Agent 之间的发言轮次
- 上下文注入（state machine 状态、blueprint 节点、历史记录）
- 冲突仲裁：同一时间只允许一个 Agent 发言
"""

from dataclasses import dataclass, field
from typing import Optional
from agora.agents.base import Agent, AgentRole


@dataclass
class BusMessage:
    """总线上的一条消息"""
    role: str          # user / architect / coach / companion / system
    content: str
    type: str = "speak"  # speak / tool_call / system
    metadata: dict = field(default_factory=dict)


@dataclass
class MessageBus:
    """Agent 消息总线"""

    agents: dict[AgentRole, Agent] = field(default_factory=dict)
    history: list[BusMessage] = field(default_factory=list)
    verbose: bool = False

    def register(self, agent: Agent):
        """注册一个 Agent"""
        self.agents[agent.role] = agent

    def dispatch(self, user_message: str, context: dict) -> list[dict]:
        """
        处理一轮用户输入。
        
        流程：
        1. 注入上下文到各 Agent
        2. 确定发言顺序（主教→助教→学伴）
        3. 每个 Agent 自主 think → act
        4. 后续 Agent 观察到前面的发言
        
        返回：所有 Agent 的响应消息列表
        """
        self.history.append(BusMessage(role="user", content=user_message))
        all_responses = []

        # 发言顺序
        speak_order = [AgentRole.ARCHITECT, AgentRole.COACH, AgentRole.COMPANION]

        for role in speak_order:
            agent = self.agents.get(role)
            if not agent:
                continue

            # 注入上下文
            ctx = {
                **context,
                "user_message": user_message,
                "bus_history": [
                    {"role": m.role, "content": m.content}
                    for m in self.history[-20:]
                ],
            }

            # Agent 自主行动
            responses = agent.act(ctx)

            for r in responses:
                all_responses.append(r)
                if r.get("type") == "speak":
                    self.history.append(BusMessage(
                        role=r["role"],
                        content=r["content"],
                        type="speak",
                    ))
                    # 通知其他 Agent
                    for other_role, other_agent in self.agents.items():
                        if other_role != role:
                            other_agent.observe(r)

                if self.verbose and r.get("type") == "tool_call":
                    self.history.append(BusMessage(
                        role=r["role"],
                        content=f"[tool:{r['tool']}] {str(r.get('result', ''))[:200]}",
                        type="tool_call",
                        metadata={"tool": r["tool"], "result": r.get("result")},
                    ))

        return all_responses

    def get_context_for(self, role: AgentRole, context: dict) -> dict:
        """为特定 Agent 构建上下文"""
        return {
            **context,
            "recent_history": [
                m for m in self.history[-20:]
                if m.role != role.value  # 不给 Agent 看自己的历史发言（避免重复）
            ],
        }
