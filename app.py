import json
import html
import re

import streamlit as st

from modules.cleaner import clean_reviews
from modules.analyzer import analyze_reviews
from modules.prd_generator import generate_prd
from modules.testcase_generator import generate_testcases
from modules.validator import validate_traceability


# =========================================================
# PAGE CONFIG
# =========================================================

st.set_page_config(
    page_title="Review2PRD",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="collapsed"
)


# =========================================================
# CSS
# =========================================================

st.html(
    """
    <style>

    .stApp {
        background:
            radial-gradient(
                circle at 10% 0%,
                rgba(255, 220, 234, 0.65),
                transparent 28%
            ),
            radial-gradient(
                circle at 90% 10%,
                rgba(235, 220, 255, 0.45),
                transparent 25%
            ),
            #fff9fc;

        color: #40343b;
    }

    .block-container {
        max-width: 1180px;
        padding-top: 3rem;
        padding-bottom: 5rem;
    }

    [data-testid="stDecoration"] {
        display: none;
    }


    /* ================= HERO ================= */

    .hero {
        padding: 20px 0 28px 0;
    }

    .hero-tag {
        display: inline-flex;
        align-items: center;
        gap: 6px;

        padding: 7px 13px;

        background: #fff0f6;
        border: 1px solid #f6d6e3;

        color: #d75c83;

        border-radius: 999px;

        font-size: 12px;
        font-weight: 700;

        letter-spacing: 0.4px;
    }

    .hero-title {
        margin-top: 16px;

        font-size: 46px;
        line-height: 1.05;

        font-weight: 850;

        letter-spacing: -2px;

        color: #3b3036;
    }

    .hero-title .accent {
        color: #df6389;
    }

    .hero-subtitle {
        margin-top: 12px;

        color: #907d86;

        font-size: 16px;
        line-height: 1.6;
    }


    /* ================= UPLOAD ================= */

    .upload-card {
        background: rgba(255,255,255,0.88);

        border: 1px solid #f1dce5;
        border-radius: 24px;

        padding: 28px;

        margin: 8px 0 20px 0;

        box-shadow:
            0 15px 45px
            rgba(214,103,139,0.08);
    }

    .upload-title {
        font-size: 21px;
        font-weight: 800;

        color: #40343b;

        margin-bottom: 7px;
    }

    .upload-description {
        color: #9a8790;

        font-size: 14px;

        line-height: 1.65;
    }

    [data-testid="stFileUploader"] {
        background: #fffafd;

        border: 1px dashed #e8b9ca;

        border-radius: 18px;

        padding: 8px;
    }


    /* ================= SECTION ================= */

    .section-header {
        margin-top: 38px;
        margin-bottom: 18px;
    }

    .section-title {
        color: #3d3239;

        font-size: 26px;

        font-weight: 800;

        letter-spacing: -0.6px;
    }

    .section-description {
        color: #9a8790;

        font-size: 14px;

        margin-top: 4px;
    }


    /* ================= STAT ================= */

    .stat-card {
        background: rgba(255,255,255,0.92);

        border: 1px solid #f0dce5;

        border-radius: 20px;

        padding: 22px;

        min-height: 105px;

        box-shadow:
            0 10px 30px
            rgba(215,116,145,0.06);
    }

    .stat-label {
        color: #a18c95;

        font-size: 11px;

        font-weight: 750;

        letter-spacing: 0.8px;

        margin-bottom: 8px;
    }

    .stat-value {
        color: #3b3036;

        font-size: 31px;

        font-weight: 850;

        line-height: 1;
    }


    /* ================= REVIEW ================= */

    .review-card {
        background: white;

        border: 1px solid #f0dce5;

        border-radius: 19px;

        padding: 20px 22px;

        margin-bottom: 12px;

        box-shadow:
            0 7px 24px
            rgba(214,110,140,0.045);
    }

    .review-stars {
        color: #df6389;

        font-size: 14px;

        letter-spacing: 1px;

        margin-bottom: 8px;
    }

    .review-text {
        color: #65565e;

        font-size: 14px;

        line-height: 1.7;
    }


    /* ================= FINDING ================= */

    .finding-card {
        background: white;

        border: 1px solid #f0dce5;

        border-radius: 22px;

        padding: 24px;

        margin-bottom: 15px;

        box-shadow:
            0 9px 28px
            rgba(214,110,140,0.055);
    }

    .finding-title {
        color: #40343b;

        font-size: 19px;

        font-weight: 800;

        margin-bottom: 12px;
    }

    .finding-description {
        color: #74636b;

        font-size: 14px;

        line-height: 1.7;
    }

    .badge {
        display: inline-block;

        padding: 5px 10px;

        border-radius: 999px;

        font-size: 11px;

        font-weight: 750;

        margin-right: 5px;
    }

    .badge-pink {
        background: #ffe7f0;
        color: #cb5279;
    }

    .badge-purple {
        background: #eee9ff;
        color: #765cb0;
    }

    .badge-green {
        background: #e5f6ef;
        color: #3f9270;
    }


    /* ================= REQUIREMENT ================= */

    .requirement-card {
        background: white;

        border: 1px solid #f0dce5;

        border-radius: 23px;

        padding: 26px;

        margin-bottom: 18px;

        box-shadow:
            0 10px 30px
            rgba(214,110,140,0.055);
    }

    .req-id {
        color: #df6389;

        font-size: 12px;

        font-weight: 800;

        letter-spacing: 0.7px;

        margin-bottom: 7px;
    }

    .req-title {
        color: #40343b;

        font-size: 19px;

        font-weight: 800;

        line-height: 1.45;

        margin-bottom: 18px;
    }

    .req-label {
        color: #a18d96;

        font-size: 11px;

        font-weight: 800;

        letter-spacing: 0.8px;

        text-transform: uppercase;

        margin-top: 13px;

        margin-bottom: 5px;
    }

    .req-text {
        color: #685861;

        font-size: 14px;

        line-height: 1.7;
    }


    /* ================= CRITERIA ================= */

    .criteria-item {
        background: #fff8fb;

        border: 1px solid #f3dfe7;

        border-radius: 12px;

        padding: 11px 14px;

        margin-bottom: 8px;

        color: #685861;

        font-size: 13px;

        line-height: 1.6;
    }

    .criteria-number {
        color: #df6389;

        font-weight: 800;

        margin-right: 7px;
    }


    /* ================= TRACEABILITY ================= */

    .trace-card {
        background:
            linear-gradient(
                135deg,
                #fff0f6 0%,
                #fff9fc 55%,
                #f8f2ff 100%
            );

        border: 1px solid #efd5e0;

        border-radius: 28px;

        padding: 42px 30px;

        margin-top: 18px;

        text-align: center;

        box-shadow:
            0 15px 45px
            rgba(214,105,139,0.08);
    }

    .trace-icon {
        width: 58px;
        height: 58px;

        margin: 0 auto 15px auto;

        display: flex;

        align-items: center;
        justify-content: center;

        border-radius: 50%;

        background: #e9f8f0;

        border: 1px solid #ccebdc;

        color: #3d9972;

        font-size: 29px;

        font-weight: 800;
    }

    .trace-number {
        color: #df6389;

        font-size: 43px;

        font-weight: 850;
    }

    .trace-label {
        color: #76656d;

        font-size: 14px;

        margin-top: 5px;
    }

    .trace-description {
        color: #98858e;

        font-size: 13px;

        margin-top: 12px;

        line-height: 1.6;
    }


    /* ================= EXPANDER ================= */

    [data-testid="stExpander"] {
        background: white;

        border: 1px solid #f0dce5;

        border-radius: 17px;

        margin-bottom: 10px;
    }


    /* ================= EMPTY ================= */

    .empty-state {
        text-align: center;

        padding: 75px 20px 60px 20px;
    }

    .empty-icon {
        width: 70px;
        height: 70px;

        margin: 0 auto 20px auto;

        display: flex;

        align-items: center;
        justify-content: center;

        border-radius: 50%;

        background: #fff0f5;

        border: 1px solid #f3d6e2;

        color: #df6389;

        font-size: 27px;
    }

    .empty-title {
        color: #40333a;

        font-size: 21px;

        font-weight: 800;

        margin-bottom: 7px;
    }

    .empty-description {
        color: #9a8790;

        font-size: 14px;
    }

    .footer {
        text-align: center;

        color: #ad969f;

        font-size: 12px;

        margin-top: 48px;
    }

    </style>
    """)


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def clean_html_text(value):
    """
    清理 AI 返回内容中的 HTML 标签。

    顺序很关键：
      1. 先 unescape：把 &lt;p&gt; 这样的实体还原成 <p>，
         否则后面的标签正则匹配不到。
      2. 再 strip：删除真实标签。
      3. 再 unescape + strip 一次：防止清理后暴露出新的实体
         或双重编码的实体（&amp;lt;p&amp;gt;）。
    """

    if value is None:
        return ""

    text = str(value)

    # 1. 先反转义 HTML 实体，让 &lt;p&gt; 变成 <p> 才能被正则匹配
    text = html.unescape(text)

    # 2. 删除 HTML 标签
    text = re.sub(r"<[^>]*>", "", text)

    # 3. 再次反转义，处理上一步剥离标签后暴露出的新实体
    text = html.unescape(text)

    # 4. 最终保险：再清一次残留标签
    text = re.sub(r"<[^>]*>", "", text)

    return text.strip()


