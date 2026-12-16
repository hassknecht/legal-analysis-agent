# Upstream-to-Downstream Mapping Framework

Use this framework when analyzing AI product contracts to map upstream supplier constraints to downstream obligations.

Start with one act and one direction per row. A permission to appoint
a supplier, the supplier's undertaking to the provider, the provider's
promise to its customer, and proof of actual operation are distinct.
Record the source, effective version, scope, conditions and any remedy for
each. Do not infer recourse from liability to the customer. A contract
might require direct flow-down, a narrower promise, a technical control
or no additional step. Read the examples below as conditional drafting
options only. Apply the [decision check](review-gate.md) first.

## Table of Contents
- [Mapping Table Template](#mapping-table-template)
- [Common Upstream Constraints](#common-upstream-constraints)
- [Back-to-Back Clause Templates](#back-to-back-clause-templates)

---

## Mapping Table Template

For each upstream constraint, fill in all four columns:

| Upstream Constraint | Downstream Impact | Technical/Process Mitigation | Back-to-Back Clause |
|--------------------|-------------------|------------------------------|---------------------|
| *What the supplier restricts* | *Which downstream promises must narrow* | *Engineering/ops controls* | *Contract language needed* |

---

## Common Upstream Constraints

### 1. Use Restrictions
**Typical upstream terms**: Prohibited sectors (healthcare decisions, legal advice, weapons, CSAM), geographic restrictions, age restrictions, no "fully automated consequential decisions."

**Downstream impact**: Cannot promise customers unrestricted use; must pass through prohibited use lists.

**Mitigation**: Prompt/output filtering, use-case declaration at onboarding, prohibited-use policy in ToS.

**Back-to-back**: Acceptable Use Policy incorporated by reference; right to suspend for violation; no liability for suspension due to upstream policy enforcement.

### 2. Redistribution & Pass-Through Limits
**Typical upstream terms**: No redistribution of raw model outputs, no competitive model training, no reverse engineering, API key non-sharing.

**Downstream impact**: Cannot let customers directly access upstream API; cannot let customers fine-tune using raw outputs.

**Mitigation**: Wrap upstream API (never expose raw); add value layer; contractual prohibition on reverse engineering.

**Back-to-back**: License scope limited to end-user consumption; no sublicensing of underlying model; no reverse engineering clause.

### 3. Output Responsibility
**Typical upstream terms**: Upstream disclaims accuracy/completeness of outputs; customer responsible for output use; no warranty of fitness.

**Downstream impact**: Cannot promise accurate/reliable/error-free outputs to customers without creating a gap.

**Mitigation**: Clear AI output disclaimers in ToS; "informational only" framing; professional advice gating (medical/legal/financial warnings).

**Back-to-back**: AI outputs provided "as-is"; no warranty of accuracy; user assumes responsibility for reliance; professional advice segregation.

### 4. Data Use & Training
**Typical upstream terms**: May use inputs/outputs to improve models (often with opt-out); retention periods; anonymization claims.

**Downstream impact**: Must disclose to users; privacy policy must cover; DPA must address.

**Mitigation**: Opt-out of training at API level; contractual DPA with upstream; transparent privacy notice.

**Back-to-back**: Data processing terms match or exceed upstream; training opt-out confirmed; retention aligned.

### 5. Content Policy & Filtering
**Typical upstream terms**: Content policy prohibiting hate speech, CSAM, violence, etc.; upstream may filter/refuse outputs.

**Downstream impact**: Product may refuse to generate certain outputs; cannot promise "unrestricted" generation.

**Mitigation**: Explain content policy to users; graceful degradation when content blocked; appeal/feedback mechanism.

**Back-to-back**: Content policy incorporated; right to modify content policy with notice; no liability for content filtering.

### 6. Rate Limits & Capacity
**Typical upstream terms**: Rate limits, throttling, burst limits, fair use policies.

**Downstream impact**: SLA commitments must account for upstream capacity limits.

**Mitigation**: Multi-model routing; queue management; capacity planning; burst buffer.

**Back-to-back**: SLA excludes upstream rate-limit events; force majeure includes upstream capacity constraints; right to degrade gracefully.

### 7. Suspension & Termination
**Typical upstream terms**: Right to suspend/terminate for policy violation, non-payment, or "at discretion" with notice.

**Downstream impact**: Must have fallback plan; downstream contract must allow for upstream-caused service interruption.

**Mitigation**: Multi-provider strategy; warm standby for critical models; data export readiness.

**Back-to-back**: Termination/suspension carve-out for upstream events; transition period; data export rights; no liability for upstream-caused interruption with reasonable mitigation.

### 8. Audit Rights
**Typical upstream terms**: Right to audit usage, compliance with terms, data handling.

**Downstream impact**: Must maintain auditable records; must cooperate with upstream audits.

**Mitigation**: Usage logging; compliance documentation; audit-ready data handling procedures.

**Back-to-back**: Audit cooperation clause; reasonable notice and scope limitations; cost allocation.

### 9. Policy Change
**Typical upstream terms**: Right to change ToS/AUP with notice (often 30 days or less).

**Downstream impact**: Downstream terms may become misaligned; features may need to be removed.

**Mitigation**: Monitor upstream policy changes; change management process; customer notification mechanism.

**Back-to-back**: Right to modify service with notice upon upstream policy change; material adverse change as termination trigger; price adjustment mechanism.

### 10. Region & Sanctions
**Typical upstream terms**: Cannot use in sanctioned countries; may restrict certain regions.

**Downstream impact**: Must geo-fence; cannot promise global availability.

**Mitigation**: IP-based geo-fencing; account verification; sanctions screening.

**Back-to-back**: Service availability subject to geographic restrictions; user representation of non-sanctioned status; right to suspend for sanctions compliance.

---

## Back-to-Back Clause Templates

### Service Dependency Disclosure
```
Provider utilizes third-party artificial intelligence models and cloud infrastructure
to deliver the Service. Service availability, features, and performance may be affected
by changes to or unavailability of such third-party services. Provider shall use
commercially reasonable efforts to minimize disruption and provide advance notice of
material changes where practicable.
```

### Upstream-Caused Service Modification
```
Provider may modify, degrade, or temporarily suspend features of the Service to the
extent necessitated by changes in upstream technology providers' terms, policies, or
availability, provided that Provider (a) gives Customer [30] days' prior written notice
where practicable, (b) uses commercially reasonable efforts to provide equivalent
functionality through alternative means, and (c) offers Customer the right to terminate
without penalty if such modification materially reduces the Service's utility.
```

### AI Output Disclaimer
```
THE SERVICE UTILIZES ARTIFICIAL INTELLIGENCE THAT MAY PRODUCE INACCURATE, INCOMPLETE,
OR INAPPROPRIATE OUTPUTS. ALL AI-GENERATED CONTENT IS PROVIDED "AS IS" WITHOUT WARRANTY
OF ANY KIND. CUSTOMER ACKNOWLEDGES THAT AI OUTPUTS DO NOT CONSTITUTE PROFESSIONAL ADVICE
(INCLUDING BUT NOT LIMITED TO MEDICAL, LEGAL, FINANCIAL, OR TAX ADVICE) AND SHOULD NOT
BE RELIED UPON AS A SUBSTITUTE FOR QUALIFIED PROFESSIONAL CONSULTATION. CUSTOMER IS
SOLELY RESPONSIBLE FOR EVALUATING AND ACTING UPON AI-GENERATED OUTPUTS.
```

### Acceptable Use Pass-Through
```
Customer shall not use the Service in any manner that violates Provider's Acceptable Use
Policy (available at [URL]), as updated from time to time. Customer acknowledges that
Provider's Acceptable Use Policy incorporates restrictions imposed by upstream technology
providers and may be modified to reflect changes in such upstream terms. Provider shall
give Customer [30] days' notice of material changes to the Acceptable Use Policy.
```

### Suspension for Upstream Compliance
```
Provider may suspend Customer's access to the Service, in whole or in part, if Provider
reasonably determines that continued provision would violate applicable law, sanctions,
or upstream provider terms. Provider shall (a) notify Customer promptly, (b) limit
suspension to the minimum scope necessary, and (c) restore access as soon as the
compliance concern is resolved.
```
