# 上下游义务与具体决定

示例为虚构展馆、档案馆、学校和学生的单一服务链。核实角色之后，在项目根目录读取 examples/obligations.json。通过独立核证人提交审查记录，禁止模型自行填写已核验。独立运行示例仅展示程序结果。需要 Lean 时交由统一核验程序编译返回的断言。

```sh
python3 -B -c 'import json; from tools.obligations import evaluate; print(evaluate(json.load(open("examples/obligations.json")))[0])'
```

一份记录对应一个项目 project、版本 version、活动范围 scope、核证人 reviewer 和一项决定 decision。scope 需写明地区、用途、时点及实际产品。四个不同主体为供应商 supplier、我方 provider、客户 customer、终端用户 end_user。无此四方关系时，不能为使检查通过而虚构主体。不同供应商、活动或收款人另行建档。

## 证据方向

evidence 中每条证据都有 project、version、scope、actor、recipient、kind、value、source 和 verified。source 指向真实文件及条款或操作记录。只有 verified 为布尔真且范围和方向均匹配的证据才进入计算。value 仅取 yes 或 no。缺证为 unknown，同一事项的相反证据为 conflict，多数票不消除冲突。ignored_indices 从零开始，列出未核实或方向、范围不符的记录位置。

| kind | actor 向 recipient | 需要单独查明的事实 |
|---|---|---|
| framework | 我方向客户 | 本次框架签署条件是否具备 |
| supply | 供应商向我方 | 供应商能否在本范围供给服务 |
| contract | 我方向客户 | 合同是否允许提供该项服务 |
| regulatory | 我方向客户 | 此项供给是否满足相应监管前提 |
| downstream | 客户向终端用户 | 客户是否有权按指定方式提供服务 |
| authorization | 客户向我方 | 客户是否已经授权委托 |
| flow_down | 我方向客户 | 我方是否负有向供应商传递义务的责任 |
| undertaking | 供应商向我方 | 是否已书面接受应传递的义务 |
| performance | 供应商向我方 | 经核实的实际履行是否满足本次决定需要 |
| payment | 我方向供应商 | 是否确有该笔结算安排 |
| payment_basis | 我方向供应商 | 付款依据、收款人、金额、币种及期次是否核对 |
| payment_regulatory | 我方向供应商 | 这笔付款适用的税务、备案及支付条件是否满足 |

## 三项决定的范围

- framework 仅核验框架签署条件，不证明可以实际开通或结算。
- activation 适用已有试运行或其他可验证履行记录、须委托供应商的服务链。须满足前八类中适用的要求及 performance。flow_down 为 yes 时必须核实 undertaking。只有明确的 no 才可略过该项。未查明是否需要传递时不得略过审查。若首次开通尚无可能取得的履行记录，应由法务另评首次开通所需的前置条件，不得把未来承诺写成已履行。
- settlement 先确认我方向供应商是否有独立结算。客户向我方的付款不能替代该事实。payment 为 yes 时才核实付款依据和监管手续。明确为 no 时结果为 notTriggered，表示本次无此笔款项可审，绝不表示准予付款。

met 表示已列的必要条件得到支持。pending 的 blockers 说明仍缺哪些证据。核证人仍须判断具体法源是否完备、职责分配及来源是否真实。此模块只审查登记的服务链，不能代替对其他主体或交易的审查。
