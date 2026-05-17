# -*- coding: utf-8 -*-
"""只读 SQL 校验与执行。"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from chatbi.domain.charts import generate_chart_png, image_dir
from chatbi.domain.constants import (
    EXC_SQL_MARKDOWN_MAX_ROWS_DEFAULT,
    EXC_SQL_MARKDOWN_SHOW_ALL_MAX_TOTAL_DEFAULT,
    SQL_MAX_RETRIES,
)
from chatbi.domain.db import build_mysql_engine


def _exc_sql_markdown_show_all_max_total() -> int:
    raw = (os.getenv("EXC_SQL_MARKDOWN_SHOW_ALL_MAX_TOTAL") or "").strip()
    if not raw:
        return EXC_SQL_MARKDOWN_SHOW_ALL_MAX_TOTAL_DEFAULT
    try:
        return max(1, min(int(raw), 5000))
    except ValueError:
        return EXC_SQL_MARKDOWN_SHOW_ALL_MAX_TOTAL_DEFAULT


def _exc_sql_markdown_max_rows() -> int:
    raw = (os.getenv("EXC_SQL_MARKDOWN_MAX_ROWS") or "").strip()
    if not raw:
        return EXC_SQL_MARKDOWN_MAX_ROWS_DEFAULT
    try:
        return max(1, min(int(raw), 5000))
    except ValueError:
        return EXC_SQL_MARKDOWN_MAX_ROWS_DEFAULT


def validate_sql_security(sql_input: str) -> tuple[bool, str]:
    sql = (sql_input or "").strip()
    if not sql:
        return False, "SQL 不能为空。"

    lowered = sql.lower()

    if ";" in lowered:
        return False, "仅允许单条只读 SQL，禁止使用分号拼接多语句。"

    if not (lowered.startswith("select") or lowered.startswith("with")):
        return False, "仅允许只读查询（SELECT/WITH）。"

    blocked_keywords = [
        "insert",
        "update",
        "delete",
        "drop",
        "truncate",
        "alter",
        "create",
        "replace",
        "grant",
        "revoke",
        "rename",
        "load_file",
        "outfile",
        "into dumpfile",
    ]
    for keyword in blocked_keywords:
        if re.search(rf"\b{re.escape(keyword)}\b", lowered):
            return False, f"检测到不允许的关键字：{keyword}。仅支持只读查询。"

    if " from " not in f" {lowered} " and " join " not in f" {lowered} ":
        return False, "SQL 必须包含 FROM/JOIN，并且仅允许查询 stock_history_prices。"

    table_refs = re.findall(r"\b(?:from|join)\s+([a-zA-Z0-9_\.]+)", lowered)
    if not table_refs:
        return False, "无法识别查询表名，请仅查询 stock_history_prices。"

    allowed_table = "stock_history_prices"
    for table_name in table_refs:
        normalized = table_name.split(".")[-1]
        if normalized != allowed_table:
            return False, f"仅允许查询 {allowed_table}，检测到表：{table_name}。"

    return True, ""


def run_exc_sql_stock(workspace: Path, sql_input: str) -> str:
    is_valid, err_msg = validate_sql_security(sql_input)
    if not is_valid:
        return f"SQL 校验未通过：{err_msg}"

    df = None
    last_error: Exception | None = None

    for attempt in range(SQL_MAX_RETRIES + 1):
        try:
            engine = build_mysql_engine()
            df = pd.read_sql(text(sql_input), engine)
            last_error = None
            break
        except Exception as error:
            last_error = error
            if attempt < SQL_MAX_RETRIES:
                time.sleep(1)

    if last_error is not None:
        return (
            f"查询执行失败（可重试），已达到最大重试次数 {SQL_MAX_RETRIES} 次。"
            f"错误信息：{last_error}"
        )

    if df is None:
        return "查询执行失败：未获得查询结果（内部状态异常）。"

    if len(df) == 1:
        markdown_table = df.to_markdown(index=False)
        return f"{markdown_table}\n\n仅返回 1 条数据，已按明细直接输出，未生成统计与可视化图表。"

    max_rows = _exc_sql_markdown_max_rows()
    show_all_cap = _exc_sql_markdown_show_all_max_total()
    total = len(df)
    if total <= show_all_cap:
        shown = df
    else:
        shown = df.tail(max_rows)
    markdown_table = shown.to_markdown(index=False) or ""
    if total > len(shown):
        markdown_table += (
            f"\n\n（共 {total} 条，表格仅展示最后 {len(shown)} 条，完整趋势见上图。）"
        )

    image_name = f"stock_chart_{int(time.time() * 1000)}.png"
    image_abs_path = str(image_dir(workspace) / image_name)
    generate_chart_png(df, image_abs_path)

    image_md_path = os.path.join("image_show", image_name).replace("\\", "/")
    image_markdown = f"![股票查询图表]({image_md_path})"
    return f"{markdown_table}\n\n{image_markdown}"
