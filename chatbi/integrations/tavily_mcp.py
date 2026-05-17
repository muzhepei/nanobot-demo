# -*- coding: utf-8 -*-
"""
Tavily 远程 MCP（Streamable HTTP）桥接层。

文档: https://docs.tavily.com/guides/mcp
"""

from __future__ import annotations

import json
import os
from datetime import timedelta
from typing import Any
from urllib.parse import urlencode

import httpx
import mcp.types as mcp_types
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client

_DEFAULT_MAX_RESULT_CHARS = 12_000


def _tavily_api_key() -> str:
    return (os.environ.get("TAVILY_API_KEY") or os.environ.get("TAVILY_MCP_API_KEY") or "").strip()


def tavily_remote_mcp_url(api_key: str) -> str:
    override = (os.environ.get("TAVILY_MCP_URL") or "").strip()
    if override:
        return override
    if not api_key:
        return ""
    q = urlencode({"tavilyApiKey": api_key})
    return f"https://mcp.tavily.com/mcp/?{q}"


def _call_tool_result_to_text(result: mcp_types.CallToolResult) -> str:
    parts: list[str] = []
    for block in result.content:
        if isinstance(block, mcp_types.TextContent):
            parts.append(block.text)
        elif isinstance(block, mcp_types.ImageContent):
            parts.append(f"[image type={block.mimeType}]")
        else:
            parts.append(str(block))
    prefix = "【工具返回错误】" if result.isError else ""
    body = "\n\n".join(parts) if parts else ""
    if result.structuredContent is not None:
        try:
            body = body + "\n\n" + json.dumps(result.structuredContent, ensure_ascii=False, indent=2)
        except (TypeError, ValueError):
            body = body + "\n\n" + str(result.structuredContent)
    return prefix + body


def _truncate(text: str, max_chars: int) -> str:
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    return text[:max_chars] + f"\n\n…（已截断，原长约 {len(text)} 字符，max={max_chars}）"


async def call_tavily_mcp_tool(
    mcp_tool_name: str,
    arguments: dict[str, Any],
    *,
    max_result_chars: int = _DEFAULT_MAX_RESULT_CHARS,
) -> str:
    key = _tavily_api_key()
    if not key and not (os.environ.get("TAVILY_MCP_URL") or "").strip():
        return (
            "未配置 Tavily：请设置环境变量 TAVILY_API_KEY（与官方控制台 API Key 一致），"
            "或设置 TAVILY_MCP_URL 指向已带鉴权的完整 MCP URL；然后重试联网搜索。"
        )

    url = tavily_remote_mcp_url(key)
    if not url:
        return "无法确定 Tavily MCP 地址：请检查 TAVILY_API_KEY 或 TAVILY_MCP_URL。"

    connect_s = float(os.environ.get("TAVILY_MCP_CONNECT_TIMEOUT", "60"))
    read_s = float(os.environ.get("TAVILY_MCP_READ_TIMEOUT", "300"))
    client = create_mcp_http_client(
        timeout=httpx.Timeout(
            connect=connect_s,
            read=read_s,
            write=read_s,
            pool=read_s,
        )
    )
    try:
        async with client:
            async with streamable_http_client(url, http_client=client) as (
                read,
                write,
                _get_session_id,
            ):
                async with ClientSession(
                    read,
                    write,
                    read_timeout_seconds=timedelta(seconds=read_s),
                ) as session:
                    _ = await session.initialize()
                    res = await session.call_tool(mcp_tool_name, arguments)
                    return _truncate(_call_tool_result_to_text(res), max_result_chars)
    except OSError as e:
        return f"连接 Tavily MCP 失败（网络）: {e}"
    except Exception as e:  # noqa: BLE001
        return f"Tavily MCP 调用失败: {type(e).__name__}: {e}"
