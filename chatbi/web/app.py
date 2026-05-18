#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ChatBI 股票助手 — Gradio Web 界面。
"""

from __future__ import annotations

import asyncio
import inspect
import os
import sys
import uuid
from typing import Any

if sys.platform == "win32":
    os.environ.setdefault("PYTHONUTF8", "1")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from chatbi.bootstrap import ensure_nanobot

ensure_nanobot()


def _ensure_localhost_bypasses_proxy() -> None:
    extra = ("127.0.0.1", "localhost", "::1")
    for key in ("NO_PROXY", "no_proxy"):
        cur = (os.environ.get(key) or "").strip()
        if not cur:
            os.environ[key] = ",".join(extra)
            continue
        parts = [p.strip() for p in cur.replace(";", ",").split(",") if p.strip()]
        for host in extra:
            if host not in parts:
                parts.append(host)
        os.environ[key] = ",".join(parts)


_ensure_localhost_bypasses_proxy()

import gradio as gr

from chatbi.agent import WORKSPACE, build_bot, default_hooks, run_agent_streaming
from chatbi.web.images import (
    CollectChartImagesHook,
    build_assistant_history_entries,
    merge_tool_images_into_reply,
    resolve_markdown_images,
)

WELCOME_TEXT = """你好，我是股票数据助手。

我可以陪你闲聊，也可以根据数据库里的历史行情做统计、画图；还可使用 ARIMA 对单只股票未来若干交易日的收盘价做统计预测，或使用布林带（20 日、2σ）检测近一年或指定区间内的超买、超卖交易日。若你已配置 TAVILY_API_KEY，我还可以通过 **Tavily 远程 MCP** 检索公开网页上的新闻、政策等（**股价、成交等仍以你本地库为准 为保证准确性 进行股票预测前请先更新数据**）。
由于是快速部署版 demo，目前示例数据可能仅覆盖部分股票（如广发证券、五粮液、贵州茅台、中芯国际等）2020 年至今的行情，具体以你本地库为准。

