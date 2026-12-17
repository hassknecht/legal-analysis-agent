# 业务事实、公司立场与历史处置

本功能按案启用。在 `scope.json` 中省略 `precedent` 时，程序不读公司库，也不提取上一案的结论。原有的 `--previous` 仍保留上一案的问题清单。

## 用虚构数据试运行

在项目根目录执行以下命令。创建独立的临时目录，保留示例来源文件的原始字节。目录中的示例日期仅用于演示，正式记录须根据证据确定有效期。

```sh
PRIVATE_DIR="$(mktemp -d)"
export PRIVATE_DIR
cp examples/precedent_catalog.json examples/precedent_source.json "$PRIVATE_DIR/"
python3 legal.py init DemoHistory contract
python3 - <<'PY'
import json, os
from datetime import date, timedelta
from pathlib import Path
f = Path("matters/DemoHistory/scope.json")
scope = json.loads(f.read_text(encoding="utf-8"))
scope.update(json.loads(Path("examples/precedent_scope.json").read_text(encoding="utf-8")))
scope["precedent"].update(library=str(Path(os.environ["PRIVATE_DIR"]).resolve()/"precedent_catalog.json"),
                          as_of=date.today().isoformat(),
                          valid_until=(date.today()+timedelta(days=7)).isoformat())
f.write_text(json.dumps(scope,ensure_ascii=False,indent=2),encoding="utf-8")
PY
python3 -m tools.precedent preview DemoHistory
```

预期有一项业务事实和一项公司立场。预览不需要先冻结。正式使用时先核对 `brief.md` 和 `inputs/`，再按主流程冻结。示例的虚构审批仅覆盖 2026 年 1 月 1 日至 2030 年 12 月 31 日。超出期间不会命中。

## 按案登记适用范围

将 `examples/precedent_scope.json` 的 `precedent` 对象加入本案原有的 `scope.json`。不要覆盖原有委托、保护事项和上一案标识。

| 字段 | 填写方法 |
| --- | --- |
| `library` | 发行目录外的绝对文件路径。省略此字段时，仅检查上一案。 |
| `entity`、`product` | 实际签约或经营主体、具体产品及版本的稳定标识。须与原始订单和产品配置核对。 |
| `region`、`direction` | 单个地区和交易方向，如德国销售、德国采购须分别登记。 |
| `exceptions` | 本案适用的全部例外编号，无例外明确填 `[]`。集合须完全相同，次序不限。 |
| `as_of`、`valid_until` | 经核对的事实基准日和本次复核截止日。使用 YYYY-MM-DD，按运行机器本地日期判断，起止日均含当日。 |

四个范围字段逐字匹配。产品简称、关联公司、相邻法域、相反交易方向不自动等同。多产品或多地区按各自事实分开核对。程序不能从合同名称判断实际交付的产品，也不能发现遗漏填报的例外。

## 维护只读公司库

正式库由有权人员在受控私人目录维护，格式见 `examples/precedent_catalog.json`。目录及文件不接受符号链接，文件不接受多个硬链接。来源须为同一目录中的独立普通文件。`source.file` 仅填文件名，`locator` 填页码、段落或记录号，`sha256` 填原始文件的 SHA-256。可用以下命令计算文件摘要。

```sh
python3 -c 'import hashlib,pathlib,sys; print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())' "$PRIVATE_DIR/precedent_source.json"
```

每行均须载明唯一 `id`、类别 `kind`、主题标识 `topic`、原文或核准内容 `value`、适用范围、审批人 `approved_by`、审批日 `approved_on`、生效日 `effective_from`、失效日 `valid_until`、来源和被取代的编号 `supersedes`。

1. 只读取 `approved: true` 且 `case: null` 的可跨事项记录。单案价格、折让、临时技术安排均留在该案。事实 `fact` 和立场 `position` 分开显示。内部谈判立场不能证明合同已经授予权利。
2. 同类、同范围、同主题和同内容仅显示一次，保留各自来源。内容不一致时在 `conflicts` 列出编号，由复核人回查决定。来源缺失或摘要不符会停止读取。
3. 新记录明确列出被取代的编号。旧记录须与新记录同类、同主题、同范围，生效日严格早于新记录，审批日不得晚于新记录。新记录一旦生效，即使后来过期也不恢复旧记录。基准日至今出现新决定时，须重新核对基准日和适用范围。
4. 仅凭文件摘要和审批人字段，无法证明填报者有权批准，也无法验证来源文字是否支持该条记录。须由独立保管人控制写入权限和审批依据。匹配结果会进入案卷，须限制案卷读取和模型调用范围。

## 上一案何时可以减少重复核对

启动下一案时使用 `python3 legal.py init NextHistory contract --previous DemoHistory`。前案应已合并两份独立阅读结果并完成核证和正式检查。新案重新提交委托、材料及范围。两案都要在冻结前登记 `precedent`。

历史建议位于 `control/scan.json` 中的 `precedent.carry`。没有前案时为 `none`。仅在范围、期限、委托书、原件文件名和字节、匹配结果、前案快照、问题清单、封存报告、证据登记、处置结果与核验证明记录均相符时才显示 `suggested`。程序读取前案留存的证明记录，不在此步骤重跑 Lean。存在外部核证登记时，还须与登记文件一致。

每条建议只含前案处置、理由和来源定位。复核人可直接到相应位置核对，仍须逐项确认新案事实、法律适用与权限。不得把前案的接受风险、豁免、签批、证据编号或模型判断登记成本案核证。初审和复核须先独立阅读原件，合并时再查看历史建议，以免先入为主。

任何条件不符，返回 `recheck` 和空建议。产品方案需另行检查，改稿案还须核对候选稿完全一致。没有历史建议不影响保留原问题清单。外部记录无法证明所有客观事实仍然有效，发现新情况立即重审。

## 提议修正

```sh
python3 -m tools.precedent feedback DemoHistory position transfer \
  '建议明确账户转移生效时间' '订单第 2 条' '本次谈判暴露时间差'
```

此命令只向标准输出写入本案的待审建议，标记 `approved: false`。不会改动公司库或核证表。独立保管人确认跨案适用性、权限、来源、例外和取代关系后，另行登记为新记录。
