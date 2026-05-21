# Template-Carryover Traps — Known Boilerplate Patterns by Contract Type

## Purpose

合同模板再利用是律所与企业的常态。模板原本服务的业务（"原宿主"）与当前业务（"现宿主"）不一致时，会留下"模板残留条款"——形式上完整、措辞规范，但与当前交易的实质毫不相干，甚至会反向损害当事人利益。

**Form-vs-Substance Test 的核心目标**：识别这些条款，并默认建议**整条删除**，而不是对其进行措辞修订（修订就是承认它"应当存在"）。

**判断口诀**：
> 当一个条款看起来"很专业但和这单生意没关系"时，它极可能是模板残留。
> 修条款 = 承认它合理；删条款 = 否认它应当存在。
> 在 Form-vs-Substance 阶段，**默认选删**。

---

## Trap Catalog（按合同类型）

### 1. 猎头服务协议（Headhunting / Executive Search）

| 编号 | 残留条款特征 | 真实宿主 | 危害 | 处置 |
|------|-------------|---------|------|------|
| HH-1 | "广告服务"、"广告费用"、"取消广告服务通知期" | 广告代理 / 媒介投放 | 让甲方支付不存在的广告费；产生灰色费用通道 | **删除全条**，并加入"本协议不包含任何广告/媒介/营销服务"的明确否定条款 |
| HH-2 | "印刷品"、"创意设计费"、"摄影费"、"模特费" | 平面广告 / 品牌设计 | 同上 | 删除 |
| HH-3 | "媒介采购"、"刊例价"、"代理返点" | 媒介代理 | 同上 | 删除 |
| HH-4 | "外包人员管理"、"派遣员工责任" | 劳务派遣 / RPO | 与猎头"推荐-入职"模式无关，可能错误转嫁雇主责任 | 删除 |
| HH-5 | "知识产权归属于服务方"（非常见于猎头）| 设计 / 软件开发 | 没有 IP 产出却写归属，徒增解释风险 | 删除或改为"本协议不产生需要分配归属的知识产权" |
| HH-6 | "活动现场布置"、"会议执行" | 会展 / 活动公关 | 同 HH-1 | 删除 |
| HH-7 | "差旅费由甲方承担"（不区分推荐成功与否） | 顾问 / 现场服务 | 猎头惯例是 success-fee 内含，单列差旅是双重收费 | 删除或限定为"经甲方书面同意的特殊差旅" |

**典型场景**：律所/猎头公司的合同库里，广告代理合同与猎头合同共享同一份"服务协议"基础模板，因此猎头合同里会冒出广告条款。

---

### 2. 纯 SaaS / 云服务 MSA

| 编号 | 残留条款特征 | 真实宿主 | 危害 | 处置 |
|------|-------------|---------|------|------|
| SaaS-1 | "On-Premise installation"、"on-site deployment"、"客户机房" | 传统软件许可 / On-prem 部署 | 制造不存在的部署义务；触发本不该有的现场服务责任 | 删除 |
| SaaS-2 | "Source code escrow"（源代码托管） | 传统 software license | SaaS 模式下源码无意义；徒增 vendor 抗辩理由 | 删除 |
| SaaS-3 | "Software media delivery"、"光盘 / 介质交付" | 早期软件销售 | 不存在的交付物 | 删除 |
| SaaS-4 | "Perpetual license"（永久许可）混入订阅条款 | 传统软件 | 与订阅模型冲突；vendor 可能借此主张 termination 后客户仍欠费 | 删除并明确"subscription-only, no perpetual license granted" |
| SaaS-5 | "Hardware warranty / 硬件保修" | 软硬一体 | 不存在的硬件 | 删除 |
| SaaS-6 | "客户负责备份"（无云端 SLA 时） | On-prem 软件 | SaaS vendor 应承担备份义务，反向甩锅 | 改为 vendor 承担 backup |
| SaaS-7 | "Implementation Services"（未约定但残留） | Enterprise software | 未定义但保留 vague obligation | 明确删除或定义到 SOW |

---

### 3. 单纯 NDA（非交易型保密协议）

| 编号 | 残留条款特征 | 真实宿主 | 危害 | 处置 |
|------|-------------|---------|------|------|
| NDA-1 | "Right of First Refusal / 优先购买权" | M&A LOI / 投资协议 | NDA 不应锁定商业机会；可能被对方主张排他 | 删除 |
| NDA-2 | "Exclusivity / no-shop" | M&A / 投资 | 同上 | 删除 |
| NDA-3 | "Indemnification"（高额赔偿） | 商业合同主体 | NDA 通常以禁令救济为主，不应承担间接损害 | 改为 "injunctive relief + actual damages only, no indirect/consequential" |
| NDA-4 | "Insurance requirement / 保险义务" | 服务合同 | NDA 无服务履约不需要保险 | 删除 |
| NDA-5 | "IP assignment / IP 归属" | 雇佣 / 委托开发 | 单纯 NDA 不应转移 IP | 删除 |
| NDA-6 | "Audit rights" 进入受披露方系统 | DPA / Vendor agreement | NDA 双向保密不需要审计权 | 删除或限定为"在合理怀疑泄密时的取证权" |

