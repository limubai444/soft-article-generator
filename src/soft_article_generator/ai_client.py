"""AI 客户端封装 - 统一的 OpenAI 兼容 API 调用"""

from __future__ import annotations

import base64
import mimetypes
from pathlib import Path

from openai import OpenAI

from .config import AIConfig


def _build_client(config: AIConfig) -> OpenAI:
    return OpenAI(base_url=config.base_url, api_key=config.api_key)


def chat_completion(
    config: AIConfig,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.8,
    max_tokens: int = 4096,
) -> str:
    """调用文本 AI 生成回复"""
    client = _build_client(config)
    response = client.chat.completions.create(
        model=config.model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content or ""


def vision_completion(
    config: AIConfig,
    prompt: str,
    image_path: str,
    max_tokens: int = 2048,
) -> str:
    """调用视觉 AI 分析图片"""
    client = _build_client(config)

    path = Path(image_path)
    mime_type = mimetypes.guess_type(path.name)[0] or "image/png"
    b64_data = base64.b64encode(path.read_bytes()).decode("utf-8")
    image_url = f"data:{mime_type};base64,{b64_data}"

    response = client.chat.completions.create(
        model=config.model,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": image_url}},
                ],
            }
        ],
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content or ""
