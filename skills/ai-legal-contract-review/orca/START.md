# Orca 法律审查 3.2

默认由 Gemini 初审，当前非 Gemini 主对话承担独立复核、调度与合并。两名审查者可以并行读同一个版本。只定位、摘录或简单核对数字，由主对话直接完成。程序不自动签字、修改原件、发件或代替有权人接受风险。

先读 docs/Supervision.md 与 docs/Upgrade31.md。双人摘要只作内部草稿，逐题交付还需完成独立督查。核证请参照 docs/Assist.md。

## 快速启动

进入解压后的 Orca-Legal 目录，运行以下第一行即可完成离线演示。第二行跑完整回归测试。已配置 Lean 4.19.0 后可用第三行同时编译、运行测试并检查案例命题。只运行本机脚本不会派发模型。需要 Orca 时按第 2 节继续。发行压缩文件提供完整性清单，如修改了程序或说明，请保留原始副本核对，开发时可直接使用相应单项命令。

```sh
sh start.sh
sh start.sh test
sh start.sh verify
```

九个模块的示例、关联条件和未覆盖范围见 docs/Modules.md。查看虚构许可反例时，四个数字依次表示原稿、只修第一处、只修第二处、两处均修。程序检查提出的法律解释，不代替查清事实和适用依据。

## 1. 安装和本机检查

解压后把整个 Orca-Legal 目录作为独立文件夹打开，保留旧项目。按实际位置调整第一行。需要 macOS 或 Linux、Python 3.10 以上。使用离线包时检查脚本从随包的固定版本安装，仓库目录从上一级取已核准的源文件。

```sh
cd "$HOME/Downloads/Orca-Legal"
python3 --version
python3 tools/checks.py setup
python3 tools/checks.py test
python3 tools/checks.py demo
python3 -B -m unittest discover -s tests
lean --version
python3 tools/lean_build.py
lean .runtime/ai-legal-contract-review/verification/Review.lean
python3 legal.py demo
python3 legal.py demo-all
```

