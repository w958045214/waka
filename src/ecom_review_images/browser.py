"""Playwright 浏览器会话管理。"""

from __future__ import annotations

import logging
import random
from pathlib import Path

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from .config import RuntimeConfig

logger = logging.getLogger(__name__)


class BrowserSession:
    """封装 Playwright 上下文，负责代理、随机 UA 和登录态持久化。"""

    def __init__(self, config: RuntimeConfig) -> None:
        self.config = config
        self._playwright = None
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None

    async def __aenter__(self) -> BrowserSession:
        self._playwright = await async_playwright().start()
        launch_kwargs = {"headless": self.config.headless}
        if self.config.browser_proxy:
            launch_kwargs["proxy"] = {"server": self.config.browser_proxy}
            logger.info("浏览器将使用代理：%s", self.config.browser_proxy)
        self.browser = await self._playwright.chromium.launch(**launch_kwargs)

        state_path = self.config.storage_state_path
        context_kwargs = {
            "user_agent": random.choice(self.config.user_agents),
            "viewport": {"width": 1366, "height": 900},
        }
        if state_path.exists():
            context_kwargs["storage_state"] = str(state_path)
            logger.info("已加载浏览器登录态：%s", state_path)
        self.context = await self.browser.new_context(**context_kwargs)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:  # noqa: ANN001
        if self.context:
            await self.context.close()
        if self.browser:
            await self.browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def new_page(self) -> Page:
        """创建新页面。"""

        if not self.context:
            raise RuntimeError("浏览器上下文尚未初始化")
        return await self.context.new_page()

    async def manual_login_and_save(self, login_url: str) -> None:
        """首次运行时人工登录/验证并保存 Cookie 与 LocalStorage。

        这里刻意不自动破解滑块或验证码；用户在真实浏览器窗口中完成授权后，
        程序只负责保存浏览器状态，便于后续复用。
        """

        page = await self.new_page()
        await page.goto(login_url, wait_until="domcontentloaded", timeout=int(self.config.timeout_seconds * 1000))
        logger.info("请在打开的浏览器中完成登录/验证，完成后回到终端按 Enter。")
        await self._wait_for_enter()
        await self.save_storage_state()
        await page.close()

    async def save_storage_state(self) -> None:
        """保存 Cookie/LocalStorage 到本地文件。"""

        if not self.context:
            raise RuntimeError("浏览器上下文尚未初始化")
        path = Path(self.config.storage_state_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        await self.context.storage_state(path=str(path))
        logger.info("已保存浏览器登录态：%s", path)

    async def _wait_for_enter(self) -> None:
        """异步等待用户按 Enter，避免阻塞事件循环。"""

        import asyncio

        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, input)
