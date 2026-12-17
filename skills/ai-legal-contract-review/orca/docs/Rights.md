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
| required | 逐项指定 `scenario`、`action`、`feature` 及期望的 `status`，取 `permitted` 或 `excluded`。单独调用 `evaluate` 时可留空。正式流程要求每个情景至少指定一项。 |

`action` 分 `access`（访问）、`use`（使用）与 `sublicense`（转许可）。获准使用不能直接推出可向第三方转许可，禁止转许可也不排除本人使用。逐项核对受领人、用途和条件。功能范围可以是 `all`、`original` 或非空编号列表。范围不同的产品或组合包应逐项列出适用功能，避免把当前样本中全部功能误记为某一产品。

## 如何区分明示禁止和范围限制

下表假定只核对一条已生效的规则。每项规则只判断所填的行为，未涉及的行为仍须另找依据。

| `kind` | 虚构条款及录入方式 | 列明范围内 | 列明范围外 |
|---|---|---|---|
| `grant` | 允许使用地图。录为 `use`、`["maps"]` | 许可 | 未知 |
| `forbid` | 不得使用地图。录为 `use`、`["maps"]` | 排除 | 未知 |
| `limit` | 使用范围仅限地图。录为 `use`、`["maps"]` | 未知，须另查授权 | 排除 |
| `price` | 地图免收使用费。录为 `use`、`["maps"]` | 未知 | 未知 |

“不得转许可任何功能”填 `forbid`、`sublicense`、`all`。如禁止对象仅为素材库，应只列素材库编号。不要用其余功能的清单代替禁止对象，否则新加入的功能也会被排除。仅凭合同未授予某项权利，不填写 `forbid`。

在同一范围、情景、行为和功能下，先核对有权替代的条款，再按剩余依据判断。只有授权为 `permitted`，只有排除为 `excluded`，两者均无为 `unknown`，同时存在为 `conflict`。报告的 `grants` 列出授权依据，`limits` 按录入次序列出全部排除依据，可按编号查回 `limit` 或 `forbid`。互斥条件分别设置情景，不合并为冲突。情景缺少规则引用的事实时，程序列明缺项并跳过该情景，补证前不能作出判断。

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

三次的反例数应依次为 2、1、0。原有检索权始终由独立条款提供。第三次在前两个情景中仍可访问地图，但地图使用权已被明确排除。`untested_rules` 列出生效标记为真、但在任何已核证情景下均未进入适用检查的规则。如果真实产品还有其他触发方式，须补充情景后复核。

以下示例单独测试“不得使用地图”。只保留这条假设规则时，地图使用被排除，检索使用仍待查明。再加入同一范围的地图使用授权，应出现一处冲突。

```sh
python3 -B - <<'PY'
import json
from pathlib import Path
from tools import rights
case = json.loads(Path('examples/rights.json').read_text(encoding='utf-8'))
case['scenarios'] = case['scenarios'][:1]
case['required'] = [dict(scenario='merged', action='use', feature='maps', status='excluded')]
ban = dict(id='ban', scope=case['scope'], kind='forbid', action='use', features=['maps'],
           when={}, operative=True, source='虚构附件第 1 条', verified=True)
case['rules'] = [ban]
report, _ = rights.evaluate(case)
print({o['feature']: o['status'] for o in report['outcomes'] if o['action'] == 'use'})
case['rules'].append(dict(ban, id='allow', kind='grant', source='虚构附件第 2 条'))
print(rights.evaluate(case)[0]['witnesses'])
PY
```

## 程序和证明的边界

`tools.rights.inspect_text` 按段提示整体授权与限制用语。`inspect_prohibition` 另行提示“不得使用素材库”“不得转许可”等中英文用语，供冻结时核对是否需要专项检查。单独命中禁止用语不代表授权冲突，也不会自动写入 `forbid`。两项提示均可能误报，或漏掉跨段关系、产品专名、例外及同义词。未提示时仍须核对原件，必要时在冻结前手动加入 `rights`。

`evaluate` 处理核证后的解释。主程序将本地编号和枚举交给 Lean，复算适用条件、优先关系和每个情景下的授权与排除清单。证书通过也可以证明某个反例成立。应同时检查 `blockers`、`witnesses`、`outcomes` 和证明结果。冲突反例不等于合同无效。核实能否作协调解释，再决定是否需要局部修订。
