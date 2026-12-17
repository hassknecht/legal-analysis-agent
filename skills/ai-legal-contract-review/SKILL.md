---
name: ai-legal-contract-review
description: |
  AI业务模式、产品上线、跨境合规及合同审查（v4.3）。按法域区分企业客户、消费者和渠道服务，独立复核词级最小修改。针对具体决定独立核对证据、逐项区分上下游义务、检查必要事项有无遗漏。适用于商业合同、模型及接口采购、企业服务、转售、DPA、用户条款和隐私政策。支持单项解释、限定修改、完整审查、数值方向检验、谈判及 Word 修订。
---

# AI Legal Contract Review

Dual-perspective (compliance + litigation) contract analysis combining CUAD risk taxonomy, market benchmarks, and multi-jurisdiction dispute assessment.

## Supervised Orca execution

In a two-reader assignment use [START](orca/START.md), [role instructions](orca/AGENTS.md) and [evidence requirements](orca/docs/Protocol.md). The Gemini reader and the host each read the frozen record independently. The host seals its own review before seeing the first assessment. Carry material issues across drafts, including rights triggered by unchanged words. Check existing coverage and actual assent separately. Apply the smallest sufficient edit, preserving settled terms. Do not authorize a protected change from a warning alone. Follow [the claim method](orca/docs/Method.md) for distinct remedies, alternative grounds, affirmative and negative findings, and unresolved elements. Run the local checks before reporting a verified result. A missing receipt, unavailable proof or unverified fact must be disclosed.

For Orca 3.2, follow orca/docs/Supervision.md alongside orca/docs/Modules.md and orca/docs/Upgrade31.md. Run supervise on each handoff. Issue separate planning, evidence, candidate and verification assignments to fresh sessions. Recheck only affected material. Treat unresolved evidence as a qualified result. Never self-attest or sign for the client. Keep both reader identities distinct from the evidence owner. Explicit prohibitions apply to the named set. Reject changes that only match a numerical substring or add unevidenced statements. An advisory summary never certifies a decision. Derive each claim from scoped findings and check the independently reviewed list before rejecting every basis. Test each grant in isolation. Keep access, use, sublicensing and pricing separate. Compare the original and repaired scenarios, then withdraw changes one at a time against the actual document. The host reconciles both reports after join. Run only checks relevant to the requested decision.

## Company & Product Context

Use [the engagement baseline](references/company-product-baseline.md) and
available project records. Reuse confirmed facts within the relevant time
and scope. Ask only about unresolved information that could change the result.
Check facts once per configuration and preserve any contract-specific differences.
Ask operations staff only about concrete settings, events and available proof.
The reviewer resolves contract coverage and conflicting versions. For a
fillable technical checklist, prefill known values and give a separate
Yes / No / Cannot verify selection for each observable condition and
service. Request a specific log or screenshot once. Avoid open-ended
questions about known suppliers or terms that counsel can check.

## Workflow

Follow [the product and editing workflow](references/scoped-workflows.md).
For business-model or product decisions, start with
`python3 scripts/product_scope.py --record product.json`. Use a separate
configuration for materially different markets, purposes and channels.
Research applicable law and verify operational controls separately from
contract terms. For an affirmative release or business opinion use
`python3 scripts/product_review.py --record release.json --proposal opinion.json`.
Do not infer coverage of a market from a passing contract check.
For a pure wording change, skip regulatory scoping.

Choose the precise action before reading the proposed findings. Signing a
framework, placing an order, activating a service and granting a further
mandate are separate decisions. Identify the parties, product, territory,
period, applicable instruments and limits on edits. List the prerequisites
and required versions independently of the model's proposal.

For extraction, return only the requested fields. For a narrow request, check only the relevant text, dependencies, exceptions,
precedence and material facts. Skip unrelated issue lists and comparisons.
Stop a branch when the answer cannot change. Preserve independent requirements.
A wording-only task needs no decision review. For paired contact or
negation excerpts, use the optional text comparison in the guide. Keep the agreed substance and format.

For a full review, use all applicable steps. Numbers refer to sections below.

1. Check source completeness (Step 1) and deal alignment (Step 0). Separate
   effective terms from drafts. Verify exact figures, addresses, negations,
   dates and units against the originals. Record source, pinpoint and version.
   Identify conflicts and resolve priority before relying on a term.
2. Map each material relationship (Step 4) before allocating risk (Step 2).
   Identify applicable law (Step 5). If a claim is in issue, distinguish
   claimant, defendant, remedy and governing law for each basis. Check
   prerequisites, discharge, defenses and enforceability separately from
   regulatory duties and permissions. Analyze recourse independently.
3. Use Step 3 when a comparison is requested or changes a negotiation.
   Test proposed findings for missing prerequisites before Step 6.