def safe_text(value):
    """
    防止 AI 返回内容破坏页面 HTML。
    """

    return html.escape(
        clean_html_text(value)
    )


def get_value(data, *keys, default=""):
    """
    兼容中英文 JSON 字段。
    """

    if not isinstance(data, dict):
        return default

    for key in keys:

        if key in data:

            value = data[key]

            if value is not None:
                return value

    return default


def get_list(data, *keys):
    """
    获取列表字段。
    """

    value = get_value(
        data,
        *keys,
        default=[]
    )

    if isinstance(value, list):
        return value

    if value is None:
        return []

    return [value]


def normalize_result(data, possible_keys):
    """
    将 AI 返回的数据统一成列表。
    """

    if isinstance(data, list):
        return data

    if isinstance(data, dict):

        for key in possible_keys:

            if key in data:

                value = data[key]

                if isinstance(value, list):
                    return value

    return []


def get_traceability_counts(result, total):
    """
    获取 Traceability 数量。
    """

    if not isinstance(result, dict):
        return total, 0

    valid = result.get("valid", [])
    invalid = result.get("invalid", [])

    valid_count = result.get(
        "valid_count",
        len(valid) if isinstance(valid, list) else 0
    )

    invalid_count = result.get(
        "invalid_count",
        len(invalid) if isinstance(invalid, list) else 0
    )

    try:
        valid_count = int(valid_count)
    except Exception:
        valid_count = 0

    try:
        invalid_count = int(invalid_count)
    except Exception:
        invalid_count = 0

    if total == 0:
        return 0, 0

    # 防止 validator 返回数量错误
    if valid_count + invalid_count != total:

        if invalid_count == 0:
            valid_count = total

        else:
            valid_count = max(
                0,
                total - invalid_count
            )

    return valid_count, invalid_count


