# -*- coding: utf-8 -*-
"""智能体应用层。"""

from chatbi.agent.factory import build_bot, default_hooks
from chatbi.agent.runner import run_agent_streaming
from chatbi.paths import WORKSPACE

__all__ = ["WORKSPACE", "build_bot", "default_hooks", "run_agent_streaming"]
