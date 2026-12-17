# 九个模块如何共同处理一项决定

先确立要决定的行为与证据版本。两名审查者独立读同一套材料。核证人根据原件确认要件、权限和相反证据。Python 比对真实文件、计算差异，把有限的标识、数字和判断转换成命题。Lean 检查这些命题能否由已登记条件推出。法律解释及证据本身仍由法务负责。

| 编号 | 证明文件 | 在什么条件下需要停下来 |
|---|---|---|
| 01 | LegalRelation.lean | 主体、方向、给付或版本错配，或者存在互相矛盾的证据 |
| 02 | Applicability.lean | 法域、行为、时点或适用范围未核清 |
| 03 | Claim.lean | 请求权的发生、存续或当前可行使性缺乏要件依据。抗辩须按反向效果处理 |
| 04 | Completeness.lean | 已查依据都不成立，但候选清单未经独立确认，或者有遗漏 |
| 05 | Permission.lean | 把许可使用当作转许可，把必要访问当作全功能使用，或者仅凭价款推导许可 |
| 06 | NormConflict.lean | 同一事实同时触发授予与排除，且无法证明某一规则取代另一规则 |
| 07 | Counterexample.lean | 列举同一情景中的具体对象，指出相互矛盾的授权与限制。未覆盖的情景另列 |
| 08 | Obligation.lean | 把客户同意、向供应商传递义务、供应商承诺和实际履行混为一谈，或没有独立付款依据 |
| 09 | MinimalEdit.lean | 逐处撤回后目标仍能满足、有更小可行改法、未保留受保护文字或候选不符 |

原 Decision.lean 仍处理鉴定式记录顺序、争点清单和处置权限，另保留上游 Review.lean。二者不计入新增九项。没有把不同法域的全部实体规范预写进程序。检索的法条、版本、适用条件及相反解释须逐案核对。

## 先独立运行一项检查

在项目根目录运行，末尾可加 `--logic-only` 只看计算，无证明时显示 skipped。授权示例故意留下两处冲突，退出码为 1。无 Lean 时其他命令也会报告待核。

```sh
python3 legal.py analyze grounds examples/grounds.json
python3 legal.py analyze obligations examples/obligations.json
python3 legal.py analyze minimal examples/minimal.json
python3 legal.py analyze rights examples/rights.json
```

`python3 legal.py demo-all` 用一个虚构许可例子检验四稿。前两项授权各自可扩大使用范围。原稿有两个反例，只修第一项或第二项各有一个，两项都改后为零。同时检查其余三个示例。这些数字是预置场景中的反例数，不代表准确率。不同输出应分别看 report.blockers、certificate.status 及整案的 control/audit.json。单项 CALCULATED 只表示该项计算完成。

## 连接案卷

| 路径 | 冻结前和汇集后的操作 |
|---|---|
| quick | 仅摘录定位。停在 freeze，不触发审查、证明或批准 |
| claim | 主张写在 brief.md。核证人按 examples/grounds.json 准备 modules.grounds。每项独立依据分别审查，proposed 只能是 yes、no、unknown |
| deal | 按 examples/obligations.json 准备 modules.obligations。选 framework、activation 或 settlement。无独立付款事实不能据此批准付款 |
| contract | 先读全部原文。当同段出现扩大许可与限制语，或发现明确禁止时，另行检查 modules.rights |
| edit | 在原文、授权范围和候选稿之间逐段核实 modules.minimal。触发授权比对时，修改前后分别填 prior_rights 和 rights |
| product | 沿用按实际市场、经营主体、企业客户、个人用户及平台分工的检查。涉及许可、义务链或请求时可增选相应模块 |

冻结前在 scope.json 的 checks 数组添加 grounds、rights 或 obligations，例如 `"checks":["rights","obligations"]`。不能取消默认项目。合同、交易及编辑会扫描同段的扩大授权、限制语及单独的明示禁止。不同段落、引用文件及 PDF 仍需人工阅读，必要时主动选 rights。没有主动选择的专项不自动推定通过。不能以虚构主体满足四方义务链。

执行 join 后，按照返回的 checks 在 host/evidence.json 的 modules 内分别填入对应示例的内容。只填写有材料支持的事实。把示例中的 reviewer 改为独立核证人的实际标识，与 owner 一致。授权记录在整案中也需要 reviewer，每一情景至少有一个 required 目标。由核证人明确新增功能、原许可及必要访问的不同目标。修改前后保持 scope、features、scenarios、required 和规则编号一致，失效规则保留编号并说明理由，改 operative。程序逐项核对原冲突是否纳入修改后的目标，不能通过删掉情景宣称已修复。规则是否准确反映自然语言仍需独立核实。

编辑稿使用 inputs/original.txt 和 draft/revised.txt，按 L1、L2 编号，保留行尾。Word 使用 inputs/original.docx、draft/revised.docx 和可选 draft/clean.docx，按 p1、p2 编号。modules.minimal 是段落编号到一份 examples/minimal.json 同类对象的映射，例如 `{"p2":{…}}`。原文、候选全文和全部改动段落必须与文件相符。无变化时保留相同文件，填空映射及 host 的 no_change_reason。若文件结构变化，转人工比对。提交前另核涉及的附件和输出。词句成本仅用于比较法律效果已确认等同的有限候选。

来源版本改变时开启新案卷。若 grounds 与 obligations 同时提交，保持 scope、version 相同。涉及不同主体、法域、日期、义务方向的请求须分案，保留相互引用。权限、监管许可和履行能力逐项核查，任何一项成立都不能代替其他项目。
