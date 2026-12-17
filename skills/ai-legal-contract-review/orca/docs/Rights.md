# 许可范围、冲突与反例

这项检查回答同一交易中，某个具体功能在特定条件下可否访问、使用或转许可。先核对适用文件，再把可争论的解释分别录入。程序只检验已提交的规则和情景。不能从“没有发现冲突”推断整份许可安全。

## 如何构造输入

参考 `examples/rights.json`。顶层 `scope` 填写精确范围，至少区分当事人和方向、项目与版本、时间、地域和用途。每份记录只分析同一范围。各项 `id` 为以英文字母开头的短代号。每个功能、情景、规则和替代关系均须填写 `source` 证据位置与 `verified` 核证结果。未核证时保留待审。

| 字段 | 记录内容 |
|---|---|
| features | 逐项登记功能。`original` 表明是否属于原许可。不能仅按技术上同属一个系统就标为原有功能。 |
| scenarios | `when` 为各触发事实的布尔值。需覆盖本案规则引用的所有条件，缺项保持待审。假设场景明确标注来源和假设，核证仅表示同意用该假设测试。 |
| rules | 除编号及来源，还填同一 `scope`、规则类型 `kind`、行为 `action`、功能范围 `features`、触发条件 `when` 以及是否生效或在本轮假设中适用的 `operative`。条件为并且关系，空对象表示不附条件。或者关系拆为独立规则。 |
| overrides | 每项填写 `winner`、`loser` 规则编号，同一 `scope`、有权替代的证据与 `authorized`。不同动作或价格不能相互替代。仅在胜出规则本身适用时整条替代。部分替代先拆细规则，链条或循环须先核清。 |
| required | 可选。逐项指定 `scenario`、`action`、`feature` 及期望的 `status`，取 `permitted` 或 `excluded`。未设要求时仅查一致性。 |

`action` 分 `access`（访问）、`use`（使用）与 `sublicense`（转许可）。获准使用不能直接推出可向第三方转许可，受领人及用途须在范围内逐项核对。功能范围可以是 `all`、`original` 或明确的编号列表。`grant` 是范围内积极授权。`limit` 表示明确排除范围以外的行为，不在范围内另行创设权利。`price` 是收费安排，不产生使用权。范围不同的产品或组合包应逐项列出适用功能，避免把当前样本中全部功能误记为某一产品。

## 虚构档案馆例子

原有检索功能独立授权。新版增加地图工具。两种情形分别为重新包装后无法拆分以及仅以组合形式供给。示例假定两项条款均授予整体使用权，另有一条统一限制仅可使用原功能。程序列出两处地图使用冲突，保留各自的情景、规则和来源。若修改其中一项，另一项仍可能有冲突。

以下命令在项目根目录运行，修改的是内存中的虚构案例。真实审查须重新核对修订文字、独立证据与权限，不能在程序中单改标签就认定改稿生效。

```sh
python3 -B - <<'PY'
import json
from pathlib import Path
from tools import rights, decision
case = json.loads(Path('examples/rights.json').read_text(encoding='utf-8'))
for change in (None, 'merge', 'bundle'):
    if change:
        for rule in case['rules']:
            if rule['id'] == change:
                rule['action'] = 'access'
    report, lines = rights.evaluate(case)
    print(change, report['status'], len(report['witnesses']))
    print(decision.certify(lines)['status'])
PY
```

三次的反例数应依次为 2、1、0。原有检索权始终由独立条款提供。第三次仍有地图访问权限，但没有地图使用许可。判定 `unknown` 代表缺少支持，`excluded` 代表有明示排除，`conflict` 代表两种相反规则并存。观察 `untested_rules` 中未触发、未生效或已被替代的规则。若真实产品还存在其他触发方式，须补充情景后复核。

## 程序和证明的边界

`tools.rights.inspect_text` 按段提示整体授权与限制用语，可能漏掉跨段关系、同义词，也可能误报。提示不选择优先条款，不直接产生授权、法律意见或修改。`evaluate` 处理核证后的解释。主程序将本地编号和枚举交给 Lean，复算适用条件、优先关系和每个情景下的授权与排除清单。证书通过也可以证明某个反例成立。应同时检查 `blockers`、`witnesses`、`outcomes` 和证明结果。冲突反例不等于合同无效。核实能否作协调解释，再决定是否需要局部修订。
