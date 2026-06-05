"""视觉分析模块 - 使用视觉 AI 识别和描述图片内容"""

from __future__ import annotations

from .ai_client import vision_completion
from .config import AIConfig

VISION_PROMPT = """\
请仔细观察这张图片，用简洁的中文描述你看到的内容，包括：
1. 图片的主要内容和主题
2. 关键的细节元素（颜色、构图、物体等）
3. 图片的风格和氛围
4. 如果图片包含文字，请准确识别
5. 图片传达的情感或信息

请用2-3段话描述，不需要分点列出，直接自然地描述即可。"""


def analyze_image(config: AIConfig, image_path: str) -> str:
    """分析单张图片，返回描述文本"""
    return vision_completion(config, VISION_PROMPT, image_path)


def analyze_images(
    config: AIConfig,
    image_paths: list[str],
    progress_callback: callable | None = None,
) -> list[dict[str, str]]:
    """分析多张图片，返回描述列表

    Args:
        config: 视觉 AI 配置
        image_paths: 图片路径列表
        progress_callback: 进度回调 (当前索引, 总数)

    Returns:
        [{"path": "...", "description": "..."}]
    """
    results: list[dict[str, str]] = []
    total = len(image_paths)

    for i, path in enumerate(image_paths):
        if progress_callback:
            progress_callback(i, total)

        try:
            desc = analyze_image(config, path)
            results.append({"path": path, "description": desc})
        except Exception as e:
            results.append({"path": path, "description": f"[图片分析失败: {e}]"})

    return results
