"""
JSON Utils
容错 JSON 解析：剥离 Markdown 标记 → 直接解析 → json-repair 修复 → 提取最外层。
"""
import json
import re


def safe_json_loads(text):
    """
    强力容错 JSON 解析。

    依次尝试：
      a. 剥离 ```json / ``` 等 Markdown 代码块标记
      b. 直接 json.loads
      c. json_repair.repair_json 修复后再 json.loads
      d. 提取最外层 { } 或 [ ] 之间的内容解析

    Args:
        text: LLM 返回的原始文本

    Returns:
        parsed dict / list

    Raises:
        json.JSONDecodeError: 所有方法都失败时
    """
    if not text or not isinstance(text, str):
        raise ValueError("Empty or non-string input to safe_json_loads")

    text = text.strip()

    # ---------- a. 剥离 Markdown 代码块标记 ----------
    # 匹配开头的 ```json 或 ```
    text = re.sub(r"^```(?:json|JSON)?\s*\n?", "", text)
    # 匹配结尾的 ```
    text = re.sub(r"\n?```\s*$", "", text)
    text = text.strip()

    # ---------- b. 直接解析 ----------
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # ---------- c. json-repair 修复 ----------
    try:
        from json_repair import repair_json

        repaired = repair_json(text)
        if isinstance(repaired, str):
            return json.loads(repaired)
        return repaired
    except Exception:
        pass

    # ---------- d. 提取最外层 { } ----------
    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > 0:
        try:
            return json.loads(text[start:end])
        except json.JSONDecodeError:
            # 再试一次 json-repair + 提取
            try:
                from json_repair import repair_json

                repaired = repair_json(text[start:end])
                if isinstance(repaired, str):
                    return json.loads(repaired)
                return repaired
            except Exception:
                pass

    # ---------- e. 提取最外层 [ ] ----------
    start = text.find("[")
    end = text.rfind("]") + 1
    if start != -1 and end > 0:
        try:
            return json.loads(text[start:end])
        except json.JSONDecodeError:
            pass

    # ---------- f. 全部失败 ----------
    raise json.JSONDecodeError(
        "safe_json_loads: Failed to parse JSON after all attempts. "
        f"First 200 chars: {text[:200]!r}",
        text, 0
    )
