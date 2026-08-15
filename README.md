# Review2PRD

> 基于 Large Language Model（LLM）的用户评论分析工具，可自动将用户评价转换为产品需求（PRD）、版本规划（Release Plan）、验收标准（Acceptance Criteria）、测试用例（Test Cases），并完成全流程可追溯性验证（Traceability Validation）。

---

## 📌 项目背景与解决的痛点

在产品开发过程中，产品经理通常需要阅读大量用户评论，从中整理问题、分析需求，再编写 PRD 和测试用例。整个过程耗时较长，而且面对大量评论时容易遗漏重要信息。

随着大语言模型的发展，这部分工作可以借助 AI 自动完成，但 LLM 在生成内容时存在输出格式不稳定、引用信息不一致等问题，例如：
* `Review 1` / `review-001` / `评论1` / `R-01` / `Review#1`

这些混乱的格式会导致后续的需求推导与测试用例无法精准关联到原始反馈。

**Review2PRD** 通过引入 **Traceability Pipeline** 和 **容错清洗管道**，实现了从用户反馈到产品需求的全流程结构化输出，并通过统一的引用规范与追溯校验看板，保证每一条生成的测试用例都能 100% 精准溯源到真实用户评论。

---

## ✨ 核心功能

- **多源数据接入**：支持本地 `.json`、`.csv`、`.xlsx` 文件上传，或直接输入 **App Store 应用名称 / 数字 ID / 应用链接**（支持美区 `/us/` 与国区 `/cn/` 自动识别解析与抓取）。
- **哈希防重与内容去重**：内置 MD5 哈希校验，上传相同文件时自动命中缓存跳过重复调用；自动清理文件内部重复评论，避免 Token 浪费。
- **自定义分析目标与限制**：支持输入特定分析方向（如“重点关注崩溃问题”、“订阅转化率”或“低分评价”），定向提炼关键痛点。
- **动态痛点提取与版本规划**：AI 自动完成反馈聚类与问题归因，并输出带有优先级（P0/P1/P2）与建议迭代版本（如 v1.0, v1.1）的产品需求。
- **结构化 QA 测试用例生成**：基于需求自动推导前置条件、测试步骤与预期结果。
- **全链路可追溯性验证看板**：建立 `Review -> Finding -> Requirement -> Test Case` 的双向链条，并在 UI 界面实时展示 100% 校验结果。
- **多格式文档导出**：支持将生成的 PRD 文档一键导出为 **Markdown (.md)** 或 **Word (.docx)** 本地文件。

---

## 🌐 高健壮性网络与数据降级策略

> **内置多重 Fallback 机制**：抓取 App Store 评论时优先调用 Search API 与 RSS，若遇到网络封锁、超时或频控限流，系统将**自动无缝降级加载对应应用的预载数据**，确保 AI 分析、PRD 生成与测试用例导出等核心链条 **100% 可靠可用**。

---

## 🛠️ 技术栈

- **语言 / 框架**：Python 3.10+ / Streamlit
- **LLM 集成**：OpenAI API / DeepSeek API / Prompt Engineering / `json-repair` (结构化 JSON 容错)
- **数据抓取与处理**：`requests` / `app-store-scraper` / `pandas` / `python-docx`
- **算法与校验**：MD5 文件签名 / 正则编号规范化 / 自定义关联校验器

---

## 📁 项目结构

```text
Review2PRD/
├── app.py                     # Streamlit 主界面与业务调度流
├── requirements.txt           # 项目依赖包列表
├── README.md                  # 项目说明文档
├── .env.example               # 环境变量示例文件
│
├── modules/                   # 核心功能模块
│   ├── collector.py           # App Store 链接解析、API lookup 与评论抓取
│   ├── cleaner.py             # 评论文本清洗、去重与标准化编号分配
│   ├── analyzer.py            # AI 用户痛点聚类与问题归因分析
│   ├── prd_generator.py       # 结构化 PRD 与版本规划 (Release Plan) 生成
│   ├── testcase_generator.py  # QA 测试用例推导
│   ├── traceability.py        # 引用 ID 正则化与强容错提纯管道
│   ├── validator.py           # 全链路 100% 可追溯性验证引擎
│   └── exporter.py            # PRD 导出为 Markdown 和 Docx 逻辑
│
├── sample_data/               # 本地测试样例数据
│   └── reviews.json
│
└── screenshots/               # 系统运行效果截图