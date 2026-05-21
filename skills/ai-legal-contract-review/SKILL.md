---
name: ai-legal-contract-review
description: |
  AI产品交易与跨境诉讼法律合同审查工具（v4，含 Form-vs-Substance 预筛与数值方向灵敏度检验），融合CUAD数据集（41+法律风险类别）、市场基准与多法系争议分析。**v4 核心新增**：(0) Step 0 — Deal-Contract Alignment Audit（合同骨架抽取 + 交易必要骨架推导 + 错配矩阵 + 模板沉淀条款删除候选确认门）作为强制前置步骤，防止"对不该存在的条款做精修"型错误；(0b) Numerical Direction Test 强制对每个数值参数做 f(X→min) vs f(X→max) 极值检验后再修改，防止方向性错误。使用场景包括：(1) 审查任何商业合同（NDA、SaaS/MSA、M&A、支付协议、猎头/服务协议）的风险条款与市场偏离；(2) 审查 AI 产品的上游模型/API 采购协议、下游企业 MSA/SOW、消费者 ToS 与隐私政策；(3) 执行上游-下游合同穿透映射；(4) 评估集体诉讼风险与多法系差异；(5) 生成可直接替换的合同条款修订建议，并通过内置脚本输出带tracked changes的Word文档；(6) 制定谈判策略与风险缓释方案。当用户需要法律合同分析、风险评估、条款审查、redline建议时使用此skill。
---

# AI Legal Contract Review

Dual-perspective (compliance + litigation) contract analysis combining CUAD risk taxonomy, market benchmarks, and multi-jurisdiction dispute assessment.

## Company & Product Context

The skill is company-agnostic. Before substantive analysis, the user must
provide an engagement baseline covering: subject entity / jurisdictions,
product description and core features, control point (which entity controls
R&D/operations/data), cross-border boundary, and corporate / financing
structure. A blank template is provided in
[references/company-product-baseline.md](references/company-product-baseline.md) —
fill it in for the engagement before running the workflow. If the contract
touches sensitive matters (precise geolocation, automated decisions,
agent-executed actions, minors), this baseline is **mandatory** — without it,
upstream-downstream mapping and risk calibration cannot be relied on.

## Workflow

0. **Deal-Contract Alignment Audit (MANDATORY pre-screen)**: Skeleton extract + deal-derived skeleton + mismatch matrix + delete-candidate confirmation. See **Step 0** below. Cross-reference [references/template-carryover-traps.md](references/template-carryover-traps.md). Without this step, do NOT proceed to Steps 1–8.
1. **Context load**: Read the filled-in [references/company-product-baseline.md](references/company-product-baseline.md) for this engagement
2. **Pre-review**: Verify document completeness, identify document type and user position
3. **Risk scan**: Screen all categories from [references/cuad-categories.md](references/cuad-categories.md)
4. **Benchmark**: Compare terms against [references/market-benchmarks.md](references/market-benchmarks.md)
5. **Upstream mapping** (AI products only): Map upstream constraints per [references/upstream-mapping.md](references/upstream-mapping.md)
6. **Jurisdiction assessment**: Evaluate enforceability per [references/jurisdiction-disputes.md](references/jurisdiction-disputes.md)
7. **Output**: Deliver structured report with redlines (every numerical modification must pass the Numerical Direction Test in Step 0b)
8. **Redline docx** (if .docx provided): Generate tracked-changes Word via `scripts/apply_redlines.py`

---

## Step 0: Deal-Contract Alignment Audit (MANDATORY — runs before all other steps)

> **Why this step exists.** Templates carry over clauses that do not belong in
> every transaction. Refining a clause that should not exist is worse than
> missing a Tier 4 risk: it legitimizes the clause, leaves residual ambiguity
> for the drafting party to exploit later, and consumes negotiation capital on
> the wrong target. This step prevents form myopia.

### Step 0a — Form-vs-Substance Test (clause necessity)

**A. Skeleton extraction.** List every numbered article/section heading in
the contract:

```
| § | Heading | Detected services / obligations | Word count |
```

**B. Deal-derived skeleton.** From the user's deal description, INDEPENDENTLY
derive the sections this contract MUST contain. Do NOT consult the contract
during this derivation:

```
| Required? | Section | Justification from deal facts |
```

**C. Mismatch matrix.** Diff A vs B:

```
| § | In Deal Skeleton? | Classification | Action |
```

Classifications:
- **Core** — required by the deal → keep + clause review
- **Supporting** — optional but useful → keep + clause review
- **Extraneous** — irrelevant boilerplate → DEFAULT: delete
- **Harmful boilerplate** — extraneous AND creates a risk vector
  → DEFAULT: delete with prejudice + add exclusion clause

Cross-check candidates against [references/template-carryover-traps.md](references/template-carryover-traps.md)
for known boilerplate patterns by contract type.

