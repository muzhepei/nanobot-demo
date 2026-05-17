# -*- coding: utf-8 -*-
"""ARIMA 收盘价预测。"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.tseries.offsets import BDay
from sqlalchemy import text
from statsmodels.tsa.arima.model import ARIMA

from chatbi.domain.charts import generate_arima_forecast_chart, image_dir
from chatbi.domain.constants import (
    ARIMA_DEFAULT_N,
    ARIMA_MAX_FORECAST_STEPS,
    ARIMA_MIN_HISTORY_ROWS,
)
from chatbi.domain.db import build_mysql_engine


def validate_ts_code(ts_code: str) -> tuple[bool, str]:
    code = (ts_code or "").strip()
    if not code:
        return False, "ts_code 不能为空。"
    if len(code) > 16:
        return False, "ts_code 长度超出允许范围。"
    if not re.fullmatch(r"\d{6}\.[A-Z]{2}", code):
        return False, "ts_code 格式应为类似 600519.SH、000776.SZ（6位数字 + 点 + 2位大写字母后缀）。"
    return True, ""


def run_arima_stock(workspace: Path, ts_code: str, n: int | str | None = None) -> str:
    ok, err = validate_ts_code(str(ts_code))
    if not ok:
        return err

    if n is None:
        n_steps = ARIMA_DEFAULT_N
    else:
        try:
            n_steps = int(n)
        except (TypeError, ValueError):
            return f"参数 n 必须是整数，当前值：{n!r}。"
    if n_steps < 1:
        return "参数 n 至少为 1。"
    if n_steps > ARIMA_MAX_FORECAST_STEPS:
        return f"参数 n 不能超过 {ARIMA_MAX_FORECAST_STEPS}。"

    history_sql = text(
        """
            SELECT trade_date, close
            FROM stock_history_prices
            WHERE ts_code = :ts_code
              AND trade_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)
              AND trade_date <= CURDATE()
            ORDER BY trade_date ASC
            """
    )

    try:
        engine = build_mysql_engine()
        df = pd.read_sql(history_sql, engine, params={"ts_code": ts_code})
    except Exception as exc:
        return f"从 MySQL 读取历史行情失败：{exc}"

    if df.empty:
        return f"数据库中未找到股票 {ts_code} 在近一年（截至今天）内的行情记录。"

    df = df.dropna(subset=["close"])
    if len(df) < ARIMA_MIN_HISTORY_ROWS:
        return (
            f"有效收盘价样本仅 {len(df)} 条，低于 ARIMA 建模建议下限 {ARIMA_MIN_HISTORY_ROWS} 条，"
            "无法可靠拟合 ARIMA(5,1,5)。请换更长区间数据或确认该股票是否已入库。"
        )

    df["trade_date"] = pd.to_datetime(df["trade_date"])
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df = df.dropna(subset=["close"])
    if len(df) < ARIMA_MIN_HISTORY_ROWS:
        return f"收盘价转为数值后有效样本不足 {ARIMA_MIN_HISTORY_ROWS} 条，无法建模。"

    close_series = df["close"].astype(float).reset_index(drop=True)

    try:
        model = ARIMA(close_series, order=(5, 1, 5))
        fitted = model.fit()
        forecast_values = fitted.forecast(steps=n_steps)
    except Exception as exc:
        return (
            "ARIMA(5,1,5) 拟合或预测失败（可能为样本不足、收敛问题或数据异常）。"
            f"错误信息：{exc}"
        )

    fv = np.asarray(forecast_values, dtype=float).ravel()

    last_trade = df["trade_date"].iloc[-1]
    approx_dates: list[pd.Timestamp] = []
    cursor = pd.Timestamp(last_trade)
    for _ in range(n_steps):
        nxt = pd.Timestamp(cursor + BDay(1))
        if pd.isna(nxt):
            break
        approx_dates.append(nxt)
        cursor = nxt

    out_df = pd.DataFrame(
        {
            "step": np.arange(1, n_steps + 1),
            "approx_next_trade_date": [d.date().isoformat() for d in approx_dates],
            "forecast_close": fv,
        }
    )

    start_d = df["trade_date"].iloc[0].date().isoformat()
    end_d = df["trade_date"].iloc[-1].date().isoformat()
    summary = (
        f"**ARIMA(5,1,5) 收盘价预测（统计外推，不构成投资建议）**\n\n"
        f"- 股票代码：`{ts_code}`\n"
        f"- 训练数据：`trade_date` 自 {start_d} 至 {end_d}，共 **{len(df)}** 个交易日\n"
        f"- 预测步数：**{n_steps}**（每个 step 对应一个交易日步长的向前预测）\n"
        f"- 列 `approx_next_trade_date` 为由最后交易日按 **工作日（BDay）** 递推的近似日期，"
        f"**未**剔除 A 股节假日，仅便于阅读。\n\n"
    )
    table_md = out_df.to_markdown(index=False) or ""

    safe_ts = str(ts_code).replace(".", "_")
    image_name = f"arima_forecast_{safe_ts}_{int(time.time() * 1000)}.png"
    image_abs_path = str(image_dir(workspace) / image_name)
    generate_arima_forecast_chart(df, approx_dates, fv, str(ts_code), image_abs_path)
    image_md_path = os.path.join("image_show", image_name).replace("\\", "/")
    image_markdown = f"\n\n![ARIMA 历史与预测收盘价]({image_md_path})"

    return summary + table_md + image_markdown
