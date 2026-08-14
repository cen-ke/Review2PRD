"""
Collector Module
负责加载本地示例评论数据或从 App Store 在线抓取评论。

抓取采用“先检索后抓取”机制：
  1. 解析用户输入：
     - apps.apple.com 链接 → 正则提取 country + app_id，再 Lookup 拿名称
     - 纯数字 → iTunes Lookup API（默认 cn 区）
     - 名称 → iTunes Search API（默认 cn 区）
  2. 优先使用 Apple 官方 RSS API（按提取到的 country 选择分区）抓评论
  3. 若 RSS 无数据，降级调用 app-store-scraper（同样按 country 选择地区）
  4. 统一返回字段：每条评论均含非空 "content" 键
"""
import json
import re
import time
import requests

# Apple 部分接口对默认 UA 敏感，统一带浏览器 UA
_HEADERS = {"User-Agent": "Mozilla/5.0"}

# Apple RSS 单页最多 50 条，且最多 10 页（即 500 条上限）
_RSS_PAGE_SIZE = 50
_RSS_MAX_PAGES = 10

# HTTP 429 限流最大重试次数与默认退避
_RATE_LIMIT_MAX_RETRIES = 3
_RATE_LIMIT_DEFAULT_BACKOFF = 5  # 秒


class RateLimitError(Exception):
    """Apple 接口触发 HTTP 429 限流。"""

    def __init__(self, retry_after, attempts):
        self.retry_after = retry_after
        self.attempts = attempts
        super().__init__(
            f"App Store 接口触发限流（HTTP 429），"
            f"已重试 {attempts} 次仍失败。"
            f"建议稍后再试或减少抓取数量。"
        )


def collect_reviews():
    """加载本地示例评论。"""
    print("Collect Reviews...")

    with open("sample_data/reviews.json", "r", encoding="utf-8") as file:
        reviews = json.load(file)

    print(f"Loaded {len(reviews)} reviews.")
    return reviews


def _parse_appstore_url(text):
    """
    从字符串中解析 apps.apple.com 链接，提取 country 与 app_id。

    支持 URL 示例：
      https://apps.apple.com/us/app/workout-for-women-home-gym/id939285684
      https://apps.apple.com/cn/app/抖音/id1142110895?l=en-GB
      https://apps.apple.com/jp/app/line/id443904275

    Returns:
        tuple (country: str, app_id: str) 或 None（非 URL 输入）
    """
    text = str(text).strip()
    # apps.apple.com / {2字母国家码} / app / ...slug... / id{数字}
    m = re.search(
        r"apps\.apple\.com/(?P<country>[a-z]{2})/app/(?:[^/?#\s]+/)*id(?P<app_id>\d+)",
        text,
        re.IGNORECASE,
    )
    if not m:
        return None

    country = m.group("country").lower()
    app_id = m.group("app_id")
    print(f"[URL] detected: country={country}, app_id={app_id}")
    return country, app_id


