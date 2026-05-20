"""命令行入口。"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from .config import RuntimeConfig
from .exceptions import EcomImageToolError
from .logging_utils import setup_logging


def build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。"""

    parser = argparse.ArgumentParser(description="电商同款评价图自动化下载工具")
    parser.add_argument("--image", required=True, help="本地商品图片绝对路径，支持 JPG/PNG")
    parser.add_argument("--out", required=True, help="图片下载输出目录")
    parser.add_argument("--platform", default="jd", choices=["jd"], help="目标电商平台，当前内置 jd")
    parser.add_argument("--max-images", type=int, default=50, help="每款商品最多下载图片数")
    parser.add_argument("--proxy", default=None, help="通用代理地址，同时用于浏览器识图和 HTTP 请求，例如 http://127.0.0.1:7890")
    parser.add_argument("--browser-proxy", default=None, help="仅浏览器/以图搜图使用的代理；不传则沿用 --proxy")
    parser.add_argument("--request-proxy", default=None, help="仅评价接口和图片下载使用的代理；不传则沿用 --proxy")
    parser.add_argument("--no-browser-proxy-fallback", action="store_true", help="浏览器代理连接失败时不自动直连重试")
    parser.add_argument("--min-delay", type=float, default=1.0, help="最小请求延迟秒数")
    parser.add_argument("--max-delay", type=float, default=3.0, help="最大请求延迟秒数")
    parser.add_argument("--timeout", type=float, default=20.0, help="请求/浏览器超时秒数")
    parser.add_argument("--storage-state", default=".runtime/storage_state.json", help="Cookie/LocalStorage 保存路径")
    parser.add_argument("--login", action="store_true", help="首次运行时打开浏览器人工登录并保存 Cookie")
    parser.add_argument("--headless", action="store_true", help="无头模式；首次登录不建议开启")
    parser.add_argument("--verbose", action="store_true", help="输出调试日志")
    return parser


async def async_main() -> int:
    """异步 CLI 主函数。"""

    parser = build_parser()
    args = parser.parse_args()
    setup_logging(args.verbose)

    config = RuntimeConfig(
        output_dir=Path(args.out),
        platform=args.platform,
        max_images=args.max_images,
        timeout_seconds=args.timeout,
        min_delay_seconds=args.min_delay,
        max_delay_seconds=args.max_delay,
        proxy=args.proxy,
        browser_proxy=args.browser_proxy,
        request_proxy=args.request_proxy,
        retry_without_browser_proxy=not args.no_browser_proxy_fallback,
        headless=args.headless,
        storage_state_path=Path(args.storage_state),
    )
    # 延迟导入流水线，保证 --help 等基础命令不依赖 Playwright 已安装。
    from .pipeline import ReviewImagePipeline

    pipeline = ReviewImagePipeline(config)
    try:
        result = await pipeline.run(args.image, login_first=args.login)
    except EcomImageToolError as exc:
        print(f"运行失败：{exc}")
        return 2
    except KeyboardInterrupt:
        print("用户中断运行")
        return 130

    print(f"下载完成：{len(result.saved_files)} 张图片")
    print(f"输出目录：{result.output_dir}")
    print(f"去重跳过：{result.skipped_duplicate_count}，失败：{result.failed_count}")
    return 0


def main() -> None:
    """同步入口，供 console_scripts 调用。"""

    raise SystemExit(asyncio.run(async_main()))


if __name__ == "__main__":
    main()
