"""
Collector Module
负责加载本地示例评论数据或从 App Store 在线抓取评论。

抓取采用"多重抓取源自动切换"机制（Fallback Chain）：
  1. 解析用户输入：
     - apps.apple.com 链接 → 正则提取 country + app_id
     - 纯数字 → iTunes Lookup API（CN 区失败自动 US 区兜底）
     - 名称 → iTunes Search API（CN 区失败自动 US 区兜底）
  2. 抓取源降级链（确保任何网络环境都能产出数据）：
     - 第一优先级：app-store-scraper 库（最稳定、内容最全）
     - 第二优先级：Apple 官方 RSS Feed API（按 country 分区）
     - 第三优先级：sample_data/reviews.json 预载样例数据（兜底，不报错）
  3. 统一返回字段：每条评论均含非空 "content" 键
"""
import json
import os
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

# 统一短超时：3 秒，防止网络卡死导致 UI 无响应
# 只要超过 3 秒没有响应，立马放弃并快速切入预载样例数据
_SEARCH_TIMEOUT = 3    # Search/Lookup API
_RSS_TIMEOUT = 3       # RSS 单页抓取
_SCRAPER_TIMEOUT = 3   # app-store-scraper 抓取超时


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


def _load_sample_reviews_fallback(app_name_hint=""):
    """
    兜底方案：网络彻底失败/限流时，载入 sample_data/reviews.json。

    保证全流程不中断，UI 会提示用户"已启用预载样例数据"。
    返回的评论统一归一化为 {content, title, rating, author} 格式。
    """
    sample_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "sample_data",
        "reviews.json",
    )
    if not os.path.exists(sample_path):
        # 极端兜底：返回最小占位评论
        return [{
            "content": f"无法连接 App Store 抓取 '{app_name_hint}' 的评论，"
            f"且本地样例数据缺失。请检查网络后重试。",
            "title": "网络异常·样例兜底",
            "rating": 3,
            "author": "system",
        }]

    try:
        with open(sample_path, "r", encoding="utf-8") as f:
            raw_reviews = json.load(f)
        # 字段归一化：text/review/comment → content（与 cleaner.py 兼容链一致）
        reviews = []
        for r in raw_reviews:
            if not isinstance(r, dict):
                if isinstance(r, str) and r.strip():
                    reviews.append({
                        "content": r.strip(),
                        "title": f"预载样例·{app_name_hint}",
                        "rating": 0,
                        "author": "system",
                    })
                continue
            content = (
                r.get("content")
                or r.get("review")
                or r.get("text")
                or r.get("comment")
                or ""
            )
            content = str(content).strip()
            if not content:
                continue
            reviews.append({
                "content": content,
                "title": str(r.get("title") or f"预载样例·{app_name_hint}").strip(),
                "rating": int(r.get("rating", 0) or 0),
                "author": str(r.get("author") or "system").strip(),
            })
        return reviews
    except Exception as e:
        return [{
            "content": f"读取样例数据失败：{e}",
            "title": "样例读取失败",
            "rating": 3,
            "author": "system",
        }]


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