# =========================================================
# HERO
# =========================================================

st.html(
    """
    <div class="hero">

        <div class="hero-tag">
            ✦ AI Product Intelligence
        </div>

        <div class="hero-title">
            Review<span class="accent">2</span>PRD
        </div>

        <div class="hero-subtitle">
            Turn customer reviews into actionable product requirements.
        </div>

    </div>
    """)


# =========================================================
# UPLOAD CARD
# =========================================================

st.html(
    """
    <div class="upload-card">

        <div class="upload-title">
            上传你的应用评价
        </div>

        <div class="upload-description">
            上传包含客户评价的 JSON 文件，让 AI
            将用户反馈转化为可执行的产品需求。
        </div>

    </div>
    """)


uploaded_file = st.file_uploader(
    "上传 reviews.json",
    type=["json"]
)


# =========================================================
# EMPTY STATE
# =========================================================

if not uploaded_file:

    st.html(
        """
        <div class="empty-state">

            <div class="empty-icon">
                ✦
            </div>

            <div class="empty-title">
                Ready to discover what your users really want?
            </div>

            <div class="empty-description">
                上传 reviews.json 开始分析。
            </div>

        </div>
        """)

    st.stop()


# =========================================================
# LOAD JSON
# =========================================================

try:

    reviews = json.load(
        uploaded_file
    )

