"""文章记忆模块 - 存储和检索历史文章摘要

每次生成文章后保存摘要到本地 JSON 文件，下次生成时注入提示词，
让 AI 参考历史内容避免重复、保持风格一致、复用关键素材。
记忆循环滚动，只保留最近的记录避免上下文过长。
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

# 默认保存路径（用户主目录下）
_DEFAULT_DIR = Path.home() / ".soft_article_generator"
_MEMORY_FILE = "article_memory.json"

# 最多保留的记忆条数
MAX_MEMORIES = 30

# 注入提示词时最多使用的条数
MAX_INJECT = 8


@dataclass
class ArticleMemory:
    """单篇文章的记忆摘要"""

    title: str
    style: str
    keywords: list[str] = field(default_factory=list)
    key_points: list[str] = field(default_factory=list)
    product_name: str = ""
    image_count: int = 0
    created_at: str = ""

    def summary_text(self) -> str:
        """生成用于注入提示词的摘要文本"""
        parts = [f"标题: {self.title}"]
        if self.style:
            parts.append(f"风格: {self.style}")
        if self.keywords:
            parts.append(f"关键词: {', '.join(self.keywords)}")
        if self.key_points:
            parts.append(f"要点: {'; '.join(self.key_points)}")
        if self.created_at:
            parts.append(f"时间: {self.created_at[:10]}")
        return " | ".join(parts)


def _memory_path(data_dir: Path | None = None) -> Path:
    d = data_dir or _DEFAULT_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d / _MEMORY_FILE


def load_memories(data_dir: Path | None = None) -> list[ArticleMemory]:
    """加载所有历史记忆"""
    path = _memory_path(data_dir)
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return [ArticleMemory(**item) for item in raw]
    except (json.JSONDecodeError, TypeError, KeyError):
        return []


def save_memories(
    memories: list[ArticleMemory], data_dir: Path | None = None,
) -> None:
    """保存记忆列表到文件（自动裁剪到 MAX_MEMORIES）"""
    trimmed = memories[-MAX_MEMORIES:]
    path = _memory_path(data_dir)
    path.write_text(
        json.dumps(
            [asdict(m) for m in trimmed],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def add_memory(
    title: str,
    style: str,
    keywords: list[str],
    key_points: list[str],
    product_name: str = "",
    image_count: int = 0,
    data_dir: Path | None = None,
) -> ArticleMemory:
    """添加一条新记忆"""
    mem = ArticleMemory(
        title=title,
        style=style,
        keywords=keywords,
        key_points=key_points,
        product_name=product_name,
        image_count=image_count,
        created_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
    )
    memories = load_memories(data_dir)
    memories.append(mem)
    save_memories(memories, data_dir)
    return mem


def get_recent_memories(
    count: int = MAX_INJECT, data_dir: Path | None = None,
) -> list[ArticleMemory]:
    """获取最近的 N 条记忆"""
    memories = load_memories(data_dir)
    return memories[-count:]


def build_memory_prompt(
    count: int = MAX_INJECT, data_dir: Path | None = None,
) -> str:
    """构建注入提示词的历史记忆段落

    返回空字符串表示没有历史记忆。
    """
    recent = get_recent_memories(count, data_dir)
    if not recent:
        return ""

    lines = ["## 历史文章记忆（参考，避免重复）", ""]
    lines.append(
        "以下是你之前写过的文章摘要。请参考这些历史内容：\n"
        "- 避免与历史文章的标题、角度、开头方式过于雷同\n"
        "- 可以延续或呼应之前文章提到的内容，形成系列感\n"
        "- 复用历史中效果好的表达方式和叙事技巧\n"
        "- 如果是同一产品的多篇文章，确保每篇有不同切入点\n"
    )

    for i, mem in enumerate(recent, 1):
        lines.append(f"{i}. {mem.summary_text()}")

    return "\n".join(lines)


def extract_keywords_from_article(article: str) -> list[str]:
    """从文章中提取关键词（简单实现：提取标题和粗体词）"""
    import re

    keywords: list[str] = []

    # 提取标题
    for m in re.finditer(r"^#{1,3}\s+(.+)$", article, re.MULTILINE):
        title = m.group(1).strip()
        if len(title) <= 20:
            keywords.append(title)

    # 提取粗体文本
    for m in re.finditer(r"\*\*(.+?)\*\*", article):
        word = m.group(1).strip()
        if 2 <= len(word) <= 15:
            keywords.append(word)

    # 去重保序
    seen: set[str] = set()
    unique: list[str] = []
    for kw in keywords:
        if kw not in seen:
            seen.add(kw)
            unique.append(kw)

    return unique[:10]


def extract_key_points(article: str) -> list[str]:
    """从文章中提取要点（取前几个段落的首句）"""
    import re

    points: list[str] = []
    paragraphs = re.split(r"\n\n+", article.strip())

    for para in paragraphs:
        para = para.strip()
        # 跳过标题和图片
        if not para or para.startswith("#") or para.startswith("!"):
            continue
        # 取首句
        first_sentence = re.split(r"[。！？.!?]", para)[0].strip()
        # 去掉 Markdown 标记
        first_sentence = re.sub(r"\*+", "", first_sentence)
        first_sentence = re.sub(r"`[^`]+`", "", first_sentence)
        if 5 <= len(first_sentence) <= 50:
            points.append(first_sentence)
        if len(points) >= 5:
            break

    return points