def _lookup_app_id(app_id, country):
    """
    用 iTunes Lookup API 校验 App ID 并拿 trackName。
    超时 _SEARCH_TIMEOUT 秒。
    """
    url = "https://itunes.apple.com/lookup"
    params = {"id": app_id, "country": country}
    resp = requests.get(url, params=params, headers=_HEADERS, timeout=_SEARCH_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    results = data.get("results", [])
    if not results:
        return None
    first = results[0]
    track_id = first.get("trackId")
    track_name = (
        first.get("trackName")
        or first.get("trackCensoredName")
        or None
    )
    if not track_id:
        return None
    return str(track_id), str(track_name or app_id)


def _search_app_by_name(name, country):
    """
    用 iTunes Search API 按名称搜索应用。
    超时 _SEARCH_TIMEOUT 秒。
    """
    url = "https://itunes.apple.com/search"
    params = {
        "term": name,
        "country": country,
        "entity": "software",
        "limit": 1,
    }
    resp = requests.get(url, params=params, headers=_HEADERS, timeout=_SEARCH_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    results = data.get("results", [])
    if not results:
        return None
    first = results[0]
    track_id = first.get("trackId")
    track_name = (
        first.get("trackName")
        or first.get("trackCensoredName")
        or name
    )
    if not track_id:
        return None
    return str(track_id), str(track_name)


def _resolve_app(user_input):
    """
    用 iTunes 官方 API 把用户输入解析为 (app_id, track_name, country)。

    优先级：
      1. apps.apple.com URL  → 正则提取 country + id → Lookup 校验并拿名称
      2. 纯数字 App ID       → Lookup API（CN 区失败自动 US 区兜底）
      3. 应用名称             → Search API（CN 区失败自动 US 区兜底）

    Returns:
        (app_id: str, track_name: str, country: str)

    Raises:
        ValueError: CN+US 两区都未找到相关应用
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
            result = _lookup_app_id(app_id, country)
            if result:
                track_name = result[1]
        except Exception:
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
                    f"继续抓取尝试"
                )
            else:
                track_name = f"App-{app_id}"

        return str(app_id), str(track_name), country

    # ---------- 2. 纯数字：Lookup API，CN 失败自动 US 兜底 ----------
    if user_input.isdigit():
        # 先 CN 区
        try:
            result = _lookup_app_id(user_input, "cn")
            if result:
                print(f"[Lookup(CN)] app_id={result[0]}, name={result[1]}")
                return result[0], result[1], "cn"
        except Exception as e:
            print(f"[Lookup(CN)] 失败：{e}")

        # CN 失败 → US 区兜底
        try:
            result = _lookup_app_id(user_input, "us")
            if result:
                print(f"[Lookup(US 兜底)] app_id={result[0]}, name={result[1]}")
                return result[0], result[1], "us"
        except Exception as e:
            print(f"[Lookup(US 兜底)] 失败：{e}")

        raise ValueError(
            f"未在 CN/US 区 App Store 中找到 App ID '{user_input}'。"
            f"请检查 ID 是否正确。"
        )

    # ---------- 3. 名称：Search API，CN 失败自动 US 兜底 ----------
    # 先 CN 区
    try:
        result = _search_app_by_name(user_input, "cn")
        if result:
            print(f"[Search(CN)] app_id={result[0]}, name={result[1]}")
            return result[0], result[1], "cn"
    except Exception as e:
        print(f"[Search(CN)] 失败：{e}")

    # CN 失败 → US 区兜底
    try:
        result = _search_app_by_name(user_input, "us")
        if result:
            print(f"[Search(US 兜底)] app_id={result[0]}, name={result[1]}")
            return result[0], result[1], "us"
    except Exception as e:
        print(f"[Search(US 兜底)] 失败：{e}")

    raise ValueError(
        f"未在 CN/US 区 App Store 中找到应用 '{user_input}'。"
        f"请检查名称是否正确，或尝试使用 App ID / apps.apple.com 链接。"
    )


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
    超时 _RSS_TIMEOUT 秒。
    """
    country_lc = str(country).lower() or "cn"
    url = (
        f"https://itunes.apple.com/{country_lc}/rss/customerreviews"
        f"/page={page}/id={app_id}/sortBy=mostRecent/json"
    )

    last_exc = None
    for attempt in range(1, _RATE_LIMIT_MAX_RETRIES + 1):
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=_RSS_TIMEOUT)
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


def _fetch_rss_reviews(app_id, count, country):
    """
    用 Apple 官方 RSS API 分页抓取评论。

    每页 50 条，最多 10 页（500 条）。
    失败/超时返回空列表（由调用方决定是否降级）。
    """
    pages_needed = min(
        (count + _RSS_PAGE_SIZE - 1) // _RSS_PAGE_SIZE,
        _RSS_MAX_PAGES,
    )

    reviews = []
    for page in range(1, pages_needed + 1):
        try:
            page_reviews = _fetch_reviews_page(app_id, page, country=country)
        except RateLimitError:
            # 限流：向上抛出，让 fetch_app_reviews 决定是否走兜底
            raise
        except requests.exceptions.HTTPError as e:
            # page>1 超出 Apple 上限返回 400，属正常边界
            status = getattr(e.response, "status_code", None)
            if page == 1:
                print(f"[RSS {country.upper()}] 第 1 页 HTTP {status}，停止 RSS")
                return []
            break
        except requests.exceptions.RequestException as e:
            print(f"[RSS {country.upper()}] page={page} 网络异常：{e}")
            return []

        if not page_reviews:
            break

        reviews.extend(page_reviews)
        if len(reviews) >= count:
            break

    return reviews


def _fetch_via_app_store_scraper(app_id, track_name, count, country):
    """
    第一优先级：使用 app-store-scraper 抓取评论。

    返回统一字段（含非空 content）的评论列表；失败时返回空列表。
    """
    try:
        from app_store_scraper import AppStore
    except ImportError:
        print("[Scraper] app-store-scraper 未安装，跳过此降级路径。")
        return []

    try:
        import threading

        country_lc = str(country).lower() or "cn"
        app = AppStore(
            country=country_lc,
            app_name=str(track_name),
            app_id=int(app_id),
        )

        # 用线程封装实现超时控制（app-store-scraper 原生不支持 timeout）
        result_holder = {}

        def _do_scrape():
            try:
                app.review(how_many=count, sleep=0.1)
                result_holder["reviews"] = getattr(app, "reviews", []) or []
            except Exception as e:
                result_holder["error"] = e

        t = threading.Thread(target=_do_scrape, daemon=True)
        t.start()
        t.join(timeout=_SCRAPER_TIMEOUT)

        if t.is_alive():
            # 超时：放弃 scraper，快速降级
            print(f"[Scraper] 超时（{_SCRAPER_TIMEOUT}s），放弃并降级")
            return []

        if "error" in result_holder:
            print(f"[Scraper] app-store-scraper({country}) 抓取失败：{result_holder['error']}")
            return []

        raw_reviews = result_holder.get("reviews", [])
    except Exception as e:
        print(f"[Scraper] app-store-scraper({country}) 初始化失败：{e}")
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
    从 App Store 在线抓取指定应用的评论（多重抓取源自动切换）。

    Fallback Chain:
      1. app-store-scraper（最稳定，内容最全）
      2. Apple 官方 RSS Feed API（按解析出的 country 分区）
      3. sample_data/reviews.json 预载样例数据（兜底，不报错）

    Args:
        user_input: apps.apple.com 链接 / 应用名称 / App ID
        count:       抓取评论数量（默认 50）

    Returns:
        tuple (reviews, meta):
            reviews (list): [{"content": str, "title": str, "rating": int, "author": str}, ...]
            meta (dict): {
                "data_source": "scraper" | "rss" | "sample_fallback",
                "app_id": str,
                "track_name": str,
                "country": str,
                "fallback_reason": str (仅 sample_fallback 时有值),
            }

    Raises:
        ValueError: 仅当 _resolve_app 在 CN+US 两区都搜不到应用时
    """
    # 1. 解析 app（URL → 纯数字 → 名称检索；CN 失败自动 US 兜底）
    # 若解析失败（应用不存在/网络不通），直接走 sample_data 兜底，不 crash
    try:
        app_id, track_name, country = _resolve_app(user_input)
    except (ValueError, Exception) as e:
        # 解析完全失败：网络异常或应用不存在 → 兜底 sample_data
        print(f"[Resolve] 应用解析失败，直接兜底 sample_data：{e}")
        reviews = _load_sample_reviews_fallback(str(user_input))
        return reviews, {
            "data_source": "sample_fallback",
            "app_id": "unknown",
            "track_name": str(user_input),
            "country": "unknown",
            "fallback_reason": f"应用解析失败（{type(e).__name__}）：{e}",
        }

    print(
        f"Fetching reviews: app_id={app_id}, name={track_name}, "
        f"country={country.upper()}, count={count}"
    )

    count = max(1, int(count))
    meta = {
        "data_source": "unknown",
        "app_id": app_id,
        "track_name": track_name,
        "country": country,
        "fallback_reason": "",
    }

    # ---------- 2. 第一优先级：app-store-scraper ----------
    reviews = _fetch_via_app_store_scraper(app_id, track_name, count, country)
    if reviews:
        meta["data_source"] = "scraper"
        reviews = [r for r in reviews if r.get("content")][:count]
        print(f"[Scraper] 成功抓取 {len(reviews)} 条评论 ({country.upper()})")
        return reviews, meta
    print(f"[Scraper] 0 条评论，降级 RSS...")

    # ---------- 3. 第二优先级：Apple RSS Feed API ----------
    try:
        reviews = _fetch_rss_reviews(app_id, count, country)
        if reviews:
            meta["data_source"] = "rss"
            reviews = [r for r in reviews if r.get("content")][:count]
            print(f"[RSS] 成功抓取 {len(reviews)} 条评论 ({country.upper()})")
            return reviews, meta
        print(f"[RSS] 0 条评论，降级 sample_data...")
        meta["fallback_reason"] = f"RSS 与 scraper 均无 '{track_name}' 评论数据"
    except RateLimitError as e:
        print(f"[RSS] 触发限流，降级 sample_data... ({e})")
        meta["fallback_reason"] = f"App Store 触发限流（HTTP 429）：{e}"
    except Exception as e:
        print(f"[RSS] 网络异常，降级 sample_data... ({e})")
        meta["fallback_reason"] = f"网络异常：{e}"

    # ---------- 4. 第三优先级：sample_data 兜底 ----------
    reviews = _load_sample_reviews_fallback(track_name)
    meta["data_source"] = "sample_fallback"
    reviews = [r for r in reviews if r.get("content")][:count]
    print(f"[Sample Fallback] 载入 {len(reviews)} 条预载样例数据")
    return reviews, meta