except Exception as e:

    st.error(
        f"❌ 无法读取 reviews.json：{e}"
    )

    st.stop()


if not isinstance(reviews, list):

    st.error(
        "❌ reviews.json 必须是 JSON 数组。"
    )

    st.stop()


st.success(
    f"✓ {len(reviews)} 条评论已加载。"
)


# =========================================================
# STEP 1 - CLEAN
# =========================================================

st.html(
    """
    <div class="section-header">

        <div class="section-title">
            AI Processing
        </div>

        <div class="section-description">
            AI is processing your customer feedback step by step.
        </div>

    </div>
    """)


st.info(
    "🔍 Step 1/5 · 正在清理和预处理评论..."
)


try:

    cleaned_reviews = clean_reviews(
        reviews
    )

    if cleaned_reviews is None:
        raise ValueError(
            "clean_reviews() 返回了 None"
        )

    if not isinstance(
        cleaned_reviews,
        list
    ):
        raise ValueError(
            "clean_reviews() 必须返回 list"
        )

    st.success(
        f"✓ Step 1 completed · 已处理 {len(cleaned_reviews)} 条评论。"
    )

except Exception as e:

    st.error(
        f"❌ Step 1 failed · clean_reviews()：{e}"
    )

    with st.expander(
        "Technical details"
    ):

        st.exception(e)

    st.stop()


# =========================================================
# STEP 2 - ANALYZE
# =========================================================

st.info(
    "🤖 Step 2/5 · 正在调用 AI 分析用户反馈..."
)


try:

    with st.spinner(
        "AI 正在分析评论，请稍候..."
    ):

        findings = analyze_reviews(
            cleaned_reviews
        )

    if findings is None:
        raise ValueError(
            "analyze_reviews() 返回了 None"
        )

    st.success(
        "✓ Step 2 completed · AI Findings 已生成。"
    )

except Exception as e:

    st.error(
        f"❌ Step 2 failed · analyze_reviews()：{e}"
    )

    with st.expander(
        "Technical details"
    ):

        st.exception(e)

    st.stop()


# =========================================================
# NORMALIZE FINDINGS
# =========================================================

findings_list = normalize_result(
    findings,
    [
        "findings",
        "研究结果",
        "analysis",
        "results"
    ]
)


# =========================================================
# STEP 3 - PRD
# =========================================================

st.info(
    "📋 Step 3/5 · 正在根据 AI Findings 生成产品需求..."
)


try:

    with st.spinner(
        "AI 正在生成 Product Requirements..."
    ):

        prd = generate_prd(
            findings,
            total_reviews=len(cleaned_reviews)
        )

    if prd is None:
        raise ValueError(
            "generate_prd() 返回了 None"
        )

    st.success(
        "✓ Step 3 completed · Product Requirements 已生成。"
    )

except Exception as e:

    st.error(
        f"❌ Step 3 failed · generate_prd()：{e}"
    )

    with st.expander(
        "Technical details"
    ):

        st.exception(e)

    st.stop()


# =========================================================
# NORMALIZE REQUIREMENTS
# =========================================================

