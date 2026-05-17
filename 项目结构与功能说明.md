# ChatBI 股票助手 — 项目结构与功能说明

基于 **nanobot** 的智能体应用：在本地 MySQL 历史行情表上做只读统计与出图，可选 ARIMA 预测、布林带检测、Tushare 增量同步，以及通过 **Tavily 远程 MCP** 做公开网页检索。业务规则见 `AGENTS.md`、`TOOLS.md` 与 `skills/` 目录。

---

## 一、项目定位

| 维度 | 说明 |
|------|------|
| 运行形态 | 命令行 `agent.py` / Web 界面 `gradio_app.py` |
| 智能体框架 | PyPI 包 `nanobot-ai`（`requirements.txt`）；可选 `NANOBOT_ROOT` 指向本地源码调试 |
| 大模型 | 阿里云 DashScope（`config.json` 中 `qwen-turbo`，密钥由环境变量覆盖） |
| 数据 | 表 `stock_history_prices`（MySQL）；写库仅通过 `sync_stock_history` / `chatbi/data/tushare_sync.py` |

---

## 二、目录与文件结构

```
chatbi-stock/
├── agent.py                 # CLI 薄入口
├── gradio_app.py            # Gradio Web 薄入口
├── config.json              # nanobot 配置
├── AGENTS.md / TOOLS.md
├── skills/                  # nanobot Skills
├── requirements.txt
│
└── chatbi/                  # 主 Python 包
    ├── paths.py             # PROJECT_ROOT / WORKSPACE（仓库根）
    ├── bootstrap.py         # ensure_nanobot()
    ├── agent/               # 应用层：build_bot、流式 runner、Hook
    ├── domain/              # 领域层：SQL、ARIMA、布林带、出图
    │   ├── constants.py
    │   ├── db.py
    │   ├── sql.py
    │   ├── charts.py
    │   ├── arima.py
    │   └── boll.py
    ├── data/                # Tushare → MySQL
    │   └── tushare_sync.py
    ├── integrations/        # Tavily MCP 客户端
    │   └── tavily_mcp.py
    ├── tools/               # nanobot Tool 适配
    │   ├── stock.py
    │   ├── sync.py
    │   └── tavily.py
    └── web/                 # Gradio UI
        ├── images.py
        └── app.py
```

### 运行时目录

| 路径 | 作用 |
|------|------|
| `image_show/` | 领域层写入的图表；回复 Markdown 引用 `image_show/xxx.png` |
| `sessions/*.jsonl` | 多轮会话持久化 |
| `.nanobot/tool-results/` | 工具输出缓存 |

---

## 三、分层职责

| 层 | 目录 | 职责 |
|----|------|------|
| 入口 | `agent.py` / `gradio_app.py` | 启动 CLI / Web |
| 展示 | `chatbi/web/` | Gradio、流式 UI、图表展示 |
| 应用 | `chatbi/agent/` | Nanobot 构建、Hook、流式 runner |
| 适配 | `chatbi/tools/` | Tool 类 → 领域/数据/集成 |
| 领域 | `chatbi/domain/` | SQL / ARIMA / 布林带 / matplotlib |
| 数据 | `chatbi/data/` | Tushare 同步写库 |
| 集成 | `chatbi/integrations/` | Tavily MCP HTTP 客户端 |

---

## 四、运行方式

- **安装**：`pip install -r requirements.txt`
- **CLI**：`python agent.py "问题"`
- **Web**：`python gradio_app.py`
- **Docker**：`docker compose up -d --build`（CMD 仍为 `python gradio_app.py`）

---

## 五、工具一览

| 工具名 | 只读 | 实现位置 |
|--------|------|----------|
| `exc_sql_stock` | 是 | `chatbi/tools/stock.py` → `domain/sql.py` |
| `arima_stock` | 是 | `chatbi/tools/stock.py` → `domain/arima.py` |
| `boll_detection` | 是 | `chatbi/tools/stock.py` → `domain/boll.py` |
| `sync_stock_history` | 否 | `chatbi/tools/sync.py` → `data/tushare_sync.py` |
| `tavily_mcp_search` | 是 | `chatbi/tools/tavily.py` |
| `tavily_mcp_extract` | 是 | `chatbi/tools/tavily.py` |

---

*文档随 `chatbi/` 分层结构更新；行为细节仍以各模块源码与 `skills/` 为准。*
