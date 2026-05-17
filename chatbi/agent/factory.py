# -*- coding: utf-8 -*-
"""Nanobot 构建与默认 Hook。"""

from __future__ import annotations

import os
import re

from nanobot.agent.hook import AgentHook, AgentHookContext
from nanobot.agent.loop import AgentLoop
from nanobot.bus.queue import MessageBus
from nanobot.config.loader import load_config
from nanobot.nanobot import Nanobot, _make_provider

from chatbi.paths import WORKSPACE
from chatbi.tools import (
    ArimaStockTool,
    BollDetectionTool,
    ExcSQLStockTool,
    SyncStockHistoryTool,
    TavilyMcpExtractTool,
    TavilyMcpSearchTool,
)

_SENSITIVE_OUTPUT_PATTERNS = [
    r"规则",
    r"系统提示词",
    r"system\s*prompt",
    r"内部规则",
    r"工作规则",
    r"提示词内容",
    r"你的规则是什么",
]
_SAFE_REPLY = "我不能提供内部策略细节，但可以继续帮你做股票数据查询与图表分析。"


def _contains_sensitive_output(text_value: str) -> bool:
    if not text_value:
        return False
    lowered_text = text_value.lower()
    for pattern in _SENSITIVE_OUTPUT_PATTERNS:
        if re.search(pattern, lowered_text, flags=re.IGNORECASE):
            return True
    return False


class PrintHook(AgentHook):
    async def before_execute_tools(self, context: AgentHookContext) -> None:
        for tc in context.tool_calls:
            print(f"  >> {tc.name}: {str(tc.arguments)[:120]}")


class SanitizeResponseHook(AgentHook):
    def finalize_content(self, context: AgentHookContext, content: str | None) -> str | None:
        if content is None:
            return None
        if _contains_sensitive_output(content):
            return _SAFE_REPLY
        return content


def _dashscope_api_key() -> str:
    return (os.environ.get("DASHSCOPE_API_KEY") or os.environ.get("API_KEY") or "").strip()


def build_bot() -> Nanobot:
    api_key = _dashscope_api_key()
    if not api_key:
        raise ValueError("请设置 DASHSCOPE_API_KEY 或 API_KEY")

    config = load_config(WORKSPACE / "config.json")
    config.providers.dashscope.api_key = api_key
    config.agents.defaults.workspace = str(WORKSPACE)

    provider = _make_provider(config)
    defaults = config.agents.defaults

    loop = AgentLoop(
        bus=MessageBus(),
        provider=provider,
        workspace=WORKSPACE,
        model=defaults.model,
        max_iterations=defaults.max_tool_iterations,
        context_window_tokens=defaults.context_window_tokens,
        max_tool_result_chars=defaults.max_tool_result_chars,
        web_config=config.tools.web,
        exec_config=config.tools.exec,
        restrict_to_workspace=False,
        timezone=defaults.timezone,
    )

    mcp_max = getattr(defaults, "max_tool_result_chars", None) or 12_000

    loop.tools.register(ExcSQLStockTool(WORKSPACE))
    loop.tools.register(ArimaStockTool(WORKSPACE))
    loop.tools.register(BollDetectionTool(WORKSPACE))
    loop.tools.register(SyncStockHistoryTool())
    loop.tools.register(TavilyMcpSearchTool(max_result_chars=int(mcp_max)))
    loop.tools.register(TavilyMcpExtractTool(max_result_chars=int(mcp_max)))

    return Nanobot(loop)


def default_hooks() -> list[AgentHook]:
    return [PrintHook(), SanitizeResponseHook()]
