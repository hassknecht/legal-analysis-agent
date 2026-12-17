# 逐处撤回与最小文字修改

示例为虚构印刷协议。先把需要消除、需要保留和必须出现的原文片段交给独立复核人确认。不得在看见候选稿后，为使其通过而倒推审查目标。约定有多种等效表达时，须分别评价。

```sh
python3 -B -c 'import json; from tools.minimal import evaluate; print(evaluate(json.load(open("examples/minimal.json")))[0])'
```

## 如何填写

| 字段 | 内容 |
|---|---|
| reviewer | 独立复核会话标识，由主程序另核身份 |
| source、candidate | 同一段落的原文与候选全文。保留空格、换行和标点，使用相同的修订显示方式 |
| forbidden | 要消除的确切文字，需包含足够上下文，避免新文字中的相同名词导致误判 |
| required | 修改后必须全部出现的确切文字。无此要求时填空数组 |
| equivalents | 可选。每组列出复核人事先认可的等效完整表达，每组至少命中一项。组内不得留空或重复。不提供时沿用 required |
| preserve | 不得触碰的原文片段。不得仅凭修改后仍出现相同文字证明履行条件未变 |
| edits | 每处以 old、new 指定。old 在原文中须唯一，重复时另填 start，按原文 Unicode 码点从零计数。插入应填空 old 和明确位置，删除填空 new |
| alternatives | 其他候选的 edits 列表，均基于同一原文。程序自动比较不作修改的结果 |

## 同一要求有两种表达时

下例约定印样留存十天，复核人已确认用英文或阿拉伯数字表达期限均可接受。若还需限定印刷份数，可另列一组。每组都要满足。程序仅作逐字匹配，不能判断法律效果是否等同。等效文字写入 equivalents，用于比较的实际修改另填 alternatives。

```json
{
  "reviewer": "review-session",
  "source": "The print shop may keep proofs forever.",
  "candidate": "The print shop may keep proofs for ten days.",
  "forbidden": ["keep proofs forever"],
  "required": [],
  "preserve": [],
  "equivalents": [["keep proofs for ten days.", "keep proofs for 10 days."]],
  "edits": [{"old": "forever", "new": "for ten days"}],
  "alternatives": [[{"old": "forever", "new": "for 10 days"}]]
}
```

两稿均满足期限要求。扣除相同前缀 for 后，英文数字稿改动 13 个字符，阿拉伯数字稿改动 12 个字符。程序返回 `cheaper alternative 0`，提示复核人优先采用后者。若原文已满足任一等效表达及其他所有要求，优先保留原文。

## 检查方式

1. 在原文定位全部改动，拒绝重叠和模糊位置。重放后须逐字与候选稿一致。
2. 忽略每个替换首尾未变的上下文，删除范围须位于某一条 forbidden 中，插入范围须位于某一条 required 或已匹配的 equivalents 表达中。不能用一次跨句重写横跨两个不同授权范围。保留片段不得被编辑或增减次数。
3. 逐一撤回一个改动，再执行全部字面目标检查。withdrawal_safe 中任一项为真，说明该项撤回后仍能满足所列目标，应退回复核。下标按原始 edits 顺序从零计。
4. changed_characters 为各处去掉共同前后缀后删除字符与插入字符的总和。比较满足同一字面目标和范围的候选方案，若存在改动更少者，提示选择更小方案。alternatives 的首项为程序加入的原文，其余按输入顺序。无需修改时，candidate 等于 source，edits 为空数组。

localPass 仅指原文与候选精确对应、已授权范围内逐处撤回均不能满足要求，且给定候选中没有更小的合格方案。只对登记的字面条件和改动单位检查，无法排除同一替换内部仍可精简、其他等义表达、语法错误或未列法律风险。由复核人另外核对权利效果和主协议优先关系。Word 痕迹、版式、批注和清洁稿还需要实际文件检查。
