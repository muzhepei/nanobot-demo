# -*- coding: utf-8 -*-
"""仓库根路径（含 config.json、skills/、image_show/）。"""

from __future__ import annotations

from pathlib import Path

# chatbi/ 的上一级 = 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = PROJECT_ROOT
