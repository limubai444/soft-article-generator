"""微信公众号 HTML 格式化模块

将 Markdown 转换为带内联样式的 HTML，可直接粘贴到微信公众号编辑器。
生成的 HTML 页面包含「一键复制」按钮，在浏览器中打开后点击即可复制富文本。

参考实现:
- neurapress: navigator.clipboard.write + ClipboardItem text/html
- wxmp: inline CSS styles for WeChat compatibility
"""

from __future__ import annotations

import base64
import html
import re
import tempfile
from pathlib import Path

# ------------------------------------------------------------------ #
#  微信兼容内联样式
# ------------------------------------------------------------------ #

S = {
    "section": (
        "font-size:15px;color:#333;line-height:1.8;"
        "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,"
        "'PingFang SC','Hiragino Sans GB','Microsoft YaHei',Arial,sans-serif;"
        "word-break:break-word;letter-spacing:0.5px;"
    ),
    "h1": (
        "font-size:22px;font-weight:bold;color:#1a1a1a;"
        "margin:28px 0 16px;text-align:center;line-height:1.4;"
    ),
    "h2": (
        "font-size:18px;font-weight:bold;color:#1a1a1a;"
        "margin:24px 0 12px;padding-bottom:6px;"
        "border-bottom:1px solid #eaeaea;line-height:1.4;"
    ),
    "h3": (
        "font-size:16px;font-weight:bold;color:#333;"
        "margin:20px 0 8px;line-height:1.4;"
    ),
    "p": "margin:16px 0;line-height:1.8;letter-spacing:0.5px;",
    "img": (
        "max-width:100%;border-radius:4px;"
        "margin:16px auto;display:block;"
    ),
    "blockquote": (
        "border-left:3px solid #dcdcdc;padding:10px 16px;"
        "color:#666;margin:16px 0;background:#f9f9f9;"
        "font-size:14px;line-height:1.7;border-radius:0 4px 4px 0;"
    ),
    "ul": "margin:12px 0;padding-left:24px;list-style-type:disc;",
    "ol": "margin:12px 0;padding-left:24px;",
    "li": "margin:6px 0;line-height:1.8;",
    "strong": "font-weight:bold;color:#1a1a1a;",
    "em": "font-style:italic;",
    "code": (
        "background:#f5f5f5;padding:2px 6px;border-radius:3px;"
        "font-family:Consolas,Monaco,monospace;font-size:13px;color:#e74c3c;"
    ),
    "hr": "border:none;border-top:1px solid #eaeaea;margin:24px 0;",
    "img_caption": (
        "text-align:center;font-size:13px;color:#999;"
        "margin:-8px 0 16px;line-height:1.6;"
    ),
}

_MIME_MAP = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".svg": "image/svg+xml",
}


# ------------------------------------------------------------------ #
#  图片处理
# ------------------------------------------------------------------ #

def _image_to_data_uri(file_path: str) -> str | None:
    """将本地图片转为 base64 data URI"""
    p = Path(file_path)
    if not p.exists() or not p.is_file():
        return None
    mime = _MIME_MAP.get(p.suffix.lower(), "image/png")
    data = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def _resolve_image_src(
    raw_src: str,
    image_paths: list[str] | None,
    image_urls: dict[str, str] | None,
) -> str:
    """解析图片源: CDN URL > base64 data URI > 原始路径"""
    # "图片N" 占位符
    m = re.match(r"图片(\d+)", raw_src)
    if m:
        idx = int(m.group(1)) - 1
        if image_paths and 0 <= idx < len(image_paths):
            local_path = image_paths[idx]
            if image_urls and local_path in image_urls:
                return image_urls[local_path]
            data_uri = _image_to_data_uri(local_path)
            if data_uri:
                return data_uri
            return local_path

    # 已经是 URL
    if raw_src.startswith(("http://", "https://")):
        return raw_src
    if raw_src.startswith(("data:", "file:///")):
        return raw_src

    # 本地路径
    if image_urls and raw_src in image_urls:
        return image_urls[raw_src]
    data_uri = _image_to_data_uri(raw_src)
    if data_uri:
        return data_uri
    return raw_src


# ------------------------------------------------------------------ #
#  Markdown 行内格式处理
# ------------------------------------------------------------------ #

def _escape(text: str) -> str:
    return html.escape(text, quote=False)


def _process_inline(text: str) -> str:
    """处理行内 Markdown: 粗体、斜体、行内代码"""
    text = re.sub(
        r"`([^`]+)`",
        rf'<code style="{S["code"]}">\1</code>',
        text,
    )
    text = re.sub(
        r"\*\*\*(.+?)\*\*\*",
        rf'<strong style="{S["strong"]}"><em>\1</em></strong>',
        text,
    )
    text = re.sub(
        r"\*\*(.+?)\*\*",
        rf'<strong style="{S["strong"]}">\1</strong>',
        text,
    )
    text = re.sub(
        r"\*(.+?)\*",
        r"<em>\1</em>",
        text,
    )
    return text


