#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ChatBI 股票助手 — CLI 薄入口。

示例:
  python agent.py "检测 600519.SH 近一年布林带超买超卖"
  python gradio_app.py
"""

from __future__ import annotations

import asyncio
import os
import sys

if sys.platform == "win32":
    os.environ.setdefault("PYTHONUTF8", "1")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from chatbi.bootstrap import ensure_nanobot

ensure_nanobot()

from chatbi.agent import WORKSPACE, build_bot, default_hooks, run_agent_streaming  # noqa: E402
from chatbi.agent.runner import main  # noqa: E402

__all__ = ["WORKSPACE", "build_bot", "default_hooks", "run_agent_streaming"]

if __name__ == "__main__":
    asyncio.run(main())
