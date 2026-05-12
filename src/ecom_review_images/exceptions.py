"""业务异常定义。"""


class EcomImageToolError(Exception):
    """工具基础异常。"""


class ImageValidationError(EcomImageToolError):
    """输入图片不存在、格式不支持或无法读取。"""


class ImageSearchError(EcomImageToolError):
    """以图搜图失败或没有找到候选商品。"""


class ReviewParseError(EcomImageToolError):
    """商品评价解析失败。"""


class ProxyConnectionError(ImageSearchError):
    """代理服务器不可连接导致浏览器或网络请求失败。"""


class NoReviewImagesError(EcomImageToolError):
    """评价区没有可下载图片。"""
