"""
PRD Generator Module
基于 AI Findings 自动推导并生成结构化的产品需求文档（PRD）。
包含需求 ID、问题描述、优先级、版本规划、验收标准（Acceptance Criteria）及溯源映射。
"""
import os
import json

from dotenv import load_dotenv
from openai import OpenAI

from .traceability import normalize_review_ids_in_prd
from .json_utils import sanitize_api_key


load_dotenv(encoding='utf-8', override=True)


def get_llm_client():
    """
    获取 DeepSeek LLM 客户端。

    Key 优先级：
      1. Streamlit session_state["_deepseek_api_key"]（侧边栏 UI 输入）
      2. 环境变量 DEEPSEEK_API_KEY（.env）

    Raises:
        RuntimeError: 两处都未配置有效 Key
    """
    api_key = None
    try:
        import streamlit as st
        api_key = st.session_state.get("_deepseek_api_key") or None
    except Exception:
        pass

    if not api_key or api_key.startswith("your_"):
        api_key = os.getenv("DEEPSEEK_API_KEY", "") or None

    # 安全清理：strip + 过滤非 ASCII 字符，防止 latin-1 编码错误
    api_key = sanitize_api_key(api_key)

    if not api_key or api_key.startswith("your_"):
        raise RuntimeError(
            "未检测到有效的 DEEPSEEK_API_KEY。请在左侧侧边栏输入，或在 .env 文件中配置。"
        )

    return OpenAI(api_key=api_key, base_url="https://api.deepseek.com")


def generate_prd(findings, total_reviews=None, analysis_goal=None):
    """
    findings:       analyze_reviews 的输出
    total_reviews:  cleaned_reviews 的长度（用于越界检查）。
                    如果没传则不做越界检查，只做格式转换。
    analysis_goal:  可选的用户分析目标，影响 PRD 聚焦方向与版本规划。
    """
    print("Generate PRD...")

    findings_text = json.dumps(findings, ensure_ascii=False)

    goal_suffix = ""
    if analysis_goal and str(analysis_goal).strip():
        goal_text = str(analysis_goal).strip()
        goal_suffix = f"""
- Focus requirements around the user's analysis goal: "{goal_text}".
  If the goal mentions urgent fixes / subscriptions / crashes / conversion,
  treat those as high priority and place them in earlier target_version releases.
"""

    prompt = f"""
You are a senior product manager.

Based on the following product findings, generate product requirements.

For each requirement, provide:

- requirement_id
- problem
- requirement
- priority
- target_version
- acceptance_criteria
- source_finding_ids
- source_review_ids

Important:
- All JSON field names MUST be exactly in English.
- Do not translate field names.
- Use English values for priority.
- target_version should distribute requirements across multiple releases (Release Plan).
  Examples: "v1.0 (紧急修复 / Hotfix)", "v1.1 (功能迭代)", "v1.2 (体验优化)", etc.
  Place P0/high priority items in the earliest version, P2/low items in later versions.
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
{goal_suffix}

Findings:

{findings_text}
"""

    response = get_llm_client().chat.completions.create(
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
        temperature=0.2,
        timeout=120
    )

    result = response.choices[0].message.content

    print("===== DeepSeek PRD Response =====")
    print(result)
    print("=================================")

    from .json_utils import safe_json_loads
    prd = safe_json_loads(result)

    # 代码级强制规范化：即使 AI 改写了 REVIEW-001 → Review 1，
    # 这里也强制还原为 REVIEW-NNN。
    prd = normalize_review_ids_in_prd(prd, total_reviews)

    print("PRD source_review_ids 规范化结果：")
    for r in prd.get("requirements", []) or []:
        print(f"  {r.get('requirement_id')}: source_review_ids={r.get('source_review_ids')}")

    return prd