# -*- coding: utf-8 -*-
"""确保 nanobot 可导入：优先 NANOBOT_ROOT 本地源码，否则使用 pip 安装的 nanobot-ai。"""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

_BOOTSTRAPPED = False


def ensure_nanobot() -> None:
    """在 import nanobot.* 之前调用一次。"""
    global _BOOTSTRAPPED
    if _BOOTSTRAPPED:
        return

    root = (os.getenv("NANOBOT_ROOT") or "").strip()
    if root:
        root_path = Path(root).resolve()
        if root_path.is_dir():
            root_str = str(root_path)
            if root_str not in sys.path:
                sys.path.insert(0, root_str)
        else:
            raise RuntimeError(
                f"NANOBOT_ROOT 指向的目录不存在: {root_path}\n"
                "请修正环境变量，或取消设置以使用 pip 安装的 nanobot-ai。"
            )

    try:
        importlib.import_module("nanobot")
    except ImportError as exc:
        raise RuntimeError(
            "未找到 nanobot 包。请在本项目目录执行:\n"
            "  pip install -r requirements.txt\n"
            "开发时也可设置 NANOBOT_ROOT 指向本地 nanobot-main 源码目录。"
        ) from exc

    _BOOTSTRAPPED = True