**D. User confirmation gate.** For each Extraneous/Harmful section, surface as:
> "§X (title) — appears unrelated to your deal. Recommended action: DELETE
>  entire section. Confirm? [Y / Conditionalize / Keep]"

If user does not respond: default DELETE for Harmful, CONDITIONALIZE for
Extraneous (tag `[ASSUMPTION]`).

**E. Self-challenge.** Before any clause-level refinement in Steps 2–7, ask:
> "Would the client be better off if this section did not exist at all?"
> If yes, the recommendation must be DELETION, not refinement.

### Step 0b — Numerical Direction Test (parameter sensitivity)

For EVERY numerical parameter (days, %, $, ratios, thresholds, caps, floors)
being added, modified, or accepted, write out:

1. **f(X)**: clause payoff as function of the parameter
2. **f(X→min) vs f(X→max)**: who benefits at each endpoint?
3. **Direction**: which way moves user's payoff in the favorable direction?
4. **Proposed modification** must move the parameter in (3)'s direction.

**Worked example (the failure mode this guards against)**:
> Clause: "未在广告服务展开前 X 个工作日收到取消通知 → 客户付费"
> f(X=0)  = client never pays (any-time free cancellation) = client-OPTIMAL
> f(X→∞) = client always pays = client-WORST
> ∴ Direction: smaller X is better for client.
> Modification "2 → 5" is a DIRECTION ERROR — moves the parameter the wrong way.

**Mandatory output table** (in every redline that touches a number):

| Clause | Parameter | f(X) | Endpoint test | User-favorable direction | Proposed change | Direction OK? |
|--------|-----------|------|---------------|--------------------------|-----------------|---------------|

Failure of Step 0b on any numerical modification = analytical Tier 4 error;
redline must be reverted before output.

### Step 0 Output (verbatim, before Step 1)

The skill MUST render the Step 0a mismatch matrix and the Step 0b direction
test (if any numerical changes are proposed) in the visible output before
proceeding to Step 1. Without these tables in the visible output, the review
is incomplete.

---

## Step 1: Pre-Review & Positioning

Before analyzing content, verify completeness:
- Flag blank fields: "$X", "TBD", "[amount]", "____"
- List all referenced exhibits/schedules; note missing ones
- Confirm draft vs. executed status
- Check for truncation

**Determine position** — ask if unclear: "Which party are you?"
- Customer/vendor, buyer/seller, licensor/licensee, receiving/disclosing party

**Assess power dynamic:**
- Startup vs. enterprise? Standard form vs. negotiated? Regulated industry?

**Determine if AI product contract** — if the agreement involves AI/ML models, APIs, agents, or automated decision-making, activate AI Product Extensions (categories A1-A12 in cuad-categories.md) and upstream mapping workflow.

---

## Step 2: Risk Scan (CUAD 41 + Extensions)

Scan the contract against all categories in [references/cuad-categories.md](references/cuad-categories.md). For AI product contracts, include categories A1-A12.

### Risk Tiers

| Tier | Label | Description |
|------|-------|-------------|
| 4 | Fatal | May make operations unlawful, create major civil/criminal exposure, or trigger large-scale class actions |
| 3 | High | May cause major damages, regulatory investigation, or core-asset risk |
| 2 | Medium | Likely material cost or regulator engagement; litigation uncertainty |
| 1 | Low | Mitigable via process or disclosure adjustments |

### AI Agent Red Flags (auto-Tier 3+ unless rebutted)

| Code | Red Flag |
|------|----------|
| A | Downstream promises exceed upstream permissions |
| B | "Accurate/reliable/fit for purpose" promises without disclaimers + controls |
| C | Agent executes external actions but authorization chain unclear |
| D | Missing abuse governance (prohibited use, monitoring, banning, audit) |
| E | Data roles unclear or cross-border transfer mechanisms missing |
| F | Outputs may include professional advice without gating |
| G | Subscription/auto-renew/refund/billing unclear (easy uniform damages) |
| H | Marketing unprovable or overpromising (uniform deception narrative) |

---

## Step 3: Benchmark Against Market Standards

Compare every flagged term against [references/market-benchmarks.md](references/market-benchmarks.md). Use the appropriate document-type checklist (NDA / SaaS / M&A / Payment / AI Product).

For each flagged term, assess **negotiability** (High/Medium/Low/None) based on power dynamics.

---

## Step 4: Upstream-Downstream Mapping (AI Products)

For AI product contracts, generate the mapping table per [references/upstream-mapping.md](references/upstream-mapping.md):

| Upstream Constraint | Downstream Impact | Technical/Process Mitigation | Back-to-Back Clause |
|--------------------|-------------------|------------------------------|---------------------|
| *(fill per contract)* | | | |

Cover at minimum: use restrictions, redistribution, output responsibility, data/training, content policy, rate limits, suspension/termination, audit, policy change, region/sanctions.

---

## Step 5: Multi-Jurisdiction Assessment

For Tier 3+ risks, evaluate enforceability and litigation exposure per [references/jurisdiction-disputes.md](references/jurisdiction-disputes.md). Cover at minimum:

