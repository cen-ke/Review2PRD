"""
PRD Generator Module
基于 AI Findings 自动推导并生成结构化的产品需求文档（PRD）。
包含需求 ID、问题描述、优先级、验收标准（Acceptance Criteria）及溯源映射。
"""
import os
import json

from dotenv import load_dotenv
from openai import OpenAI

from .traceability import normalize_review_ids_in_prd


load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com"
)


def generate_prd(findings, total_reviews=None):
    """
    findings:       analyze_reviews 的输出
    total_reviews:  cleaned_reviews 的长度（用于越界检查）。
                    如果没传则不做越界检查，只做格式转换。
    """
    print("Generate PRD...")

    findings_text = json.dumps(findings, ensure_ascii=False)

    prompt = f"""
You are a senior product manager.

Based on the following product findings, generate product requirements.

For each requirement, provide:

- requirement_id
- problem
- requirement
- priority
- acceptance_criteria
- source_finding_ids
- source_review_ids

Important:
- All JSON field names MUST be exactly in English.
- Do not translate field names.
- Use English values for priority.
- source_finding_ids must be copied VERBATIM from the "finding_id" values in the findings below.
- source_review_ids must be copied VERBATIM from the "source_review_ids" values of the referenced findings.
  The review IDs look like REVIEW-001, REVIEW-002, etc. Do NOT invent or rewrite them.
  Do NOT use "Review 1", 1, or any other form.
- Every requirement must be traceable to at least one finding.
- Do not include Markdown.
- Do not include HTML tags (such as <p>, </p>, <br>, <strong>, <li>) in any field value.
- Do not include HTML entities (such as &lt;p&gt;, &amp;, &nbsp;) in any field value.
- Use plain text only in all field values, including inside acceptance_criteria items.
- Do not include explanations before or after the JSON.
- Return ONLY a JSON object.
- Do not add extra fields.

Findings:

{findings_text}
"""

    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {
                "role": "system",
                "content": "You are a senior product manager."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.2
    )

    result = response.choices[0].message.content

    print("===== DeepSeek PRD Response =====")
    print(result)
    print("=================================")

    # 找到 JSON 的开始位置
    json_start = result.find("{")

    # 找到 JSON 的结束位置
    json_end = result.rfind("}") + 1

    if json_start == -1 or json_end == 0:
        raise ValueError("DeepSeek did not return valid JSON.")

    result = result[json_start:json_end]

    prd = json.loads(result)

    # 代码级强制规范化：即使 AI 改写了 REVIEW-001 → Review 1，
    # 这里也强制还原为 REVIEW-NNN。
    prd = normalize_review_ids_in_prd(prd, total_reviews)

    print("PRD source_review_ids 规范化结果：")
    for r in prd.get("requirements", []) or []:
        print(f"  {r.get('requirement_id')}: source_review_ids={r.get('source_review_ids')}")

    return prd