---
name: stock-sql-core
description: 股票库只读 SQL、表结构、日期区间与多轮对话语义。用户查价、涨跌幅、成交量、排名、近一月走势、两票对比、完整明细、区间统计时使用。
always: true
---

# 股票 SQL 核心

## 可查询表结构（MySQL）

```sql
CREATE TABLE stock_history_prices (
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
  UNIQUE KEY uk_ts_code_trade_date (ts_code, trade_date)
);
```

## 调用与只读

1. 用户明确要求查股票数据（价格、涨跌幅、成交量、区间统计、排名等）时，才调用 `exc_sql_stock`。
2. SQL **只允许只读**，不允许写操作或 DDL。
3. **只允许**查询 `stock_history_prices` 这一张表。
4. 若工具返回「查询执行失败（可重试）」或结果明显异常，自动改写 SQL 并最多重试 2 次。

## 两票对比 SQL 模板

对比两只股票在某段时间的涨跌幅时，优先按日期聚合的条件聚合，保证一行一个 `trade_date`、不同股票分不同列：

```sql
SELECT
    trade_date,
    MAX(CASE WHEN ts_code='000776.SZ' THEN pct_chg END) AS guangfa_pct,
    MAX(CASE WHEN ts_code='000858.SZ' THEN pct_chg END) AS wuliangye_pct
FROM stock_history_prices
WHERE ts_code IN ('000776.SZ','000858.SZ')
  AND trade_date BETWEEN '2025-01-01' AND '2025-12-31'
GROUP BY trade_date
ORDER BY trade_date;
```

## 自然语言日期区间

按「近一月 / 最近一个月 / 近 30 天」等查走势、收盘价序列时：

- 用 `trade_date` **区间过滤**，例如：`trade_date >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH) AND trade_date <= CURDATE()`，并 `ORDER BY trade_date`。
- **不要用** `LIMIT 10`（或其它小 `LIMIT`）截断日期序列。
- 若用户明确要**自然月（本月月初至今）**：`trade_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND trade_date <= CURDATE()`；与「自今天起向前滚动一个月」含义不同，按需选用并可在回复中简要说明。
- **仅在**用户明确要「前 N 条 / 前 N 名 / 只要最近几条」时，才在 SQL 中使用 `LIMIT`。

## 多轮对话：「完整数据 / 全部数据 / 明细」

- 用户未给出**新的日期范围或股票**时，「完整」= **沿用上一轮**同一只股票 + 同一时间窗口下的逐日明细，把同一 SQL 区间结果列全；若上一轮有图表，本轮也需给出对应图表。
- **不要**把「完整」理解成 demo 的「2020 年至今全长」。
- 仅当用户**明确改口**（如「从开始上市到现在」「近五年」「从今年年初」）时，才扩大 `WHERE` 中的 `trade_date` 区间。
- 若 Markdown 表格因行数上限只展示末尾若干行但走势图已含全区间，说明：**查询区间未变**；完整序列以图为准。

## Demo 数据范围

快速部署版 demo 可能仅含部分股票（如广发证券、五粮液、贵州茅台、中芯国际等）2020 年至今数据，以库中实际数据为准。此句仅说明**库里可能有哪些历史**，**不是**用户说「完整数据」时的默认查询区间。
