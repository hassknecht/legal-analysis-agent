# Legal Analysis Agent — Generic Package

公司无关的 Legal Analysis Agent 部署包，已剥离原 Karpo / MachinePulse
背景。包含一份 Agent system prompt 与三个配套 skill。

## 目录结构

```
legal_package/
├── README.md                              ← 本文件
├── agent/
│   └── system-prompt.md                   ← Agent system prompt (v3.2，已脱敏)
└── skills/
    ├── ai-legal-contract-review/          ← 主分析 skill（合同审查 + CUAD + 多法系）
    │   ├── SKILL.md
    │   ├── references/
    │   │   ├── company-product-baseline.md   ← 通用空白模板（每个项目填入）
    │   │   ├── cuad-categories.md
    │   │   ├── jurisdiction-disputes.md
    │   │   ├── market-benchmarks.md
    │   │   ├── template-carryover-traps.md
    │   │   └── upstream-mapping.md
    │   └── scripts/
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
的 system prompt。**Part 4 (Engagement Baseline)** 需要用户在每个项目开始
时填入或经访谈补全。

### 2. Skills
- **ai-legal-contract-review** — 主 skill。使用前先填写
  `references/company-product-baseline.md` 中的留空字段（公司架构 / 产品 /
  上游依赖 / 高风险领域）。
- **safe-docx-edit** — 用于输出带 tracked changes 的 Word 文档（agent 提
  到生成 redline 时必须调用此 skill，不能用 python-docx 直接保存）。
- **feishu-reader** — 仅在需要读取飞书云盘内容时启用；其他场景可移除。

### 3. 模型与工具建议
- **模型**: Claude Opus 4.x / Sonnet 4.x（推理深度优先）
- **必备工具**: Read, Write, Edit, Bash, Glob, Grep, WebSearch, WebFetch
- **可选 MCP**: lark-mcp（如需飞书联动）

## 脱敏说明

下列内容已从原版中移除或替换为占位符：
- 原顶层控股名称、子公司命名、办公地、融资详情
- 产品名称、品牌主张、目标用户画像、城市清单
- 内部技术架构细节、模型选型、上游供应商清单
- 内部飞书文档链接、知识库（Luna）引用
- 营销活动名称、KOL 投放策略、品牌禁忌词

System prompt 中的 `Author = "Legal Analysis Agent"` 修订标记保留（这是
docx 工具签名，不含公司信息）。`feishu-reader` skill 中保留 `.alice/`
路径（运行时所需）。

## 版本

- Agent prompt: v3.2
- ai-legal-contract-review: v4
- safe-docx-edit: v1
- feishu-reader: v4