# ------------------------------------------------------------------ #
#  Markdown → 微信 HTML 转换
# ------------------------------------------------------------------ #

def md_to_wechat_html(
    markdown_text: str,
    image_paths: list[str] | None = None,
    image_urls: dict[str, str] | None = None,
) -> str:
    """将 Markdown 转换为微信公众号兼容的 HTML（内联样式）

    图片自动转为 base64 data URI 嵌入 HTML，确保复制粘贴到微信时图片不丢失。
    如果提供了 image_urls (CDN 链接)，优先使用 CDN 链接。
    """
    lines = markdown_text.split("\n")
    html_parts: list[str] = []
    i = 0
    in_list = False
    list_type = ""

    def _close_list() -> None:
        nonlocal in_list
        if in_list:
            html_parts.append("</ul>" if list_type == "ul" else "</ol>")
            in_list = False

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # 空行
        if not stripped:
            _close_list()
            i += 1
            continue

        # 水平线
        if re.match(r"^[-*_]{3,}\s*$", stripped):
            _close_list()
            html_parts.append(f'<hr style="{S["hr"]}"/>')
            i += 1
            continue

        # 标题
        heading_match = re.match(r"^(#{1,3})\s+(.*)", stripped)
        if heading_match:
            _close_list()
            level = len(heading_match.group(1))
            text = _process_inline(_escape(heading_match.group(2)))
            tag = f"h{level}"
            html_parts.append(f'<{tag} style="{S[tag]}">{text}</{tag}>')
            i += 1
            continue

        # 图片
        img_match = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", stripped)
        if img_match:
            _close_list()
            alt = _escape(img_match.group(1))
            src = _resolve_image_src(img_match.group(2), image_paths, image_urls)
            html_parts.append(
                f'<p style="text-align:center;margin:16px 0;">'
                f'<img src="{src}" alt="{alt}" style="{S["img"]}"/>'
                f"</p>"
            )
            if alt:
                html_parts.append(f'<p style="{S["img_caption"]}">{alt}</p>')
            i += 1
            continue

        # 引用块
        if stripped.startswith(">"):
            _close_list()
            quote_lines: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                qt = lines[i].strip()
                if qt.startswith("> "):
                    qt = qt[2:]
                elif qt == ">":
                    qt = ""
                quote_lines.append(_process_inline(_escape(qt)))
                i += 1
            content = "<br/>".join(quote_lines)
            html_parts.append(
                f'<blockquote style="{S["blockquote"]}">{content}</blockquote>'
            )
            continue

        # 无序列表
        bullet_match = re.match(r"^[-*+]\s+(.*)", stripped)
        if bullet_match:
            if not in_list or list_type != "ul":
                _close_list()
                html_parts.append(f'<ul style="{S["ul"]}">')
                in_list = True
                list_type = "ul"
            item_text = _process_inline(_escape(bullet_match.group(1)))
            html_parts.append(f'<li style="{S["li"]}">{item_text}</li>')
            i += 1
            continue

        # 有序列表
        ordered_match = re.match(r"^(\d+)[.)]\s+(.*)", stripped)
        if ordered_match:
            if not in_list or list_type != "ol":
                _close_list()
                html_parts.append(f'<ol style="{S["ol"]}">')
                in_list = True
                list_type = "ol"
            item_text = _process_inline(_escape(ordered_match.group(2)))
            html_parts.append(f'<li style="{S["li"]}">{item_text}</li>')
            i += 1
            continue

        # 普通段落
        _close_list()
        text = _process_inline(_escape(stripped))
        html_parts.append(f'<p style="{S["p"]}">{text}</p>')
        i += 1

    _close_list()
    return "\n".join(html_parts)


# ------------------------------------------------------------------ #
#  HTML 页面模板 (含 Clipboard API 复制)
# ------------------------------------------------------------------ #

