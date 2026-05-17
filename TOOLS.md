# 股票助手工具速查

工具参数以 function calling 提供的 schema 为准；下表为业务约定摘要。细则见 `skills/` 下各 `SKILL.md`。

| 工具 | 只读 | 何时使用 |
|------|------|----------|
| `exc_sql_stock` | 是 | 库内行情查询、统计、排名、走势；用户明确要求查价/涨跌幅/成交量等 |
| `arima_stock` | 是 | 用户明确要求 ARIMA 或「预测未来 n 个交易日收盘价」 |
| `boll_detection` | 是 | 布林带、20 日 2σ、超买/超卖日期 |
| `sync_stock_history` | 否 | 用户明确要求把库同步到最新、从 Tushare 拉日线；**不是** SQL 工具 |
| `tavily_mcp_search` | 是 | 库外公开信息：新闻、政策、公告报道等 |
| `tavily_mcp_extract` | 是 | 对已知 URL 抽取正文/摘要 |

## 输出约定

- `exc_sql_stock`：多行时 Markdown 表可能只展示末尾若干行，完整序列在返回的图片中；行数少时常展示全表。
- `arima_stock` / `boll_detection`：含预测或检测图；须原样输出表格与图片 markdown。
- 未配置 `TAVILY_API_KEY` / `TUSHARE_TOKEN` 时，据实转述工具返回，勿编造成功。

## 环境变量（可选能力）

| 变量 | 关联工具 |
|------|----------|
| `TUSHARE_TOKEN` | `sync_stock_history` |
| `TAVILY_API_KEY`（或 `TAVILY_MCP_API_KEY`） | `tavily_mcp_*` |
| `STOCK_SYNC_ALLOW_FULL=true` | 全量 `mode=full` 同步 |
