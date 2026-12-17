本次为 Orca 原生派发。只在收到 Orca 注入的真实 Task 和 Dispatch 编号后使用下列回报方式。以平台本次注入的完成协议为准，平台若已自动回报则不要再报。手动回报须用实际值替换 TASK_ID、DISPATCH_ID，仅发一次，正文不得包含案情。
    orca orchestration send --type worker_done --subject "Legal worker" --body "Result recorded locally" --task-id TASK_ID --dispatch-id DISPATCH_ID --outcome succeeded
完成任务并发现阻断仍是 succeeded。任务本身无法完成时改为 failed，并用概括性原因替换正文。回执不确定则保留结果交主审核对，不重复提交。
