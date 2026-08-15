import json
import html
import re
import hashlib
import os

import streamlit as st
from dotenv import load_dotenv

from modules.cleaner import clean_reviews, clean_reviews_with_stats
from modules.collector import fetch_app_reviews


# =========================================================
# ENVIRONMENT (延迟加载，避免首屏同步 IO)
# =========================================================

@st.cache_data(show_spinner=False)
def _load_env_cached():
    """缓存 .env 加载结果，避免每次 rerun 重复读文件。"""
    load_dotenv(encoding='utf-8', override=True)
    return True

# 首次调用（命中缓存后零开销）
_load_env_cached()


# =========================================================
# 延迟导入 LLM 模块（避免首屏导入 openai / dotenv 重 IO）
# =========================================================

@st.cache_resource(show_spinner=False)
def _get_llm_funcs():
    """延迟导入 LLM 相关模块，仅在真正开始分析时才加载。"""
    from modules.analyzer import analyze_reviews
    from modules.prd_generator import generate_prd
    from modules.testcase_generator import generate_testcases
    from modules.validator import validate_traceability
    return {
        "analyze_reviews": analyze_reviews,
        "generate_prd": generate_prd,
        "generate_testcases": generate_testcases,
        "validate_traceability": validate_traceability,
    }


# =========================================================
# 缓存本地样例数据读取（避免重复文件 IO）
# =========================================================

@st.cache_data(show_spinner=False)
def _load_sample_reviews_cached():
    """缓存 sample_data/reviews.json 读取结果。"""
    from modules.collector import collect_reviews
    return collect_reviews()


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
# SIDEBAR — 重新分析控制台
# 点击后清空 last_file_hash 及 LLM 结果缓存，允许强制重跑
# =========================================================

with st.sidebar:

    st.markdown("### 控制台")

    # ---------- API Key 输入容错 ----------
    # 优先用 UI 输入；缺省回退 .env；两处都没配置则友好提示
    _env_key = os.getenv("DEEPSEEK_API_KEY", "") or ""
    _is_placeholder = _env_key.startswith("your_") or not _env_key

    st.markdown("#### 🔑 DeepSeek API Key")
    st.caption(
        "优先使用此处输入；留空则读取 .env"
        + ("（⚠️ .env 未配置有效 Key）" if _is_placeholder else "（✓ .env 已配置）")
    )
    _ui_key = st.text_input(
        "DEEPSEEK_API_KEY",
        value="",
        type="password",
        placeholder="sk-..." if _is_placeholder else "（使用 .env 中的 Key）",
        label_visibility="collapsed",
    )

    # 合成最终 Key：UI 输入优先，否则回退 .env
    _final_key = (_ui_key.strip() if _ui_key and _ui_key.strip() else _env_key)
    st.session_state["_deepseek_api_key"] = _final_key

    if not _final_key or _final_key.startswith("your_"):
        st.warning(
            "⚠️ 未检测到有效 API Key。请在上方输入或配置 .env 后重试。"
        )

    st.divider()

    if st.button(
        "🔄 重新分析",
        help="清空文件哈希与 AI 结果缓存，强制重新跑一遍解析流水线"
    ):
        for _key in (
            "last_file_hash",
            "findings",
            "prd",
            "testcases",
        ):
            st.session_state.pop(_key, None)
        st.success("已清空缓存，即将重新分析...")
        st.rerun()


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
# INPUT CARD
# =========================================================

st.html(
    """
    <div class="upload-card">

        <div class="upload-title">
            上传你的应用评价
        </div>

        <div class="upload-description">
            上传 JSON 文件或直接输入 App Store 应用名称，
            让 AI 将用户反馈转化为可执行的产品需求。
        </div>

    </div>
    """)


# =========================================================
# TABS — 两种输入模式
# =========================================================

tab_upload, tab_fetch = st.tabs(
    ["📁 上传文件分析", "🔗 链接/App 名称直接分析"]
)

reviews = None
uploaded_file = None


# ---------------------------------------------------------
# Tab 1: 文件上传（支持 JSON / CSV / XLSX）
# ---------------------------------------------------------

