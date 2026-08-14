"""
Cleaner Module:
清理与预处理原始评论数据，分配标准化 ID 并过滤无效噪声。
"""


def clean_reviews_with_stats(reviews):
    """
    清洗原始评论列表，并返回去重统计信息。

    兼容多种输入格式：
      - dict: {"content": "..."} / {"review": "..."} / {"text": "..."}
      - str:  纯字符串，自动封装为 {"content": item}

    根据 content 字段做完全匹配去重。

    Args:
        reviews (list): 原始评论列表（dict 或 str 混合）
    Returns:
        tuple: (cleaned_reviews, stats)
            cleaned_reviews (list): 清洗后的评论列表（统一含 content + review_id）
            stats (dict): {
                "input_count": int,         # 输入总数
                "valid_count": int,         # 非空评论数（去重前）
                "duplicates_removed": int,  # 被去重的数量
                "remaining": int,           # 最终保留数
            }
    """
    print("Clean Reviews...")

    cleaned_reviews = []
    seen_texts = set()
    running_number = 0

    input_count = len(reviews) if isinstance(reviews, list) else 0
    valid_count = 0

    for review in (reviews or []):

        # ---------- 1. 提取文本内容 ----------
        text = ""

        if isinstance(review, dict):
            # 按优先级尝试多个常见字段名（兼容 JSON / CSV / XLSX 列头）
            text = (
                review.get("content")
                or review.get("review")
                or review.get("text")
                or review.get("comment")
                or review.get("评论")
                or review.get("评论内容")
                or review.get("内容")
                or review.get("正文")
                or ""
            )
        elif isinstance(review, str):
            text = review

        if not isinstance(text, str):
            text = str(text)

        text = text.strip()

        # 空内容直接跳过，不计入有效评论
        if not text:
            continue

        valid_count += 1

        # ---------- 2. content 去重 ----------
        if text in seen_texts:
            continue

        seen_texts.add(text)

        # ---------- 3. 分配稳定 ID ----------
        running_number += 1
        review_id = f"REVIEW-{running_number:03d}"

        # ---------- 4. 统一输出格式 ----------
        # 保留原始 rating 等字段，同时确保 content 字段存在
        if isinstance(review, dict):
            review_copy = dict(review)
        else:
            review_copy = {}

        review_copy["content"] = text
        review_copy["review_id"] = review_id

        # 兼容 CSV/XLSX 的中文 rating 列名
        if "rating" not in review_copy:
            for rkey in ("评分", "打分", "星级", "rating"):
                if rkey in review and review[rkey] is not None:
                    review_copy["rating"] = review[rkey]
                    break

        cleaned_reviews.append(review_copy)

    remaining = len(cleaned_reviews)
    stats = {
        "input_count": input_count,
        "valid_count": valid_count,
        "duplicates_removed": valid_count - remaining,
        "remaining": remaining,
    }

    print(
        f"Cleaned {remaining} reviews "
        f"(input={input_count}, valid={valid_count}, "
        f"duplicates_removed={stats['duplicates_removed']})."
    )
    for r in cleaned_reviews:
        print(f"  {r['review_id']}: {r.get('content','')[:40]}")

    return cleaned_reviews, stats


def clean_reviews(reviews):
    """
    清洗原始评论列表（向后兼容入口）。

    等同于 clean_reviews_with_stats，但只返回清洗后的列表。
    需要去重统计信息请使用 clean_reviews_with_stats。
    """
    cleaned_reviews, _ = clean_reviews_with_stats(reviews)
    return cleaned_reviews
