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
from pathlib import Path
from typing import Optional
from dataclasses import dataclass


def _load_env_file():
    """极简 .env 加载器（项目根目录），避免新增 python-dotenv 依赖。

    规则：KEY=VALUE、# 注释、可带引号；已存在的环境变量优先，不覆盖。
    模块导入时执行一次，因此 server.py / CLI / 测试脚本都能在读取
    AGORA_LLM_* 之前拿到 .env 里的值。
    """
    env_path = Path(__file__).resolve().parent.parent.parent / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_env_file()


@dataclass
class LLMConfig:
    provider: str = "openai"     # openai | deepseek | ollama | mock
    model: str = "gpt-4o"
    api_key: str = ""
    base_url: str = ""
    temperature: float = 0.7
    max_tokens: int = 2048
    # DeepSeek 思考模式（AGORA_LLM_THINKING=enabled/disabled，AGORA_LLM_REASONING_EFFORT=low/high/max）
    thinking: str = ""           # "enabled" / "disabled" / ""（不设置）
    reasoning_effort: str = ""   # "low" / "medium" / "high" / "xhigh" / "max" / ""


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

        # DeepSeek 思考模式：thinking 走 extra_body，reasoning_effort 为顶层参数
        # （OpenAI 原生 API 不认识这两个参数，仅在 deepseek provider 下透传）
        if self.config.provider == "deepseek":
            extra_body = {}
            if self.config.thinking in ("enabled", "disabled"):
                extra_body["thinking"] = {"type": self.config.thinking}
            if extra_body:
                kwargs["extra_body"] = extra_body
            if self.config.reasoning_effort:
                kwargs["reasoning_effort"] = self.config.reasoning_effort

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
    # 思考模式配置（deepseek 生效）
    config.thinking = kwargs.get("thinking") or os.getenv("AGORA_LLM_THINKING", "")
    config.reasoning_effort = kwargs.get("reasoning_effort") or os.getenv("AGORA_LLM_REASONING_EFFORT", "")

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
