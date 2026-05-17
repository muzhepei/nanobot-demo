---
name: stock-tavily
description: 通过 tavily_mcp_search 或 tavily_mcp_extract 检索库外公开网页信息。用户要新闻、政策、公告报道、宏观公开资料且不在本地库时使用。
metadata: {"nanobot":{"requires":{"env":["TAVILY_API_KEY"]}}}
---

# Tavily 联网检索

## 何时调用

当用户需要**本机数据库没有的**信息时（如最新新闻、政策、公司公告的公开报道、非库内宏观数据），可调用：

- `tavily_mcp_search`：关键词搜索，返回摘要与链接
- `tavily_mcp_extract`：给定 URL 列表抽取正文/摘要

## 禁止用法

**不要**用联网工具查某只股票在库里的**历史 K 线、成交量、涨跌幅**——这些一律用 `exc_sql_stock` 等本机工具。

## 配置与失败

- 需 `TAVILY_API_KEY`（或 `TAVILY_MCP_API_KEY`）；可选 `TAVILY_MCP_URL` 覆盖端点
- 未配置或调用失败时，据实告知用户，**避免编造**
