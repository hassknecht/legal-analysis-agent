# 从证据到结论

3.2 的督查规则以 docs/Supervision.md 为准。3.1 的独立核证和工作量选择见 docs/Upgrade31.md。表单操作见 docs/Assist.md。

## 原件和独立性

每案在 matters 下。原件、审批及决定采用同一个范围。只放有权使用的原件，包含主协议、在用附件和变更证据。旧案只读。分工由 AGENTS.md 定义，具体任务书由 spec 生成。不要把题目的后续纠错、评分表、其他结果或敏感信息放在模型可读范围。冻结时计算摘要。能写控制目录的人仍能篡改记录，正式使用须把可信原件、审批和记录副本交由独立人员或受控存储保管。当前应用不提供身份认证和操作系统级文件隔离。

冻结前的 scope.json 保留 init 生成的内容，按本次指示填写 required、protected 及必要的 checks，参看 docs/Modules.md。例如以下两项分别是一定要分析的主张，以及不应由模型代为改动的条件。

```json
{
  "required":{"module":{"question":"客户能否要求提供额外模块","effect":"客户可能主张不另收费","source":"订单第3段"}},
  "protected":{"billing":"双方已定季度预付，未经授权不得更改"}
}
```

原件扫描查看 control/scan.json，普通文字、Word 正文和表格按接受修订后的可见文字标注疑点。检查断句与授权、收费等词组，PDF 仅记录摘要并提示逐页复核。保留页面和字词定位。程序发现授权、条件、纳入和收费同时出现的段落时，即使没有改动也要独立复核。合同、修改和交易审查还会分别登记转许可、第三方接入使用、公开披露内容的文字。否定句也会触发。处理时核实主体、行为、范围、限制、既有依据和具体影响。登记不代表存在授权或必须改动。原件为 PDF 时，另放经核对的对应文字以便扫描。纯文本或 Markdown 中断尾、括号等行尾提示累计至少五次时，统一形成一次回对原件任务，保留全部行号。该数量仅用于减少换行误报。逐项对照发现真实缺文时，另列实质问题后再复核。粘连、授权等仍单列。其余词组提示供法务参考。正则会漏掉同义词和跨段关系，也有误报，不能替代全文阅读。可单独运行 python3 tools/scan_text.py 文件路径。

## 独立报告与合并

spec 提供当前摘要和报告样例。每个角色的 reader 填真实不同的会话标识，issues 按本报告内唯一的短英文编号记录 source、question、effect。中文显示在字段值中。seal 检查版本和报告编号，原生模式还核对指定任务及派发回执。只校验身份字符串不证明是两个独立的人。join 后运行 python3 legal.py spec 案号 settle，主会话读取 control/union.json。各报告中的同类发现保留独立编号，交付时则只说明一次。没有记录的案件不能得到肯定检查结果。

resolution.json 中按顺序填写 question、rule、application、conclusion 四段文字。每条记录填 state、reason 和 proof。proof 为证据类别到 host/evidence.json 中记录编号的映射。用真实的带前缀争点编号替换以下演示中的 Q。各证据可来自同一有效文件，但每一项都要解释证明对象。

```json
{"state":"refuted","reason":"订单明确排除另一模块","proof":{"supported":"r1","reviewed":"r2","rebutted":"r3"}}
```

独立核证人填写 host/evidence.json 的 owner，禁止初审及复核会话自证。records 的例子如下。

```json
{
  "r1":{"issue":"Q","fact":"supported","verified":true,"locator":"已核订单第3段","reason":"核对了本交易版本和产品名"},
  "r2":{"issue":"Q","fact":"reviewed","verified":true,"locator":"第3段及定义","reason":"独立读者复核了范围和费用"},
  "r3":{"issue":"Q","fact":"rebutted","verified":true,"locator":"第3段第2句","reason":"预测模块被明确排除"}
}
```

| 处置 | 除 supported 与 reviewed 外必需的独立记录 |
|---|---|
| unresolved | 不放行，保留缺口 |
| fixed | implemented 修改或措施已落实，afterEffect 效果已复核 |
| existing | operative 有效，sameScope 同一范围，afterEffect 后果复核，authorized 有权决定，exactApproval 同意具体后果 |
| accepted | authorized 与 exactApproval |
| refuted | rebutted 有足以推翻原判断的依据 |

