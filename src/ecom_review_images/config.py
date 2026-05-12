"""运行配置与反爬友好策略。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0 Safari/537.36",
]


@dataclass(slots=True)
class RuntimeConfig:
    """全局运行配置。

    这些字段集中体现反爬虫和稳定性设计：随机 UA、请求间隔、超时、代理、
    Cookie/LocalStorage 持久化，以及单商品最大下载数。
    """

    output_dir: Path
    platform: str = "jd"
    max_images: int = 50
    timeout_seconds: float = 20.0
    min_delay_seconds: float = 1.0
    max_delay_seconds: float = 3.0
    proxy: str | None = None
    browser_proxy: str | None = None
    request_proxy: str | None = None
    retry_without_browser_proxy: bool = True
    headless: bool = False
    storage_state_path: Path = Path(".runtime/storage_state.json")
    user_agents: list[str] = field(default_factory=lambda: USER_AGENTS.copy())

    def __post_init__(self) -> None:
        self.output_dir = Path(self.output_dir).expanduser().resolve()
        self.storage_state_path = Path(self.storage_state_path).expanduser().resolve()
        if self.browser_proxy is None:
            self.browser_proxy = self.proxy
        if self.request_proxy is None:
            self.request_proxy = self.proxy
        if self.max_images <= 0:
            raise ValueError("max_images 必须大于 0")
        if self.min_delay_seconds < 0 or self.max_delay_seconds < self.min_delay_seconds:
            raise ValueError("请求延迟配置不合法")
