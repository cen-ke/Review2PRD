"""
Exporter Module
将生成的 PRD 需求文档导出为 Markdown (.md) 与 Word (.docx)。

两个导出函数均兼容中英文 JSON 字段名，且自带 HTML 标签清理，
确保导出内容为纯文本。
"""
import io
import re
import html


def _clean(text):
    """清理文本：反转义 HTML 实体 → 剥离标签 → 再反转义，返回纯文本。"""
    if text is None:
        return ""
    text = str(text)
    text = html.unescape(text)
    text = re.sub(r"<[^>]*>", "", text)
    text = html.unescape(text)
    text = re.sub(r"<[^>]*>", "", text)
    return text.strip()


def _get_value(req, *keys, default=""):
    """按优先级获取需求字段（兼容中英文键名）。"""
    if not isinstance(req, dict):
        return default
    for key in keys:
        if key in req and req[key] is not None:
            return req[key]
    return default


def _get_text(req, *keys, default=""):
    """获取并清理文本字段。"""
    return _clean(_get_value(req, *keys, default=default))


def _get_criteria(req):
    """获取验收标准列表（兼容 str/list/None）。"""
    value = _get_value(req, "acceptance_criteria", "验收标准", default=[])
    if isinstance(value, list):
        items = [_clean(c) for c in value]
        return [c for c in items if c]
    if isinstance(value, str):
        cleaned = _clean(value)
        return [cleaned] if cleaned else []
    return []


def _get_source_review_ids(req):
    """获取溯源评论 ID 列表。"""
    value = _get_value(req, "source_review_ids", default=[])
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def export_prd_to_markdown(prd_list):
    """
    将 PRD 需求数组格式化为结构清晰的 Markdown 文本。

    Args:
        prd_list (list): PRD 需求列表（dict 数组）

    Returns:
        str: Markdown 文本
    """
    prd_list = prd_list or []
    lines = []

    lines.append("# 产品需求文档 (PRD)")
    lines.append("")
    lines.append(f"> 由 Review2PRD 自动生成 · 共 {len(prd_list)} 条需求")
    lines.append("")
    lines.append("---")
    lines.append("")

    if not prd_list:
        lines.append("_暂无需求内容。_")
        return "\n".join(lines)

    for req in prd_list:
        req_id = _get_text(req, "requirement_id", "需求编号", "id", default="REQ-UNKNOWN")
        requirement = _get_text(req, "requirement", "需求", "title", "标题", default="未命名需求")
        priority = _get_text(req, "priority", "优先级", default="未指定")
        target_version = _get_text(req, "target_version", "版本规划", "目标版本", default="未指定")
        problem = _get_text(req, "problem", "问题", default="")
        criteria = _get_criteria(req)
        source_ids = _get_source_review_ids(req)

        lines.append(f"## {req_id} · {requirement}")
        lines.append("")
        lines.append(f"- **优先级 (Priority)**: {priority}")
        lines.append(f"- **版本规划 (Target Version)**: {target_version}")
        if problem:
            lines.append(f"- **痛点归因 (Problem)**: {problem}")
        lines.append("")

        if criteria:
            lines.append("### 验收标准 (Acceptance Criteria)")
            lines.append("")
            for i, c in enumerate(criteria, 1):
                lines.append(f"{i}. {c}")
            lines.append("")

        if source_ids:
            lines.append(f"> 溯源评论: {', '.join(source_ids)}")
            lines.append("")

        lines.append("---")
        lines.append("")

    return "\n".join(lines)


def export_prd_to_docx(prd_list):
    """
    使用 python-docx 构建 Word 文档，返回 io.BytesIO 二进制流。

    Args:
        prd_list (list): PRD 需求列表（dict 数组）

    Returns:
        io.BytesIO: Word 文档二进制流
    """
    from docx import Document
    from docx.shared import Pt

    prd_list = prd_list or []
    doc = Document()

    # 标题
    title = doc.add_heading("产品需求文档 (PRD)", level=0)
    doc.add_paragraph(f"由 Review2PRD 自动生成 · 共 {len(prd_list)} 条需求")

    if not prd_list:
        doc.add_paragraph("暂无需求内容。")
    else:
        for req in prd_list:
            req_id = _get_text(req, "requirement_id", "需求编号", "id", default="REQ-UNKNOWN")
            requirement = _get_text(req, "requirement", "需求", "title", "标题", default="未命名需求")
            priority = _get_text(req, "priority", "优先级", default="未指定")
            target_version = _get_text(req, "target_version", "版本规划", "目标版本", default="未指定")
            problem = _get_text(req, "problem", "问题", default="")
            criteria = _get_criteria(req)
            source_ids = _get_source_review_ids(req)

            # 需求标题（二级）
            doc.add_heading(f"{req_id} · {requirement}", level=1)

            # 优先级 & 版本规划 & 痛点
            p_priority = doc.add_paragraph()
            p_priority.add_run("优先级 (Priority): ").bold = True
            p_priority.add_run(priority)

            p_version = doc.add_paragraph()
            p_version.add_run("版本规划 (Target Version): ").bold = True
            p_version.add_run(target_version)

            if problem:
                p_problem = doc.add_paragraph()
                p_problem.add_run("痛点归因 (Problem): ").bold = True
                p_problem.add_run(problem)

            # 验收标准
            if criteria:
                doc.add_heading("验收标准 (Acceptance Criteria)", level=2)
                for i, c in enumerate(criteria, 1):
                    doc.add_paragraph(c, style="List Number")

            # 溯源评论
            if source_ids:
                p_src = doc.add_paragraph()
                p_src.add_run("溯源评论: ").bold = True
                p_src.add_run(", ".join(source_ids))

            # 需求间分隔
            doc.add_paragraph("")

    # 写入 BytesIO
    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer
