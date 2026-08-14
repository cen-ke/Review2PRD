"""
Cleaner Module:
清理与预处理原始评论数据，分配标准化 ID 并过滤无效噪声。
"""
def clean_reviews(reviews):
    """
    清洗原始 JSON 评论列表。
    
    Args:
        reviews (list): 原始评论字典列表
    Returns:
        list: 清洗后的评论列表（包含结构化字段与唯一 review_id）
    """
    print("Clean Reviews...")

    cleaned_reviews = []
    seen_texts = set()
    running_number = 0

    for review in reviews:
        if not isinstance(review, dict):
            continue

        text = review.get("text", "").strip()

        if not text:
            continue

        if text in seen_texts:
            continue

        seen_texts.add(text)

        # 如果源数据里已经有 review_id / id，保留；
        # 否则基于清理后的顺序分配稳定的 REVIEW-NNN id。
        # 保留原值并以 review_id 作为统一字段，
        # 这样 analyzer / PRD / testcase 都引用同一个 key。
        existing_id = (
            review.get("review_id")
            or review.get("id")
        )

        if existing_id is not None and str(existing_id).strip() != "":
            review_id = existing_id
        else:
            running_number += 1
            review_id = f"REVIEW-{running_number:03d}"

        # 拷贝一份，避免污染原始对象
        review_copy = dict(review)
        review_copy["review_id"] = review_id

        cleaned_reviews.append(review_copy)

    print(f"Cleaned {len(cleaned_reviews)} reviews.")
    for r in cleaned_reviews:
        print(f"  {r['review_id']}: {r.get('text','')[:40]}")

    return cleaned_reviews