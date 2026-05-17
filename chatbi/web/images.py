# -*- coding: utf-8 -*-
"""Gradio 图片 Markdown 解析与工具结果图表收集。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from nanobot.agent.hook import AgentHook, AgentHookContext

_IMG_MD = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")


def tool_result_text(result: Any) -> str:
    if result is None:
        return ""
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        content = result.get("content")
        if isinstance(content, str):
            return content
    return str(result)


def image_markdown_blocks_from_text(text: str) -> list[str]:
    blocks: list[str] = []
    for m in _IMG_MD.finditer(text or ""):
        src = m.group(2).strip().replace("\\", "/")
        if "image_show/" not in src and not src.startswith("image_show/"):
            continue
        block = m.group(0)
        if block not in blocks:
            blocks.append(block)
    return blocks


def merge_tool_images_into_reply(reply: str, extra_blocks: list[str]) -> str:
    if not extra_blocks:
        return reply
    body = reply or ""
    norm_body = body.replace("\\", "/")
    to_append: list[str] = []
    for block in extra_blocks:
        m = _IMG_MD.search(block)
        if not m:
            continue
        src = m.group(2).strip().replace("\\", "/")
        if src in norm_body:
            continue
        name = src.rsplit("/", 1)[-1]
        if name and name in norm_body:
            continue
        to_append.append(block)
    if not to_append:
        return body
    joined = "\n\n".join(to_append)
    return f"{body.rstrip()}\n\n{joined}" if body.strip() else joined


class CollectChartImagesHook(AgentHook):
    def __init__(self, sink: list[str]) -> None:
        super().__init__()
        self._sink = sink

    async def after_iteration(self, context: AgentHookContext) -> None:
        for result in context.tool_results:
            for block in image_markdown_blocks_from_text(tool_result_text(result)):
                if block not in self._sink:
                    self._sink.append(block)


def resolve_markdown_images(text: str, workspace: Path) -> str:
    def repl(m: re.Match[str]) -> str:
        alt, src = m.group(1), m.group(2).strip()
        normalized = src.replace("\\", "/")
        if normalized.startswith("image_show/"):
            abs_path = (workspace / normalized).resolve()
            if abs_path.is_file():
                return f"![{alt}]({abs_path.as_posix()})"
        return m.group(0)

    return _IMG_MD.sub(repl, text)


def paths_from_resolved_markdown(resolved: str, workspace: Path) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for m in _IMG_MD.finditer(resolved):
        alt, src = m.group(1), m.group(2).strip()
        p = Path(src)
        if not p.is_absolute():
            p = (workspace / src.replace("\\", "/")).resolve()
        if p.is_file():
            out.append((str(p.resolve()), alt or p.name))
    return out


def strip_image_markdown(md: str) -> str:
    text = _IMG_MD.sub("", md)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def image_file_content(path: str, alt: str) -> dict[str, str]:
    resolved = str(Path(path).resolve())
    return {"path": resolved, "alt_text": alt or Path(path).name}


def build_assistant_history_entries(
    reply: str, workspace: Path
) -> tuple[list[dict], list[str]]:
    resolved = resolve_markdown_images(reply, workspace)
    images = paths_from_resolved_markdown(resolved, workspace)
    text_only = strip_image_markdown(resolved)
    entries: list[dict] = []
    if text_only:
        entries.append({"role": "assistant", "content": text_only})
    elif images:
        entries.append({"role": "assistant", "content": "已生成以下图表（见消息内预览与下方画廊）。"})
    for path, alt in images:
        entries.append({"role": "assistant", "content": image_file_content(path, alt)})
    gallery_paths = [p for p, _ in images]
    return entries, gallery_paths
