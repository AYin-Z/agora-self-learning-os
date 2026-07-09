"""
Agent 基类

每个 Agent 是独立的自主实体，拥有：
- identity: 角色身份（architect/coach/companion）
- llm: LLM 客户端
- memory: 短期+长期记忆
- tools: 可用工具集
- system_prompt: 角色人格 Prompt
"""

from dataclasses import dataclass, field
from typing import Optional, Callable, Any
from enum import Enum
import json


class AgentRole(str, Enum):
    ARCHITECT = "architect"
    COACH = "coach"
    COMPANION = "companion"


@dataclass
class Tool:
    """Agent 可调用的工具"""
    name: str
    description: str
    parameters: dict  # JSON Schema
    handler: Callable  # 实际执行函数


@dataclass
class AgentMemory:
    """Agent 的记忆"""
    short_term: list[dict] = field(default_factory=list)   # 最近 N 轮对话
    long_term: dict[str, Any] = field(default_factory=dict)  # 持久化知识（BKT分数、偏好等）
    max_short_term: int = 20

    def add(self, role: str, content: str):
        self.short_term.append({"role": role, "content": content})
        if len(self.short_term) > self.max_short_term:
            self.short_term = self.short_term[-self.max_short_term:]

    def recent(self, n: int = 10) -> list[dict]:
        return self.short_term[-n:]

    def to_openai_messages(self) -> list[dict]:
        return self.short_term.copy()


@dataclass
class Agent:
    """自主 Agent 基类"""
    role: AgentRole
    name: str
    system_prompt: str
    llm: Any  # LLM 客户端（需实现 chat(messages, tools) -> response）
    memory: AgentMemory = field(default_factory=AgentMemory)
    tools: list[Tool] = field(default_factory=list)
    temperature: float = 0.7
    verbose: bool = False

    def think(self, context: dict) -> dict:
        """
        Agent 自主思考：决定是否发言、说什么、调什么工具。
        
        返回:
        {
            "should_speak": bool,
            "content": str | None,
            "tool_calls": [{"name": str, "args": dict}] | None,
            "reasoning": str  # 内部推理（verbose 模式展示）
        }
        """
        # 构建消息
        messages = [{"role": "system", "content": self._build_system_prompt(context)}]
        messages += self.memory.to_openai_messages()

        # 添加当前上下文
        context_msg = self._build_context_message(context)
        if context_msg:
            messages.append(context_msg)

        # 调用 LLM
        tool_schemas = self._tool_schemas() if self.tools else None

        if self.llm and self.llm.config.provider != "mock":
            try:
                response = self.llm.chat(
                    messages=messages,
                    tools=tool_schemas,
                    temperature=self.temperature,
                )
                parsed = self._parse_response(response)
                # LLM 返回空内容且无工具调用时，走 fallback
                if not parsed.get("content") and not parsed.get("tool_calls"):
                    return self._fallback_think(context)
                return parsed
            except Exception as e:
                if self.verbose:
                    print(f"[{self.role}] LLM error: {e}")
                return self._fallback_think(context)

        # 无 LLM 或 mock 模式时的 fallback
        return self._fallback_think(context)

    def act(self, context: dict) -> list[dict]:
        """
        Agent 执行一轮完整的 思考→决策→行动 循环。
        返回: 一组消息（可能包含多次 tool_call + 最终回复）
        """
        thought = self.think(context)
        if self.verbose:
            print(f"[{self.role}] reasoning: {thought.get('reasoning', '')[:200]}")

        results = []

        # 1. 执行工具调用
        if thought.get("tool_calls"):
            for tc in thought["tool_calls"]:
                tool_result = self._execute_tool(tc["name"], tc["args"])
                results.append({
                    "role": self.role.value,
                    "type": "tool_call",
                    "tool": tc["name"],
                    "args": tc["args"],
                    "result": tool_result,
                })
                if self.verbose:
                    print(f"[{self.role}] tool: {tc['name']}({tc['args']}) → {str(tool_result)[:100]}")

        # 2. 发言
        if thought.get("should_speak") and thought.get("content"):
            msg = {
                "role": self.role.value,
                "type": "speak",
                "content": thought["content"],
            }
            results.append(msg)
            self.memory.add(self.role.value, thought["content"])

        return results

    def observe(self, message: dict):
        """观察其他 Agent 或用户的发言"""
        self.memory.add(message.get("role", "system"), message.get("content", ""))

    # ── 子类覆盖 ──

    def _build_system_prompt(self, context: dict) -> str:
        """构建当前上下文的 system prompt（子类覆盖）"""
        return self.system_prompt

    def _build_context_message(self, context: dict) -> Optional[dict]:
        """构建注入到 messages 的上下文信息"""
        return None

    def _parse_response(self, llm_response: any) -> dict:
        """解析 LLM 返回的结构化响应"""
        # 默认处理 OpenAI 格式的响应
        try:
            msg = llm_response.choices[0].message
            return {
                "should_speak": bool(msg.content),
                "content": msg.content,
                "tool_calls": [
                    {"name": tc.function.name, "args": json.loads(tc.function.arguments)}
                    for tc in (msg.tool_calls or [])
                ] if hasattr(msg, 'tool_calls') and msg.tool_calls else None,
                "reasoning": msg.content[:200] if msg.content else "",
            }
        except Exception:
            return {"should_speak": False, "content": None, "tool_calls": None, "reasoning": ""}

    def _fallback_think(self, context: dict) -> dict:
        """无 LLM 时的 fallback 逻辑（子类覆盖）"""
        return {"should_speak": False, "content": None, "tool_calls": None, "reasoning": "no LLM"}

    def _tool_schemas(self) -> list[dict]:
        """生成 OpenAI function-calling 格式的工具 schema"""
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                }
            }
            for t in self.tools
        ]

    def _execute_tool(self, name: str, args: dict) -> Any:
        """执行工具调用"""
        for t in self.tools:
            if t.name == name:
                try:
                    return t.handler(**args)
                except Exception as e:
                    return {"error": str(e)}
        return {"error": f"tool '{name}' not found"}
