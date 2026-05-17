---
name: stock-sync-tushare
description: 使用 sync_stock_history 从 Tushare 增量或全量同步日线到 MySQL。用户明确要求更新数据库、同步 Tushare、拉取最近日线到库时使用。
metadata: {"nanobot":{"requires":{"env":["TUSHARE_TOKEN"]}}}
---

# Tushare 行情同步

## 何时调用

用户**明确**要「把数据库/行情更新到最新、同步 Tushare、拉取最近日线到库里」时，使用 `sync_stock_history`。

**禁止**用 `exc_sql_stock` 尝试 INSERT/UPDATE 写库（只读工具无法也禁止写）。

## 模式

- 默认 `mode=incremental`（增量合并）
- 仅在用户**明确要求**全量重建，且可说明将清空表时，才使用 `mode=full`
- 全量清表重导需服务端已设置 `STOCK_SYNC_ALLOW_FULL=true`

## 失败处理

若未配置 `TUSHARE_TOKEN` 或 Tushare 返回积分/频控错误，据实转述工具返回，**不要编造成功**。
