"""
全链路 Review traceability 工具。

职责：
1. normalize_review_id() — 把 AI 可能返回的任意 review 引用格式
   （R1、Review 1、评论1、review-1、REVIEW-001、1、"1" …）
   规范化为稳定的 REVIEW-NNN 字面量。

2. normalize_review_ids_in_findings / prd / testcases — 在各 AI
   模块返回结果后立即调用，保证后续环节只看到精确 review_id。

所有规范化都**基于原始 cleaned_reviews 列表长度** —— REVIEW-NNN 的
"NNN" 就是 cleaner.py 分配时的序号（第 1 条 → 001，第 2 条 → 002...）。
只要 cleaned_reviews 的顺序不变，映射就完全稳定。
"""
import re


_NAMED_RE = re.compile(
    r"(?:\b|^)(?:Review|review|复习|评论|R|r)\s*[-_#]?\s*(\d+)"
)

# REVIEW-001 本身也匹配（提取 001），方便把 REVIEW-001 归一到同一格式
_REVIEW_NNN_RE = re.compile(r"^REVIEW-(\d+)$", re.IGNORECASE)


def normalize_review_id(raw, total_reviews=None):
    """
    把任意 review 引用规范化为 REVIEW-NNN。

    参数:
      raw:          任意类型值（str、int、None …）
      total_reviews: cleaned_reviews 的长度；用来校验下标是否越界。
                     传 None 则不做越界检查，只做格式转换。

    返回:
      str: "REVIEW-NNN" — 规范化后的精确 id。
      None: 完全无法解析或超出范围。
    """
    if raw is None:
        return None

    # ---------- 1. REVIEW-001 格式本身 ----------
    if isinstance(raw, str):
        m = _REVIEW_NNN_RE.match(raw.strip())
        if m:
            n = int(m.group(1))
            if total_reviews is None or (1 <= n <= total_reviews):
                return f"REVIEW-{n:03d}"

    # ---------- 2. 命名式：Review 1 / R1 / r-1 / 评论1 / 复习1 ----------
    if isinstance(raw, str):
        stripped = raw.strip()
        m = _NAMED_RE.search(stripped)
        if m:
            n = int(m.group(1))
            if total_reviews is None or (1 <= n <= total_reviews):
                return f"REVIEW-{n:03d}"

    # ---------- 3. 纯数字：int 或可转 int 的 str ----------
    try:
        n = int(raw)
        if total_reviews is None or (1 <= n <= total_reviews):
            return f"REVIEW-{n:03d}"
    except (TypeError, ValueError):
        pass

    # ---------- 4. 无法解析 ----------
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

    只改 source_review_ids，其他测试用例字段（preconditions、steps、
    expected_result、title 等）完全不动。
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
