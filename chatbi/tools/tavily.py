# -*- coding: utf-8 -*-
"""Tavily 远程 MCP nanobot Tool。"""

from __future__ import annotations

from typing import Any

from nanobot.agent.tools.base import Tool

from chatbi.integrations.tavily_mcp import _DEFAULT_MAX_RESULT_CHARS, call_tavily_mcp_tool


class TavilyMcpSearchTool(Tool):
    def __init__(self, max_result_chars: int = _DEFAULT_MAX_RESULT_CHARS) -> None:
        self._max = max_result_chars

    @property
    def name(self) -> str:
        return "tavily_mcp_search"

    @property
    def description(self) -> str:
        return (
            "通过 Tavily 远程 MCP 进行联网检索，获取新闻、政策、行业动态等**公开网页**摘要与链接。"
            "不用于查询本机 MySQL 中的 K 线/成交数据；问股价/涨跌幅/成交量等请用 exc_sql_stock。"
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "搜索关键词或问句",
                },
                "search_depth": {
                    "type": "string",
                    "enum": ["basic", "advanced", "fast", "ultra-fast"],
                },
                "max_results": {"type": "integer", "description": "返回条数，约 5–20"},
            },
            "required": ["query"],
        }

    @property
    def read_only(self) -> bool:
        return True

    async def execute(self, **kwargs: Any) -> str:
        query = str(kwargs.get("query", "")).strip()
        if not query:
            return "参数 query 不能为空。"
        args: dict[str, Any] = {"query": query}
        if kwargs.get("search_depth") is not None:
            args["search_depth"] = str(kwargs["search_depth"]).strip()
        if kwargs.get("max_results") is not None:
            try:
                args["max_results"] = int(kwargs["max_results"])
            except (TypeError, ValueError):
                pass
        return await call_tavily_mcp_tool("tavily_search", args, max_result_chars=self._max)


class TavilyMcpExtractTool(Tool):
    def __init__(self, max_result_chars: int = _DEFAULT_MAX_RESULT_CHARS) -> None:
        self._max = max_result_chars

    @property
    def name(self) -> str:
        return "tavily_mcp_extract"

    @property
    def description(self) -> str:
        return (
            "给定一个或多个公开网页 URL，通过 Tavily MCP 提取正文。"
            "在已有明确链接时使用。"
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "urls": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "要抓取的 http(s) 链接列表",
                }
            },
            "required": ["urls"],
        }

    @property
    def read_only(self) -> bool:
        return True

    async def execute(self, **kwargs: Any) -> str:
        urls = kwargs.get("urls")
        if not urls or not isinstance(urls, list):
            return "参数 urls 必须为非空字符串数组。"
        clean = [str(u).strip() for u in urls if str(u).strip()]
        if not clean:
            return "参数 urls 不能为空。"
        return await call_tavily_mcp_tool("tavily_extract", {"urls": clean}, max_result_chars=self._max)
