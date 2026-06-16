"""七牛云图片上传模块 - 上传本地图片并返回 CDN 链接"""

from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path

import qiniu

from .config import QiniuConfig


def _file_key(file_path: str, prefix: str = "article-images") -> str:
    """生成文件存储 key：prefix/md5hash.ext"""
    path = Path(file_path)
    md5 = hashlib.md5(path.read_bytes()).hexdigest()
    ext = path.suffix or ".png"
    return f"{prefix}/{md5}{ext}"


def upload_image(config: QiniuConfig, file_path: str) -> str:
    """上传单张图片到七牛云

    Args:
        config: 七牛云配置
        file_path: 本地图片路径

    Returns:
        图片的 CDN 访问 URL

    Raises:
        RuntimeError: 上传失败
    """
    auth = qiniu.Auth(config.access_key, config.secret_key)
    key = _file_key(file_path)
    token = auth.upload_token(config.bucket, key)

    ret, info = qiniu.put_file(token, key, file_path)

    if info.status_code != 200:
        raise RuntimeError(f"七牛云上传失败: {info.error}")

    domain = config.domain.rstrip("/")
    if not domain.startswith("http"):
        domain = f"https://{domain}"

    return f"{domain}/{key}"


def upload_images(
    config: QiniuConfig,
    file_paths: list[str],
    progress_callback: callable | None = None,
) -> list[dict[str, str]]:
    """批量上传图片到七牛云

    Args:
        config: 七牛云配置
        file_paths: 本地图片路径列表
        progress_callback: 进度回调 (当前索引, 总数)

    Returns:
        [{"path": "本地路径", "url": "CDN链接"}]
    """
    results: list[dict[str, str]] = []
    total = len(file_paths)

    for i, path in enumerate(file_paths):
        if progress_callback:
            progress_callback(i, total)

        try:
            url = upload_image(config, path)
            results.append({"path": path, "url": url})
        except Exception as e:
            results.append({"path": path, "url": "", "error": str(e)})

    return results