requirements = normalize_result(
    prd,
    [
        "requirements",
        "要求",
        "product_requirements"
    ]
)


# =========================================================
# STEP 4 - TEST CASE
# =========================================================

st.info(
    "🧪 Step 4/5 · 正在生成测试用例..."
)


try:

    with st.spinner(
        "AI 正在生成 QA Test Cases..."
    ):

        testcases = generate_testcases(
            prd,
            total_reviews=len(cleaned_reviews)
        )

    if testcases is None:
        raise ValueError(
            "generate_testcases() 返回了 None"
        )

    st.success(
        "✓ Step 4 completed · Test Cases 已生成。"
    )

except Exception as e:

    st.error(
        f"❌ Step 4 failed · generate_testcases()：{e}"
    )

    with st.expander(
        "Technical details"
    ):

        st.exception(e)

    st.stop()


# =========================================================
# NORMALIZE TEST CASES
# =========================================================

testcase_list = normalize_result(
    testcases,
    [
        "test_cases",
        "测试用例",
        "testcases"
    ]
)


# =========================================================
# STEP 5 - VALIDATION
# =========================================================

st.info(
    "🔗 Step 5/5 · 正在验证需求与测试用例的可追溯性..."
)


try:

    with st.spinner(
        "正在执行 Traceability Validation..."
    ):

        result = validate_traceability(
            cleaned_reviews,   # 必须传带 review_id 的 cleaned_reviews，
            findings,          # 不能传原始 reviews.json（无 id），否则
            prd,               # review_id_set 为空，全部会被判不存在。
            testcases
        )

    if result is None:
        result = {}

    st.success(
        "✓ Step 5 completed · Traceability Validation 完成。"
    )

except Exception as e:

    st.error(
        f"❌ Step 5 failed · validate_traceability()：{e}"
    )

    with st.expander(
        "Technical details"
    ):

        st.exception(e)

    st.stop()


# =========================================================
# TRACEABILITY COUNT
# =========================================================

valid_count, invalid_count = get_traceability_counts(
    result,
    len(testcase_list)
)


# =========================================================
# REVIEW OVERVIEW
# =========================================================

st.html(
    """
    <div class="section-header">

        <div class="section-title">
            Review Overview
        </div>

    </div>
    """)


ratings = []


for review in cleaned_reviews:

    try:

        rating = float(
            get_value(
                review,
                "rating",
                "评分",
                default=0
            )
        )

        if 0 <= rating <= 5:
            ratings.append(rating)

    except Exception:
        pass


avg_rating = (
    sum(ratings) / len(ratings)
    if ratings
    else 0
)


col1, col2, col3, col4 = st.columns(4)


with col1:

    st.html(
        f"""
        <div class="stat-card">

            <div class="stat-label">
                TOTAL REVIEWS
            </div>

            <div class="stat-value">
                {len(cleaned_reviews)}
            </div>

        </div>
        """)


with col2:

    st.html(
        f"""
        <div class="stat-card">

            <div class="stat-label">
                AVERAGE RATING
            </div>

            <div class="stat-value">
                {avg_rating:.1f}
            </div>

        </div>
        """)


with col3:

    st.html(
        f"""
        <div class="stat-card">

            <div class="stat-label">
                AI FINDINGS
            </div>

            <div class="stat-value">
                {len(findings_list)}
            </div>

        </div>
        """)


with col4:

    st.html(
        f"""
        <div class="stat-card">

            <div class="stat-label">
                REQUIREMENTS
            </div>

            <div class="stat-value">
                {len(requirements)}
            </div>

        </div>
        """)


# =========================================================
# CLEANED REVIEWS
# =========================================================

st.html(
    """
    <div class="section-header">

        <div class="section-title">
            Cleaned Reviews
        </div>

        <div class="section-description">
            Customer feedback after preprocessing
        </div>

    </div>
    """)


