# -*- coding: utf-8 -*-
"""matplotlib 出图与 image_show 目录。"""

from __future__ import annotations

from pathlib import Path
from typing import cast

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import chatbi.domain.constants  # noqa: F401 — 触发 Agg 与中文字体
from chatbi.domain.constants import ARIMA_CHART_MAX_HISTORY_BARS, BOLL_K, BOLL_WINDOW


def _normalize_date_like_column(df: pd.DataFrame, col_name: str) -> pd.Series:
    try:
        converted = pd.to_datetime(df[col_name], errors="coerce")
        if converted.notna().sum() >= max(1, len(df) // 2):
            return converted
    except Exception:
        pass
    return cast(pd.Series, df[col_name])


def image_dir(workspace: Path) -> Path:
    d = workspace / "image_show"
    d.mkdir(parents=True, exist_ok=True)
    return d


def generate_chart_png(df_sql: pd.DataFrame, save_path: str) -> None:
    if df_sql.empty:
        plt.figure(figsize=(8, 4))
        plt.title("查询结果为空")
        plt.text(0.5, 0.5, "当前查询没有返回数据", ha="center", va="center")
        plt.axis("off")
        plt.tight_layout()
        plt.savefig(save_path)
        plt.close()
        return

    columns = list(df_sql.columns)
    if len(columns) < 2:
        plt.figure(figsize=(8, 4))
        plt.title("结果列不足，无法绘制趋势图")
        plt.text(0.5, 0.5, "请至少返回 1 个维度列 + 1 个数值列", ha="center", va="center")
        plt.axis("off")
        plt.tight_layout()
        plt.savefig(save_path)
        plt.close()
        return

    x_col = columns[0]
    numeric_cols = df_sql.select_dtypes(include=["number"]).columns.tolist()
    numeric_cols = [c for c in numeric_cols if c != x_col]

    if not numeric_cols:
        plt.figure(figsize=(8, 4))
        plt.title("未识别到数值列")
        plt.text(0.5, 0.5, "请在 SQL 中返回至少一个数值指标列", ha="center", va="center")
        plt.axis("off")
        plt.tight_layout()
        plt.savefig(save_path)
        plt.close()
        return

    x_values = _normalize_date_like_column(df_sql, x_col)
    is_datetime_axis = pd.api.types.is_datetime64_any_dtype(x_values)

    plt.figure(figsize=(12, 6))
    if is_datetime_axis:
        for col in numeric_cols:
            plt.plot(x_values, df_sql[col], marker="o", linewidth=1.8, label=str(col))
        plt.title("股票指标趋势图")
    else:
        bar_width = 0.8 / max(1, len(numeric_cols))
        x_positions = np.arange(len(df_sql))
        for idx, col in enumerate(numeric_cols):
            shift = (idx - (len(numeric_cols) - 1) / 2) * bar_width
            plt.bar(x_positions + shift, df_sql[col], width=bar_width, label=str(col))
        plt.xticks(x_positions, [str(v) for v in x_values], rotation=45)
        plt.title("股票指标对比图")

    plt.xlabel(str(x_col))
    plt.ylabel("数值")
    plt.legend()
    plt.tight_layout()
    plt.savefig(save_path)
    plt.close()


def generate_arima_forecast_chart(
    df_history: pd.DataFrame,
    forecast_dates: list[pd.Timestamp],
    forecast_values: np.ndarray,
    ts_code: str,
    save_path: str,
    max_history_bars: int = ARIMA_CHART_MAX_HISTORY_BARS,
) -> None:
    from matplotlib.dates import date2num

    hist = df_history[["trade_date", "close"]].copy()
    hist["trade_date"] = pd.to_datetime(hist["trade_date"])
    hist["close"] = pd.to_numeric(hist["close"], errors="coerce")
    hist = cast(pd.DataFrame, hist).dropna(subset=["trade_date", "close"])
    if len(hist) > max_history_bars:
        hist = hist.iloc[-max_history_bars:].reset_index(drop=True)

    fv = np.asarray(forecast_values, dtype=float).ravel()
    fdates_idx = pd.DatetimeIndex([pd.Timestamp(d) for d in forecast_dates])

    plt.figure(figsize=(12, 6))
    plt.plot(
        hist["trade_date"],
        hist["close"],
        color="#1f77b4",
        linewidth=1.8,
        marker="o",
        markersize=3,
        label="历史收盘价",
    )
    last_d = pd.Timestamp(hist["trade_date"].iloc[-1])
    if pd.isna(last_d):
        raise ValueError("最后一条 trade_date 无法解析为有效时间戳，无法绘图。")
    last_c = float(hist["close"].iloc[-1])
    if len(fdates_idx) > 0:
        x_bridge = pd.DatetimeIndex([last_d, fdates_idx[0]])
        y_bridge = np.array([last_c, float(fv[0])], dtype=float)
        plt.plot(
            x_bridge,
            y_bridge,
            color="#ff7f0e",
            linestyle="--",
            linewidth=1.5,
            alpha=0.85,
        )
        plt.plot(
            fdates_idx,
            fv,
            color="#ff7f0e",
            linestyle="--",
            linewidth=2.0,
            marker="s",
            markersize=4,
            label=f"ARIMA 预测（未来 {len(fdates_idx)} 个交易日）",
        )

    plt.axvline(
        x=date2num(last_d.to_pydatetime()),
        color="gray",
        linestyle=":",
        linewidth=1,
        alpha=0.7,
        label="最后历史交易日",
    )
    plt.title(f"{ts_code} 收盘价：历史与 ARIMA 预测")
    plt.xlabel("日期")
    plt.ylabel("收盘价")
    plt.legend(loc="best")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(save_path, dpi=120)
    plt.close()


def generate_boll_chart(df_plot: pd.DataFrame, ts_code: str, save_path: str) -> None:
    plot_df = df_plot.copy()
    plot_df["trade_date"] = pd.to_datetime(plot_df["trade_date"])
    for col_name in ("close", "bb_mid", "bb_upper", "bb_lower"):
        plot_df[col_name] = pd.to_numeric(plot_df[col_name], errors="coerce")
    plot_df = cast(
        pd.DataFrame,
        plot_df.dropna(subset=["trade_date", "close", "bb_mid", "bb_upper", "bb_lower"]),
    )
    if plot_df.empty:
        plt.figure(figsize=(8, 4))
        plt.title("布林带图表")
        plt.text(0.5, 0.5, "有效数据不足，无法绘制布林带图", ha="center", va="center")
        plt.axis("off")
        plt.tight_layout()
        plt.savefig(save_path, dpi=120)
        plt.close()
        return

    plt.figure(figsize=(12, 6))
    plt.plot(plot_df["trade_date"], plot_df["close"], label="收盘价", linewidth=1.6, color="#1f77b4")
    plt.plot(
        plot_df["trade_date"],
        plot_df["bb_mid"],
        label=f"布林中轨（{BOLL_WINDOW} 日 SMA）",
        linewidth=1.2,
        color="#9467bd",
        alpha=0.95,
    )
    plt.plot(
        plot_df["trade_date"],
        plot_df["bb_upper"],
        label=f"上轨（+{int(BOLL_K)}σ）",
        linestyle="--",
        linewidth=1.1,
        color="#d62728",
        alpha=0.85,
    )
    plt.plot(
        plot_df["trade_date"],
        plot_df["bb_lower"],
        label=f"下轨（-{int(BOLL_K)}σ）",
        linestyle="--",
        linewidth=1.1,
        color="#2ca02c",
        alpha=0.85,
    )

    if "signal" in plot_df.columns:
        ob_df = plot_df[plot_df["signal"] == "超买"]
        os_df = plot_df[plot_df["signal"] == "超卖"]
        if not ob_df.empty:
            plt.scatter(
                ob_df["trade_date"],
                ob_df["close"],
                color="#d62728",
                s=42,
                zorder=5,
                marker="^",
                label="超买（收盘≥上轨）",
            )
        if not os_df.empty:
            plt.scatter(
                os_df["trade_date"],
                os_df["close"],
                color="#2ca02c",
                s=42,
                zorder=5,
                marker="v",
                label="超卖（收盘≤下轨）",
            )

    plt.title(f"{ts_code} 布林带（{BOLL_WINDOW} 日周期，{int(BOLL_K)}σ）")
    plt.xlabel("日期")
    plt.ylabel("价格")
    plt.legend(loc="best", fontsize=9)
    plt.grid(True, alpha=0.3)
    plt.gcf().autofmt_xdate()
    plt.tight_layout()
    plt.savefig(save_path, dpi=120)
    plt.close()
