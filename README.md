# 电商同款评价图自动化下载工具

该项目提供一个可扩展的 Python 后端工具：用户输入本地商品图，程序通过浏览器自动化调用第三方识图页面定位电商商品链接，再进入已支持的平台评价接口抓取“带图评价/买家秀”图片并下载到本地。

> 合规提示：电商平台页面、接口、Cookie 与图片版权均受平台规则和法律约束。请仅在拥有授权、遵守平台 ToS/robots、控制频率的前提下使用。本项目不绕过验证码、滑块或风控；遇到登录/验证时只提供人工登录并保存浏览器状态的机制。

## 核心系统架构设计

```text
本地图片 JPG/PNG
   │
   ▼
ImagePreprocessor（Pillow 校验与可选压缩）
   │
   ▼
VisualSearchProvider（Playwright 以图搜图）
   ├─ BaiduGraphSearchProvider：打开百度识图，上传图片，解析候选电商 URL
   └─ 后续可扩展：Google Lens / 淘宝 / 1688 / 京东原生识图 Provider
   │
   ▼
商品链接筛选（按平台域名和候选顺序选择 Top1）
   │
   ▼
ReviewCrawler（平台评价解析）
   └─ JDReviewCrawler：解析京东商品 ID，调用京东评价分页接口，提取 imageList
   │
   ▼
ImageDownloader（httpx 下载、URL/内容 MD5 去重、限额、随机 UA、延迟、代理）
   │
   ▼
输出目录/商品标题_时间戳/*.jpg
```

### 模块职责

- `config.py`：统一配置随机 User-Agent、代理、超时、延迟、Cookie 存储路径、最大下载数。
- `browser.py`：Playwright 浏览器上下文管理；首次运行可手动登录/验证并保存 Cookie/LocalStorage，后续自动加载。
- `image_utils.py`：本地图片读取、格式校验、图片 URL/内容 MD5 工具。
- `providers/search.py`：以图搜图 Provider 接口及百度识图实现。
- `providers/jd.py`：京东商品 URL 解析、商品标题提取、评价接口分页解析。
- `downloader.py`：评价图批量下载、去重、限额、友好日志。
- `pipeline.py`：串联“输入图片 → 识图 → 同款筛选 → 评价图解析 → 下载”。
- `cli.py`：命令行入口。

## 运行前准备工作

### 1. 安装 Python 依赖

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
playwright install chromium
```

### 2. 首次登录/授权说明

部分平台或识图页面会要求登录、滑块验证或安全验证。本工具不会自动破解验证码。首次运行建议加 `--login`：

```bash
ecom-review-images --image /abs/path/product.jpg --out ./downloads --platform jd --login
```

程序会打开浏览器，请手动完成登录/验证，然后回到终端按 Enter。工具会把 Cookie/LocalStorage 保存到 `.runtime/storage_state.json`；后续运行会自动加载。

### 3. 常规运行

```bash
ecom-review-images \
  --image /abs/path/product.jpg \
  --out ./downloads \
  --platform jd \
  --max-images 50 \
  --min-delay 1.0 \
  --max-delay 3.0
```

如需代理：

```bash
ecom-review-images --image /abs/path/product.png --out ./downloads --platform jd --proxy http://127.0.0.1:7890
```

代理可按用途拆分：

```bash
# 浏览器识图直连，仅评价接口和图片下载走代理
ecom-review-images --image /abs/path/product.png --out ./downloads --platform jd --request-proxy http://127.0.0.1:7890

# 浏览器识图和 HTTP 请求使用不同代理
ecom-review-images --image /abs/path/product.png --out ./downloads --platform jd --browser-proxy http://127.0.0.1:7890 --request-proxy http://127.0.0.1:7891
```

如果出现 `ERR_PROXY_CONNECTION_FAILED`，工具会默认让浏览器识图改为直连自动重试一次，评价接口和下载仍使用 `--request-proxy`/`--proxy`。若在 Docker 或远程环境运行，请注意 `127.0.0.1` 指向运行程序的容器/主机自身，可能需要改用 `host.docker.internal` 或宿主机局域网 IP。可通过 `--no-browser-proxy-fallback` 禁止自动直连重试。

## 当前支持范围

- 以图搜图：百度识图网页上传（Playwright）。页面结构可能变化，若上传控件/结果选择器变化，需要更新 `BaiduGraphSearchProvider` 中的选择器。
- 评价抓取：京东商品评价接口（`club.jd.com`），支持从 `item.jd.com/<sku>.html` 链接提取 SKU 并下载 `imageList` 中的买家秀图片。
- 淘宝/天猫、拼多多、1688：已预留 Provider 扩展点；由于强登录、动态签名和风控策略差异，不在示例实现中绕过其保护机制。
