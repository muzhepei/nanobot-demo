# -*- coding: utf-8 -*-
"""Tushare 行情同步 Tool。"""

from __future__ import annotations

import asyncio
from typing import Any

from nanobot.agent.tools.base import Tool

from chatbi.data import run_sync


class SyncStockHistoryTool(Tool):
    @property
    def name(self) -> str:
        return "sync_stock_history"

    @property
    def description(self) -> str:
        return (
            "当用户**明确要求**把本地行情数据更新/同步到最新、或从 Tushare 拉取并写入数据库时使用。"
            "使用环境变量 TUSHARE_TOKEN 调用 Tushare `daily` 接口，写入表 `stock_history_prices`。"
            "**不要**用 `exc_sql_stock` 做写库。`mode` 通常用 `incremental`；"
            "`full` 会清空后全量重导，需 `STOCK_SYNC_ALLOW_FULL=true` 且用户明确要全量重建。"
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": ["incremental", "full"],
                    "description": "incremental=增量；full=清空表后全量（需环境允许）",
                },
                "ts_codes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Tushare 股票代码列表；省略则同步预置 4 只",
                },
                "end_date": {
                    "type": "string",
                    "description": "结束日 YYYYMMDD 或 YYYY-MM-DD，省略为今天",
                },
            },
            "required": [],
        }

    @property
    def read_only(self) -> bool:
        return False

    async def execute(self, **kwargs: Any) -> str:
        mode = str(kwargs.get("mode") or "incremental").strip()
        end_date = kwargs.get("end_date")
        ed: str | None = str(end_date).strip() if end_date is not None else None
        if ed == "":
            ed = None
        raw_codes = kwargs.get("ts_codes")
        codes: list[str] | None
        if raw_codes is None or (isinstance(raw_codes, list) and len(raw_codes) == 0):
            codes = None
        elif isinstance(raw_codes, list):
            codes = [str(x).strip() for x in raw_codes if str(x).strip()]
        else:
            codes = None
        return await asyncio.to_thread(run_sync, mode, codes, ed)
