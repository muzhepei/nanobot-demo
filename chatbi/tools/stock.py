# -*- coding: utf-8 -*-
"""股票 SQL / ARIMA / 布林带 Tool。"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from nanobot.agent.tools.base import Tool

from chatbi.domain import (
    ARIMA_DEFAULT_N,
    ARIMA_MAX_FORECAST_STEPS,
    EXC_SQL_MARKDOWN_MAX_ROWS_DEFAULT,
    EXC_SQL_MARKDOWN_SHOW_ALL_MAX_TOTAL_DEFAULT,
    run_arima_stock,
    run_boll_detection,
    run_exc_sql_stock,
)


class ExcSQLStockTool(Tool):
    def __init__(self, workspace: Path) -> None:
        self._workspace = workspace

    @property
    def name(self) -> str:
        return "exc_sql_stock"

    @property
    def description(self) -> str:
        return (
            "执行股票 SQL 只读查询，并自动生成图表（多行结果时：若总行数不超过"
            f" {EXC_SQL_MARKDOWN_SHOW_ALL_MAX_TOTAL_DEFAULT}（可用 EXC_SQL_MARKDOWN_SHOW_ALL_MAX_TOTAL 调整），"
            f"Markdown 表格展示全部行；超过则至多展示末尾 {EXC_SQL_MARKDOWN_MAX_ROWS_DEFAULT} 行"
            "（可用 EXC_SQL_MARKDOWN_MAX_ROWS 调整）；走势图始终基于完整查询结果）。"
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "sql_input": {
                    "type": "string",
                    "description": "模型生成的 SQL 语句（仅 SELECT/WITH，仅表 stock_history_prices）",
                }
            },
            "required": ["sql_input"],
        }

    @property
    def read_only(self) -> bool:
        return True

    async def execute(self, **kwargs: Any) -> str:
        sql_input = str(kwargs.get("sql_input", "")).strip()
        return await asyncio.to_thread(run_exc_sql_stock, self._workspace, sql_input)


class ArimaStockTool(Tool):
    def __init__(self, workspace: Path) -> None:
        self._workspace = workspace

    @property
    def name(self) -> str:
        return "arima_stock"

    @property
    def description(self) -> str:
        return (
            "基于本地 MySQL 中 stock_history_prices 表，读取指定 ts_code 截至今天的近一年收盘价，"
            f"使用 ARIMA(5,1,5) 预测未来 n 个交易日收盘价。ts_code 必填；n 可选，默认 {ARIMA_DEFAULT_N}，"
            f"最大 {ARIMA_MAX_FORECAST_STEPS}。"
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "ts_code": {
                    "type": "string",
                    "description": "股票代码，Tushare 风格，如 600519.SH",
                },
                "n": {
                    "type": "integer",
                    "description": f"预测未来交易日个数，默认 {ARIMA_DEFAULT_N}，不超过 {ARIMA_MAX_FORECAST_STEPS}",
                },
            },
            "required": ["ts_code"],
        }

    @property
    def read_only(self) -> bool:
        return True

    async def execute(self, **kwargs: Any) -> str:
        ts_code = str(kwargs.get("ts_code", "")).strip()
        n_raw = kwargs.get("n", None)
        return await asyncio.to_thread(run_arima_stock, self._workspace, ts_code, n_raw)


class BollDetectionTool(Tool):
    def __init__(self, workspace: Path) -> None:
        self._workspace = workspace

    @property
    def name(self) -> str:
        return "boll_detection"

    @property
    def description(self) -> str:
        return (
            "基于 MySQL 的 stock_history_prices，计算 20 日、2σ 布林带，列出分析区间内超买/超卖交易日。"
            "ts_code 必填；start_date、end_date 须同时为 YYYY-MM-DD 或同时省略（省略则默认近一年）。"
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "ts_code": {"type": "string", "description": "股票代码，如 600519.SH"},
                "start_date": {
                    "type": "string",
                    "description": "区间起始 YYYY-MM-DD，须与 end_date 同时提供或同时省略",
                },
                "end_date": {"type": "string", "description": "区间结束 YYYY-MM-DD"},
            },
            "required": ["ts_code"],
        }

    @property
    def read_only(self) -> bool:
        return True

    async def execute(self, **kwargs: Any) -> str:
        ts_code = str(kwargs.get("ts_code", "")).strip()
        start_date = kwargs.get("start_date")
        end_date = kwargs.get("end_date")
        sd = str(start_date).strip() if start_date is not None else None
        ed = str(end_date).strip() if end_date is not None else None
        if sd == "":
            sd = None
        if ed == "":
            ed = None
        return await asyncio.to_thread(
            run_boll_detection,
            self._workspace,
            ts_code,
            sd,
            ed,
        )
