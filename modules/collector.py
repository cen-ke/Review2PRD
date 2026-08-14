"""
Collector Module
负责加载本地示例评论数据或从数据源采集评论。
"""
import json

def collect_reviews():
    print("Collect Reviews...")

    with open("sample_data/reviews.json", "r", encoding="utf-8") as file:
        reviews = json.load(file)

    print(f"Loaded {len(reviews)} reviews.")
    return reviews