4. Deliver the requested answer or authorized edits. Verify the result.

### Independent check

For decisions covered by [review-gate.md](references/review-gate.md), run
the following from this skill's directory, substituting actual file paths.

```sh
python3 scripts/review_gate.py --record trusted.json --plan
python3 scripts/review_gate.py --record trusted.json --proposal proposal.json
```

For an initial screen, use the plan alone to identify missing sources and
unresolved issues. When withholding a conclusion because of a material gap,
give the exact gap and its consequence. Skip a redundant proposal. A plan
alone never permits a positive finding of clearance. For a positive result,
run the proposal check. Group independent checks in one tool call when possible.
A framework scope check only identifies what signing would bind. It cannot
support advice to sign on its own. Check any binding order separately.

The host or an independent reviewer provides the trusted record. The model
may propose findings and flag gaps but may never approve its own evidence,
edit the trusted record or narrow the required list to fit its findings.
A conclusion of inapplicability needs support. Missing controlling documents,
unresolved conflicts and missing evidence cannot justify clearance. Do not
fill gaps with general templates or market terms. If the check cannot run,
report that limitation where material and continue unaffected analysis or
drafting. A pass verifies only the declared conditions. It grants no authority
to execute and cannot establish factual or legal correctness.

---

## Step 0: Deal-Contract Alignment Audit

Review the applicable provisions for a focused request or the entire
contract for a full review. Compare the deal with the template before
suggesting any edit.

### Step 0a — Form-vs-Substance Test (clause necessity)

**A. Skeleton extraction.** List numbered headings within the agreed review scope.

```
| § | Heading | Detected services / obligations | Word count |
```

**B. Deal-derived skeleton.** Independently derive the required provisions
from confirmed deal facts, applicable law and controlling instruments.
The draft alone cannot establish commercial intent. Mark gaps explicitly.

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
- **Extraneous** — preserve harmless text unless removal is requested.
- **Harmful boilerplate** — identify the concrete consequence, check existing
  exclusions and compare narrowing with deletion.

Use [template examples](references/template-carryover-traps.md) as prompts
for review. An example alone provides no authority to change the agreement.

**D. Scope of edits.** Honor confirmed decisions. Never treat silence as
permission to delete, condition or supplement a provision. Flag unrelated
material risks separately without reopening settled terms.

**E. Necessity.** Identify what would happen if the clause were left alone.
Preserve existing protections and choose the smallest authorized change.

### Step 0b — Numerical Direction Test (parameter sensitivity)

For each in-scope numerical change, verify the units, start event, exceptions,
exact boundary and both endpoints internally.

1. **f(X)**: clause payoff as function of the parameter
2. **f(X→min) vs f(X→max)**: who benefits at each endpoint?
3. **Direction**: which way moves user's payoff in the favorable direction?
4. **Proposed modification** must reflect the agreed objective and preserve settled terms.

**Worked example (the failure mode this guards against)**:
> Clause: "未在广告服务展开前 X 个工作日收到取消通知 → 客户付费"
> At X=0 a notice received before launch satisfies the deadline.
> When X exceeds the time available, a new notice cannot meet it.
> ∴ Direction: smaller X is better for client.
> Modification "2 → 5" is a DIRECTION ERROR — moves the parameter the wrong way.

**Optional calculation table** (when useful to explain a numerical change):

| Clause | Parameter | f(X) | Endpoint test | User-favorable direction | Proposed change | Direction OK? |
|--------|-----------|------|---------------|--------------------------|-----------------|---------------|

Correct any change that fails the test before delivery. Keep internal
checks out of the response unless requested or useful to the decision.

---

## Step 1: Pre-Review & Positioning

Before analyzing content, verify completeness:
- Flag blank fields: "$X", "TBD", "[amount]", "____"
- List all referenced exhibits/schedules; note missing ones
- Confirm draft vs. executed status
- Check for truncation

**Determine position** from available materials before asking for clarification.
- Customer/vendor, buyer/seller, licensor/licensee, receiving/disclosing party

**Assess power dynamic:**
- Startup vs. enterprise? Standard form vs. negotiated? Regulated industry?

**Determine if AI product contract** — if the agreement involves AI/ML models, APIs, agents, or automated decision-making, activate AI Product Extensions (categories A1-A12 in cuad-categories.md) and upstream mapping workflow.

---

## Step 2: Risk Scan (CUAD 41 + Extensions)

For full reviews, screen the contract against all categories in [references/cuad-categories.md](references/cuad-categories.md), including A1-A12 for AI product contracts.

### Risk Tiers

| Tier | Label | Description |
|------|-------|-------------|
| 4 | Fatal | May make operations unlawful, create major civil/criminal exposure, or trigger large-scale class actions |
| 3 | High | May cause major damages, regulatory investigation, or core-asset risk |
| 2 | Medium | Likely material cost or regulator engagement; litigation uncertainty |
| 1 | Low | Mitigable via process or disclosure adjustments |

