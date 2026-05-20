"""核心业务流水线。"""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from .browser import BrowserSession
from .config import RuntimeConfig
from .downloader import DownloadResult, ImageDownloader
from .exceptions import ImageSearchError, ProxyConnectionError, ReviewParseError
from .image_utils import safe_filename, validate_local_image
from .providers.base import SearchCandidate
from .providers.jd import JD_LOGIN_URL, JDReviewCrawler
from .providers.search import BaiduGraphSearchProvider

logger = logging.getLogger(__name__)


class ReviewImagePipeline:
    """串联图片输入、以图搜图、评价解析和自动下载。"""

    def __init__(self, config: RuntimeConfig) -> None:
        self.config = config

    async def run(self, image_path: str | Path, login_first: bool = False) -> DownloadResult:
        """执行完整流程。"""

        local_image = validate_local_image(image_path)
        logger.info("输入图片校验通过：%s", local_image)

        try:
            product_url = await self._search_product_url(local_image, login_first, self.config)
        except ProxyConnectionError:
            if not self.config.browser_proxy or not self.config.retry_without_browser_proxy:
                raise
            logger.warning(
                "浏览器代理连接失败，将仅本次识图自动改为直连重试；HTTP 下载/评价接口仍按 request_proxy/proxy 配置执行。"
            )
            direct_browser_config = replace(self.config, browser_proxy="")
            product_url = await self._search_product_url(local_image, login_first, direct_browser_config)

        crawler = self._crawler_for_url(product_url)
        review_images = await crawler.fetch_review_images(product_url, self.config.max_images)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        folder_name = f"{safe_filename(review_images.product_title)}_{timestamp}"
        output_dir = self.config.output_dir / folder_name

        downloader = ImageDownloader(self.config)
        result = await downloader.download(review_images.image_urls, output_dir)
        if not result.saved_files:
            raise ReviewParseError("评价图片 URL 已解析，但下载结果为空，请检查网络或图片防盗链")
        logger.info("完成：保存 %s 张图片到 %s", len(result.saved_files), result.output_dir)
        return result

    async def _search_product_url(
        self, local_image: Path, login_first: bool, config: RuntimeConfig
    ) -> str:
        """运行浏览器识图并返回最佳商品链接。"""

        async with BrowserSession(config) as browser:
            if login_first:
                await browser.manual_login_and_save(self._login_url_for_platform())

            search_provider = BaiduGraphSearchProvider(browser, config.timeout_seconds)
            candidates = await search_provider.search(local_image)
            product_url = self._pick_best_candidate(candidates)
            logger.info("选中商品链接：%s", product_url)
            return product_url

    def _pick_best_candidate(self, candidates: list[SearchCandidate]) -> str:
        """根据平台与匹配顺序选择最优商品。"""

        if not candidates:
            raise ImageSearchError("没有可用的识图候选结果")
        platform = self.config.platform.lower()
        for candidate in sorted(candidates, key=lambda item: item.score, reverse=True):
            host = urlparse(candidate.url).netloc.lower()
            if platform == "jd" and "jd.com" in host:
                return candidate.url
        raise ImageSearchError(f"识图结果中没有匹配平台 {self.config.platform} 的商品链接")

    def _crawler_for_url(self, product_url: str) -> JDReviewCrawler:
        """按商品 URL 选择评价抓取器。"""

        if self.config.platform.lower() == "jd" and JDReviewCrawler.can_handle(product_url):
            return JDReviewCrawler(self.config)
        raise ReviewParseError(f"当前仅内置京东评价抓取器，无法处理：{product_url}")

    def _login_url_for_platform(self) -> str:
        """返回平台登录页。"""

        if self.config.platform.lower() == "jd":
            return JD_LOGIN_URL
        return "https://www.baidu.com/"
