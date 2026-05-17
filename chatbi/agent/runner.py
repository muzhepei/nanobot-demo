# -*- coding: utf-8 -*-
"""流式与非流式对话 runner。"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Awaitable, Callable

from nanobot.agent.hook import AgentHook
from nanobot.nanobot import Nanobot, RunResult

from chatbi.agent.factory import PrintHook, SanitizeResponseHook, build_bot, default_hooks


async def run_agent_streaming(
    bot: Nanobot,
    message: str,
    *,
    session_key: str = "sdk:default",
    hooks: list[AgentHook] | None = None,
    on_stream: Callable[[str], Awaitable[None]],
    on_stream_end: Callable[..., Awaitable[None]] | None = None,
) -> RunResult:
    prev = bot._loop._extra_hooks
    if hooks is not None:
        bot._loop._extra_hooks = list(hooks)
    try:
        response = await bot._loop.process_direct(
            message.strip(),
            session_key=session_key,
            on_stream=on_stream,
            on_stream_end=on_stream_end,
        )
    finally:
        bot._loop._extra_hooks = prev

    content = (response.content if response else None) or ""
    return RunResult(content=content, tools_used=[], messages=[])


async def main() -> None:
    question = (
        " ".join(sys.argv[1:])
        if len(sys.argv) > 1
        else "你好，简单介绍一下你能做什么。"
    )

    print("\nChatBI 股票助手 (nanobot)")
    print(f"问题: {question}\n")

    try:
        bot = build_bot()
    except ValueError as e:
        print(f"[Error] {e}")
        sys.exit(1)

    hooks: list[AgentHook] = [PrintHook(), SanitizeResponseHook()]
    result = await bot.run(question, session_key="chatbi:stock", hooks=hooks)

    print(f"\n{'=' * 60}")
    print(f"回答: {result.content}")
    print(f"{'=' * 60}")