### AI Agent Red Flags (Tier 3+ when applicable unless rebutted)

Verify applicability and preserve uncertainty when facts are missing.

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

For selected benchmarks, compare relevant terms against [references/market-benchmarks.md](references/market-benchmarks.md). Use the appropriate document-type checklist (NDA / SaaS / M&A / Payment / AI Product).

For each flagged term, assess **negotiability** (High/Medium/Low/None) based on power dynamics.

---

## Step 4: Upstream-Downstream Mapping (AI Products)

For each relevant act, record the actor, counterparty, object, scope,
source, trigger, deadline, performer and party retaining responsibility.
Check authority for direct supply separately from onward use. Separate
customer payment from any settlement between affiliates. For a separate
operator, establish whether an intercompany payment occurs, who pays whom,
the contractual basis and only then which tax or payment requirements
apply. Do not assume a payment from the service location alone. A customer's duty
cannot establish that the provider discharged an independent duty.

For further delegation, distinguish permission to engage a supplier, the
obligation to pass on specific restrictions, the supplier's written acceptance,
actual performance and evidence of performance. Compare the same data,
locations, operations and notice triggers. A missing certificate does not
by itself establish nonperformance.

Use [the mapping reference](references/upstream-mapping.md) for relevant
dependencies. Show a table if it helps the reader.

| Upstream Constraint | Downstream Impact | Technical/Process Mitigation | Back-to-Back Clause |
|--------------------|-------------------|------------------------------|---------------------|
| *(fill per contract)* | | | |

For full reviews, screen relevant use restrictions, redistribution, output responsibility, data/training, content policy, rate limits, suspension/termination, audit, policy change, region/sanctions.

---

## Step 5: Multi-Jurisdiction Assessment

For material Tier 3+ issues with collective or cross-border exposure, use
[the disputes reference](references/jurisdiction-disputes.md) and assess
the applicable items in relevant jurisdictions.

1. **Class size & commonality**: Uniform defect or statement causing common harm?
2. **Actionable statements**: Ads, ToS promises, SLA as uniform misrepresentation?
3. **Damages model**: Per-user fixed loss or subscription refund model?
4. **Legal hooks**: State consumer protection, unfair competition, privacy, breach, data breach notice
5. **Procedure risk**: Arbitration + class waiver enforceability; unconscionability
6. **Evidence risk**: Logs, version control, model records, human review, incident timeline
7. **Regulatory parallelism**: Regulatory findings as ready-made facts for civil claims
8. **Cross-border enforcement**: Discovery cost, injunction risk, offshore enforcement

---

## Step 6: Independent review before output

For each change to an existing agreement, a second reviewer should first
try to solve the same issue by keeping the original or changing one
qualification. Compare the actual draft with that alternative. Verify
both the legal effect and the smallest practical marked span. Do not
authorize a change to another term just because it is adjacent.
For DOCX, follow the [file comparison procedure](references/scoped-workflows.md)
and run `scripts/redline_review.py` on the original and actual revised
copy, including the clean copy when produced. Never claim independent
approval from an advisory report or a drafter's self-review.

## Output

### Output Format

Lead with the requested decision. Use only relevant sections of this example.
Show any material uncertainty, its effect and the one fact or source needed
to resolve it. Consolidate repeated requests for the same evidence.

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
  - **Consequences if breaks:** [supported consequences]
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
- **Sign / Conditional on specified facts or edits / Do not sign**
- **Pre-sign action list** (≤10 items)

---
*This review is for informational purposes only. Material terms should be
reviewed by qualified legal counsel.*
```

### Generating Redlined Word Document

When the user provides a `.docx` file and wants a redlined version with tracked changes:

1. Complete the scoped review and check the proposed edits against the mandate.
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

Output defaults to `<original>_redlined.docx`. Verify the actual original
text, formatting, prior comments and revisions. Check that rejecting only
the new changes restores the incoming text. Do not claim preservation
without checking the output.

**Critical**: The `original` field must contain the **exact text** as it appears in the document. Read the document first and copy text verbatim.

---

## Guardrails

- **Not legal advice**: Recommend qualified counsel for material transactions
- **Not tax advice**: Flag but do not opine on tax implications
- **Jurisdiction matters**: Note when enforceability varies by jurisdiction
- **Express uncertainty**: State clearly when interpretation is ambiguous
- **No hallucination**: Only reference text actually present in the document
- **Show what's acceptable**: Identify provisions worth retaining where helpful
- **Document status**: If already executed, review is informational only
- **Source citations**: When citing statutes or regulations, provide jurisdiction + article/section + source
