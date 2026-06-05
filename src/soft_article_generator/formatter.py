"""输出格式化模块 - 将文章转换为不同平台需要的格式"""

from __future__ import annotations

import re


def format_markdown(article: str, image_paths: list[str] | None = None) -> str:
    """格式化为标准 Markdown（适用于博客/网站/GitHub）

    将 ![](图片N) 占位符替换为实际图片路径。
    """
    if not image_paths:
        return article

    result = article
    for i, path in enumerate(image_paths, 1):
        # 替换 ![](图片N) 或 ![xxx](图片N) 格式
        result = re.sub(
            rf"!\[([^\]]*)\]\(图片{i}\)",
            rf"![\1]({path})",
            result,
        )
    return result


def format_plain_text(article: str) -> str:
    """转换为纯文本格式（去除 Markdown 语法）

    适用于需要纯文本的场景。
    """
    text = article

    # 移除图片标记
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "[图片]", text)

    # 移除链接，保留文本
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)

    # 移除标题的 # 号，保留文本
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)

    # 移除粗体/斜体标记
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"__([^_]+)__", r"\1", text)
    text = re.sub(r"_([^_]+)_", r"\1", text)

    # 移除行内代码标记
    text = re.sub(r"`([^`]+)`", r"\1", text)

    # 移除水平线
    text = re.sub(r"^[-*_]{3,}\s*$", "", text, flags=re.MULTILINE)

    # 整理多余空行
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def format_wechat(article: str) -> str:
    """格式化为微信公众号友好的格式

    微信编辑器不直接支持 Markdown，这里转换为适合粘贴到
    第三方 Markdown 转微信工具（如 mdnice）的格式。
    保留 Markdown 语法，但做一些微信平台的优化。
    """
    text = article

    # 确保段落间有足够间距（微信排版需要）
    text = re.sub(r"\n\n", "\n\n&nbsp;\n\n", text)

    # 图片标记转换为微信友好格式
    text = re.sub(
        r"!\[([^\]]*)\]\(图片(\d+)\)",
        r"**[请在此处插入图片\2]**",
        text,
    )

    return text


def extract_title(article: str) -> str:
    """从文章中提取标题"""
    for line in article.splitlines():
        line = line.strip()
        if line.startswith("# "):
            return line[2:].strip()
    return ""