def _resolve_app(user_input):
    """
    用 iTunes 官方 API 把用户输入解析为 (app_id, track_name, country)。

    优先级：
      1. apps.apple.com URL  → 正则提取 country + id → Lookup 校验并拿名称
      2. 纯数字 App ID       → 默认 cn 区 Lookup API
      3. 应用名称             → 默认 cn 区 Search API

    Returns:
        (app_id: str, track_name: str, country: str)

    Raises:
        ValueError: 未在指定地区 App Store 中找到相关应用
    """
    user_input = str(user_input).strip()
    if not user_input:
        raise ValueError("应用名称不能为空。")

    # ---------- 1. apps.apple.com URL：用 URL 里的 country + id ----------
    url_info = _parse_appstore_url(user_input)
    if url_info is not None:
        country, app_id = url_info

        # 1a. 先尝试 Lookup 拿官方 trackName
        track_name = None
        try:
            lookup_url = "https://itunes.apple.com/lookup"
            params = {"id": app_id, "country": country}
            resp = requests.get(lookup_url, params=params, headers=_HEADERS, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            results = data.get("results", [])
            if results:
                first = results[0]
                track_name = (
                    first.get("trackName")
                    or first.get("trackCensoredName")
                    or None
                )
        except Exception:
            # Lookup 网络问题忽略，走兜底路径
            pass

        # 1b. Lookup 没拿到名称：从 URL slug 推断 app_name
        if not track_name:
            m2 = re.search(
                r"/app/(?P<slug>[^/?#\s]+)/id" + re.escape(app_id),
                user_input,
                re.IGNORECASE,
            )
            if m2:
                track_name = m2.group("slug").replace("-", " ").title()
                print(
                    f"[URL] Lookup({country}) 无结果，用 URL slug 推断 name={track_name!r}，"
                    f"继续 RSS / scraper 尝试"
                )
            else:
                track_name = f"App-{app_id}"

        return str(app_id), str(track_name), country

    # ---------- 2. 纯数字：默认 cn 区 Lookup API ----------
    if user_input.isdigit():
        country = "cn"
        url = "https://itunes.apple.com/lookup"
        params = {"id": user_input, "country": country}
        resp = requests.get(url, params=params, headers=_HEADERS, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results", [])
        if not results:
            raise ValueError(
                f"未在 CN 区 App Store 中找到相关应用，请检查输入"
                f"（App ID '{user_input}' 无匹配结果）。"
            )
        first = results[0]
        track_id = first.get("trackId")
        track_name = (
            first.get("trackName")
            or first.get("trackCensoredName")
            or user_input
        )
        if not track_id:
            raise ValueError(
                f"应用 ID '{user_input}' 缺少 trackId，无法抓取评论。"
            )
        print(f"[Lookup({country})] app_id={track_id}, name={track_name}")
        return str(track_id), str(track_name), country

    # ---------- 3. 名称：默认 cn 区 Search API ----------
    country = "cn"
    url = "https://itunes.apple.com/search"
    params = {
        "term": user_input,
        "country": country,
        "entity": "software",
        "limit": 1,
    }
    resp = requests.get(url, params=params, headers=_HEADERS, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    results = data.get("results", [])
    if not results:
        raise ValueError(
            f"未在 CN 区 App Store 中找到相关应用，请检查输入"
            f"（搜索 '{user_input}' 无结果）。"
        )
    first = results[0]
    track_id = first.get("trackId")
    track_name = (
        first.get("trackName")
        or first.get("trackCensoredName")
        or user_input
    )
    if not track_id:
        raise ValueError(
            f"应用 '{user_input}' 缺少 trackId，无法抓取评论。"
        )
    print(f"[Search({country})] app_id={track_id}, name={track_name}")
    return str(track_id), str(track_name), country


def _parse_rss_entry(entry):
    """
    将一条 RSS entry 规范化为统一格式的评论 dict。
    确保 content 为非空字符串。
    """
    content_obj = entry.get("content") or {}
    content = ""
    if isinstance(content_obj, dict):
        content = content_obj.get("label", "") or ""
    elif isinstance(content_obj, str):
        content = content_obj

    title_obj = entry.get("title") or {}
    title = ""
    if isinstance(title_obj, dict):
        title = title_obj.get("label", "") or ""
    elif isinstance(title_obj, str):
        title = title_obj

    rating_obj = entry.get("im:rating") or {}
    rating_val = "0"
    if isinstance(rating_obj, dict):
        rating_val = rating_obj.get("label", "0") or "0"
    elif isinstance(rating_obj, str):
        rating_val = rating_obj

    author_obj = entry.get("author") or {}
    author_name = ""
    if isinstance(author_obj, dict):
        name_obj = author_obj.get("name") or {}
        if isinstance(name_obj, dict):
            author_name = name_obj.get("label", "") or ""

    return {
        "content": str(content).strip(),
        "title": str(title).strip(),
        "rating": int(rating_val) if str(rating_val).isdigit() else 0,
        "author": str(author_name).strip(),
    }


def _fetch_reviews_page(app_id, page, country="cn"):
    """
    用 Apple 官方 RSS API（按指定 country 分区）抓取一页评论。

    URL 格式：
        https://itunes.apple.com/{country}/rss/customerreviews/
        page={page}/id={app_id}/sortBy=mostRecent/json

    Apple 限制最多 10 页（500 条）。超过会返回 HTTP 400。
    遇到 HTTP 429 限流时，按 Retry-After 头退避重试最多 3 次。
    """
    country_lc = str(country).lower() or "cn"
    url = (
        f"https://itunes.apple.com/{country_lc}/rss/customerreviews"
        f"/page={page}/id={app_id}/sortBy=mostRecent/json"
    )

    last_exc = None
    for attempt in range(1, _RATE_LIMIT_MAX_RETRIES + 1):
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=30)
            # 429 限流特殊处理
            if resp.status_code == 429:
                retry_after = 0
                try:
                    retry_after = int(resp.headers.get("Retry-After", "0") or "0")
                except ValueError:
                    retry_after = 0
                wait = retry_after if retry_after > 0 else _RATE_LIMIT_DEFAULT_BACKOFF * attempt
                print(
                    f"[RSS {country.upper()}] HTTP 429 限流，"
                    f"第 {attempt}/{_RATE_LIMIT_MAX_RETRIES} 次重试，"
                    f"等待 {wait}s..."
                )
                last_exc = RateLimitError(retry_after, attempt)
                time.sleep(wait)
                continue
            resp.raise_for_status()
            data = resp.json()
            entries = data.get("feed", {}).get("entry", [])
            break
        except requests.exceptions.RequestException as e:
            # 非限流类网络异常：直接抛出（由调用方处理分页边界）
            if isinstance(e, requests.exceptions.HTTPError) and e.response.status_code == 429:
                continue
            raise
    else:
        # 重试用尽
        raise last_exc or RateLimitError(0, _RATE_LIMIT_MAX_RETRIES)

    # 单条评论时 RSS 会返回 dict 而非 list
    if isinstance(entries, dict):
        entries = [entries]

    reviews = []
    for entry in entries:
        # 跳过 App 元数据条目（没有 im:rating 字段）
        if not entry.get("im:rating"):
            continue
        review = _parse_rss_entry(entry)
        if review["content"]:
            reviews.append(review)
    return reviews


def _fallback_app_store_scraper(app_id, track_name, count, country="cn"):
    """
    降级方案：使用 app-store-scraper 抓取评论。

    仅在 RSS API 返回 0 条时调用。
    返回统一字段（含非空 content）的评论列表；失败时返回空列表。
    """
    try:
        from app_store_scraper import AppStore
    except ImportError:
        print("[Fallback] app-store-scraper 未安装，跳过降级。")
        return []

    try:
        country_lc = str(country).lower() or "cn"
        app = AppStore(
            country=country_lc,
            app_name=str(track_name),
            app_id=int(app_id),
        )
        # how_many 取需要数量，sleep 避免被限流
        app.review(how_many=count, sleep=0.1)
        raw_reviews = getattr(app, "reviews", []) or []
    except Exception as e:
        print(f"[Fallback] app-store-scraper({country}) 抓取失败：{e}")
        return []

    reviews = []
    for item in raw_reviews:
        # app-store-scraper 字段：review / title / rating / userName
        content = (
            item.get("review")
            or item.get("content")
            or item.get("text")
            or ""
        )
        content = str(content).strip()
        if not content:
            continue
        reviews.append({
            "content": content,
            "title": str(item.get("title", "") or "").strip(),
            "rating": int(item["rating"]) if str(item.get("rating", "0")).isdigit() else 0,
            "author": str(item.get("userName", "") or "").strip(),
        })
    return reviews


def fetch_app_reviews(user_input, count=50):
    """
    从 App Store 在线抓取指定应用的评论。

    流程：
      1. _resolve_app 解析用户输入 → (app_id, track_name, country)
         - apps.apple.com URL：优先用链接中的 country
         - 纯数字 / 名称：默认使用 cn 区
      2. Apple RSS API 分页抓取（每页 50 条，最多 10 页）
      3. 若 RSS 0 条 → 降级 app-store-scraper（同样按 country 分区）
      4. 规范化字段，确保每条评论含非空 "content"

    Args:
        user_input: apps.apple.com 链接 / 应用名称 / App ID（如 1142110895）
        count:       抓取评论数量（默认 50，上限 500）

    Returns:
        list: [{"content": str, "title": str, "rating": int, "author": str}, ...]

    Raises:
        ValueError: 未找到应用 / 两种方式都未抓到评论
        Exception:  网络错误
    """
    # 1. 解析 app（URL → 纯数字 → 名称检索）
    app_id, track_name, country = _resolve_app(user_input)
    print(f"Fetching reviews: app_id={app_id}, name={track_name}, country={country.upper()}, count={count}")

    # 2. RSS 分页抓取
    count = max(1, int(count))
    pages_needed = min(
        (count + _RSS_PAGE_SIZE - 1) // _RSS_PAGE_SIZE,
        _RSS_MAX_PAGES,
    )

    reviews = []
    for page in range(1, pages_needed + 1):
        try:
            page_reviews = _fetch_reviews_page(app_id, page, country=country)
        except RateLimitError:
            # 限流：直接向上抛出，让 UI 提示用户
            raise
        except requests.exceptions.HTTPError as e:
            # page>1 超出 Apple 上限返回 400，属正常边界，直接停止分页
            status = getattr(e.response, "status_code", None)
            if page == 1:
                raise ValueError(
                    f"抓取评论失败（HTTP {status}, {country.upper()} 区），"
                    f"请确认 App ID '{app_id}' 是否正确支持该地区。"
                ) from e
            break
        except requests.exceptions.RequestException as e:
            if page == 1:
                raise
            break

        if not page_reviews:
            break

        reviews.extend(page_reviews)
        if len(reviews) >= count:
            break

    # 3. RSS 无数据 → 降级 app-store-scraper
    if not reviews:
        print(f"[RSS {country.upper()}] 0 条评论，降级 app-store-scraper 重试...")
        reviews = _fallback_app_store_scraper(app_id, track_name, count, country=country)

    # 4. 规范化与截断
    reviews = [r for r in reviews if r.get("content")]
    reviews = reviews[:count]

    if not reviews:
        raise ValueError(
            f"未抓取到 '{track_name}'（app_id={app_id}, {country.upper()} 区）的评论，"
            f"RSS 与 app-store-scraper 均无结果，请确认应用名称或 ID 是否正确。"
        )

    print(f"Fetched {len(reviews)} reviews from App Store ({country.upper()}).")
    return reviews
