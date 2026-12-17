# Orca Legal 3.2

在 macOS 或 Linux 上解压，用 Python 3.10 以上版本执行 `sh start.sh`。演示只使用虚构资料，依次计算请求权、许可冲突、上下游义务及最小修改。双击发行包中的 Guide.html 可离线查看操作手册。在已有项目旁新建目录，保留历史案卷与版本。

| 需要完成的工作 | 入口 |
|---|---|
| 3.2 委托、督查与定向交接 | [督查](docs/Supervision.md) · [拆题](docs/Intake.md) · [调度](docs/Relay.md) · [事实库](docs/Precedent.md) · [新增四项证明](docs/GuardLogic.md) |
| 3.1 的级别、证据预填及独立记录 | [版本说明](docs/Upgrade31.md) · [表单](docs/Assist.md) |
| 环境、真实双会话调度及一次定点返工 | [START.md](START.md) |
| Gemini 初审与独立复核 | [初审](prompts/primary.md) · [复核](prompts/reviewer.md) · [共同要求](prompts/limits.md) · [复核会话合并](prompts/settle.md) |
| 鉴定式审查与独立证据 | [审查方法](docs/Method.md) · [案卷格式](docs/Protocol.md) |
| 九个 Lean 模块及输入示例 | [模块和运行命令](docs/Modules.md) |
| 按原件生成标记稿与清洁稿 | [Word 修订](docs/WordPatch.md) |
| 回归测试与前瞻评估 | [验收](docs/Acceptance.md) |

`sh start.sh test` 运行本地测试。`sh start.sh verify` 另需 Lean 4.19.0。单独的模型账户、Orca CLI 和 Gemini CLI 由宿主提供。命令不会自动发件、批准交易或上传客户资料。真实合同、评分和历史答案保存在项目外的私人空间。源代码的启动脚本优先使用随包的固定版本或仓库中的对应目录。