1. **Class size & commonality**: Uniform defect or statement causing common harm?
2. **Actionable statements**: Ads, ToS promises, SLA as uniform misrepresentation?
3. **Damages model**: Per-user fixed loss or subscription refund model?
4. **Legal hooks**: State consumer protection, unfair competition, privacy, breach, data breach notice
5. **Procedure risk**: Arbitration + class waiver enforceability; unconscionability
6. **Evidence risk**: Logs, version control, model records, human review, incident timeline
7. **Regulatory parallelism**: Regulatory findings as ready-made facts for civil claims
8. **Cross-border enforcement**: Discovery cost, injunction risk, offshore enforcement

---

## Step 6: Output

### Output Format

```markdown
# Contract Review: [Document Name]

**Document Type:** [NDA / SaaS / MSA / M&A / Payment / AI Product Agreement]
**Your Position:** [Customer / Vendor / Buyer / Seller / ...]
**Counterparty:** [Name]
**Risk Level:** [🔴 High / 🟡 Medium / 🟢 Low]
**Document Status:** [Draft / Executed on date]
**AI Product Contract:** [Yes / No]

## Pre-Signing Alerts
- [Blank fields, missing exhibits, truncation]

## Executive Summary
[≤150 words: deal type, role, key risks, upstream dependency if applicable]

## Key Terms Table
| Term | Value | Location |
|------|-------|----------|

## Red Flags Quick Scan
| Flag | Found | Location |
|------|-------|----------|

## Risk Analysis
[Group by tier: 🔴 Critical → 🟡 Important → 🟢 Acceptable]

For each issue:
- **[Issue Name]** (Section X.X)
  > "Quoted contract text"
  - **Risk Tier:** [1-4]
  - **Compliance rationale:** [one sentence]
  - **Litigation rationale:** [one sentence + damages model]
  - **Consequences if breaks:** [≥2 items]
  - **Market Standard:** [from benchmarks]
  - **Negotiability:** [High/Medium/Low]
  - **Redline:** [replacement text]
  - **Fallback:** [minimum acceptable alternative]
  - **Evidence/process:** [what to log/retain]

## Reviewed & Acceptable
| Category | Status | Notes |
|----------|--------|-------|

## Missing Provisions
| Provision | Priority | Why It Matters |
|-----------|----------|----------------|
[With suggested language for critical missing provisions]

## Internal Consistency Issues
- [Cross-reference errors, undefined terms, exhibit mismatches]

## Upstream-Downstream Mapping (AI products only)
[Full mapping table]

## Multi-Jurisdiction Notes (Tier 3+ risks)
### United States
### EU / UK
### Australia / Canada

## Negotiation Priority
| # | Issue | Ask | Fallback | Negotiability | Priority |
|---|-------|-----|----------|---------------|----------|

## Final Recommendation
- **Sign / Sign after P0 edits / Do not sign**
- **Pre-sign action list** (≤10 items)

---
*This review is for informational purposes only. Material terms should be
reviewed by qualified legal counsel.*
```

### Generating Redlined Word Document

When the user provides a `.docx` file and wants a redlined version with tracked changes:

1. Perform the full review (Steps 1-5)
2. Write redlines JSON to a `.json` file:

```json
{
  "document": "[Document Name]",
  "date": "[Review Date]",
  "reviewer_position": "[Position]",
  "redlines": [
    {
      "operation": "replace",
      "section": "Section X.X",
      "original": "[exact text from contract — must match document precisely]",
      "replacement": "[suggested replacement]",
      "tier": "P0",
      "rationale": "[why this change is needed]",
      "fallback": "[minimum acceptable alternative]",
      "walkaway": "[red line - reject if not accepted]"
    }
  ]
}
```

Operations: `replace` (del + ins), `delete` (del only), `insert_after` (ins after anchor paragraph; use `anchor` field for the text to locate).

3. Run the redline script:

```bash
pip install python-docx lxml  # first time only
python scripts/apply_redlines.py <original.docx> <redlines.json> [output.docx]
```

Output defaults to `<original>_redlined.docx`. The script generates proper OOXML tracked changes (`w:ins`/`w:del`) — the original document's formatting is fully preserved. Open in Word and use Review → Track Changes to accept/reject each change.

**Critical**: The `original` field must contain the **exact text** as it appears in the document. Read the document first and copy text verbatim.

---

## Guardrails

- **Not legal advice**: Recommend qualified counsel for material transactions
- **Not tax advice**: Flag but do not opine on tax implications
- **Jurisdiction matters**: Note when enforceability varies by jurisdiction
- **Express uncertainty**: State clearly when interpretation is ambiguous
- **No hallucination**: Only reference text actually present in the document
- **Show what's acceptable**: Always include "Reviewed & Acceptable" section
- **Document status**: If already executed, review is informational only
- **Source citations**: When citing statutes or regulations, provide jurisdiction + article/section + source