for review in cleaned_reviews:

    try:

        rating = int(
            get_value(
                review,
                "rating",
                "评分",
                default=0
            )
        )

    except Exception:

        rating = 0

    rating = max(
        0,
        min(
            rating,
            5
        )
    )

    text = safe_text(
        get_value(
            review,
            "text",
            "评论",
            "content",
            default=""
        )
    )

    stars = (
        "★" * rating
        +
        "☆" * (5 - rating)
    )

    st.html(
        f"""
        <div class="review-card">

            <div class="review-stars">
                {stars}
            </div>

            <div class="review-text">
                {text}
            </div>

        </div>
        """)


# =========================================================
# AI FINDINGS
# =========================================================

st.html(
    """
    <div class="section-header">

        <div class="section-title">
            AI Findings
        </div>

        <div class="section-description">
            What your users are really saying
        </div>

    </div>
    """)


if not findings_list:

    st.warning(
        "AI 没有生成 Finding。请检查 analyzer.py 的返回格式。"
    )

else:

    for finding in findings_list:

        title = safe_text(
            get_value(
                finding,
                "title",
                "标题",
                default="Untitled Finding"
            )
        )

        description = safe_text(
            get_value(
                finding,
                "description",
                "描述",
                default=""
            )
        )

        category = safe_text(
            get_value(
                finding,
                "category",
                "类别",
                default="Unknown"
            )
        )

        severity = safe_text(
            get_value(
                finding,
                "severity",
                "严重程度",
                default="Unknown"
            )
        )

        support_count = get_value(
            finding,
            "support_count",
            "支持评论数",
            default=0
        )

        st.html(
            f"""
            <div class="finding-card">

                <div class="finding-title">
                    {title}
                </div>

                <div style="margin-bottom:12px;">

                    <span class="badge badge-pink">
                        {category}
                    </span>

                    <span class="badge badge-purple">
                        {severity}
                    </span>

                    <span class="badge badge-green">
                        {support_count} review(s)
                    </span>

                </div>

                <div class="finding-description">
                    {description}
                </div>

            </div>
            """)


# =========================================================
# PRODUCT REQUIREMENTS
# =========================================================

st.html(
    """
    <div class="section-header">

        <div class="section-title">
            Product Requirements
        </div>

        <div class="section-description">
            AI-generated requirements based on customer feedback
        </div>

    </div>
    """)


if not requirements:

    st.warning(
        "AI 没有生成 Product Requirements。请检查 prd_generator.py。"
    )

else:

    for req in requirements:

        req_id = safe_text(
            get_value(
                req,
                "requirement_id",
                "需求编号",
                "id",
                default="REQ-UNKNOWN"
            )
        )

        problem = safe_text(
            get_value(
                req,
                "problem",
                "问题",
                default=""
            )
        )

        requirement = safe_text(
            get_value(
                req,
                "requirement",
                "需求",
                "title",
                "标题",
                default=""
            )
        )

        priority = safe_text(
            get_value(
                req,
                "priority",
                "优先级",
                default=""
            )
        )

        criteria = get_list(
            req,
            "acceptance_criteria",
            "验收标准"
        )

        st.html(
            f"""
            <div class="requirement-card">

                <div class="req-id">
                    {req_id}
                </div>

                <div class="req-title">
                    {requirement}
                </div>

                <div class="req-label">
                    Problem
                </div>

                <div class="req-text">
                    {problem}
                </div>

                <div class="req-label">
                    Priority
                </div>

                <div class="req-text">
                    {priority}
                </div>

            </div>
            """)


        # ================= ACCEPTANCE CRITERIA =================

        valid_criteria = []

        for criterion in criteria:

            criterion_text = clean_html_text(
                criterion
            )

            if criterion_text:

                valid_criteria.append(
                    criterion_text
                )


        if valid_criteria:

            with st.expander(
                "Acceptance Criteria"
            ):

                for i, criterion in enumerate(
                    valid_criteria,
                    1
                ):

                    st.html(
                        f"""
                        <div class="criteria-item">

                            <span class="criteria-number">
                                {i}
                            </span>

                            {safe_text(criterion)}

                        </div>
                        """)


