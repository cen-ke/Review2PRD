"""
全链路 Review traceability 工具。

职责：
1. normalize_review_id() — 把 AI 可能返回的任意 review 引用格式
   （R1、Review 1、评论1、review-1、REVIEW-001、审查 REVIEW-001 …）
   规范化为稳定的 REVIEW-NNN 字面量。

2. normalize_review_ids_in_findings / prd / testcases — 在各 AI
   模块返回结果后立即调用，保证后续环节只看到精确 review_id。
"""
import re


# 优先匹配标准 REVIEW-NNN 格式（含中英文前缀干扰）。
# 必须放在兜底之前，避免 "REQ-001-005" 这类 ID 被误判。
_REVIEW_NNN_RE = re.compile(r"REVIEW[-_\s:：]*(\d+)", re.IGNORECASE)

# LLM 可能附加的中文/英文前缀。
_PREFIX = (
    r"(?:审查|评论|复习|评审|评估|评测|评议|review|Review|REVIEW|R|r)"
)

# 命名式：前缀词 + 可选分隔符 + 数字。
_NAMED_RE = re.compile(
    rf"{_PREFIX}\s*[-_#:：]?\s*(\d+)",
    re.IGNORECASE,
)

# 兜底：字符串里任意数字。
_DIGIT_FALLBACK_RE = re.compile(r"(\d+)")


def normalize_review_id(review_ref, total_reviews=None):
    """
    终极容错 Review ID 解析。
    能吞掉任意中文/英文前缀（"审查"、"评论"、"Review" 等），
    提取数字并格式化为标准 "REVIEW-001"（补零 3 位）。

    匹配优先级：
      1. REVIEW-NNN 格式（最精确，避免 "REQ-001-005" 误中）
      2. 命名式前缀 + 数字（"审查 1"、"Review 2"、"R-3"）
      3. 纯数字（int 或 "5"）
      4. 兜底：硬扫字符串里第一个数字

    参数:
      review_ref:    任意类型值（str、int、None …）
      total_reviews: cleaned_reviews 的长度；用来校验越界。
                     传 None 则不做越界检查。

    返回:
      str: "REVIEW-NNN"
      None: 无法解析或超出 [1, total_reviews] 范围
    """
    if not review_ref:
        return None

    # ---------- 辅助：越界检查 ----------
    def _valid(n):
        return total_reviews is None or (1 <= n <= total_reviews)

    # ---------- 1. 字符串 ----------
    if isinstance(review_ref, str):
        text = review_ref.strip()
        if not text:
            return None

        # 1a. 优先匹配 REVIEW-NNN（吞掉前缀干扰，如 "审查 REVIEW-001"）
        m = _REVIEW_NNN_RE.search(text)
        if m:
            n = int(m.group(1))
            return f"REVIEW-{n:03d}" if _valid(n) else None

        # 1b. 命名式：前缀词 + 数字（"评论 1"、"R1"、"review-2"）
        m = _NAMED_RE.search(text)
        if m:
            n = int(m.group(1))
            return f"REVIEW-{n:03d}" if _valid(n) else None

        # 1c. 纯数字字符串
        try:
            n = int(text)
            return f"REVIEW-{n:03d}" if _valid(n) else None
        except ValueError:
            pass

        # 1d. 兜底：硬扫第一个数字
        m = _DIGIT_FALLBACK_RE.search(text)
        if m:
            n = int(m.group(1))
            return f"REVIEW-{n:03d}" if _valid(n) else None

        return None

    # ---------- 2. 非字符串：尝试 int ----------
    try:
        n = int(review_ref)
        return f"REVIEW-{n:03d}" if _valid(n) else None
    except (TypeError, ValueError):
        pass

    return None


def normalize_review_ids_list(raw_list, total_reviews=None):
    """
    规范化一个 source_review_ids 列表。

    - 跳过 None / 空字符串
    - 每个能解析的条目都变成 REVIEW-NNN
    - 去重（保持原顺序）
    - 无法解析的条目原样保留（让 validator 明确报错）
    """
    if not isinstance(raw_list, list):
        return raw_list

    seen = set()
    result = []
    for item in raw_list:
        if item is None or item == "":
            continue
        normalized = normalize_review_id(item, total_reviews)
        target = normalized if normalized is not None else item
        if target not in seen:
            seen.add(target)
            result.append(target)
    return result


# =========================================================
# 对 AI 返回的各层级结构做规范化
# =========================================================

def normalize_review_ids_in_findings(findings, total_reviews):
    """
    对 analyze_reviews 的输出：
    findings["findings"][*]["source_review_ids"] 全部规范化。
    """
    if not isinstance(findings, dict):
        return findings
    items = findings.get("findings")
    if not isinstance(items, list):
        return findings
    for finding in items:
        if not isinstance(finding, dict):
            continue
        if "source_review_ids" in finding:
            finding["source_review_ids"] = normalize_review_ids_list(
                finding["source_review_ids"], total_reviews
            )
    return findings


def normalize_review_ids_in_prd(prd, total_reviews):
    """
    对 generate_prd 的输出：
    prd["requirements"][*]["source_review_ids"] 全部规范化。
    """
    if not isinstance(prd, dict):
        return prd
    items = prd.get("requirements")
    if not isinstance(items, list):
        return prd
    for req in items:
        if not isinstance(req, dict):
            continue
        if "source_review_ids" in req:
            req["source_review_ids"] = normalize_review_ids_list(
                req["source_review_ids"], total_reviews
            )
    return prd


def normalize_review_ids_in_testcases(testcases, total_reviews):
    """
    对 generate_testcases 的输出：
    testcases["test_cases"][*]["source_review_ids"] 全部规范化。
    """
    if not isinstance(testcases, dict):
        return testcases
    items = testcases.get("test_cases")
    if not isinstance(items, list):
        return testcases
    for tc in items:
        if not isinstance(tc, dict):
            continue
        if "source_review_ids" in tc:
            tc["source_review_ids"] = normalize_review_ids_list(
                tc["source_review_ids"], total_reviews
            )
    return testcases