_PAGE_TEMPLATE = """\
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>微信公众号文章预览</title>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{
    background: #f0f0f0;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto,
                 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei',
                 Arial, sans-serif;
}}
.toolbar {{
    position: fixed; top: 0; left: 0; right: 0; z-index: 100;
    background: #fff; border-bottom: 1px solid #e0e0e0;
    padding: 10px 20px; display: flex; align-items: center;
    justify-content: center; gap: 12px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.08);
}}
.toolbar button {{
    padding: 8px 20px; border: none; border-radius: 6px;
    font-size: 14px; cursor: pointer; font-weight: 500;
    transition: all 0.2s;
}}
.btn-copy {{
    background: #07C160; color: #fff;
}}
.btn-copy:hover {{ background: #06ae56; }}
.btn-copy:active {{ transform: scale(0.97); }}
.btn-done {{
    background: #999; color: #fff;
}}
.btn-src {{
    background: #1989fa; color: #fff;
}}
.btn-src:hover {{ background: #1480ef; }}
.toolbar .hint {{
    font-size: 13px; color: #888;
}}
.container {{
    max-width: 580px; margin: 70px auto 40px; padding: 30px 24px;
    background: #fff; min-height: 100vh;
    box-shadow: 0 0 12px rgba(0,0,0,0.06);
}}
</style>
</head>
<body>

<div class="toolbar">
    <button class="btn-copy" id="btnCopy" onclick="copyRichText()">
        复制到微信编辑器
    </button>
    <button class="btn-src" onclick="copyHtmlSource()">
        复制HTML源码
    </button>
    <span class="hint" id="hintText">复制后直接粘贴到微信公众号编辑器即可</span>
</div>

<div class="container">
    <section id="article" style="{section_style}">
{article_html}
    </section>
</div>

<script>
// 方法1: 使用 Clipboard API 写入 text/html (neurapress 方案)
// 微信编辑器读取 text/html 格式，保留排版和图片
async function copyRichText() {{
    const el = document.getElementById('article');
    const btn = document.getElementById('btnCopy');
    const hint = document.getElementById('hintText');

    const htmlContent = el.innerHTML;
    const plainText = el.innerText || '';

    try {{
        // 优先使用 Clipboard API + ClipboardItem
        await navigator.clipboard.write([
            new ClipboardItem({{
                'text/html': new Blob([htmlContent], {{ type: 'text/html' }}),
                'text/plain': new Blob([plainText], {{ type: 'text/plain' }})
            }})
        ]);
        showSuccess(btn, hint);
    }} catch (e1) {{
        // 降级方案: 选中内容后 execCommand
        try {{
            const range = document.createRange();
            range.selectNodeContents(el);
            const sel = window.getSelection();
            sel.removeAllRanges();
            sel.addRange(range);
            const ok = document.execCommand('copy');
            sel.removeAllRanges();
            if (ok) {{
                showSuccess(btn, hint);
            }} else {{
                showFallback(btn, hint);
            }}
        }} catch (e2) {{
            showFallback(btn, hint);
        }}
    }}
}}

// 方法2: 复制 HTML 源码 (wxmp 方案)
// 可在微信编辑器的 HTML 模式粘贴
function copyHtmlSource() {{
    const el = document.getElementById('article');
    const hint = document.getElementById('hintText');
    navigator.clipboard.writeText(el.innerHTML).then(() => {{
        hint.textContent = 'HTML 源码已复制！可在微信编辑器 HTML 模式粘贴';
        setTimeout(() => {{
            hint.textContent = '复制后直接粘贴到微信公众号编辑器即可';
        }}, 3000);
    }});
}}

function showSuccess(btn, hint) {{
    btn.textContent = '已复制！';
    btn.className = 'btn-done';
    hint.textContent = '直接去微信公众号编辑器 Ctrl+V 粘贴即可，图片和格式都会保留';
    setTimeout(() => {{
        btn.textContent = '复制到微信编辑器';
        btn.className = 'btn-copy';
        hint.textContent = '复制后直接粘贴到微信公众号编辑器即可';
    }}, 4000);
}}

function showFallback(btn, hint) {{
    // 手动选中内容让用户 Ctrl+C
    const el = document.getElementById('article');
    const range = document.createRange();
    range.selectNodeContents(el);
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    hint.textContent = '已选中全文，请按 Ctrl+C 复制，然后粘贴到微信编辑器';
    btn.textContent = '请手动 Ctrl+C';
    btn.className = 'btn-done';
}}
</script>

</body>
</html>"""


# ------------------------------------------------------------------ #
#  公开 API
# ------------------------------------------------------------------ #

def generate_wechat_preview_html(
    markdown_text: str,
    image_paths: list[str] | None = None,
    image_urls: dict[str, str] | None = None,
) -> str:
    """生成完整的微信预览 HTML 页面"""
    article_html = md_to_wechat_html(markdown_text, image_paths, image_urls)
    return _PAGE_TEMPLATE.format(
        section_style=S["section"],
        article_html=article_html,
    )


def save_wechat_preview(
    markdown_text: str,
    image_paths: list[str] | None = None,
    image_urls: dict[str, str] | None = None,
    output_path: str | None = None,
) -> str:
    """生成微信预览 HTML 并保存到文件，返回文件路径"""
    page_html = generate_wechat_preview_html(
        markdown_text, image_paths, image_urls,
    )

    if output_path:
        path = Path(output_path)
    else:
        fd = tempfile.NamedTemporaryFile(
            suffix=".html", prefix="wechat_article_",
            delete=False, mode="w", encoding="utf-8",
        )
        path = Path(fd.name)
        fd.close()

    path.write_text(page_html, encoding="utf-8")
    return str(path)