---

### 4. 数据处理协议（DPA / Data Processing Agreement）

| 编号 | 残留条款特征 | 真实宿主 | 危害 | 处置 |
|------|-------------|---------|------|------|
| DPA-1 | "Joint controller" 表述（实为 controller-processor） | 联合控制场景 | 错误界定数据角色；GDPR 下双方责任不同 | 严格按事实改 |
| DPA-2 | "数据所有权归处理方所有" | License agreement | 个人数据无"所有权"概念；与 GDPR 冲突 | 删除 |
| DPA-3 | "Sub-processor 自由" | SaaS 早期模板 | GDPR 28(2) 要求事先授权 + 通知 | 改为 "with prior written consent / general authorization with notice" |
| DPA-4 | "国际传输条款" 但实际不跨境 | 跨境模板 | 引入不必要的复杂性与争议点 | 删除（如确定不跨境）|

---

### 5. 服务采购合同（通用 Service Agreement）

| 编号 | 残留条款特征 | 真实宿主 | 危害 | 处置 |
|------|-------------|---------|------|------|
| SVC-1 | "Deliverables IP 归乙方所有" | License / Subscription | 一般委托服务下产出应归甲方 | 改为甲方所有 |
| SVC-2 | "Warranties of merchantability and fitness" 全部排除 | 货物销售 | 服务合同中以服务标准 warranty 为主 | 替换为 "performed in workmanlike manner per industry standards" |
| SVC-3 | "Risk of loss / 货物灭失风险" | 销售合同 | 服务无"货物" | 删除 |

---

### 6. AI 产品 / API 采购协议

| 编号 | 残留条款特征 | 真实宿主 | 危害 | 处置 |
|------|-------------|---------|------|------|
| AI-1 | "Customer data used for training, no opt-out" | 早期 cloud / analytics | 严重合规与商业秘密风险 | 改为 "no training without opt-in" |
| AI-2 | "Model output warranty" | 软件产品 | 生成式 AI 不应承诺输出准确 | 改为 "as-is, no warranty on output accuracy" |
| AI-3 | "Service available 24/7 / no rate limit" 但实际有速率限制 | 简单 API | 与 vendor policy 冲突；下游承诺超限 | 加入速率限制与降级条款 |
| AI-4 | "On-premise deployment of model" 实际为云 API | Enterprise software | 不存在的部署模式 | 删除 |

---

## 检测程序（在 Step 0a 中使用）

### A. 识别信号（任一即触发深度审查）

1. **关键词冲突**：合同标题/Recital/服务定义指向 X 业务，但条款体内出现 X 业务**不需要**的概念（"广告"、"机房"、"光盘"、"展会"等）
2. **附件未提及**：条款引用 Schedule / Exhibit 但 Schedule 未列示该项内容
3. **义务无来源**：条款施加义务，但合同其他部分（费用、SOW、Recital）从未提及该义务的对价
4. **救济无对应**：违约救济针对某种行为，但合同从未授权或要求该行为
5. **定义未使用**：定义条款定义了某术语，但全文除定义外不再出现
6. **价格条款不闭环**：费用条款列了某项费用，但服务范围条款不包含产生该费用的服务

### B. 处置层级

| 层级 | 描述 | 行动 |
|------|------|------|
| **L1 — 整条删除** | 条款与本交易毫不相干 | 用 `<w:del>` 删除整条 + 在合适位置加入"本协议不包含 X 服务"否定条款 |
| **L2 — 范围限定** | 条款方向相关但范围错误 | 删除冗余范围 + 限定到当前业务 |
| **L3 — 修订措辞** | 条款核心相关但措辞需调整 | 走正常 redline 流程 |

**默认偏好**：能 L1 不 L2，能 L2 不 L3。在 Form-vs-Substance 阶段，**给用户的第一选项必须是删除**。

### C. 用户确认门槛

任何 L1（整条删除）建议必须在向用户提交前明确说明：
1. 该条款的形式存在位置
2. 为什么判断为模板残留（哪个识别信号触发）
3. 删除后是否需要补充否定条款（"本协议不包含 X"）
4. 如果不删除会有什么具体危害

**禁止**：未经用户确认即在 redline 中执行 L1 删除。但**必须**在风险报告中明确提出 L1 建议。

---

## 自检问题（每次审查必答）

1. 这份合同的真实业务是什么？（一句话）
2. 哪些条款的存在前提与上述真实业务**不一致**？
3. 这些不一致条款是 L1 / L2 / L3？
4. 如果选 L1，删除后是否留下了应当被否认的"业务可能性"？需要补充否定条款吗？
5. 我有没有把"措辞规范"误认为"条款合理"？
