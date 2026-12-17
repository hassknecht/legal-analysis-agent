# 3.1 日常使用与正式核证

本节保留分级、表单与证据规则。3.2 需另按 docs/Supervision.md 完成独立督查及定稿核证，双人摘要仅供内部参考。

把新项目解压到单独目录。保留旧项目和案卷。不要将旧项目的控制文件直接复制到新案卷。新版本的提示词和证明会改变案件摘要。持续事项可把已经核准的事实、原件及待解决的问题作为新材料，经人工对照后录入。

## 先决定工作量

| 任务 | 默认级别 | 输出与停止点 |
|---|---|---|
| 定位文字、核对数字、提取版本差异 | quick | 主会话读取扫描结果并核原件，不派第二人，不出签署意见 |
| 普通合同、DPA、修改稿 | standard | Gemini 和主会话各自读一次。双方封存后 join，主会话依 summary 和合并指令提供注明未核证的初步意见 |
| 请求权、交易链、产品、重大事项 | deep | 按决定取证、核查附件和证明。必须解决阻塞项才能得到正式检查结果 |

命令示例中的案号各不相同。任选一个建案，完成 brief.md 和 inputs 后再冻结。需要普通级别以外的核查时，在 init 时明确指定 --high-risk、--level deep 或独立记录路径 --register。重大事项不得靠切换输出模式跳过核证。已知重大事项在建案时标明。系统也会按 workflow.json 中的有限关键词上调级别，不保证识别全部风险。普通级别被明确指定后遇到上调条件，需按深度事项另行建案。quick 仅适合摘录与对照。

```sh
python3 legal.py init locate01 quick
python3 legal.py init draft01 edit
python3 legal.py init important01 contract --high-risk
```

普通级别和深度级别在 join 后都可查看摘要。主会话使用 spec settle 对照原文作最终合并。summary 原样提供两份意见和来源导航，不能代替合并，也不会将未经确认的事项写为已解决。未安装 Lean 时仍可用 quick、summary 和 analyze --logic-only。正式 check 缺少有效证明时仍返回 REVIEW。所有路径的 legal_approval 均为 false。

```sh
python3 legal.py summary draft01
python3 legal.py spec draft01 settle
```

## 只回看需要核对的原文

- control/union.json 保留每一个来源编号。control/groups.json 仅合并来源、版本和具体内容相同的展示项，保留独立证据。
- control/locations.json 按可确认的同一文档、版本和段落安排回看顺序。一个段落中的两个独立授权必须分别核实。跨文件位置不明时不合并。
- 如有 inputs/original.docx 或 inputs/original.txt，control/proposals.json 列出两名审查者意见的实际文字差异、仅单方提出的修改和无法唯一匹配的建议。填写报告的 edits 时，逐项提供 paragraph、old 和 new。无意见用空数组。任何建议都不能据此直接写入正式稿。
- 需要核证时，host/checklist.json 已预填争点、出处和待核字段。按 docs/Assist.md 操作。已有依据可引用，但授权及有权人对具体后果的接受须另有证据。未决项保留原状。普通咨询不强制填满核证表。
- 两名审查者即使同意一处改动，也要做撤回试验。同段多处修改时，使用 python3 legal.py shortlist examples/minimal.json --logic-only 试算可保留的组合，实际案件替换为经核对的单段输入。没有独立目标就保留待核，不推定两份相同意见等于授权。详见 docs/Minimal.md。
- 修改稿备妥后，运行 python3 legal.py prefill draft01，按实际改动生成 host/minimal-template.json，仅包含变动段落的两版文字。独立核证人另填目标、保护项、授权来源和候选，核对后放入证据表 modules.minimal。不得从候选稿反推唯一允许措辞。
- 所有导航文件都供内部使用。控制台同时显示两份原始意见，向业务交付时只保留必要结论和可操作的待确认事项。

## 独立性

primary 及 reviewer 都不得作为 owner。程序对标识做 Unicode 规范处理，去除两端空格并忽略大小写。Word 的 assessment.reviewer 应为第二阅读会话，负责校对文字。独立证据表的 owner 必须另有其人。两个模型不能代替有权人签字，不增加常驻模型。

缺省模式仅能检查身份标识不同，返回 distinct_declared_ids。无法验证自然人身份、账号别名或实际授权。需要更高的独立性时，可在 init 时固定由独立核证人管理的外部记录绝对路径。此时自动上调为深度审查。项目目录不能充当独立记录。

```sh
python3 legal.py init decision01 contract --register /controlled-register/decision01.json
```

按正常流程完成合并、实际稿件及核证，固定最终意见。核证人检查姓名、两份原始报告、事实来源、结论和文件，另用可信渠道确认以下输出。由独立保管方保存确认后的 JSON。项目内会话只应有读取外部记录的权限。

```sh
python3 legal.py attestation decision01
python3 legal.py pin decision01
python3 legal.py check decision01
```

pin 及后续检查时对照外部记录，不一致即停止。external_record_matched 表示两侧记录一致。外部文件权限和人员身份须由宿主保障。如果审查会话也可以任意写入外部记录，不能主张已实现独立核证。不得将提取的摘要直接重定向到审批目录冒充批准。

## 规则变化

1. 请求权以 grounds 的最终结论为准，已查依据全部排除而检索清单不全时保留 unknown。正确提交 unknown 不再报主张相反。某一独立依据已足够时仍可得出肯定结论。
2. forbid 表示范围内禁止。limit 是范围外排除。在同一行为、同一条件下，授权和禁止同时适用时标记冲突。明确的禁止提示独立触发检查，不自动等同于冲突。要求履行的义务由 obligations 模块检查。
3. 词级检查识别常见数额、币种、期限、单位和否定表达。结构调整要有明确原文位置和独立核准的完整目标。不得把短字符串包含关系当作数额相等。不能处理的复杂句式转交复核，不自动扩大修改范围。
4. Lean 检查编码后的规则与计算结果。文字抽取、实质等效、独立授权、法律适用和证据真实性须另行审查。程序没有收录各法域全部实体规范。