def _parse_tabular_file(uploaded_file):
    """
    用 pandas 读取 CSV / XLSX 文件，归一化为 [{...}, ...] 评论列表。

    依赖：pandas / openpyxl
    """
    import pandas as pd

    name = (uploaded_file.name or "").lower()
    if name.endswith(".csv"):
        df = pd.read_csv(uploaded_file)
    elif name.endswith((".xlsx", ".xls")):
        df = pd.read_excel(uploaded_file)
    else:
        raise ValueError(f"不支持的文件类型: {uploaded_file.name}")

    # 转为 dict 列表，NaN 自动转 None
    return df.where(pd.notna(df), None).to_dict(orient="records")


with tab_upload:

    uploaded_file = st.file_uploader(
        "上传评论文件（JSON / CSV / XLSX）",
        type=["json", "csv", "xlsx"]
    )

    if uploaded_file:

        try:

            _fname = (uploaded_file.name or "").lower()
            if _fname.endswith(".json"):
                reviews = json.load(uploaded_file)
            elif _fname.endswith((".csv", ".xlsx", ".xls")):
                reviews = _parse_tabular_file(uploaded_file)
            else:
                raise ValueError(
                    "仅支持 .json / .csv / .xlsx 文件"
                )

        except Exception as e:

            st.error(
                f"❌ 无法读取文件：{e}"
            )

            st.stop()

        if not isinstance(reviews, list):

            st.error(
                "❌ 文件解析后必须是数组结构（每行一条评论）。"
            )

            st.stop()


# ---------------------------------------------------------
# Tab 2: App Store 在线抓取
# ---------------------------------------------------------

with tab_fetch:

    st.markdown(
        "**输入 App Store 中的应用名称或 App ID**"
    )

    col_name, col_count = st.columns([3, 1])

    with col_name:
        app_name_input = st.text_input(
            "App 名称 / ID / apps.apple.com 链接",
            placeholder="如: Keep, 微信, 小红书, ID 414478124, 或粘贴 apps.apple.com/... 链接（含 us/cn 等区域）"
        )

    with col_count:
        review_count = st.slider(
            "抓取数量",
            min_value=10,
            max_value=200,
            value=50,
            step=10
        )

    if st.button(
        "🚀 抓取并分析",
        type="primary"
    ):

        if not app_name_input.strip():

            st.error(
                "❌ 请输入 App 名称或 ID。"
            )

            st.stop()

        try:

            # 分阶段 spinner：搜索 App ID → 抓取最新评论 → 校验评论格式
            with st.spinner("🔍 正在搜索 App ID（CN 区失败自动 US 区兜底）..."):

                fetched, fetch_meta = fetch_app_reviews(
                    app_name_input.strip(),
                    review_count
                )

            with st.spinner("✅ 正在校验评论格式..."):
                # 规范化校验：确保每条评论有非空 content
                valid_count = sum(1 for r in fetched if r.get("content"))

            st.session_state["_fetched_reviews"] = fetched
            st.session_state["_fetch_meta"] = fetch_meta
            st.session_state["_fetch_key"] = f"{app_name_input.strip()}:{review_count}"

            # 根据数据来源显示不同提示
            data_source = fetch_meta.get("data_source", "unknown")
            track_name = fetch_meta.get("track_name", app_name_input.strip())
            country = fetch_meta.get("country", "?").upper()

            if data_source == "scraper":
                st.success(
                    f"✓ 已抓取 {len(fetched)} 条评论 · 来源：app-store-scraper"
                    f"（{track_name}, {country} 区）"
                )
            elif data_source == "rss":
                st.success(
                    f"✓ 已抓取 {len(fetched)} 条评论 · 来源：Apple RSS Feed"
                    f"（{track_name}, {country} 区）"
                )
            elif data_source == "sample_fallback":
                reason = fetch_meta.get("fallback_reason", "网络异常")
                st.warning(
                    f"⚠️ 已触发网络限流/异常，自动启用该应用的最佳匹配预载样例数据。\n"
                    f"原因：{reason}\n"
                    f"已载入 {len(fetched)} 条样例评论，全流程可继续运行。"
                    f"如需真实数据，请稍后重试或更换网络环境。"
                )
            else:
                st.success(
                    f"✓ 已抓取 {len(fetched)} 条评论。"
                )

        except Exception as e:

            # 限流特殊提示
            if "429" in str(e) or "限流" in str(e):
                st.error(
                    f"❌ App Store 接口触发限流：{e}\n"
                    "建议稍后重试或减少抓取数量。"
                )
            else:
                st.error(
                    f"❌ 抓取失败：{e}"
                )

            st.stop()

    # 如果 session_state 里有抓取结果，加载到 reviews
    if reviews is None and "_fetched_reviews" in st.session_state:
        reviews = st.session_state["_fetched_reviews"]


