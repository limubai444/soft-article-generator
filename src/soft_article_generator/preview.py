"""Markdown 实时渲染预览组件 - 在 tkinter Text 中渲染 Markdown 和内嵌图片"""

from __future__ import annotations

import re
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageTk


class MarkdownPreview(tk.Text):
    """将 Markdown 文本渲染为带格式的 tkinter Text 显示，支持内嵌图片"""

    def __init__(self, master: tk.Widget, **kwargs: object) -> None:
        defaults = {
            "wrap": "word",
            "state": "disabled",
            "padx": 16,
            "pady": 12,
            "spacing1": 2,
            "spacing3": 2,
            "font": ("", 13),
            "relief": "flat",
            "borderwidth": 0,
        }
        defaults.update(kwargs)
        super().__init__(master, **defaults)

        self._photo_refs: list[ImageTk.PhotoImage] = []
        self._setup_tags()

    def _setup_tags(self) -> None:
        self.tag_configure("h1", font=("", 22, "bold"), spacing1=14, spacing3=8)
        self.tag_configure("h2", font=("", 18, "bold"), spacing1=12, spacing3=6)
        self.tag_configure("h3", font=("", 15, "bold"), spacing1=10, spacing3=4)
        self.tag_configure("bold", font=("", 13, "bold"))
        self.tag_configure("italic", font=("", 13, "italic"))
        self.tag_configure("bold_italic", font=("", 13, "bold italic"))
        self.tag_configure("code", font=("Courier", 12), background="#f0f0f0")
        self.tag_configure("body", font=("", 13), spacing1=2, spacing3=2)
        self.tag_configure("blockquote", font=("", 13, "italic"), foreground="#666",
                           lmargin1=30, lmargin2=30)
        self.tag_configure("bullet", font=("", 13), lmargin1=20, lmargin2=36)
        self.tag_configure("hr", font=("", 4), foreground="#ccc")
        self.tag_configure("img_caption", font=("", 11), foreground="#888",
                           justify="center", spacing1=2, spacing3=8)
        self.tag_configure("center", justify="center")
        self.tag_configure("paragraph_gap", font=("", 6), spacing1=0, spacing3=0)

    def render(
        self,
        markdown_text: str,
        image_paths: list[str] | None = None,
    ) -> None:
        """渲染 Markdown 文本，可选内嵌本地图片"""
        self.configure(state="normal")
        self.delete("1.0", "end")
        self._photo_refs.clear()

        # 预处理：替换图片占位符为实际路径
        text = markdown_text
        if image_paths:
            for i, path in enumerate(image_paths, 1):
                text = re.sub(
                    rf"!\[([^\]]*)\]\(图片{i}\)",
                    rf"![\1]({path})",
                    text,
                )

        lines = text.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i]
            stripped = line.strip()

            # 空行 → 段落间距
            if not stripped:
                self.insert("end", "\n", "paragraph_gap")
                i += 1
                continue

            # 水平线
            if re.match(r"^[-*_]{3,}\s*$", stripped):
                self.insert("end", "─" * 60 + "\n", ("hr", "center"))
                i += 1
                continue

            # 标题
            heading_match = re.match(r"^(#{1,3})\s+(.*)", stripped)
            if heading_match:
                level = len(heading_match.group(1))
                title_text = heading_match.group(2)
                tag = f"h{level}"
                self._insert_inline(title_text, tag)
                self.insert("end", "\n")
                i += 1
                continue

            # 图片
            img_match = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", stripped)
            if img_match:
                alt = img_match.group(1)
                src = img_match.group(2)
                self._insert_image(src, alt)
                i += 1
                continue

            # 引用块
            if stripped.startswith("> "):
                quote_text = stripped[2:]
                self._insert_inline(quote_text, "blockquote")
                self.insert("end", "\n")
                i += 1
                continue

            # 无序列表
            bullet_match = re.match(r"^[-*+]\s+(.*)", stripped)
            if bullet_match:
                item_text = bullet_match.group(1)
                self.insert("end", "  \u2022 ", "bullet")
                self._insert_inline(item_text, "bullet")
                self.insert("end", "\n")
                i += 1
                continue

            # 有序列表
            ordered_match = re.match(r"^(\d+)[.)]\s+(.*)", stripped)
            if ordered_match:
                num = ordered_match.group(1)
                item_text = ordered_match.group(2)
                self.insert("end", f"  {num}. ", "bullet")
                self._insert_inline(item_text, "bullet")
                self.insert("end", "\n")
                i += 1
                continue

            # 普通段落
            self._insert_inline(stripped, "body")
            self.insert("end", "\n")
            i += 1

        self.configure(state="disabled")

    def _insert_inline(self, text: str, base_tag: str) -> None:
        """处理行内格式（粗体、斜体、行内代码）"""
        # 使用正则按顺序处理行内标记
        pattern = re.compile(
            r"(`[^`]+`)"             # 行内代码
            r"|(\*\*\*[^*]+\*\*\*)"  # 粗斜体
            r"|(\*\*[^*]+\*\*)"      # 粗体
            r"|(\*[^*]+\*)"          # 斜体
        )
        last_end = 0
        for m in pattern.finditer(text):
            # 普通文本
            if m.start() > last_end:
                self.insert("end", text[last_end:m.start()], base_tag)

            matched = m.group()
            if matched.startswith("`"):
                self.insert("end", matched[1:-1], "code")
            elif matched.startswith("***"):
                self.insert("end", matched[3:-3], "bold_italic")
            elif matched.startswith("**"):
                self.insert("end", matched[2:-2], "bold")
            elif matched.startswith("*"):
                self.insert("end", matched[1:-1], "italic")

            last_end = m.end()

        # 剩余文本
        if last_end < len(text):
            self.insert("end", text[last_end:], base_tag)

    def _insert_image(self, src: str, alt: str) -> None:
        """加载图片并插入到 Text 组件中"""
        path = Path(src)
        if not path.exists():
            # 图片不存在，显示占位符
            placeholder = f"\n[图片: {alt or src}]\n"
            self.insert("end", placeholder, ("img_caption", "center"))
            return

        try:
            img = Image.open(path)

            # 获取预览区宽度，限制图片最大宽度
            max_w = min(self.winfo_width() - 40, 500) if self.winfo_width() > 100 else 460
            max_h = 400
            img.thumbnail((max_w, max_h), Image.LANCZOS)

            photo = ImageTk.PhotoImage(img)
            self._photo_refs.append(photo)

            self.insert("end", "\n", "center")
            self.image_create("end", image=photo)
            self.insert("end", "\n")

            if alt:
                self.insert("end", alt + "\n", ("img_caption", "center"))

        except Exception:
            self.insert("end", f"\n[图片加载失败: {alt or src}]\n", "img_caption")
