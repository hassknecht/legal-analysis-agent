# Legal Analysis Agent — Generic Package



## Orca 3.2 双人审查与独立督查

[独立督查、交接及定向复验](skills/ai-legal-contract-review/orca/docs/Supervision.md) · [四项流程验证](skills/ai-legal-contract-review/orca/docs/GuardLogic.md)

冻结、汇集、拟改稿和收到交付时运行 `python3 legal.py supervise CASE`。默认生成本地任务，外部派发须有本案许可和预算。核证人独立确认交付版本，保留所有未决事项。

参阅 [启动说明](skills/ai-legal-contract-review/orca/START.md)、[鉴定式与请求权](skills/ai-legal-contract-review/orca/docs/Method.md) 及 [复核记录](skills/ai-legal-contract-review/orca/docs/Protocol.md)。从仓库运行时，在 skills/ai-legal-contract-review/orca 目录执行 python3 tools/checks.py setup。由已获准的 Gemini 会话初审，另一模型的主会话独立复核后合并。只作定位时不调度。Lean 检查已提交的要件、证据条件、争点及修改授权。检查结果不构成签署许可。请只使用虚构材料测试公开项目。

[九个模块与运行示例](skills/ai-legal-contract-review/orca/docs/Modules.md)涵盖权利义务、规则适用、请求权及依据范围、许可、冲突、反例、履行与最小修改。进入 orca 目录执行 `sh start.sh`，使用已安装的 Lean 4.19.0 执行 `sh start.sh verify`。

[3.1 分级与独立核证](skills/ai-legal-contract-review/orca/docs/Upgrade31.md) · [核证表单](skills/ai-legal-contract-review/orca/docs/Assist.md)

## 目录结构

```
legal_package/
├── README.md                              ← 本文件
├── agent/
│   └── system-prompt.md                   ← Agent system prompt (v3.5，已脱敏)
└── skills/
    ├── ai-legal-contract-review/          ← 主分析 skill（合同审查 + CUAD + 多法系）
    │   ├── SKILL.md
    │   ├── examples/                         ← 虚构审查记录与待核对结论
    │   ├── tests/                            ← Python 回归测试
    │   ├── verification/Review.lean          ← 必要条件的 Lean 4 证明
    │   ├── references/
    │   │   ├── scoped-workflows.md
    │   │   ├── review-gate.md
    │   │   ├── company-product-baseline.md   ← 通用空白模板（每个项目填入）
    │   │   ├── cuad-categories.md
    │   │   ├── jurisdiction-disputes.md
    │   │   ├── market-benchmarks.md
    │   │   ├── template-carryover-traps.md
    │   │   └── upstream-mapping.md
    │   └── scripts/
    │       ├── product_scope.py
    │       ├── product_review.py
    │       ├── docx_review.py
    │       ├── redline_review.py
    │       ├── review_gate.py
    │       ├── text_checks.py
    │       └── apply_redlines.py
    ├── safe-docx-edit/                    ← 安全编辑 .docx（保留 tracked changes）
    │   ├── SKILL.md
    │   └── scripts/safe_docx_append.py
    └── feishu-reader/                     ← 飞书云盘内容读取（可选）
        ├── SKILL.md
        └── scripts/
            ├── feishu_drive_api.py
            └── parse_feishu_url.py
```

## 使用方式

### 1. Agent system prompt
将 `agent/system-prompt.md` 作为目标平台 (Claude / Alice / 自建 harness)
的 system prompt。**Part 4 (Engagement Baseline)** 优先沿用已核实的本项目资料，仅补会改变判断的缺项。

### 2. Skills
- **ai-legal-contract-review** — 主 skill。按需核对
  `references/company-product-baseline.md` 中的留空字段（公司架构 / 产品 /
  上游依赖 / 高风险领域）。
- **safe-docx-edit** — 用于输出带 tracked changes 的 Word 文档（agent 提
  到生成 redline 时必须调用此 skill，不能用 python-docx 直接保存）。
- **feishu-reader** — 仅在需要读取飞书云盘内容时启用；其他场景可移除。

### 3. 模型与工具建议
- **模型**: Claude Opus 4.x / Sonnet 4.x（推理深度优先）
- **必备工具**: Read, Write, Edit, Bash, Glob, Grep, WebSearch, WebFetch
- **可选 MCP**: lark-mcp（如需飞书联动）

### 4. 按具体决定核对证据

参见[运行指引及虚构示例](skills/ai-legal-contract-review/references/review-gate.md)。
主程序或独立审查人先确定必要事项并提供经核实的记录。模型只提交待核对的结论。
程序按项目、版本、行为范围及当事人分别核对，列出缺项、冲突与证据出处。
日常执行使用 Python 3.10 以上版本。Lean 4 只在修改规则时验证部分必要条件。
仅安装提示词不会隔离权限，也不会自动核实事实或法条。示例不含实际业务数据。

### 5. 产品审查与合同独立复核

[运行方式、角色分工与输入样例](skills/ai-legal-contract-review/references/scoped-workflows.md)

业务模式和产品上线按主体、功能、客户类型和法域列出待核事项。现有地区入口为中国大陆、欧盟、美国联邦及加州。其他地区须另查。结论依赖外部核实的法律依据和实际履行证据。

合同修改由第二位审查者核实必要性，程序再比对原件、修订稿、清洁稿及授权范围。复杂修订只提供辅助比对。审查结果含合同文字，应保留在非公开目录。此仓库不自动部署模型、安排独立会话或变更文件访问权限。

## 脱敏说明

替换为占位符：
- 原顶层控股名称、子公司命名、办公地、融资详情
- 产品名称、品牌主张、目标用户画像、城市清单
- 内部技术架构细节、模型选型、上游供应商清单
- 内部文档链接、知识库引用
- 营销活动名称、KOL 投放策略、品牌禁忌词

System prompt 中的 `Author = "Legal Analysis Agent"` 修订标记保留（这是
docx 工具签名，不含公司信息）。`feishu-reader` skill 中保留 `.alice/`
路径（运行时所需）。