小提示：涉及股价、涨跌幅、成交量等查询时，我会通过安全校验后执行只读 SQL；请勿在对话中粘贴密码或敏感信息。"""

_LOADING_PLACEHOLDER = (
    "⌛ **正在处理…**\n\n"
    "正在连接模型或调用工具，请稍候。"
)
_TOOL_WAIT_PLACEHOLDER = (
    "⌛ **正在执行工具…**\n\n"
    "SQL / 绘图 / 检索等任务进行中，完成后会继续输出。"
)

_EXAMPLE_PROMPTS = [
    "查看贵州茅台近一月收盘价走势",
    "用 ARIMA 预测 贵州茅台 未来 5 个交易日收盘价",
    "检测 贵州茅台 近一年布林带超买超卖日期",
    "完美世界最近新闻",
    "更新贵州茅台数据到最新",
]

_APP_CSS = """
#chatbi-chatbot {
    width: 100% !important;
}
#chatbi-chatbot .message-wrap,
#chatbi-chatbot .bubble-wrap {
    max-width: min(92%, 48rem);
}
#chatbi-chatbot .message {
    line-height: 1.55;
}
#chatbi-send-col {
    align-self: stretch !important;
    min-width: 4.25rem !important;
    max-width: 5rem !important;
}
#chatbi-send-col > .wrap,
#chatbi-send-col > .form {
    height: 100%;
    display: flex;
    align-items: stretch;
}
#chatbi-send-btn {
    width: 100%;
    min-height: 100%;
    height: 100% !important;
    border-radius: 14px !important;
    font-weight: 600;
    padding: 0 0.75rem !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06);
}
#chatbi-input-row {
    gap: 0.5rem;
    align-items: stretch;
    margin-top: 0.35rem;
}
@media (max-width: 768px) {
    .gradio-container {
        padding: 0.5rem 0.65rem 1rem !important;
        max-width: 100% !important;
    }
    .gradio-container h1 {
        font-size: 1.25rem !important;
        line-height: 1.35 !important;
    }
    .gradio-container .prose p {
        font-size: 0.9rem;
    }
    #chatbi-chatbot {
        min-height: 58vh !important;
        height: 58vh !important;
    }
    #chatbi-chatbot .message-wrap,
    #chatbi-chatbot .bubble-wrap {
        max-width: 96%;
    }
    #chatbi-send-col {
        min-width: 3.5rem !important;
        max-width: 4.25rem !important;
    }
    #chatbi-send-btn {
        border-radius: 12px !important;
        font-size: 0.95rem;
    }
    .examples {
        overflow-x: auto;
        -webkit-overflow-scrolling: touch;
    }
}
@media (max-width: 480px) {
    #chatbi-chatbot {
        min-height: 54vh !important;
        height: 54vh !important;
    }
    #chatbi-input-row {
        flex-wrap: nowrap;
    }
    #chatbi-send-col {
        min-width: 3.25rem !important;
        max-width: 3.75rem !important;
    }
}
"""

# 发送后动态滚到对话最后一条消息（含流式更新期间）
_SCROLL_TO_LAST_MSG_JS = """
(_msg, _hist, _sk) => {
  const scrollToLast = () => {
    const root = document.getElementById("chatbi-chatbot");
    if (!root) return;
    const pane =
      root.querySelector('[data-testid="bot"]')?.closest('[class*="scroll"]') ||
      root.querySelector('[class*="scroll"]') ||
      root.querySelector(".viewport") ||
      root.querySelector(".bubble-wrap") ||
      root.querySelector(".wrapper");
    const candidates = root.querySelectorAll(
      ".message, [data-testid='user'], [data-testid='bot'], .turn, .bubble"
    );
    const last = candidates.length ? candidates[candidates.length - 1] : null;
    if (last) {
      last.scrollIntoView({ behavior: "smooth", block: "end" });
    }
    if (pane && pane.scrollHeight > pane.clientHeight) {
      pane.scrollTop = pane.scrollHeight;
    }
  };
  const armObserver = () => {
    if (window.__chatbiScrollObs) window.__chatbiScrollObs.disconnect();
    const root = document.getElementById("chatbi-chatbot");
    if (!root) return;
    let timer = null;
    window.__chatbiScrollObs = new MutationObserver(() => {
      clearTimeout(timer);
      timer = setTimeout(scrollToLast, 60);
    });
    window.__chatbiScrollObs.observe(root, {
      childList: true,
      subtree: true,
      characterData: true,
    });
    setTimeout(() => {
      if (window.__chatbiScrollObs) {
        window.__chatbiScrollObs.disconnect();
        window.__chatbiScrollObs = null;
      }
    }, 20000);
  };
  scrollToLast();
  [80, 200, 450, 900, 1600].forEach((ms) => setTimeout(scrollToLast, ms));
  armObserver();
  return [_msg, _hist, _sk];
}
"""


def _msg_hist_snapshot(parts: list[dict]) -> list[dict]:
    return [dict(p) for p in parts]


_bot = None


def _get_bot():
    global _bot
    if _bot is None:
        _bot = build_bot()
    return _bot


async def _chat_stream(message: str, history: list, session_key: str):
    message = (message or "").strip()
    if not message:
        yield history, "", session_key
        return

    hist: list[dict] = list(history) if history else []
    hist.append({"role": "user", "content": message})
    hist.append({"role": "assistant", "content": _LOADING_PLACEHOLDER})
    yield _msg_hist_snapshot(hist), "", session_key

    bot = _get_bot()
    queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()
    error_exc: list[BaseException] = []
    result_box: list[Any] = []
    chart_images: list[str] = []

    async def on_stream(delta: str) -> None:
        await queue.put(("delta", delta))

    async def on_stream_end(*, resuming: bool = False) -> None:
        await queue.put(("end", resuming))

    async def worker() -> None:
        try:
            res = await run_agent_streaming(
                bot,
                message,
                session_key=session_key,
                hooks=[*default_hooks(), CollectChartImagesHook(chart_images)],
                on_stream=on_stream,
                on_stream_end=on_stream_end,
            )
            result_box.append(res)
        except BaseException as e:
            error_exc.append(e)
        finally:
            await queue.put(("done", None))

    task = asyncio.create_task(worker())
    stream_text = ""
    try:
        while True:
            kind, payload = await queue.get()
            if kind == "delta":
                stream_text += str(payload)
                shown = resolve_markdown_images(stream_text, WORKSPACE)
                out = hist[:-1] + [{"role": "assistant", "content": shown}]
                yield _msg_hist_snapshot(out), "", session_key
            elif kind == "end":
                resuming = bool(payload)
                if not resuming:
                    continue
                if stream_text and not stream_text.endswith("\n\n"):
                    stream_text += "\n\n"
                if stream_text.strip():
                    shown = (
                        resolve_markdown_images(stream_text, WORKSPACE)
                        + "\n\n"
                        + _TOOL_WAIT_PLACEHOLDER
                    )
                else:
                    shown = _TOOL_WAIT_PLACEHOLDER
                out = hist[:-1] + [{"role": "assistant", "content": shown}]
                yield _msg_hist_snapshot(out), "", session_key
            elif kind == "done":
                break
    finally:
        await task

    if error_exc:
        err = error_exc[0]
        if isinstance(err, ValueError):
            reply = f"**配置错误**：{err}"
        else:
            reply = f"**处理出错**：{err}"
        out = hist[:-1] + [{"role": "assistant", "content": reply}]
        yield _msg_hist_snapshot(out), "", session_key
        return

    reply_raw = ""
    if result_box:
        reply_raw = (result_box[0].content or "").strip()
    reply_raw = merge_tool_images_into_reply(reply_raw, chart_images)
    reply_resolved = resolve_markdown_images(reply_raw, WORKSPACE)
    extra, _ = build_assistant_history_entries(reply_resolved, WORKSPACE)
    base = hist[:-1]
    if not extra:
        base.append({"role": "assistant", "content": reply_resolved or "（无正文）"})
        yield _msg_hist_snapshot(base), "", session_key
    else:
        base.extend(extra)
        yield _msg_hist_snapshot(base), "", session_key


def build_ui() -> gr.Blocks:
    with gr.Blocks(title="ChatBI 股票助手") as demo:
        gr.Markdown(
            "# ChatBI 股票助手（nanobot）\n"
            "本地 MySQL 行情 + DashScope；**SQL / ARIMA / 布林带** 生成的图表会直接在对话中以图片消息展示。\n"
            "助手正文会**流式**显示；调用工具时可能短暂停顿。"
        )
        session_state = gr.State(value=f"chatbi:stock:gradio:{uuid.uuid4().hex[:10]}")
        _cb_kw: dict = {
            "label": "对话",
            "height": 560,
            "render_markdown": True,
        }
        _cb_params = inspect.signature(gr.Chatbot.__init__).parameters
        if "type" in _cb_params:
            _cb_kw["type"] = "messages"
        if "autoscroll" in _cb_params:
            _cb_kw["autoscroll"] = True
        if "buttons" in _cb_params:
            _cb_kw["buttons"] = ["copy"]
        elif "show_copy_button" in _cb_params:
            _cb_kw["show_copy_button"] = True
        if "allow_tags" in _cb_params:
            _cb_kw["allow_tags"] = False
        chatbot = gr.Chatbot(**_cb_kw, elem_id="chatbi-chatbot")
        msg = gr.Textbox(
            placeholder="输入股票相关问题，或随便聊聊…",
            label="输入",
            lines=2,
            render=False,
        )
        gr.Examples(examples=_EXAMPLE_PROMPTS, inputs=msg, label="示例快捷提问")
        with gr.Row(equal_height=True, elem_id="chatbi-input-row"):
            with gr.Column(scale=5):
                msg.render()
            with gr.Column(scale=0, min_width=68, elem_id="chatbi-send-col"):
                submit_btn = gr.Button(
                    "发送",
                    variant="primary",
                    size="lg",
                    elem_id="chatbi-send-btn",
                )
        with gr.Row():
            clear_btn = gr.Button("清空会话（新上下文）")

        def page_load() -> tuple[list, str, str]:
            sk = f"chatbi:stock:gradio:{uuid.uuid4().hex[:10]}"
            hist = [{"role": "assistant", "content": WELCOME_TEXT}]
            return hist, "", sk

        def clear_session() -> tuple[list, str, str]:
            sk = f"chatbi:stock:gradio:{uuid.uuid4().hex[:10]}"
            hist = [{"role": "assistant", "content": WELCOME_TEXT}]
            return hist, "", sk

        _outputs = [chatbot, msg, session_state]
        _stream_kwargs = {
            "show_progress_on": chatbot,
            "js": _SCROLL_TO_LAST_MSG_JS,
        }
        submit_btn.click(_chat_stream, [msg, chatbot, session_state], _outputs, **_stream_kwargs)
        msg.submit(_chat_stream, [msg, chatbot, session_state], _outputs, **_stream_kwargs)
        clear_btn.click(clear_session, None, _outputs)
        demo.load(page_load, None, _outputs)

    return demo


def launch() -> None:
    try:
        _get_bot()
    except ValueError as e:
        print(f"[Error] {e}")
        sys.exit(1)

    app = build_ui()
    host = os.environ.get("GRADIO_SERVER_NAME", "127.0.0.1")
    base = int(os.environ.get("GRADIO_SERVER_PORT", "7860"))
    last_err: OSError | None = None
    for port in range(base, base + 32):
        try:
            app.launch(
                server_name=host,
                server_port=port,
                share=False,
                css=_APP_CSS,
            )
            return
        except OSError as e:
            last_err = e
            msg = str(e).lower()
            if "empty port" in msg or "cannot find empty port" in msg or "address already in use" in msg:
                print(f"[gradio] 端口 {port} 不可用，尝试 {port + 1} …")
                continue
            raise
    print(
        f"[Error] 在 {base}–{base + 31} 范围内未找到可用端口。"
        "请关闭占用端口的进程或设置 GRADIO_SERVER_PORT。"
    )
    if last_err:
        raise last_err


__all__ = ["WORKSPACE", "build_ui", "launch"]
