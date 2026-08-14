"""
Analyzer Module
调用 LLM 深度分析评论，归纳用户痛点与业务 Finding。
"""
import os
import json
from dotenv import load_dotenv
from openai import OpenAI

from .traceability import normalize_review_ids_in_findings

load_dotenv()
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com"
)

def analyze_reviews(reviews, analysis_goal=None):
    """
    分析清洗后的评论数据，提取结构化的 AI Findings。

    Args:
        reviews (list):     清洗后的评论列表
        analysis_goal (str): 可选的用户分析目标，AI 将优先聚焦该方向

    Returns:
        dict: 包含 findings 列表的字典
    """
    print("Analyze Reviews...")
    total_reviews = len(reviews) if isinstance(reviews, list) else None
    reviews_text = json.dumps(reviews, ensure_ascii=False)

    goal_suffix = ""
    if analysis_goal and str(analysis_goal).strip():
        goal_text = str(analysis_goal).strip()
        goal_suffix = f"""

User Analysis Focus:
{goal_text}

Prioritize analysis around the user's focus goals.
If the focus relates to low ratings, crashes, conversion, or specific problem areas,
ensure the findings strongly reflect those areas first.
"""

    prompt = f"""
You are an expert product analyst.
Analyze the following app reviews.
Identify:
1. Bugs
2. Feature requests
3. User complaints
4. Positive feedback
For each finding, provide:
  finding_id
  title
  description
  category
  severity
  support_count
  confidence
  source_review_ids 

Important:
  source_review_ids must contain the review_id values taken DIRECTLY from the provided reviews.
  Every review object below has a "review_id" field (such as REVIEW-001, REVIEW-002, ...).
  You MUST copy those literal "review_id" values verbatim into source_review_ids.
  Do NOT invent review IDs such as "Review 1", "review 1", 1, 2, or anything else not present in the review objects.
  confidence should be a number between 0 and 1.
  Return ONLY valid JSON.
  All JSON field names MUST be exactly in English.
  Do not translate field names.
  Use English values for category and severity.
  Do not add extra fields.
  Do not include HTML tags (such as <p>, </p>, <br>, <strong>, <li>) in any field value.
  Do not include HTML entities (such as &lt;p&gt;, &amp;, &nbsp;) in any field value.
  Use plain text only in all field values.
{goal_suffix}

Reviews:
{reviews_text}
"""

    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {
                "role": "system",
                "content": "You are an expert product analyst."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.2,
        timeout=120
    )

    result = response.choices[0].message.content

    from .json_utils import safe_json_loads
    findings = safe_json_loads(result)

    # 代码级强制规范化：无论 AI 实际返回什么格式
    # （R1 / Review 1 / 评论1 / REVIEW-001），都统一成 REVIEW-NNN。
    findings = normalize_review_ids_in_findings(findings, total_reviews)

    print("Findings source_review_ids 规范化结果：")
    for f in findings.get("findings", []) or []:
        print(f"  {f.get('finding_id')}: source_review_ids={f.get('source_review_ids')}")

    return findings