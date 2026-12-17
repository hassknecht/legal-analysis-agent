# 接力审查的四项验证

`tools.guard_logic.assess` 检查一次交接记录。输出中的 `ready` 只说明本次交接满足所选条件。任何情况下 `legal_approval` 都是 `false`。不得据此签约、上线、付款或代有权人接受风险。

## 如何判断

| 文件 | 输入与判据 | 不能据此确认的事项 |
| --- | --- | --- |
| TaskCompleteness.lean | 冻结清单非空、编号不重复、实际记录与清单逐一相符且每项已作答。 | 初始清单是否覆盖全部法律问题。 |
| EvidenceDependency.lean | 核对每条依赖的方向、编号范围和重复项。每个前提的序号必须更小，因此无法接受环形依赖。肯定意见另须逐项明确且已核证。 | 证据是否真实、条款如何解释、核证人是否有权。 |
| RevisionImpact.lean | 逐项检查变更及所有直接、间接依赖该变更的项目。要求实际影响范围与推算范围相符，每一受影响项均已重新核查。 | 是否有漏报的版本变化或未登记的依赖。 |
| DecisionReadiness.lean | 将清单、变更、重新核查和证据要求一并复算，区分交接与肯定意见。 | 任何签署或实施授权。 |

输入 `edges` 的每条记录按“依赖项，前提项”排列。例中，修改建议依赖授权范围，授权范围依赖订单版本。更新订单后须重新核对这三项，与授权范围无关的付款日期继续沿用先前记录。

在项目根目录运行以下虚构案例。

```sh
python3 -B - <<'PY'
from tools import guard_logic, decision
keys = ["draft", "license", "order", "payment"]
rows = {k: dict(done=True, known=True, verified=True, fresh=False) for k in keys}
rows["order"]["fresh"] = True
edges = [("draft", "license"), ("license", "order")]
report, lines = guard_logic.assess(keys, rows, changed=["order"], edges=edges)
print(report)
print(decision.certify(lines)["status"])
PY
```

`writing_complete` 为真，说明四项均有作答。`ready` 为假，原因是 `draft` 和 `license` 仍然沿用旧版审查结果。付款日期无需重复审查。

## 补查与停止条件

- `done` 表示本项已作答。明确写明“现有材料无法判断”时可以为真，同时应将 `known` 设为假。
- `verified` 表示本项已由独立核证程序确认。模型的判断不能直接成为核证结论。`fresh` 说明此项已针对变更后材料复核，必须由版本及相应的复核记录支持。
- 肯定意见使用默认参数 `positive=True`。只移交保留意见或待查清单，才可使用 `positive=False`。后一情形仍需完整作答并按变更复审。即使 `ready` 为真，`positive_ready` 仍可能为假。不得通过改参数规避审查。
- 漏交、额外交付、未作答、变更后未查、结论未知和缺少核证分别记录。错误字段类型、重复编号、越界或循环依赖会抛出 `ValueError`。从文件读取时使用 `tools.decision.read` 拒绝重复 JSON 键。
- Python 按拓扑顺序计算影响范围。Lean 另查每个编号是否符合以下双向条件。某项受影响，当且仅当其自身发生变更或至少有一个受影响的前提。严格递增的依赖序号保证这个集合唯一。少报下游或多报无关项均会使相应命题无法通过。

## 验证命令

```sh
python3 -B -m unittest discover -s tests -p test_guard_logic.py -v
python3 -B tools/lean_build.py
```

构建需要 Lean 4.19.0。调用 `assess` 只生成命题。只有 `decision.certify(lines)` 返回 `verified`，才表示本案命题已由 Lean 核验。核验可以证明“尚未完成”这一否定结果。缺少 Lean 时，Python 单测仍能运行，伪造结论的编译测试会跳过。不得将跳过记录为已通过独立核验。
