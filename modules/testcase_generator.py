"""
Testcase Generator Module
根据生成的 PRD 需求文档，自动推导并生成结构化的 QA 测试用例。
包含测试用例 ID、测试标题、关联需求 ID、前置条件、测试步骤与预期结果。
"""
import os
import json

from dotenv import load_dotenv
from openai import OpenAI

from .traceability import normalize_review_ids_in_testcases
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


def generate_testcases(prd, total_reviews=None):
    """
    生成测试用例。只改动 source_review_ids 字段的规范化，
    不改变测试用例的生成逻辑（preconditions / steps /
    expected_result / title / requirement_id 等都不动）。

    prd:            generate_prd 的输出
    total_reviews:  cleaned_reviews 的长度，用于越界检查。
    """
    print("Generate Test Cases...")

    prd_text = json.dumps(prd, ensure_ascii=False)

    prompt = f"""
You are a senior QA engineer.

Based on the following product requirements, generate test cases.

For each test case, provide:

- test_case_id
- title
- preconditions
- steps
- expected_result
- requirement_id
- source_review_ids

Important:
- All JSON field names MUST be exactly in English.
- Do not translate field names.
- Do not invent requirement IDs.
- requirement_id must be copied VERBATIM from the "requirement_id" value in the provided PRD.
- source_review_ids must be copied VERBATIM from the "source_review_ids" value of the requirement referenced by requirement_id.
  The review IDs look like REVIEW-001, REVIEW-002, etc. Do NOT invent or rewrite them.
  Do NOT use "Review 1", 1, or any other form.
- Every test case must be traceable to a requirement.
- Do not include Markdown.
- Do not include HTML tags (such as <p>, </p>, <br>, <strong>, <li>) in any field value.
- Do not include HTML entities (such as &lt;p&gt;, &amp;, &nbsp;) in any field value.
- Use plain text only in all field values, including inside preconditions and steps items.
- Do not include explanations before or after the JSON.
- Return ONLY a JSON object.
- Do not add extra fields.
- 请保持输出简洁精炼，为每个需求生成 1-2 个最核心的测试用例即可，严禁生成重复或过于冗长的文本。

Product Requirements:

{prd_text}
"""

    response = get_llm_client().chat.completions.create(
        model="deepseek-chat",
        messages=[
            {
                "role": "system",
                "content": "You are a senior QA engineer."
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

    print("===== DeepSeek Test Case Response =====")
    print(result)
    print("=======================================")

    from .json_utils import safe_json_loads
    testcases = safe_json_loads(result)

    # 代码级强制规范化：即使 AI 把 REVIEW-001 改写成 R1 / Review 1，
    # 也强制还原。只改 source_review_ids，其他字段保持原样。
    testcases = normalize_review_ids_in_testcases(testcases, total_reviews)

    print("Test Cases source_review_ids 规范化结果（前 5 条）：")
    for tc in (testcases.get("test_cases", []) or [])[:5]:
        print(f"  {tc.get('test_case_id')}: source_review_ids={tc.get('source_review_ids')}")

    return testcases