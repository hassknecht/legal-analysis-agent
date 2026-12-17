# 请求权、适用范围与否定结论

每次限定一个权利人、相对人、给付、法域、判断日和交易范围。要求进入一项服务与要求使用其中全部功能是两个请求。各自建案。把同一给付的独立依据逐一列入同一案件，核实优先约定、排他关系、救济选择、抗辩和不得重复受偿。程序不会自动检索适用法律，也不能从合同文字自行判定履行或违约。

## 最短可复现实验

在项目根目录运行。示例是虚构印坊订单，验收通过，双方明确确认没有免除，交付期已届至。

```sh
python3 -B - <<'PY'
from pathlib import Path
from tools import grounds, decision
data = decision.read(Path("examples/grounds.json"))
report, lines = grounds.evaluate(data)
print(report)
print(decision.certify(lines))
PY
```

正常示例得出 yes。把 evidence.findings 首项的 polarity 改为 no，保持初审 application 为 yes，将得到 unknown 以及两条记录相反的提示。把双方判断都改为 no，再把 coverage.verified 改为 false，只能排除已查的订单依据，整体仍为 unknown。修改须在临时副本中进行，原件与历史核证记录保留。

## 提交格式

以 [grounds.json](../examples/grounds.json) 为完整样例。只按列明字段提交。命题正文、法律依据、事实定位和理由不得留空。机器编号使用英文字母开头的 1 至 48 位英文字母、数字、下划线或连字符。

| 层级 | 必填字段和含义 |
|---|---|
| 根记录 | claimant 权利人，respondent 相对人，remedy 同一给付，law 法域，scope 交易范围，version 交易版本，act 行为，date 判断日。另列 reviewer 核证人、candidates、evidence、coverage。 |
| candidates 列表 | 每条为唯一 basis_id、引用条款及版本 basis_source、构成要件列表 elements。不得提交自行判定的四个阶段值。 |
| elements 列表 | id 为本依据内唯一编号，phase 为阶段，kind 为作用，proposition 为一个可核查的事实命题，application 为初审对事实本身的判断。 |
| evidence.subject | 逐字段复制并独立核对上述八项案情，防止沿用其他请求或版本的证据。 |
| evidence.rules | 按 basis_id 索引。每条列出七项关系字段，即上述八项去掉 date。填写这项规则实际适用的具体关系，另列 from、until、basis_source、elements、verified、reason。这里的 elements 是核证人独立确认的要件编号列表。 |
| evidence.findings | 每条列 basis_id 及与候选事实相同的 id、phase、kind、proposition。另列 source 原件及页码或条号、reason 判断理由、polarity 对事实的肯定或否定、verified 核实与否。一个事实可以有多条正反证据。 |
| coverage | 核证人独立确定的 candidates 编号列表，reviewer 与根记录一致，locator 指向检索及版本记录，reason 说明候选范围和遗漏检查，verified 表明审查范围是否确实得到核证。 |

双方当事人必须不同。法律规则的适用范围应填写针对本案的具体核证结果，不照抄抽象类别，不使用通配符。时间一律填写 YYYY-MM-DD，起止日均含当日。仅在核实无截止日期时填写 until 为 null。未核实的规则用 verified 为 false，不能把检索不到原件当成法律不适用。主体方向、法域、行为、给付、交易版本或适用期间确定不符时，仅排除该项依据。

## 从事实推导结论

- phase 可为 basis（适用条件）、arose（发生）、survives（存续）、enforceable（可行使）。basis 自动包含经核实的适用范围。其他三个阶段各需有具体要件，空白阶段结果为 unknown。
- kind 为 required 时该事实须成立。kind 为 defeater 时该事实一旦成立就排除相应条件。例如“债务已经免除”的事实判断为 yes 时，存续条件为 no。不能把缺证视为已证实没有免除。
- application 只允许 yes、no、unknown、conflict，均描述事实本身。polarity 只允许 yes 或 no。核证人只对核查过的材料标 verified 为 true。正反证并存时状态为 conflict，无经核实证据时为 unknown。与初审判断不符时必须列出差异，不得直接通过。缺失资料的具体原因仍写入审查意见。
- 对一个阶段的全部必要要件取合取。一个要件确定不满足可排除该路径，其余不能肯定的条件保留待证。对同一给付的独立路径取析取。分歧须留档，即使另一条充分依据已经能够支持请求。若全部已查依据均不成立，仍要求候选清单完整、经核实且与已查清单一致，才能在限定范围内得出否定结论。
- 实际检索范围由核证人确认。程序只能证明已登记清单的一致性，不能发现两位审查者都未列出的法源，也不能判断双方是否共同误解了原文。不能将生成式模型填入的字段当成独立核证。

## 整案意见与核证结论

在 `claim` 案件中，核证人将完整记录填入 `host/evidence.json` 的 `modules.grounds`，其中 `reviewer` 须与 `owner` 一致。单列 `host.claim` 不能替代这份记录。初审在 `resolution.json` 的 `claim.proposed` 填写 yes、no 或 unknown。即使只填写这一项，程序也会检查已固定的要件、证据和候选清单。若另填当事人、法域、给付或路径，所填内容须与核证记录及其推导结果相符。

整案比较采用 `report.result`。下表假定各要件的初审判断与核证证据相符，仅列请求权判断产生的复核事项。

| 已查依据 | 候选清单 | 初审意见 | 整案结论 | 须复核的事项 |
|---|---|---|---|---|
| 均不成立 | 完整且已核实 | no | no | 无 |
| 均不成立 | 有遗漏或未经核实 | unknown | unknown | 核查范围不足 |
| 均不成立 | 有遗漏或未经核实 | no | unknown | 核查范围不足，初审否定结论缺乏支持 |
| 至少一项成立 | 有遗漏 | no | yes | 初审与核证结论不符 |
| 无一成立，至少一项待证 | 完整且已核实 | unknown | unknown | 要件待证 |

两方均为 unknown 时，核查缺口仍会阻止通过，程序不会另报意见分歧。整案书面结论宜填 `hold`。若仍填 `positive` 或 `negative`，程序会另行指出给付结论与核证结果不符。

## 程序接口与责任

由工作流固定案件材料和独立记录，按 tools.grounds.evaluate(data) 取得 report 与待证命题 lines。report.paths 为派生的逐项结果。每项的 application 为受控事实状态摘要，正式意见仍须写明原文、解释和反证。report.examined_result 只覆盖已查路径。最终以 report.result 和 report.blockers 为准，保留路径与未决理由。把 lines 一并交给 tools.decision.certify 进行实际检查。未取得 verified 不得宣称已完成 Lean 验证。

四个模块依次检查主体关系与正反证、规则适用期间及范围、各阶段要件和全部候选依据。程序把案内标识映射为整数，日期变为日序数。源代码中不写入客户原文。命题表达的是登记的事实及逻辑关系，核证人的身份、证据真实性与自由文本含义仍需另核。请将真实样本与任何公开项目分开保存。