# ---------------------------------------------------------
# 分析目标与限制（两种输入模式共享）
# ---------------------------------------------------------

analysis_goal = st.text_input(
    "🎯 分析目标与限制（可选）",
    placeholder="例如：重点关注低分评价、订阅转化率、或锻炼过程中的崩溃问题",
    help="填写后 AI 将在分析评论与生成 PRD 时优先聚焦于该方向"
)

# 记录 analysis_goal 到 session_state（供缓存 key 比较，goal 变化则触发重跑）
st.session_state["_analysis_goal"] = analysis_goal or ""


# =========================================================
# EMPTY STATE
# =========================================================

if not reviews:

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
                上传 reviews.json 或输入 App 名称开始分析。
            </div>

        </div>
        """)

    st.stop()


if not isinstance(reviews, list):

    st.error(
        "❌ 评论数据必须是 JSON 数组。"
    )

    st.stop()


st.success(
    f"✓ {len(reviews)} 条评论已加载。"
)


# =========================================================
# SESSION STATE CACHE — 文件哈希防重
# 输入没变时直接用缓存的 LLM 结果，避免重复调用 API 耗费 Token
# =========================================================

# 统一文件哈希：文件模式用文件内容 md5，抓取模式用 fetch_key
if uploaded_file:
    file_hash = "file:" + hashlib.md5(uploaded_file.getvalue()).hexdigest()
elif st.session_state.get("_fetch_key"):
    file_hash = "fetch:" + st.session_state["_fetch_key"]
else:
    file_hash = None

# analysis_goal 变化同样触发重跑（防止 goal 变了但还沿用旧结果）
_goal_text = (st.session_state.get("_analysis_goal") or "").strip()
if _goal_text:
    _goal_hash = hashlib.md5(_goal_text.encode("utf-8")).hexdigest()
    if file_hash:
        file_hash = f"{file_hash}|goal:{_goal_hash}"
    else:
        file_hash = f"goal:{_goal_hash}"

# 是否命中上次的文件哈希缓存（findings 已存在即说明上次完整跑完）
_cache_hit = bool(
    file_hash
    and st.session_state.get("last_file_hash") == file_hash
    and "findings" in st.session_state
)

if file_hash and st.session_state.get("last_file_hash") != file_hash:
    # 输入变了，清掉 LLM 结果缓存（保留 _fetched_reviews）
    st.session_state["last_file_hash"] = file_hash
    st.session_state.pop("findings", None)
    st.session_state.pop("prd", None)
    st.session_state.pop("testcases", None)

if _cache_hit:
    st.warning(
        "⚠️ 检测到您上传了与上次完全相同的文件/数据！"
        "已自动跳过重复的 AI 解析流程，避免消耗 Token。"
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

    cleaned_reviews, dedup_stats = clean_reviews_with_stats(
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

    if len(cleaned_reviews) == 0:
        raise ValueError(
            "clean_reviews() 返回了空列表——"
            "原始数据中没有任何有效评论（可能字段名不匹配）。"
            "请检查评论数据是否包含 content / review / text 字段。"
        )

    st.success(
        f"✓ Step 1 completed · 已处理 {len(cleaned_reviews)} 条评论。"
    )

    # 内部 content 去重提示
    if dedup_stats.get("duplicates_removed", 0) > 0:
        st.info(
            f"ℹ️ 自动清理完成：已剔除 {dedup_stats['duplicates_removed']} 条重复评论，"
            f"剩余 {dedup_stats['remaining']} 条有效评论进行 AI 分析"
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


# ---------- API Key 安全拦截 ----------
# 主流程进入 LLM 调用前，二次校验 Key 是否已配置
# 防止用户忽略侧边栏 warning 直接点开始分析导致 RuntimeError crash
_api_key = st.session_state.get("_deepseek_api_key") or ""
if not _api_key or _api_key.startswith("your_"):
    st.warning(
        "⚠️ 请先在侧边栏配置您的 API Key 以继续分析。"
        "\n\n"
        "操作方式：\n"
        "1. 点击左侧「>」展开侧边栏\n"
        "2. 在「🔑 DeepSeek API Key」输入框中填入您的 Key（sk-...）\n"
        "3. 或在项目根目录的 .env 文件中配置 DEEPSEEK_API_KEY=sk-...\n\n"
        "获取地址：https://platform.deepseek.com/api_keys"
    )
    st.stop()


try:

    if "findings" in st.session_state:
        findings = st.session_state["findings"]
    else:
        with st.spinner(
            "AI 正在分析评论，请稍候..."
        ):

            findings = _get_llm_funcs()["analyze_reviews"](
                cleaned_reviews,
                analysis_goal=analysis_goal,
            )

        st.session_state["findings"] = findings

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

    if "prd" in st.session_state:
        prd = st.session_state["prd"]
    else:
        with st.spinner(
            "AI 正在生成 Product Requirements..."
        ):

            prd = _get_llm_funcs()["generate_prd"](
                findings,
                total_reviews=len(cleaned_reviews),
                analysis_goal=analysis_goal,
            )

        st.session_state["prd"] = prd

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

    if "testcases" in st.session_state:
        testcases = st.session_state["testcases"]
    else:
        with st.spinner(
            "AI 正在生成 QA Test Cases..."
        ):

            testcases = _get_llm_funcs()["generate_testcases"](
                prd,
                total_reviews=len(cleaned_reviews)
            )

        st.session_state["testcases"] = testcases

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

        result = _get_llm_funcs()["validate_traceability"](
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


# 数据来源标签：实时生成 vs 缓存复用
if _cache_hit:
    st.markdown("🟡 **数据来源：本地缓存**（输入未变化，已复用上次 AI 结果以节省 Token）")
else:
    st.markdown("🟢 **数据来源：实时 AI 生成**（本次为全新解析流程）")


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

        target_version = safe_text(
            get_value(
                req,
                "target_version",
                "版本规划",
                "目标版本",
                default="未指定"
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

                <div class="req-label">
                    Target Version
                </div>

                <div class="req-text">
                    {target_version}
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
# PRD EXPORT — 下载 Markdown / Word 文档
# =========================================================

# 生成导出数据（PRD 为空时按钮禁用）
if requirements:
    try:
        # 延迟导入 exporter（python-docx 重 IO，避免首屏加载）
        from modules.exporter import export_prd_to_markdown, export_prd_to_docx
        md_data = export_prd_to_markdown(requirements)
        docx_data = export_prd_to_docx(requirements)
        _export_disabled = False
    except Exception as e:
        st.error(f"❌ 导出数据生成失败：{e}")
        md_data = ""
        docx_data = b""
        _export_disabled = True
else:
    md_data = ""
    docx_data = b""
    _export_disabled = True

st.markdown("##### 导出 PRD 文档")
_col_dl1, _col_dl2 = st.columns(2)

with _col_dl1:
    st.download_button(
        "📥 导出 PRD (.md)",
        data=md_data,
        file_name="PRD_Requirements.md",
        mime="text/markdown",
        disabled=_export_disabled,
        help="请先生成 PRD" if _export_disabled else "下载 Markdown 格式的 PRD 文档",
    )

with _col_dl2:
    st.download_button(
        "📥 导出 PRD (.docx)",
        data=docx_data,
        file_name="PRD_Requirements.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        disabled=_export_disabled,
        help="请先生成 PRD" if _export_disabled else "下载 Word 格式的 PRD 文档",
    )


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