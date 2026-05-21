# CUAD 41 + Extended Risk Categories

Based on the Contract Understanding Atticus Dataset (NeurIPS 2021) with practical extensions for AI product contracts.

## Table of Contents
- [Document Basics](#document-basics)
- [Term & Termination](#term--termination)
- [Assignment & Control](#assignment--control)
- [Financial Terms](#financial-terms)
- [Liability & Risk](#liability--risk)
- [IP & Confidentiality](#ip--confidentiality)
- [Dispute Resolution](#dispute-resolution)
- [Special Provisions](#special-provisions)
- [AI Product Extensions](#ai-product-extensions)

---

## Document Basics

| # | Category | Description | Answer Type |
|---|----------|-------------|-------------|
| 1 | Document Name | The name of the contract | Text |
| 2 | Parties | The two or more parties who signed the contract | Entity names |
| 3 | Agreement Date | The date of the contract | Date |
| 4 | Effective Date | The date when the contract is effective | Date |
| 5 | Expiration Date | On what date will the contract's initial term expire? | Date/Perpetual |
| 6 | **Document Status** | Draft or executed? | Draft/Executed |
| 7 | **Blank Fields** | Flag any "$X", "TBD", "[amount]", "____" placeholders | List |
| 8 | **Missing Exhibits** | List all referenced schedules/exhibits and note which are missing | List |

## Term & Termination

| # | Category | Description | Answer Type |
|---|----------|-------------|-------------|
| 9 | Renewal Term | What is the renewal term after initial term? Includes auto-extensions and unilateral extensions with prior notice | Duration |
| 10 | Notice Period to Terminate Renewal | Notice period required to terminate renewal | Duration |
| 11 | Termination for Convenience | Can a party terminate without cause? | Yes/No + terms |
| 12 | Post-Termination Services | Obligations after termination or expiration? | Yes/No + terms |
| 13 | **Suspension Rights** | Unilateral suspension? Notice required? | Yes/No + terms |
| 14 | **Cure Periods** | Time to cure breach before termination? | Duration |
| 15 | **Data Export on Termination** | Format, duration, cost for data export post-termination? | Terms |

## Assignment & Control

| # | Category | Description | Answer Type |
|---|----------|-------------|-------------|
| 16 | Change of Control | Right to terminate or consent required if party undergoes change of control? | Yes/No + terms |
| 17 | Anti-Assignment | Consent or notice required if contract assigned to third party? | Yes/No + terms |
| 18 | **Asymmetric Assignment** | Can one party assign but not the other? | Yes/No |

## Financial Terms

| # | Category | Description | Answer Type |
|---|----------|-------------|-------------|
| 19 | Most Favored Nation | If third party gets better terms, buyer entitled to them? | Yes/No |
| 20 | Revenue/Profit Sharing | Required to share revenue or profit? | Yes/No + terms |
| 21 | Price Restrictions | Restrictions on ability to raise or reduce prices? | Yes/No + terms |
| 22 | Minimum Commitment | Minimum order size or units per period? | Yes/No + amount |
| 23 | Volume Restriction | Fee increase or consent if use exceeds threshold? | Yes/No + terms |
| 24 | Audit Rights | Right to audit books, records, or locations? | Yes/No + terms |
| 25 | **Price Escalation Caps** | Caps on price increases at renewal? | Yes/No + % |
| 26 | **Reserve/Holdback** | Funds held back? Amount, duration, release conditions? | Terms |
| 27 | **Auto-Debit Authority** | Can counterparty auto-debit? Notice before debits? | Yes/No + terms |

## Liability & Risk

| # | Category | Description | Answer Type |
|---|----------|-------------|-------------|
| 28 | Uncapped Liability | Is liability uncapped upon breach? | Yes/No |
| 29 | Cap on Liability | Liability cap upon breach? | Yes/No + amount |
| 30 | Liquidated Damages | Liquidated damages or termination fee? | Yes/No + amount |
| 31 | Warranty Duration | Duration of warranty against defects? | Duration |
| 32 | Insurance | Insurance maintenance requirement? | Yes/No + types |
| 33 | **Warranty Disclaimer (As-Is)** | Provided "as-is" with no warranty? | Yes/No |
| 34 | **Exclusive Remedy** | Are remedies limited to specific actions? | Yes/No + terms |
| 35 | **Indemnification Scope** | Mutual or asymmetric? Capped or uncapped? | Terms |

## IP & Confidentiality

| # | Category | Description | Answer Type |
|---|----------|-------------|-------------|
| 36 | IP Ownership Assignment | IP created by one party becomes property of counterparty? | Yes/No + terms |
| 37 | Joint IP Ownership | Shared IP ownership? | Yes/No |
| 38 | License Grant | License granted by one party to counterparty? | Yes/No + terms |
| 39 | Non-Transferable License | Limits on transferring the license? | Yes/No |
| 40 | Affiliate License-Licensor | License includes licensor's affiliates' IP? | Yes/No |
| 41 | Affiliate License-Licensee | License extends to licensee's affiliates? | Yes/No |
| 42 | Unlimited/All-You-Can-Eat License | Enterprise or unlimited usage license? | Yes/No |
| 43 | Irrevocable or Perpetual License | Irrevocable or perpetual license grant? | Yes/No |
| 44 | Source Code Escrow | Source code deposit required? | Yes/No + terms |
| 45 | Non-Compete | Restriction on competing? | Yes/No + scope |
| 46 | Exclusivity | Exclusive dealing commitment? | Yes/No |
| 47 | No-Solicit of Customers | Restricted from soliciting counterparty's customers? | Yes/No |
| 48 | Competitive Restriction Exception | Exceptions to non-compete/exclusivity? | Yes/No + terms |
| 49 | No-Solicit of Employees | Restricted from soliciting/hiring counterparty's employees? | Yes/No |
| 50 | Non-Disparagement | Requirement not to disparage? | Yes/No |
| 51 | Covenant Not to Sue | Restricted from contesting counterparty's IP? | Yes/No |
| 52 | Third Party Beneficiary | Non-contracting party is beneficiary? | Yes/No + who |
| 53 | ROFR/ROFO/ROFN | Right of first refusal/offer/negotiation? | Yes/No + terms |
| 54 | **Residuals Clause** | Can use general knowledge retained in memory? | Yes/No |
| 55 | **Feedback Ownership** | Who owns user feedback/suggestions? | Terms |

## Dispute Resolution

| # | Category | Description | Answer Type |
|---|----------|-------------|-------------|
| 56 | Governing Law | Which jurisdiction's law governs? | Jurisdiction |
| 57 | **Venue/Forum** | Where must disputes be litigated? | Location |
| 58 | **Arbitration vs Litigation** | Mandatory arbitration? | Yes/No + venue |
| 59 | **Jury Trial Waiver** | Jury trial rights waived? | Yes/No |
| 60 | **Class Action Waiver** | Class action rights waived? Opt-out available? | Yes/No + terms |

## Special Provisions

| # | Category | Description | Answer Type |
|---|----------|-------------|-------------|
| 61 | **Uptime/Availability SLA** | Availability guarantee with credits? | % + credits |
| 62 | **Sublicensing Rights** | Can sublicense? Conditions? | Yes/No + terms |
| 63 | **Unilateral Amendment Rights** | Can one party change terms unilaterally? | Yes/No + notice |
| 64 | **Force Majeure** | Events excusing performance? AI-specific events? | Yes/No + scope |

## AI Product Extensions

These categories are specific to AI agent products and not covered by CUAD:

| # | Category | Description | Risk if Missing |
|---|----------|-------------|-----------------|
| A1 | **Upstream Model Dependency** | Which foundation models/APIs does the product rely on? Substitutability? | Single point of failure; no fallback |
| A2 | **Upstream Use Restrictions Pass-Through** | Do upstream model terms restrict downstream use cases (sectors, geographies, content types)? | Downstream promises exceed upstream permissions |
| A3 | **Upstream Policy Change/Suspension** | Can upstream provider change AUP, rate limits, or suspend service? How does this flow to downstream? | Service disruption without contractual cover |
| A4 | **AI Output Disclaimer** | Are AI outputs disclaimed as non-guaranteed, not professional advice? | Accuracy/reliability claims become class-action fodder |
| A5 | **Agent Action Authorization** | If agent executes external actions (API calls, purchases, account operations), who authorizes and who is liable? | Unauthorized actions, unclear liability chain |
| A6 | **Credential/Third-Party Account Handling** | How are user credentials for third-party services handled? Encryption, access scope, revocation? | Security breach, credential misuse |
| A7 | **Content/Abuse Governance** | Prohibited uses, monitoring, banning, takedown, law enforcement cooperation? | Platform liability, regulatory action |
| A8 | **Training Data Use** | Can user data/inputs/outputs be used for model training? Opt-out? | Privacy violation, IP misappropriation claims |
| A9 | **Cross-Border Data Transfer** | Transfer mechanisms (SCCs, adequacy, BCRs)? Region restrictions? | GDPR/privacy enforcement, data localization breach |
| A10 | **Sensitive Output Gating** | Medical/legal/financial advice segregation and warnings? | Professional liability, regulatory action |
| A11 | **Automated Decision-Making Disclosure** | GDPR Art.22 / AI Act transparency obligations? | Regulatory fine, right-to-explanation claims |
| A12 | **Open Source Inventory** | Open source components and license obligations? | License contamination, IP risk |
