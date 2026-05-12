"""Provider 抽象模型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass(slots=True)
class SearchCandidate:
    """以图搜图得到的候选商品。"""

    url: str
    title: str = ""
    score: float = 0.0
    source: str = "unknown"


@dataclass(slots=True)
class ProductReviewImages:
    """平台评价解析结果。"""

    product_url: str
    product_title: str
    image_urls: list[str] = field(default_factory=list)


class VisualSearchProvider(Protocol):
    """以图搜图接口。"""

    async def search(self, image_path: Path) -> list[SearchCandidate]:
        """上传图片并返回候选商品链接。"""


class ReviewCrawler(Protocol):
    """商品评价抓取接口。"""

    async def fetch_review_images(self, product_url: str, max_images: int) -> ProductReviewImages:
        """从商品链接提取带图评价。"""
