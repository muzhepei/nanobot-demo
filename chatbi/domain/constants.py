# -*- coding: utf-8 -*-
"""领域常量与 matplotlib 全局配置。"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # 无 GUI 后端，适合 CLI/服务端
import matplotlib.pyplot as plt

# Matplotlib 中文与负号
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False

SQL_MAX_RETRIES = 2
ARIMA_MIN_HISTORY_ROWS = 50
ARIMA_MAX_FORECAST_STEPS = 60
ARIMA_DEFAULT_N = 5
ARIMA_CHART_MAX_HISTORY_BARS = 252

BOLL_WINDOW = 20
BOLL_K = 2.0
BOLL_FETCH_LOOKBACK_DAYS = 90

EXC_SQL_MARKDOWN_MAX_ROWS_DEFAULT = 10
EXC_SQL_MARKDOWN_SHOW_ALL_MAX_TOTAL_DEFAULT = 63
