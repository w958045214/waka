"""评价图片下载器。"""

from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

from .config import RuntimeConfig
from .image_utils import guess_extension, md5_bytes, md5_text

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class DownloadResult:
    """下载结果统计。"""

    output_dir: Path
    saved_files: list[Path]
    skipped_duplicate_count: int = 0
    failed_count: int = 0


class ImageDownloader:
    """批量下载评价图片，支持 URL 去重、内容 MD5 去重、限额和代理。"""

    def __init__(self, config: RuntimeConfig) -> None:
        self.config = config

    async def download(self, image_urls: list[str], output_dir: Path) -> DownloadResult:
        """下载图片列表到指定目录。"""

        output_dir.mkdir(parents=True, exist_ok=True)
        saved_files: list[Path] = []
        seen_url_hashes: set[str] = set()
        seen_content_hashes: set[str] = set()
        duplicate_count = 0
        failed_count = 0

        async with httpx.AsyncClient(
            timeout=self.config.timeout_seconds,
            proxy=self.config.request_proxy,
            follow_redirects=True,
        ) as client:
            for url in image_urls:
                if len(saved_files) >= self.config.max_images:
                    break
                url_hash = md5_text(url)
                if url_hash in seen_url_hashes:
                    duplicate_count += 1
                    continue
                seen_url_hashes.add(url_hash)

                try:
                    self._sleep_randomly()
                    headers = {"User-Agent": random.choice(self.config.user_agents), "Referer": "https://www.jd.com/"}
                    response = await client.get(url, headers=headers)
                    response.raise_for_status()
                    content = response.content
                    content_hash = md5_bytes(content)
                    if content_hash in seen_content_hashes:
                        duplicate_count += 1
                        continue
                    seen_content_hashes.add(content_hash)

                    ext = guess_extension(str(response.url), response.headers.get("content-type"))
                    target = output_dir / f"{len(saved_files) + 1:04d}_{content_hash[:12]}{ext}"
                    target.write_bytes(content)
                    saved_files.append(target)
                    logger.info("已下载：%s", target)
                except httpx.TimeoutException:
                    failed_count += 1
                    logger.warning("图片下载超时：%s", url)
                except httpx.HTTPError as exc:
                    failed_count += 1
                    logger.warning("图片下载失败：%s，原因：%s", url, exc)
                except Exception as exc:
                    failed_count += 1
                    logger.warning("保存图片失败：%s，原因：%s", url, exc)

        return DownloadResult(
            output_dir=output_dir,
            saved_files=saved_files,
            skipped_duplicate_count=duplicate_count,
            failed_count=failed_count,
        )

    def _sleep_randomly(self) -> None:
        """随机请求延迟，降低高频访问风险。"""

        time.sleep(random.uniform(self.config.min_delay_seconds, self.config.max_delay_seconds))