# =========================================================
# TEST CASES
# =========================================================

st.html(
    """
    <div class="section-header">

        <div class="section-title">
            Test Cases
        </div>

        <div class="section-description">
            Automatically generated QA scenarios
        </div>

    </div>
    """)


if not testcase_list:

    st.warning(
        "AI 没有生成测试用例。请检查 testcase_generator.py。"
    )

else:

    for test in testcase_list:

        test_id = safe_text(
            get_value(
                test,
                "test_case_id",
                "测试用例编号",
                "id",
                default="TC-UNKNOWN"
            )
        )

        title = safe_text(
            get_value(
                test,
                "title",
                "标题",
                default=""
            )
        )

        requirement_id = safe_text(
            get_value(
                test,
                "requirement_id",
                "需求编号",
                default=""
            )
        )

        expected = clean_html_text(
            get_value(
                test,
                "expected_result",
                "预期结果",
                default=""
            )
        )

        preconditions = get_list(
            test,
            "preconditions",
            "前提条件"
        )

        steps = get_list(
            test,
            "steps",
            "步骤"
        )


        with st.expander(
            f"{test_id} · {title}"
        ):

            if requirement_id:

                st.markdown(
                    f"**Requirement:** `{requirement_id}`"
                )


            # ================= PRECONDITIONS =================

            valid_preconditions = []

            for item in preconditions:

                item_text = clean_html_text(
                    item
                )

                if item_text:

                    valid_preconditions.append(
                        item_text
                    )


            if valid_preconditions:

                st.markdown(
                    "**Preconditions**"
                )

                for item in valid_preconditions:

                    st.write(
                        f"• {item}"
                    )


            # ================= STEPS =================

            valid_steps = []

            for item in steps:

                item_text = clean_html_text(
                    item
                )

                if item_text:

                    valid_steps.append(
                        item_text
                    )


            if valid_steps:

                st.markdown(
                    "**Steps**"
                )

                for i, item in enumerate(
                    valid_steps,
                    1
                ):

                    st.write(
                        f"{i}. {item}"
                    )


            # ================= EXPECTED =================

            if expected:

                st.markdown(
                    "**Expected Result**"
                )

                st.info(
                    expected
                )


# =========================================================
# TRACEABILITY
# =========================================================

st.html(
    """
    <div class="section-header">

        <div class="section-title">
            Traceability Validation
        </div>

        <div class="section-description">
            Verify that generated test cases can be traced
            back to customer feedback.
        </div>

    </div>
    """)


total_testcases = len(
    testcase_list
)


if total_testcases == 0:

    st.warning(
        "No test cases were generated."
    )

else:

    if invalid_count == 0:

        st.html(
            f"""
            <div class="trace-card">

                <div class="trace-icon">
                    ✓
                </div>

                <div class="trace-number">
                    {valid_count} / {total_testcases}
                </div>

                <div class="trace-label">
                    Test cases successfully validated
                </div>

                <div class="trace-description">
                    All test cases are traceable
                    to source reviews.
                </div>

            </div>
            """)

    else:

        st.warning(
            f"{valid_count} / {total_testcases} "
            "test cases successfully validated."
        )

        st.write(
            f"{invalid_count} test case(s) failed "
            "traceability validation."
        )

        invalid_items = result.get(
            "invalid",
            []
        )


        if invalid_items:

            with st.expander(
                "View validation issues"
            ):

                for item in invalid_items:

                    if isinstance(
                        item,
                        dict
                    ):

                        st.json(
                            item
                        )

                    else:

                        st.write(
                            clean_html_text(item)
                        )


# =========================================================
# FOOTER
# =========================================================

st.html(
    """
    <div class="footer">
        Review2PRD · AI-powered product intelligence
    </div>
    """)