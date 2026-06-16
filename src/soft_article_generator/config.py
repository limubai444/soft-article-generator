"""配置管理模块 - 从环境变量加载 AI 配置"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

APP_DIR = Path.home() / ".soft_article_generator"
APP_DIR.mkdir(exist_ok=True)
PRODUCT_CONFIG_PATH = APP_DIR / "product_config.json"


@dataclass
class AIConfig:
    """AI 服务配置"""

    base_url: str = ""
    api_key: str = ""
    model: str = ""

    def is_valid(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)


@dataclass
class ProductConfig:
    """产品信息配置（持久化到本地）"""

    name: str = ""
    description: str = ""
    keywords: str = ""

    def save(self) -> None:
        PRODUCT_CONFIG_PATH.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @classmethod
    def load(cls) -> ProductConfig:
        if PRODUCT_CONFIG_PATH.exists():
            try:
                data = json.loads(PRODUCT_CONFIG_PATH.read_text(encoding="utf-8"))
                return cls(**data)
            except (json.JSONDecodeError, TypeError):
                pass
        return cls()


@dataclass
class QiniuConfig:
    """七牛云存储配置"""

    access_key: str = ""
    secret_key: str = ""
    bucket: str = ""
    domain: str = ""

    def is_valid(self) -> bool:
        return bool(self.access_key and self.secret_key and self.bucket and self.domain)


def get_qiniu_config() -> QiniuConfig:
    return QiniuConfig(
        access_key=os.getenv("QINIU_ACCESS_KEY", ""),
        secret_key=os.getenv("QINIU_SECRET_KEY", ""),
        bucket=os.getenv("QINIU_BUCKET", ""),
        domain=os.getenv("QINIU_DOMAIN", ""),
    )


def get_vision_config() -> AIConfig:
    return AIConfig(
        base_url=os.getenv("VISION_AI_BASE_URL", ""),
        api_key=os.getenv("VISION_AI_API_KEY", ""),
        model=os.getenv("VISION_AI_MODEL", ""),
    )


def get_text_config() -> AIConfig:
    return AIConfig(
        base_url=os.getenv("TEXT_AI_BASE_URL", ""),
        api_key=os.getenv("TEXT_AI_API_KEY", ""),
        model=os.getenv("TEXT_AI_MODEL", ""),
    )
