"""
LLM 抽象层

支持多种 LLM 后端：
- OpenAI (GPT-4, GPT-4o)
- DeepSeek (deepseek-chat)
- Ollama (本地模型)
- Mock (测试用，不做真实调用)

所有后端统一 .chat(messages, tools, temperature) 接口。
"""

import os
import json
from typing import Optional
from dataclasses import dataclass


@dataclass
class LLMConfig:
    provider: str = "openai"     # openai | deepseek | ollama | mock
    model: str = "gpt-4o"
    api_key: str = ""
    base_url: str = ""
    temperature: float = 0.7
    max_tokens: int = 2048


class LLMClient:
    """统一 LLM 客户端接口"""

    def __init__(self, config: LLMConfig):
        self.config = config

    def chat(
        self,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
    ) -> any:
        """
        发送对话请求。
        返回 OpenAI 兼容格式的 response 对象。
        """
        temp = temperature if temperature is not None else self.config.temperature

        if self.config.provider == "mock":
            return self._mock_chat(messages, tools)
        elif self.config.provider == "ollama":
            return self._ollama_chat(messages, tools, temp)
        else:
            return self._openai_compatible_chat(messages, tools, temp)

    def _openai_compatible_chat(self, messages, tools, temp):
        """OpenAI / DeepSeek 兼容接口"""
        try:
            from openai import OpenAI
        except ImportError:
            raise ImportError("需要安装 openai: pip install openai")

        kwargs = dict(
            model=self.config.model,
            messages=messages,
            temperature=temp,
            max_tokens=self.config.max_tokens,
        )
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        if self.config.provider == "deepseek":
            client = OpenAI(
                api_key=self.config.api_key or os.getenv("DEEPSEEK_API_KEY", ""),
                base_url=self.config.base_url or "https://api.deepseek.com",
            )
        else:
            client = OpenAI(
                api_key=self.config.api_key or os.getenv("OPENAI_API_KEY", ""),
                base_url=self.config.base_url or None,
            )

        return client.chat.completions.create(**kwargs)

    def _ollama_chat(self, messages, tools, temp):
        """Ollama 本地模型"""
        import requests

        payload = {
            "model": self.config.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temp},
        }
        if tools:
            payload["tools"] = tools

        resp = requests.post(
            f"{self.config.base_url or 'http://localhost:11434'}/v1/chat/completions",
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()

        # 包装为类似 OpenAI 的对象
        class OllamaResponse:
            class Choice:
                class Message:
                    def __init__(self, d):
                        self.content = d.get("content", "")
                        self.tool_calls = None
                        tc = d.get("tool_calls")
                        if tc:
                            self.tool_calls = [
                                type('tc', (), {
                                    'function': type('fn', (), {
                                        'name': t["function"]["name"],
                                        'arguments': json.dumps(t["function"]["arguments"]),
                                    })
                                })()
                                for t in tc
                            ]
                def __init__(self, d): self.message = self.Message(d.get("message", {}))
            def __init__(self, d): self.choices = [self.Choice(d)]

        return OllamaResponse(data)

    def _mock_chat(self, messages, tools):
        """Mock 模式：返回空响应，由 Agent 的 fallback 处理"""
        class MockResponse:
            class Choice:
                class Message:
                    content = ""
                    tool_calls = None
                def __init__(self): self.message = self.Message()
            def __init__(self): self.choices = [self.Choice()]

        return MockResponse()


def create_llm(provider: str = "mock", model: str = "", **kwargs) -> LLMClient:
    """工厂函数：从环境变量 / 参数创建 LLM 客户端"""
    config = LLMConfig(provider=provider, model=model, **kwargs)

    if provider == "openai":
        config.api_key = kwargs.get("api_key") or os.getenv("OPENAI_API_KEY", "")
        config.model = model or "gpt-4o"
    elif provider == "deepseek":
        config.api_key = kwargs.get("api_key") or os.getenv("DEEPSEEK_API_KEY", "")
        config.model = model or "deepseek-chat"
        config.base_url = "https://api.deepseek.com"
    elif provider == "ollama":
        config.model = model or "llama3"
        config.base_url = kwargs.get("base_url") or "http://localhost:11434"
    elif provider == "mock":
        config.model = "mock"

    return LLMClient(config)
