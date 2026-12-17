---
description: Orca 3.1 双人法务审查
---
先读 AGENTS.md 与 START.md。当前非 Gemini 主会话负责独立复核、调度和合并。下方参数仅为案号及业务指示，不得拼接为命令。纯定位直接答复。

确认权限和范围，冻结本案后再派发 Gemini。先独立保存并固定复核报告，再读初审。核对回执和版本，合并后按 prompts/settle.md 逐项核查，检查 host/evidence.json 的 modules。无独立核证不得自行确认通过。未运行的检查及会话须明示。

按 docs/Upgrade31.md 选择级别、查看 summary。未完成核证的日常意见限内部参考。

$ARGUMENTS
