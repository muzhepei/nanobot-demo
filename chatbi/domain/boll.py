# -*- coding: utf-8 -*-
"""布林带超买/超卖检测。"""

from __future__ import annotations

import os
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any, cast

import pandas as pd
from sqlalchemy import text

from chatbi.domain.arima import validate_ts_code
from chatbi.domain.charts import generate_boll_chart, image_dir
from chatbi.domain.constants import BOLL_FETCH_LOOKBACK_DAYS, BOLL_K, BOLL_WINDOW
from chatbi.domain.db import build_mysql_engine


def _parse_iso_date_param(value: Any) -> date | None:
    if value is None:
        return None
    text_value = str(value).strip()
    if not text_value:
        return None
    try:
        return date.fromisoformat(text_value)
    except ValueError:
        return None


def _boll_pick_signal(close: float, mid: float, upper: float, lower: float) -> str | None:
    if any(pd.isna(x) for x in (mid, upper, lower)):
        return None
    if close >= upper:
        return "超买"
    if close <= lower:
        return "超卖"
    return None


def run_boll_detection(
    workspace: Path,
    ts_code: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> str:
    ok, err = validate_ts_code(str(ts_code))
    if not ok:
        return err

    raw_start = start_date
    raw_end = end_date
    has_start = raw_start is not None and str(raw_start).strip() != ""
    has_end = raw_end is not None and str(raw_end).strip() != ""

    if has_start ^ has_end:
        return (
            "参数 start_date 与 end_date 必须同时提供（均为 YYYY-MM-DD），或同时省略以使用默认「近一年」分析区间；"
            "请勿只传其中一个。"
        )

    if has_start and has_end:
        analysis_start = _parse_iso_date_param(raw_start)
        analysis_end = _parse_iso_date_param(raw_end)
        if analysis_start is None:
            return f"start_date 无法解析为合法日期（请使用 YYYY-MM-DD）：{raw_start!r}。"
        if analysis_end is None:
            return f"end_date 无法解析为合法日期（请使用 YYYY-MM-DD）：{raw_end!r}。"
        if analysis_start > analysis_end:
            return "start_date 不能晚于 end_date。"
    else:
        analysis_end = date.today()
        analysis_start = (pd.Timestamp(analysis_end) - pd.DateOffset(years=1)).date()

    fetch_start = analysis_start - timedelta(days=BOLL_FETCH_LOOKBACK_DAYS)
    fetch_end = analysis_end

    history_sql = text(
        """
            SELECT trade_date, close
            FROM stock_history_prices
            WHERE ts_code = :ts_code
              AND trade_date >= :fetch_start
              AND trade_date <= :fetch_end
            ORDER BY trade_date ASC
            """
    )

    try:
        engine = build_mysql_engine()
        df = pd.read_sql(
            history_sql,
            engine,
            params={
                "ts_code": ts_code,
                "fetch_start": fetch_start.isoformat(),
                "fetch_end": fetch_end.isoformat(),
            },
        )
    except Exception as exc:
        return f"从 MySQL 读取历史行情失败：{exc}"

    if df.empty:
        return (
            f"在扩展查询区间 {fetch_start.isoformat()} ~ {fetch_end.isoformat()} 内未找到股票 {ts_code} 的行情记录。"
        )

    df["trade_date"] = pd.to_datetime(df["trade_date"])
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df = df.dropna(subset=["close"]).sort_values("trade_date").reset_index(drop=True)

    if len(df) < BOLL_WINDOW:
        return (
            f"有效收盘价样本仅 {len(df)} 条，不足 {BOLL_WINDOW} 条，无法计算 {BOLL_WINDOW} 日布林带。"
        )

    df["bb_mid"] = df["close"].rolling(window=BOLL_WINDOW, min_periods=BOLL_WINDOW).mean()
    roll_std = df["close"].rolling(window=BOLL_WINDOW, min_periods=BOLL_WINDOW).std(ddof=0)
    df["bb_upper"] = df["bb_mid"] + BOLL_K * roll_std
    df["bb_lower"] = df["bb_mid"] - BOLL_K * roll_std

    start_ts = pd.Timestamp(analysis_start)
    end_ts = pd.Timestamp(analysis_end)
    in_window = (df["trade_date"] >= start_ts) & (df["trade_date"] <= end_ts)
    dfa = cast(pd.DataFrame, df.loc[in_window].copy())

    if dfa.empty:
        return (
            f"分析区间 {analysis_start.isoformat()} ~ {analysis_end.isoformat()} 内无行情数据，"
            f"请确认该股票在该段是否已入库。"
        )

    signals: list[str] = []
    for _, row in dfa.iterrows():
        signals.append(
            _boll_pick_signal(
                float(row["close"]),
                float(row["bb_mid"]) if not pd.isna(row["bb_mid"]) else float("nan"),
                float(row["bb_upper"]) if not pd.isna(row["bb_upper"]) else float("nan"),
                float(row["bb_lower"]) if not pd.isna(row["bb_lower"]) else float("nan"),
            )
            or ""
        )
    dfa["signal"] = signals
    dfa.loc[dfa["signal"] == "", "signal"] = pd.NA

    signal_rows = cast(pd.DataFrame, dfa[dfa["signal"].notna()].copy())
    mode_desc = (
        f"自定义区间 {analysis_start.isoformat()} ~ {analysis_end.isoformat()}"
        if has_start
        else f"默认近一年（至 {analysis_end.isoformat()}）"
    )
    summary = (
        f"**布林带超买/超卖检测（技术指标仅供参考，不构成投资建议）**\n\n"
        f"- 股票代码：`{ts_code}`\n"
        f"- 分析方式：{mode_desc}\n"
        f"- 参数：周期 **{BOLL_WINDOW}** 日，**{int(BOLL_K)}σ**，σ 为同窗口内收盘价的**总体标准差（ddof=0）**\n"
        f"- 超买定义：收盘价 **≥** 上轨；超卖定义：收盘价 **≤** 下轨\n"
        f"- 查询时已向前多取 **{BOLL_FETCH_LOOKBACK_DAYS}** 个日历日的数据用于首段布林计算\n\n"
    )

    out_cols = ["trade_date", "close", "bb_mid", "bb_upper", "bb_lower", "signal"]
    table_md = ""
    extra_tail = ""
    if signal_rows.empty:
        tail_preview = (
            dfa[out_cols].tail(5).copy()
            if not dfa[out_cols].dropna(subset=["bb_mid"]).empty
            else dfa[["trade_date", "close"]].tail(5).copy()
        )
        if not tail_preview.empty and "trade_date" in tail_preview.columns:
            tail_preview["trade_date"] = tail_preview["trade_date"].dt.date.astype(str)
        preview_md = tail_preview.to_markdown(index=False) if not tail_preview.empty else ""
        extra_tail = (
            f"\n\n该区间内未检测到超买或超卖日。以下为分析窗口内**最近若干交易日**的布林指标片段，便于核对计算是否生效：\n\n{preview_md}"
            if preview_md
            else "\n\n该区间内未检测到超买或超卖日，且有效布林样本不足，无法展示预览表。"
        )
    else:
        display_df = signal_rows[out_cols].copy()
        display_df["trade_date"] = display_df["trade_date"].dt.date.astype(str)
        table_md = display_df.to_markdown(index=False) or ""

    safe_ts = str(ts_code).replace(".", "_")
    image_name = f"boll_{safe_ts}_{int(time.time() * 1000)}.png"
    image_abs_path = str(image_dir(workspace) / image_name)

    chart_df = dfa.copy()
    chart_df["signal"] = chart_df["signal"].astype(object)
    chart_df.loc[chart_df["signal"].isna(), "signal"] = None
    generate_boll_chart(chart_df, str(ts_code), image_abs_path)
    image_md_path = os.path.join("image_show", image_name).replace("\\", "/")
    image_markdown = f"\n\n![布林带与超买超卖点]({image_md_path})"

    count_line = (
        f"- 检测到的信号交易日数：**{len(signal_rows)}**（超买/超卖见下表）\n\n"
        if not signal_rows.empty
        else "- 检测到的信号交易日数：**0**\n\n"
    )

    return summary + count_line + table_md + extra_tail + image_markdown
