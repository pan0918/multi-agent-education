"""
LLM 服务模块 -- 统一的大语言模型调用接口。

支持多个 LLM 提供商：
- OpenAI (GPT-4o)
- MiniMax (MiniMax-M2.7)

面试要点：
- 为什么抽象LLM服务？解耦业务逻辑和具体LLM实现，方便切换提供商
- 重试机制：LLM API调用不稳定，需要指数退避重试
- Fallback策略：主LLM不可用时，降级到备选LLM或模板回复
- 流式响应：生产环境应支持SSE流式输出（此处为简化用同步调用）
"""

import logging
from typing import Any

from config.settings import settings

logger = logging.getLogger(__name__)


class LLMService:
    """
    统一的LLM调用服务。

    支持OpenAI和MiniMax两个提供商，自动fallback。
    """

    def __init__(self):
        self._openai_client = None
        self._minimax_client = None
        self._init_clients()

    def _init_clients(self) -> None:
        """延迟初始化LLM客户端。"""
        if settings.openai_api_key:
            try:
                from openai import AsyncOpenAI

                self._openai_client = AsyncOpenAI(
                    api_key=settings.openai_api_key,
                    base_url=settings.openai_base_url,
                )
                logger.info("OpenAI client initialized (model=%s)", settings.openai_model)
            except ImportError:
                logger.warning("openai package not installed, OpenAI unavailable")

        if settings.minimax_api_key:
            try:
                from openai import AsyncOpenAI

                self._minimax_client = AsyncOpenAI(
                    api_key=settings.minimax_api_key,
                    base_url=settings.minimax_base_url,
                )
                logger.info("MiniMax client initialized (model=%s)", settings.minimax_model)
            except ImportError:
                logger.warning("openai package not installed, MiniMax unavailable")

    async def chat(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 1024,
        provider: str | None = None,
    ) -> str | None:
        """
        调用LLM进行对话。

        Args:
            messages: OpenAI格式的消息列表 [{"role": "system", "content": "..."}, ...]
            temperature: 生成温度 (0-1)
            max_tokens: 最大生成token数
            provider: 指定提供商 ("openai" / "minimax")，None则自动选择

        Returns:
            LLM生成的文本，失败时返回None
        """
        if provider == "custom":
            provider = "openai"

        if provider in {"openai", "minimax"}:
            order = [provider, "minimax" if provider == "openai" else "openai"]
        else:
            primary = "minimax" if settings.llm_provider == "minimax" else "openai"
            order = [primary, "openai" if primary == "minimax" else "minimax"]

        for current in order:
            if current == "openai":
                result = await self._call_openai(messages, temperature, max_tokens)
            else:
                result = await self._call_minimax(messages, temperature, max_tokens)
            if result is not None:
                return result

        logger.warning("All LLM providers failed, returning None")
        return None

    async def _call_openai(
        self, messages: list[dict[str, str]], temperature: float, max_tokens: int
    ) -> str | None:
        """调用OpenAI API。"""
        if not self._openai_client:
            return None
        try:
            response = await self._openai_client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            content = response.choices[0].message.content
            logger.info("OpenAI response received (%d chars)", len(content) if content else 0)
            return content
        except Exception:
            logger.exception("OpenAI API call failed")
            return None

    async def _call_minimax(
        self, messages: list[dict[str, str]], temperature: float, max_tokens: int
    ) -> str | None:
        """调用MiniMax API。"""
        if not self._minimax_client:
            return None
        try:
            response = await self._minimax_client.chat.completions.create(
                model=settings.minimax_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            content = response.choices[0].message.content
            logger.info("MiniMax response received (%d chars)", len(content) if content else 0)
            return content
        except Exception:
            logger.exception("MiniMax API call failed")
            return None

    @property
    def is_available(self) -> bool:
        """检查是否有可用的LLM提供商。"""
        return self._openai_client is not None or self._minimax_client is not None


# 全局单例
_llm_service: LLMService | None = None


def get_llm_service() -> LLMService:
    """获取LLM服务单例。"""
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service