unchanged、wordingFixed、businessOK 只记录事实，不足以关闭。若只是报告存量风险，不得据此要求重新谈判。只在证据充分时勾选 full_text_checked、scope_checked、decisions_checked，缺少的关键原件记入 unreviewed_sources。resolution 的 conclusion 填 hold、positive 或 negative，handling 中对每个保护项填 keep、flag 或 change。选 change 时 host.change_authority 对应项须有 subject（与 protected 内容逐字相同）、verified 为 true、locator 和 permission。程序无法判断自然语言有没有被错误标成 keep，必须对照实际答复。审批人不得以系统要求为由倒填证据。

## 最终文字核对

按 docs/Supervision.md 提交 out/answers.json 和 resolution.json，验收后由程序生成 out/opinion.md。运行 python3 legal.py digest 案号。核证人逐项对照意见和实际修改，确认与 handling 一致后，将返回的两个摘要连同 checked 为 true 填入 host/evidence.json 的 delivery 对象，再执行 pin。摘要不代表已经读过两份文件，不能自动勾选。此后任一文件改动，旧核验证明失效。完整例子见下，须替换摘要。

```json
{"delivery":{"checked":true,"opinion_sha256":"实际意见摘要","resolution_sha256":"实际记录摘要"}}
```

## 请求权与产品

claim 限单一权利人、义务人、救济及法域。resolution.claim 默认只填写 proposed，值为 yes、no 或 unknown。由核证人填写 host/evidence.json 中的 modules.grounds，格式见 examples/grounds.json 和 docs/Grounds.md。程序从有效规则、每项证据及抗辩由下至上推导路径。另有填写的路径或主体信息须与计算结果完全一致。旧版 host.claim 不能代替底层记录。若只能排除已查依据，检索范围不全时合并结论为 unknown。主张金额、举证分配及竞合仍须法律判断。

product 必须给 inputs/product.json。分别参照 examples 目录的 B2B、B2C 和 B2B2C 样例。实际合同准据法与销售市场分开。内置调查清单为 CN、EU、US、US-CA，需另核成员国和其他市场。未知范围不能作完整肯定判断。对拟肯定的产品结论还须提供 host/product-record.json 和 product-proposal.json，按 .runtime/ai-legal-contract-review/references/scoped-workflows.md 核查，把 product-record.json 的独立 SHA-256 写进 host/evidence.json 的 product_sha256。可先用 python3 tools/checks.py run product --record examples/product-record.json 查看模拟缺口。对于合同授权链、委任、开通及履约核验，沿用 .runtime/ai-legal-contract-review/references/review-gate.md 的独立记录和 tools/checks.py run review。旧版 examples/claim-record.json 专供该辅助命令，不是本版 claim 列表格式。

## 词级复核

edit 时把候选放在 draft/，核实每一处改动能否撤销，host/evidence.json 另填 minimality_checked。Word 模式冻结前备 inputs/original.docx 和 inputs/mandate.json，参考 examples/mandate.json。p1 起按正文及表格段落顺序，列准改段及需保护的文字，原稿指纹可用 shasum -a 256 取得。候选为 draft/revised.docx，需要清洁版时另放 draft/clean.docx。先运行 python3 legal.py word 案号，首次缺独立评估返回 1 属预期。按 scoped-workflows.md 中的 bundle、decisions 和逐项替换填写 host/assessment.json，reviewer 必须与复核会话一致。pin 后 check 再比对文件与评估。复杂嵌套修订只作提示。另核旧修订、批注、版式、页眉页脚、交叉引用与清洁稿。可以先按 docs/WordPatch.md 用 tools/word_patch.py 在副本上生成修订稿和清洁稿，再由独立复核会话对照原件。逐段提供 modules.minimal。普通文本和未改稿格式见 docs/Modules.md。

## 形式证明边界

Python 负责读取和校验原始数据，核对绑定关系和证据来源。把案件编号映射为正整数，只向本地 Lean 写入数字、布尔值和受限枚举。Lean 检查提交记录与预定清单相等、各项处置是否符合条件、受保护文字的处理授权、鉴定式四部分的排列、请求权路径及备选基础。结构顺序指提交的记录，无法证明模型实际思考顺序。证明未通过时仍可给出已确认的局部结论。程序既不证明证据真实，也不能排除两名审查者共同漏掉某条重要权利。没有自动签署或自动上线功能。
