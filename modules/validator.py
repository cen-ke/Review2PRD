"""
Validator Module
追溯性校验器，验证“测试用例 -> 需求 -> 痛点 -> 原始评论”的全链路溯源逻辑。
提供确定性的 ID 规范化解析与无幻觉/无断链检测看板。
"""
from .traceability import (
    normalize_review_ids_list,
    normalize_review_ids_in_prd,
    normalize_review_ids_in_testcases,
)


def resolve_review(review_ref, reviews, review_id_set, review_map, total_reviews):
    """
    Review 引用解析 —— 入口先做一次确定性规范化，再精确匹配。

    1. 先用 traceability.normalize_review_id 把任意格式
       （Review 1 / R1 / 评论1 / 1 / REVIEW-001）统一成 REVIEW-NNN。
       这一步是 100% 确定性的代码，不依赖 prompt。
    2. 再在 review_id_set 中精确命中。

    PRD 顺序变化时依然正确：因为规范化基于 cleaner 分配的序号，
    而不是 validator 当前接收到的 reviews 的位置。
    """

    if review_ref is None or review_ref == "":
        return None

    from .traceability import normalize_review_id

    normalized = normalize_review_id(review_ref, total_reviews)

    # 规范化后的值必须精确命中 review_id_set
    if normalized is not None and normalized in review_id_set:
        return review_map.get(normalized)

    return None


def validate_traceability(reviews, findings, prd, testcases):
    """
    reviews: 必须是 cleaner.clean_reviews() 的输出（每条都带 review_id）。
    """
    print("Validate Traceability...")

    valid_testcases = []
    invalid_testcases = []
    evidence_warnings = []

    total_reviews = len(reviews) if isinstance(reviews, list) else None

    # =========================
    # 1. 建立 Review 索引
    #    优先用 cleaner.py 注入的 review_id（REVIEW-001 格式）。
    # =========================

    review_map = {}
    review_id_set = set()

    for review in reviews:
        if not isinstance(review, dict):
            continue
        rid = review.get("review_id") or review.get("id")
        if rid is not None:
            review_map[rid] = review
            review_id_set.add(rid)

    # =========================
    # 1.1 双重保险：对 prd 和 testcases 入口再做一次规范化
    # （即使上游哪一环漏掉了，这里也能补救）
    # =========================
    prd = normalize_review_ids_in_prd(prd, total_reviews)
    testcases = normalize_review_ids_in_testcases(testcases, total_reviews)

    # =========================
    # 2. 建立 Finding 索引
    # =========================

    finding_list = findings.get("findings", [])

    finding_map = {}

    for finding in finding_list:
        finding_id = finding.get("finding_id")

        if finding_id is not None:
            finding_map[finding_id] = finding

    finding_ids = set(finding_map.keys())

    # =========================
    # 3. 建立 Requirement 索引
    # =========================

    requirement_list = prd.get("requirements", [])

    requirement_map = {}

    for requirement in requirement_list:
        requirement_id = requirement.get("requirement_id")

        if requirement_id is not None:
            requirement_map[requirement_id] = requirement

    requirement_ids = set(requirement_map.keys())

    # =========================
    # 4. 检查每一个 Requirement
    # =========================

    for requirement in requirement_list:

        requirement_id = requirement.get("requirement_id")

        source_finding_ids = requirement.get(
            "source_finding_ids", []
        )

        source_review_ids = requirement.get(
            "source_review_ids", []
        )

        warnings = []

        # -------------------------
        # 检查 Finding
        # -------------------------

        if not isinstance(source_finding_ids, list):

            warnings.append(
                "source_finding_ids must be a list"
            )

        else:

            for finding_id in source_finding_ids:

                if finding_id not in finding_ids:

                    warnings.append(
                        f"Finding {finding_id} does not exist"
                    )

        # -------------------------
        # 检查 Review
        # -------------------------

        if not isinstance(source_review_ids, list):

            warnings.append(
                "source_review_ids must be a list"
            )

        else:

            for review_ref in source_review_ids:

                if resolve_review(
                    review_ref, reviews, review_id_set, review_map, total_reviews
                ) is None:

                    warnings.append(
                        f"Review {review_ref} does not exist"
                    )

        # -------------------------
        # 保存警告
        # -------------------------

        if warnings:

            evidence_warnings.append(
                {
                    "type": "requirement",
                    "requirement_id": requirement_id,
                    "warnings": warnings
                }
            )

    # =========================
    # 5. 检查每一个 Test Case
    # =========================

    testcase_list = testcases.get("test_cases", [])

    for testcase in testcase_list:

        errors = []

        test_case_id = testcase.get("test_case_id")

        requirement_id = testcase.get(
            "requirement_id"
        )

        source_review_ids = testcase.get(
            "source_review_ids"
        )

        # -------------------------
        # Test Case ID
        # -------------------------

        if not test_case_id:

            errors.append(
                "Missing test_case_id"
            )

        # -------------------------
        # Requirement
        # -------------------------

        if not requirement_id:

            errors.append(
                "Missing requirement_id"
            )

        elif requirement_id not in requirement_ids:

            errors.append(
                f"Requirement {requirement_id} does not exist"
            )

        # -------------------------
        # Review IDs
        # -------------------------

        if not isinstance(source_review_ids, list):

            errors.append(
                "source_review_ids must be a list"
            )

        elif len(source_review_ids) == 0:

            errors.append(
                "source_review_ids cannot be empty"
            )

        else:

            for review_ref in source_review_ids:

                if resolve_review(
                    review_ref, reviews, review_id_set, review_map, total_reviews
                ) is None:

                    errors.append(
                        f"Review {review_ref} does not exist"
                    )

        # =========================
        # 6. 判断 Test Case
        # =========================

        if errors:

            invalid_testcases.append(
                {
                    "test_case_id": test_case_id,
                    "errors": errors
                }
            )

        else:

            valid_testcases.append(testcase)

    # =========================
    # 7. 最终结果
    # =========================

    result = {
        "valid": valid_testcases,
        "invalid": invalid_testcases,
        "evidence_warnings": evidence_warnings,
        "valid_count": len(valid_testcases),
        "invalid_count": len(invalid_testcases),
        "warning_count": len(evidence_warnings)
    }

    return result