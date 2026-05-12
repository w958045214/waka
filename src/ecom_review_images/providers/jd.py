"""京东商品评价图片抓取。"""

from __future__ import annotations

import json
import logging
import random
import re
import time
from html import unescape
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from ..config import RuntimeConfig
from ..exceptions import NoReviewImagesError, ReviewParseError
from .base import ProductReviewImages

logger = logging.getLogger(__name__)

JD_COMMENT_API = "https://club.jd.com/comment/productPageComments.action"
JD_LOGIN_URL = "https://passport.jd.com/new/login.aspx"


class JDReviewCrawler:
    """抓取京东商品带图评价。

    京东商品页通常形如 https://item.jd.com/100012043978.html 。评价图片位于
    club.jd.com 的分页 JSON 中。若接口变更或需要更高权限，本类会抛出友好异常。
    """

    def __init__(self, config: RuntimeConfig) -> None:
        self.config = config

    @staticmethod
    def can_handle(url: str) -> bool:
        """判断是否为京东商品 URL。"""

        host = urlparse(url).netloc.lower()
        return "jd.com" in host

    @staticmethod
    def extract_sku_id(product_url: str) -> str:
        """从京东 URL 中提取 SKU ID。"""

        patterns = [r"item\.jd\.com/(\d+)\.html", r"sku=(\d+)", r"productId=(\d+)"]
        for pattern in patterns:
            match = re.search(pattern, product_url)
            if match:
                return match.group(1)
        raise ReviewParseError(f"无法从京东链接提取商品 SKU：{product_url}")

    async def fetch_review_images(self, product_url: str, max_images: int) -> ProductReviewImages:
        """分页请求京东评价接口并提取 imageList。"""

        sku_id = self.extract_sku_id(product_url)
        image_urls: list[str] = []
        seen: set[str] = set()
        title = await self._fetch_title(product_url)

        try:
            async with httpx.AsyncClient(
                timeout=self.config.timeout_seconds,
                proxy=self.config.request_proxy,
                headers={
                    "User-Agent": random.choice(self.config.user_agents),
                    "Referer": product_url,
                    "Accept": "application/json,text/plain,*/*",
                },
            ) as client:
                page = 0
                while len(image_urls) < max_images:
                    self._sleep_randomly()
                    params = {
                        "productId": sku_id,
                        "score": 0,
                        "sortType": 5,
                        "page": page,
                        "pageSize": 10,
                        "isShadowSku": 0,
                        "fold": 1,
                    }
                    logger.info("请求京东评价接口：sku=%s page=%s", sku_id, page)
                    response = await client.get(JD_COMMENT_API, params=params)
                    response.raise_for_status()
                    payload = self._parse_json_response(response.text)
                    comments = payload.get("comments") or []
                    if not comments:
                        break
                    for comment in comments:
                        for image in comment.get("images") or comment.get("imageList") or []:
                            url = image.get("imgUrl") or image.get("url") or image.get("imgUrlFull")
                            normalized = self._normalize_image_url(str(url or ""))
                            if normalized and normalized not in seen:
                                seen.add(normalized)
                                image_urls.append(normalized)
                                if len(image_urls) >= max_images:
                                    break
                        if len(image_urls) >= max_images:
                            break
                    page += 1
        except httpx.TimeoutException as exc:
            raise ReviewParseError("请求京东评价接口超时") from exc
        except httpx.HTTPError as exc:
            raise ReviewParseError(f"请求京东评价接口失败：{exc}") from exc
        except json.JSONDecodeError as exc:
            raise ReviewParseError("京东评价接口返回内容不是合法 JSON，可能触发风控或接口变更") from exc

        if not image_urls:
            raise NoReviewImagesError("该商品评价区未解析到带图评价")
        return ProductReviewImages(product_url=product_url, product_title=title or f"京东商品_{sku_id}", image_urls=image_urls)

    async def _fetch_title(self, product_url: str) -> str:
        """获取商品标题，用于命名输出目录；失败时不影响主流程。"""

        try:
            async with httpx.AsyncClient(
                timeout=self.config.timeout_seconds,
                proxy=self.config.request_proxy,
                headers={"User-Agent": random.choice(self.config.user_agents)},
                follow_redirects=True,
            ) as client:
                response = await client.get(product_url)
                response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")
            if soup.title and soup.title.text:
                return unescape(soup.title.text).replace("京东", "").strip("-_ ")
        except Exception as exc:  # 标题不是关键数据，记录警告后降级即可。
            logger.warning("获取商品标题失败，将使用 SKU 命名：%s", exc)
        return ""

    @staticmethod
    def _parse_json_response(text: str) -> dict:
        """解析京东接口 JSON/JSONP 返回。"""

        stripped = text.strip()
        if stripped.startswith("fetchJSON_comment98vv"):
            start = stripped.find("(")
            end = stripped.rfind(")")
            stripped = stripped[start + 1 : end]
        return json.loads(stripped)

    @staticmethod
    def _normalize_image_url(url: str) -> str:
        """补全京东图片协议头并过滤空值。"""

        if not url:
            return ""
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("http://"):
            return "https://" + url[len("http://") :]
        if url.startswith("http"):
            return url
        if url.startswith("jfs/") or url.startswith("s"):
            return "https://img30.360buyimg.com/shaidan/" + url.lstrip("/")
        return ""

    def _sleep_randomly(self) -> None:
        """随机延迟，避免高频请求。"""

        time.sleep(random.uniform(self.config.min_delay_seconds, self.config.max_delay_seconds))
