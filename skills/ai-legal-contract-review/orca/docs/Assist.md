# 汇集后如何少填两张表

两位审查者若在同一段发现同一风险，交付意见中说明一次即可。每个原编号仍须分别核证。工具自动带入原始位置、建立证据编号、填写处置记录及证据引用。没有任何一项会因两份意见一致而自动得到确认。

## 操作顺序

1. `join` 后打开本案 `control/groups.json`，按组读原文。共同来源见 `source`，原编号见 `ids`，每项的原问题和不利后果见 `items`。完整原表 `control/union.json` 保持不变。
2. 独立核证人在 `host/evidence.json` 写入真实的 `owner`。若需引用授权或已有证据，先在 `records` 中逐项登记并核实，再用下方第一条命令更新清单。仅在原来无记录时补上核证人，或直接使用首次生成的空表，无须重新生成。
3. 核证人按原编号填写 `host/checklist.json`。有何处未查清就写在该项的 `reason`，状态保留 `unresolved`。不动的项目原样保留。需要结案的，逐项查原件并补足下表要求的事实。
4. 运行第二条命令导入，复查 `resolution.json` 和 `host/evidence.json`。新事实分别取得证据编号，`proof` 自动引用相应记录。核对其余独立审查要求后，再按 [Protocol.md](Protocol.md) 做交付核验、`pin` 和 `check`。

以虚构案 c01 为例。两条命令分开执行，中间需要人工填写。

```sh
python3 legal.py assist c01
```

```sh
python3 legal.py apply c01
```

## 单个原编号的填写示例

虚构索引订单明确排除第二份交付。下例是 `issues` 下某一条的内容，保留实际的键和 `id`。示例的勾选表示已逐项核实，实际清单默认未勾选。预填位置来自审查报告，须核对到正确文件、版本和段落。

```json
{
  "id": "reviewer_123456abcd00_copy",
  "state": "refuted",
  "reason": "交付附表明确排除第二份索引。",
  "facts": {
    "supported": {"locator": "订单第3段", "reason": "已核本次交易的交付对象。", "verified": true},
    "reviewed": {"locator": "订单第3段及附件一", "reason": "已独立核对附表效力及适用范围。", "verified": true},
    "rebutted": {"locator": "附件一第2段", "reason": "明定只交付一份，第二份须另行订购。", "verified": true}
  }
}
```

| 处置 | 在 supported 和 reviewed 之外另列的事实 |
| --- | --- |
| refuted 原判断被推翻 | rebutted 具体反证 |
| fixed 已修复 | implemented 确已落实、afterEffect 修改后的权利义务 |
| existing 现有安排已覆盖 | operative 已生效、sameScope 范围相同、afterEffect 具体后果、authorized 决定权限、exactApproval 明确接受具体后果 |
| accepted 有权人已接受 | authorized、exactApproval |
| unresolved 未决 | 可只录已核实的事实，其余保留默认值。缺口写在该项 reason 中 |

**授权只能引用独立记录。** 例如在 `facts` 下增加 `"authorized": {"ref":"r7"}` 和 `"exactApproval": {"ref":"r8"}`。两份引用均须已存在于原证据表，且编号、事实类别及核证状态相符。一般事实如有既存记录，也须按此方式引用。同一份批准文件可支持多项判断，每项都须核对其对象与后果，不能借用另一编号的引用。确认价格不代表接受其他风险。

## 何时停止

- 只把有明确位置、同版本、同来源且问题、后果和其他主体字段相同的发现放在一起。问题末尾问号和首尾空白不影响匹配。可识别的定位包括 `inputs/order.docx p3`、`terms.txt L8`、`订单第3段`。仅有文件名、笼统页码、多处定位或存在不同表述时保留各编号。报告漏写主体时，工具无法推断真实主体，仍须查原件。
- 改过原处置或原证据后，应重新生成清单，核对备份再补录。保留原有的 `snapshot`、`binding`、编号及已登记的引用。换版、漏号、跨项引用、批量确认、缺少必要核证、改写已有记录或交付已核验时，程序拒绝相关变更。已有理由或处置需要实质改正时，另走原记录复核程序。
- 按组统计仅反映减少重复展示，不代表减少必须核证的法律问题。程序不核验实际身份、文件真伪、授权有效性或法律结论，不替代正文通读、专项记录、保护项处置、交付摘要、签署或上线决定。能修改本地文件的人仍可伪造记录。应保留独立审查凭据。
