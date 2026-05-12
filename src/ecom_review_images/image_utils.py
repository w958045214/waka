"""图片校验、预处理和去重工具。"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from urllib.parse import urlparse

from .exceptions import ImageValidationError

SUPPORTED_FORMATS = {"JPEG", "PNG"}


def validate_local_image(image_path: str | Path) -> Path:
    """校验本地绝对路径图片是否存在且为 JPG/PNG。

    使用 Pillow 真正打开图片，而不是只看扩展名，避免把损坏文件传给识图页面。
    """

    path = Path(image_path).expanduser()
    if not path.is_absolute():
        raise ImageValidationError("请传入本地图片的绝对路径")
    if not path.exists() or not path.is_file():
        raise ImageValidationError(f"图片不存在：{path}")
    try:
        from PIL import Image

        with Image.open(path) as img:
            if img.format not in SUPPORTED_FORMATS:
                raise ImageValidationError("仅支持 JPG/JPEG/PNG 图片")
            img.verify()
    except ImageValidationError:
        raise
    except Exception as exc:
        raise ImageValidationError(f"图片无法读取或已损坏：{path}") from exc
    return path


def md5_bytes(data: bytes) -> str:
    """计算二进制内容 MD5，用于内容级去重。"""

    return hashlib.md5(data, usedforsecurity=False).hexdigest()


def md5_text(text: str) -> str:
    """计算字符串 MD5，用于 URL 级去重。"""

    return hashlib.md5(text.encode("utf-8"), usedforsecurity=False).hexdigest()


def safe_filename(value: str, max_length: int = 80) -> str:
    """把商品标题转换为适合作为目录名的安全字符串。"""

    value = re.sub(r"[\\/:*?\"<>|\s]+", "_", value).strip("_")
    return (value or "商品")[0:max_length]


def guess_extension(url: str, content_type: str | None = None) -> str:
    """根据 URL 或 Content-Type 猜测图片扩展名。"""

    if content_type:
        lowered = content_type.lower()
        if "png" in lowered:
            return ".png"
        if "webp" in lowered:
            return ".webp"
    suffix = Path(urlparse(url).path).suffix.lower()
    return suffix if suffix in {".jpg", ".jpeg", ".png", ".webp"} else ".jpg"
