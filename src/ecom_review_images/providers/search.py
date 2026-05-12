"""以图搜图 Provider 实现。"""

from __future__ import annotations

import logging
from pathlib import Path
from urllib.parse import urlparse

from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from ..browser import BrowserSession
from ..exceptions import ImageSearchError, ProxyConnectionError
from .base import SearchCandidate

logger = logging.getLogger(__name__)

ECOMMERCE_DOMAINS = (
    "jd.com",
    "taobao.com",
    "tmall.com",
    "pinduoduo.com",
    "yangkeduo.com",
    "1688.com",
)


class BaiduGraphSearchProvider:
    """基于百度识图网页的以图搜图实现。

    注意：网页选择器可能随百度页面更新而变化，因此这里采用多组候选选择器，
    并在失败时抛出友好异常，方便维护者定位问题。
    """

    search_url = "https://graph.baidu.com/pcpage/index?tpl_from=pc"

    def __init__(self, browser: BrowserSession, timeout_seconds: float = 20.0) -> None:
        self.browser = browser
        self.timeout_ms = int(timeout_seconds * 1000)

    async def search(self, image_path: Path) -> list[SearchCandidate]:
        page = await self.browser.new_page()
        try:
            logger.info("打开百度识图页面：%s", self.search_url)
            await page.goto(self.search_url, wait_until="domcontentloaded", timeout=self.timeout_ms)

            upload = page.locator("input[type='file']").first
            await upload.set_input_files(str(image_path))
            logger.info("已上传图片，等待识图结果...")

            await page.wait_for_load_state("networkidle", timeout=self.timeout_ms)
            await page.wait_for_timeout(2000)

            links = await page.locator("a[href]").evaluate_all(
                "els => els.map(a => ({href: a.href, text: a.innerText || a.title || ''}))"
            )
            candidates: list[SearchCandidate] = []
            seen: set[str] = set()
            for item in links:
                href = str(item.get("href") or "")
                if not href or href in seen:
                    continue
                host = urlparse(href).netloc.lower()
                if any(domain in host for domain in ECOMMERCE_DOMAINS):
                    seen.add(href)
                    candidates.append(
                        SearchCandidate(
                            url=href,
                            title=str(item.get("text") or "").strip(),
                            score=max(0.0, 1.0 - len(candidates) * 0.05),
                            source="baidu_graph",
                        )
                    )

            if not candidates:
                raise ImageSearchError("识图完成，但未找到支持平台的商品链接")
            logger.info("识图获得 %s 个候选商品", len(candidates))
            return candidates
        except PlaywrightTimeoutError as exc:
            raise ImageSearchError("识图页面加载或上传超时，请检查网络/登录态/页面结构") from exc
        except ImageSearchError:
            raise
        except Exception as exc:
            if "ERR_PROXY_CONNECTION_FAILED" in str(exc):
                raise ProxyConnectionError(
                    "浏览器无法连接代理服务器。请确认代理已启动；若在 Docker/远程环境中运行，127.0.0.1 指向运行容器/主机自身，可能需要改用 host.docker.internal 或局域网 IP。"
                ) from exc
            raise ImageSearchError(f"识图失败：{exc}") from exc
        finally:
            await page.close()