如果没有 Lean，按 [Lean 安装说明](https://lean-lang.org/install/) 安装 elan，在项目根目录执行 elan toolchain install leanprover/lean4:v4.19.0。仓内 lean-toolchain 固定版本。demo 检查五种不满足和四种满足条件的处置，还会编译三种请求权结论。看到 certificate.status 为 verified 才表示本机实际运行。missing、failed 或 unavailable 均保持待审。

```sh
gemini --version
orca open --json
orca status --json
orca repo add --path "$PWD" --kind folder --json
```

本包不附 Gemini 或 Orca 可执行程序和账户。先在本机按 [Gemini CLI 文档](https://geminicli.com/docs/) 配置获准的账户和模型。在 [Orca 的 Agent 权限](https://orca.dev/docs/agents/supported) 选择 Manual，移除默认的 --yolo 等跳过确认参数。使用受控的单案工作区。项目共享文件权限，模型之间仅隔开聊天历史，不能阻止越权读取。敏感事项须确认可用模型、数据范围和服务权限。不得把客户资料、报价、密钥或内部评分带到公开仓库。勿把另行交付的盲测报告放入模型工作目录。

## 2. 最短演示

在 Orca 的该项目内新建一个非 Gemini 主对话，例如 Codex。工作区终端运行以下命令，检查 runtime.reachable 为 true、Agent ID 包含 gemini，并确认当前版本支持调度。没有原生调度能力时走第 4 节。

```sh
orca agent installed --worktree current --json
orca skills get orchestration --full
orca orchestration worker-start --help
sh examples/start.sh example01
```

复制下面一段给主对话。第一次只用随包的虚构案。重复演示请换案号。主对话应保留实际回执和耗时，不得自称启动了未运行的模型。

> 读取 AGENTS.md、START.md 和 docs/Protocol.md。只用虚构案 example01。遵循 docs/Supervision.md 另派独立督查会话，未取得许可时仅生成本地任务。本案允许 Gemini CLI 读取此虚构素材。以当前会话独立复核，运行原生 Gemini 初审。先固定自己的独立结果，再读取 Gemini 报告。依照两份证据和原文生成带来源的合并意见，停在需要独立核证之处。报告实际会话、派发编号、未决事项及哪些检查没有运行。不允许模拟另一名审查者。

主对话执行的原生命令如下。已派发的任务勿再手动执行。--provider-approved 表示本案已获准使用该外部模型，不能凭脚本参数取得资料授权。

```sh
python3 legal.py supervise example01
# 将计划交独立会话。实际派发和回收按 docs/Supervision.md 执行。
python3 legal.py dispatch example01 --provider-approved
python3 legal.py spec example01 reviewer
```

工具只在当前工作区发起一个 Gemini Worker，主对话兼任第二位审查者。若 Orca 要求派发后结束回合，可先完成主对话独立报告再派发，或在唤醒后暂不读取结果，先独立完成。实际是否并行取决于宿主执行方式。主会话只接受不含结论的任务完成消息。按 spec 写入 reports/reviewer.json 后依次执行以下命令。

```sh
python3 legal.py seal example01 reviewer --mode host
python3 legal.py inspect example01
python3 legal.py seal example01 primary --mode native
python3 legal.py join example01
python3 legal.py summary example01
python3 legal.py supervise example01
python3 legal.py spec example01 settle
```

settle 由主对话执行，只在双方固定并汇集后提供第二阶段任务书。join 汇集初审、独立复核、主审预定、前轮及全文扫描事项，生成议题表和待填写的独立证据表。主对话此时才看初审报告。核证人查核事实，填写 host/evidence.json。主会话填写 resolution.json，详见 docs/Protocol.md。每次收到回执时执行 supervise。根据任务填写 out/answers.json，验收后由程序生成 out/opinion.md。执行 python3 legal.py digest example01，由核证人逐项对照，登记两份摘要及核对结果至 host/evidence.json 的 delivery 对象后再 pin。拟保留原文时先问是否已有足够覆盖，不得把处理建议自动写成“已获批准”。

```sh
python3 legal.py pin example01
python3 legal.py check example01
```

签署、上线和对外发布仍由法务决定。每次使用意见前重新执行 check，不能只查看旧 audit.json。0 表示命令完成，1 表示待核，2 表示程序或输入错误。CHECKED_NEGATIVE 表示否定意见所需的结构检查已通过。legal_approval 始终为 false。

## 3. 真实事项

选用一条命令。每案限定一个决定。打开该案 brief.md 填写指示，去除待填写标记，复制准许使用的材料到 inputs/。在 scope.json 的 required 填入不可漏项，在 protected 列出已谈条件、不可改段落或未获授权决定的口径。重新发起同一问题要用 --previous 关联前案。

```sh
python3 legal.py init c01 contract
python3 legal.py init c02 deal
python3 legal.py init c03 product
python3 legal.py init c04 claim
python3 legal.py init c05 edit --word --clean
python3 legal.py init c06 quick
```

准备完后以 c01 为例执行 python3 legal.py freeze c01 并依第 2 节派发。前案已 join 后，使用 python3 legal.py init c07 contract --previous c01 --retry 做一次定点修复，重新放入最新案卷再冻结。所有旧事项保留编号，历史结论只作线索，不把旧审批自动延伸到新版本。重大新事实或新决定另立案号。无需改稿时直接报告保留原文，不进入 Word 编辑环节。

## 4. 未连上 Orca 时

可用 python3 legal.py spec example01 primary 和 python3 legal.py spec example01 reviewer 将两份任务书分别交给获准的两个独立会话。初审回收用 python3 legal.py seal example01 primary --mode manual，复核仍用 --mode host。明确记录实际模型，未运行 Gemini 不得标作已运行。没有第二个会话时只交单人草案。

原生回执缺失时先用 inspect 查看，保留 control/receipt.json。检查 [Orca 原生调度说明](https://orca.dev/docs/cli/orchestration)。只查看消息时用 orca orchestration check --run RUN_ID --peek --full --json，查看原任务用 orca orchestration worker-show --dispatch DISPATCH_ID --full --json。状态不明不要重派、不要转手动覆盖原始回执。必要时排除悬挂执行后换案号。模型版本以实际服务配置与可核对的回执为准。程序不会擅自回退到其他模型。
