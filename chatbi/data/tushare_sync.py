# -*- coding: utf-8 -*-
"""
从 Tushare 拉取日线并写入本机 MySQL 表 `stock_history_prices`。

- 需环境变量 `TUSHARE_TOKEN`。
- 连接与领域层 `chatbi.domain.db` 一致：`MYSQL_*` 环境变量。
- 全量覆盖（`full` + 清空表）需同时设置 `STOCK_SYNC_ALLOW_FULL=true`。
"""

from __future__ import annotations

import os
import time
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
import pymysql
import tushare as ts

from chatbi.domain.db import mysql_pymysql_config

_DEFAULT_START = "20200101"
_TABLE = "stock_history_prices"


def get_tushare_token() -> str:
    return (os.getenv("TUSHARE_TOKEN") or "").strip()


def allow_full_mode() -> bool:
    v = (os.getenv("STOCK_SYNC_ALLOW_FULL") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def default_start_date_ymd() -> str:
    raw = (os.getenv("STOCK_SYNC_DEFAULT_START") or _DEFAULT_START).strip()
    if len(raw) == 8 and raw.isdigit():
        return raw
    if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
        return raw.replace("-", "")
    return _DEFAULT_START


def build_default_stock_mapping() -> dict[str, str]:
    return {
        "贵州茅台": "600519.SH",
        "五粮液": "000858.SZ",
        "广发证券": "000776.SZ",
        "中芯国际": "688981.SH",
    }


def _display_name_for_ts_code(ts_code: str, name_map: dict[str, str]) -> str:
    rev = {v: k for k, v in name_map.items()}
    if ts_code in rev:
        return rev[ts_code]
    return ts_code[:32] if len(ts_code) > 32 else ts_code


def _normalize_ts_code(raw: str) -> str:
    c = (raw or "").strip()
    if not c:
        return ""
    if "." in c:
        left, right = c.rsplit(".", 1)
        return f"{left.strip()}.{right.strip().upper()}"
    return c.upper()


def resolve_targets(ts_codes: list[str] | None) -> list[tuple[str, str]]:
    m = build_default_stock_mapping()
    if not ts_codes:
        return [(name, code) for name, code in m.items()]

    out: list[tuple[str, str]] = []
    for raw in ts_codes:
        c = _normalize_ts_code(raw)
        if not c:
            continue
        out.append((_display_name_for_ts_code(c, m), c))
    return out


def _to_yyyymmdd(s: str | None) -> str:
    if not s or not (t := (s or "").strip()):
        return date.today().strftime("%Y%m%d")
    t = t.replace("-", "")
    if len(t) == 8 and t.isdigit():
        return t
    raise ValueError(f"end_date 格式无效: {s}，请使用 YYYYMMDD 或 YYYY-MM-DD。")


def fetch_one_stock_history(
    pro: Any,
    stock_name: str,
    ts_code: str,
    start_date: str,
    end_date: str,
) -> pd.DataFrame:
    df = pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
    if df is None or df.empty:
        return pd.DataFrame(
            columns=[
                "stock_name",
                "ts_code",
                "trade_date",
                "open",
                "high",
                "low",
                "close",
                "pre_close",
                "change",
                "pct_chg",
                "vol",
                "amount",
            ]
        )
    df = df.copy()
    df["stock_name"] = stock_name
    keep_cols: list[str] = [
        "stock_name",
        "ts_code",
        "trade_date",
        "open",
        "high",
        "low",
        "close",
        "pre_close",
        "change",
        "pct_chg",
        "vol",
        "amount",
    ]
    return df[keep_cols]


def _build_sorted_merged(frames: list[pd.DataFrame]) -> pd.DataFrame:
    if not frames:
        return pd.DataFrame()
    merged = pd.concat(frames, ignore_index=True)
    if merged.empty:
        return merged
    merged = merged.copy()
    merged["trade_date"] = pd.to_datetime(merged["trade_date"], format="%Y%m%d")
    merged = merged.sort_values(by=["trade_date", "ts_code"], ascending=[True, True])
    merged["trade_date"] = merged["trade_date"].dt.strftime("%Y-%m-%d")
    return merged.reset_index(drop=True)


def get_incremental_start_date(
    cursor: Any,
    ts_code: str,
    default_ymd: str,
) -> str:
    cursor.execute(
        f"SELECT MAX(trade_date) FROM {_TABLE} WHERE ts_code = %s",
        (ts_code,),
    )
    row = cursor.fetchone()
    max_date = row[0] if row else None
    if max_date is None:
        return default_ymd
    if isinstance(max_date, datetime):
        d = max_date.date()
    elif isinstance(max_date, date):
        d = max_date
    else:
        s = str(max_date)
        d = datetime.strptime(s[:10], "%Y-%m-%d").date()
    return (d + timedelta(days=1)).strftime("%Y%m%d")


def _create_db_and_table(cursor: Any) -> None:
    cfg = mysql_pymysql_config()
    db = cfg["database"]
    cursor.execute(
        f"""
        CREATE DATABASE IF NOT EXISTS {db}
        DEFAULT CHARACTER SET utf8mb4
        COLLATE utf8mb4_unicode_ci
        """
    )
    cursor.execute(f"USE {db}")
    cursor.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {_TABLE} (
          id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
          stock_name VARCHAR(32) NOT NULL,
          ts_code VARCHAR(16) NOT NULL,
          trade_date DATE NOT NULL,
          open DECIMAL(18,4) NULL,
          high DECIMAL(18,4) NULL,
          low DECIMAL(18,4) NULL,
          close DECIMAL(18,4) NULL,
          pre_close DECIMAL(18,4) NULL,
          change_amount DECIMAL(18,4) NULL,
          pct_chg DECIMAL(10,4) NULL,
          vol DECIMAL(20,4) NULL,
          amount DECIMAL(20,4) NULL,
          created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
          PRIMARY KEY (id),
          UNIQUE KEY uk_ts_code_trade_date (ts_code, trade_date),
          KEY idx_trade_date (trade_date),
          KEY idx_stock_name (stock_name)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """
    )


def _save_dataframe(df: pd.DataFrame, write_mode: str) -> int:
    cfg = mysql_pymysql_config()
    conn = pymysql.connect(
        host=cfg["host"],
        port=cfg["port"],
        user=cfg["user"],
        password=cfg["password"],
        database=cfg["database"],
        charset="utf8mb4",
        autocommit=False,
    )
    inserted = 0
    try:
        with conn.cursor() as cursor:
            if df.empty:
                conn.commit()
                return 0
            rows: list[tuple[Any, ...]] = list(
                df[
                    [
                        "stock_name",
                        "ts_code",
                        "trade_date",
                        "open",
                        "high",
                        "low",
                        "close",
                        "pre_close",
                        "change",
                        "pct_chg",
                        "vol",
                        "amount",
                    ]
                ].itertuples(index=False, name=None)
            )
            prefix = "INSERT INTO" if write_mode == "full" else "INSERT IGNORE INTO"
            sql = f"""
                {prefix} {_TABLE} (
                    stock_name, ts_code, trade_date, open, high, low, close,
                    pre_close, change_amount, pct_chg, vol, amount
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
            """
            cursor.executemany(sql, rows)
            inserted = cursor.rowcount
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return int(inserted) if inserted is not None else 0


def run_sync(
    mode: str,
    ts_codes: list[str] | None,
    end_date: str | None = None,
) -> str:
    lines: list[str] = ["# 行情同步结果", ""]
    t0 = time.perf_counter()

    token = get_tushare_token()
    if not token:
        lines.append("**错误**：未设置 `TUSHARE_TOKEN`，无法调用 Tushare。请在环境变量中配置后重试。")
        return "\n".join(lines)

    mode = (mode or "incremental").strip().lower()
    if mode not in ("incremental", "full"):
        lines.append(f"**错误**：`mode` 仅支持 `incremental` 或 `full`，收到: {mode}")
        return "\n".join(lines)

    if mode == "full" and not allow_full_mode():
        lines.append(
            "**已拒绝全量模式**：`full` 会清空表 `stock_history_prices` 后重写。"
            "若确认需要，请设置环境变量 `STOCK_SYNC_ALLOW_FULL=true` 后重试；平时请使用 `incremental`。"
        )
        return "\n".join(lines)

    try:
        end_ymd = _to_yyyymmdd(end_date)
    except ValueError as e:
        return "\n".join([*lines, f"**错误**：{e}"])

    targets = resolve_targets(ts_codes)
    if not targets:
        lines.append(
            "**错误**：没有有效的 `ts_codes`，请传标准代码如 `600519.SH`；或留空以同步默认 4 只股票。"
        )
        return "\n".join(lines)

    default_start = default_start_date_ymd()
    lines.append(f"- **模式**: `{mode}`")
    lines.append(f"- **结束日期**（Tushare）: `{end_ymd}`")
    lines.append(f"- **股票**（{len(targets)} 只）: " + "、".join(f"{n}（{c}）" for n, c in targets))
    lines.append("")

    ts.set_token(token)
    pro = ts.pro_api()
    frames: list[pd.DataFrame] = []
    per_stock_lines: list[str] = []
    err_any: str | None = None

    cfg = mysql_pymysql_config()
    conn0 = pymysql.connect(
        host=cfg["host"],
        port=cfg["port"],
        user=cfg["user"],
        password=cfg["password"],
        charset="utf8mb4",
        autocommit=True,
    )
    try:
        with conn0.cursor() as c:
            _create_db_and_table(c)
    except Exception as e:  # noqa: BLE001
        return "\n".join([*lines, f"**错误**：建库/建表失败: {e}"])
    finally:
        conn0.close()

    for stock_name, code in targets:
        try:
            if mode == "full":
                start_ymd = default_start
            else:
                conn = pymysql.connect(
                    host=cfg["host"],
                    port=cfg["port"],
                    user=cfg["user"],
                    password=cfg["password"],
                    database=cfg["database"],
                    charset="utf8mb4",
                )
                try:
                    with conn.cursor() as cur:
                        start_ymd = get_incremental_start_date(cur, code, default_start)
                finally:
                    conn.close()
            e_date = datetime.strptime(end_ymd, "%Y%m%d").date()
            s_date = datetime.strptime(start_ymd, "%Y%m%d").date()
            if s_date > e_date:
                per_stock_lines.append(
                    f"- **{stock_name}**（`{code}`）: 库内已是最新，无需拉取（起点 {start_ymd} > 结束 {end_ymd}）。"
                )
                continue
            one = fetch_one_stock_history(pro, stock_name, code, start_ymd, end_ymd)
            n_fetch = len(one)
            frames.append(one)
            per_stock_lines.append(
                f"- **{stock_name}**（`{code}`）: 拉取 **{n_fetch}** 条（`{start_ymd}` ~ `{end_ymd}`）"
            )
        except Exception as e:  # noqa: BLE001
            err_any = f"{e}"
            per_stock_lines.append(
                f"- **{stock_name}**（`{code}`）: 拉取失败 — `{type(e).__name__}: {e}`"
            )

    lines.append("## 每只股票")
    lines.extend(per_stock_lines)
    lines.append("")

    if err_any and not frames:
        lines.append(f"**错误**：全部拉取失败: {err_any}")
        return "\n".join(lines)

    merged = _build_sorted_merged(frames)
    if merged.empty and mode == "incremental":
        lines.append("**结果**：无新数据可写入。")
        lines.append(f"**耗时**: {time.perf_counter() - t0:.1f} 秒")
        return "\n".join(lines)

    if merged.empty and mode == "full":
        lines.append("**结果**：全量拉取数据为空，**未执行** `TRUNCATE`（避免误清空表）。")
        lines.append(f"**耗时**: {time.perf_counter() - t0:.1f} 秒")
        return "\n".join(lines)

    try:
        if mode == "full":
            conn2 = pymysql.connect(
                host=cfg["host"],
                port=cfg["port"],
                user=cfg["user"],
                password=cfg["password"],
                database=cfg["database"],
                charset="utf8mb4",
                autocommit=False,
            )
            try:
                with conn2.cursor() as cur:
                    cur.execute(f"TRUNCATE TABLE {_TABLE}")
                conn2.commit()
            finally:
                conn2.close()
        n_ins = _save_dataframe(merged, write_mode=mode)
        lines.append("## 写入 MySQL")
        lines.append(
            f"- 合并后共 **{len(merged)}** 行，执行写入（`{'INSERT' if mode == 'full' else 'INSERT IGNORE'}`），"
            f"**影响行数约** {n_ins}（以驱动/服务端为准）。"
        )
    except Exception as e:  # noqa: BLE001
        lines.append(f"**写入失败**: `{type(e).__name__}: {e}`")

    lines.append("")
    lines.append(f"**耗时**: {time.perf_counter() - t0:.1f} 秒")
    if mode == "full":
        lines.append("*提示：全量已清空后重写；请谨慎使用。*")
    return "\n".join(lines)
