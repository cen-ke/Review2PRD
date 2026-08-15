"""
JSON Utils
容错 JSON 解析：剥离 Markdown 标记 → 直接解析 → json-repair 修复 → 提取最外层。
API Key 安全清理：strip + 过滤非 ASCII 字符，防止 urllib3 latin-1 编码错误。
"""
import json
import re


def sanitize_api_key(key):
    """
    清理 API Key，防止 urllib3 抛出 'latin-1 codec can't encode' 错误。

    处理步骤：
      1. None / 空值直接返回
      2. strip 首尾空白（包括不可见字符如 BOM、零宽空格等）
      3. 过滤掉非 ASCII 可打印字符（仅保留 0x20~0x7E）
      4. 再次 strip

    Args:
        key: 原始 API Key 字符串

    Returns:
        清理后的安全 API Key
    """
    if not key or not isinstance(key, str):
        return key
    # strip 首尾空白（包括 BOM \ufeff 等不可见字符）
    key = key.strip().strip("\ufeff").strip()
    # 仅保留 ASCII 可打印字符（0x20 空格 ~ 0x7E 波浪号）
    # 这会剔除任何非 Latin-1 兼容字符，防止 urllib3 headers 编码错误
    key = "".join(c for c in key if 32 <= ord(c) <= 126)
    return key.strip()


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
