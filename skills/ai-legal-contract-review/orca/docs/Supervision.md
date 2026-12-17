# 独立督查与接力审查

3.2 保留 Gemini 初审、另一会话独立复核并合并。督查使用单独会话，检查委托、证据和实际交付之间的差异。补查有明确对象才启动。核证人负责查证原件，有权人决定是否签署、付款或开通。所有程序输出均带有权限边界，督查验收不会产生批准。

## 三条可直接运行的演示

在项目根目录执行。第一条用虚构材料跑督查和补查全流程，其中的 Orca 命令由测试脚本模拟。第二条计算当前预算可完成的单元数。第三条显示去重后的待询事实和保留部分。均不调用模型。

```sh
python3 -B -m unittest discover -s tests -p test_supervision.py -v
python3 legal.py capacity examples/relay_budget.json
python3 legal.py questions examples/intake-questions.json
```

## 主会话每次收到事件时执行

以下用匿名案号 c01。在新目录建案，旧案保留原版程序。填写 brief.md，按 A.、B. 等分行，另有题表可放 inputs/questions.csv 或 questions.json。明确受保护条款和 scope.required。项目原件放 inputs。若需公司事实库，先按 Precedent.md 另设受控目录。盲测禁用历史提示及前案。

```sh
python3 legal.py init c01 contract
# 此处完成材料和委托准备
python3 legal.py freeze c01
python3 legal.py intake c01
python3 legal.py supervise c01
```

freeze 输出必答编号和命中专题。检查编号与原始委托，未编号的长段可能合并为一题。supervise 生成 control/G1.json，返回本次任务、期望路径及提示。无原生派发时，把 instruction 交给单独会话，按 format 生成 reports/G1.json。返回后再运行相同命令。督查计划可增列必要事项及依赖边，不能删除任何原题。开工计划不得提前接触合并意见。初审和复核按 START.md 各自封存，原始意见、程序提示及前案争点仍机械汇集。

| 督查状态 | 主会话动作 |
| --- | --- |
| plan | 独立督查只看原件与委托。全案计划是一次任务。如果清单本身无法一次核对，按互不影响的决定分案。 |
| await_join | 两份初审意见分别完成、seal、join。再次运行 supervise，核对第一批证据。 |
| evidence | 按每题检查封存报告及原件。合并者只处理 tickets_Gn.json 中的具体差异。查明外部材料缺失后如实保留。 |
| await_answers | 需要改稿的，先把候选放 draft。需要对外确认的，按 examples/intake-questions.json 准备 out/questions.json。重新执行 supervise。 |
| action / revise_actions / recheck | 查现有材料、重复询问及可撤回修改。修改草稿或问题后只允许再核一次。同一版本不重复派发。不自动发送。 |
| final | 完成 resolution.json，将 control/answers-template.json 的题号逐一填答到 out/answers.json。不得提前填写 out/opinion.md。程序绑定实际候选、问题表及处置表，提交后不能改件。 |
| repair / verify | 只向补查者派发退回部分。复验者另开会话核实改动和全部下游。原 answers 保持不变，定稿按验收后的逐题文本生成。 |
| reviewed | 读取 out/opinion.md。待证事实和冲突可完成文字交付，保留行动限制。运行 digest，核证人核对意见与处置表并填写 host/evidence.json 的 delivery.checked 及两个摘要，再 pin 和 check。 |
| escalated | 复验仍未解决、争议需裁决或超过修正次数时停止。保留进度交法务。新材料或受保护内容改变时新建案件并引用前案。 |

命令返回时，state 展示当前阶段，next 说明下一步。manual_or_dispatch 表示待派发，不能据此报告 Agent 已运行。任务文件只供当次独立会话使用。reply 的 reader 须是真实会话标识。已完成任务、两位审查者和核证人不能互相兼任。系统检查标识、已登记的文件摘要和原生回执，无法确认同一人是否用了多个账号。未在宿主配置独立读写权限时，共享工作目录中的文件隔离只靠协作约定。

## 在 Orca 中派发和接力

以下假设该案已获准使用指定服务。用本机已安装的 Agent ID 替换 codex。复核主会话在冻结、合并、拟改稿或外询、交回阶段稿、收到任务完成事件时调用命令。本项目没有在后台运行计时器，不轮询法律问题。

```sh
python3 legal.py supervise c01 --run --agent codex --provider-approved
python3 legal.py inspect c01
```

缺预算时输出 need_budget。按实际用量和保守估计填写提示中的 control/budget_Gn.json，输入格式见 examples/relay_budget.json。每个新任务重新核对。相同命令既派发也回收；只回收而不授权下一次派发时，去掉 --run 和授权参数。wait 表示已有派发，inspect 表示原任务状态待查。重复唤醒不产生新任务。处理未启动、失联和回执不明时先查原任务，禁止伪造回执，禁止改用人工报告顶替。

原生督查以每个题号为一个预算单元，计划阶段以建立全案关系为一个单元。剩余量取轮次、工具、上下文、时间和全案成本各项可用单元数的最小值，另检验单次输出长度。无法估算则暂停。会话耗尽而全案可继续时，以新会话预算重算。达到上限前，已完成的各题交 items，另写 boundary 和不重不漏的 remaining，程序保留已核结果并派发剩余项。不能完成一题时交人重新划分。不能把同一授权的授予、限制、例外割裂。此处估计依据外部输入，无法读取模型内部推理步数。主审与初审仍按其各自宿主上限安排，程序未接管宿主的计量或计费。

## 不应继续的情况

- 零项争点仍须对照委托，check 返回 NO_FINDINGS_MANUAL_REVIEW。仅作摘录时使用 quick，不出审核结论。
- 资料不足可在正文明确保留，状态为 missing。存在相互冲突依据时标 conflict。两者都不允许程序把结论记为无保留。达不到补查门槛的完善建议不发提醒。
- 签署、开通、访问、付款等须分别写清结论、范围及未满足的条件。程序按一案一个决定核对。需要独立放行的行为请分别立案。不得据一个判断推及其他地区或产品。
- Word 旧修订、批注及控件无法可靠保持时，停止生成。PDF 应另附对照过的可定位文本。原文一致只能证明字面对应，仍需核实条款效力、适用顺序和证据意义。
- 变更已封存的材料、问题范围、已绑定的交付文本或事实库时，须复核版本。案内补查仅重验相关项。跨版本仅提示可复用的既有依据，不把旧签名、旧批准或旧肯定结论带入新案。
