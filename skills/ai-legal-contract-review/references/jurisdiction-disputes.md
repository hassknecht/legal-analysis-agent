# Multi-Jurisdiction Dispute & Compliance Notes

## Table of Contents
- [United States](#united-states)
- [European Union](#european-union)
- [United Kingdom](#united-kingdom)
- [Australia](#australia)
- [Canada](#canada)
- [Singapore](#singapore)
- [Arbitration & Class Action Defenses](#arbitration--class-action-defenses)
- [Sanctions & Export Control](#sanctions--export-control)

---

## United States

### Key Statutes & Frameworks
- **FTC Act §5**: Unfair or deceptive acts/practices — primary federal consumer protection
- **State Consumer Protection**: CA UCL (Bus. & Prof. Code §17200), NY GBL §349-350, IL Consumer Fraud Act
- **CCPA/CPRA** (Cal. Civ. Code §1798.100+): Consumer data rights, private right of action for breaches
- **State Data Breach Notification**: All 50 states have notification laws; timing varies (24h–90 days)
- **CAN-SPAM Act**: Commercial email requirements
- **COPPA** (15 U.S.C. §6501+): Children's online privacy
- **AI-specific**: No comprehensive federal AI law yet; state-level (CO AI Act, IL AIPA, NYC Local Law 144)

### Class Action Landscape
- **Common claims**: Consumer fraud, breach of contract, unjust enrichment, privacy violations, data breach
- **Most sensitive clauses**: Accuracy claims, auto-renewal/cancellation, data use, billing practices
- **Arbitration enforceability**: Generally strong post-*Concepcion* (2011) and *Italian Colors* (2013), but state-level pushback exists (CA unconscionability doctrine)
- **Class waiver enforceability**: Strong federally; weaker in CA, WA, NJ for certain consumer claims
- **Damages models**: Per-user statutory damages (e.g., CCPA $100-$750/consumer/incident), refund models, unjust enrichment disgorgement
- **Evidence priorities**: Version control logs, model call records, user consent records, marketing material archives, incident response timelines

### Non-Compete Notes
- **CA, ND, OK, MN**: Non-competes generally void
- **FTC**: Attempted nationwide ban (2024 rule stayed by courts; status uncertain)
- **Other states**: Reasonableness test (duration, geography, scope)

### Choice of Law
- **Delaware**: Corp-friendly, predictable, Court of Chancery expertise
- **New York**: Financial agreements, sophisticated parties, strong commercial courts
- **California**: Employee-friendly, strong consumer protection, tech industry standard

## European Union

### Key Frameworks
- **GDPR** (Reg. 2016/679): Data protection, extraterritorial reach, up to 4% global turnover fines
- **EU AI Act** (Reg. 2024/1689): Risk-based AI regulation; high-risk system obligations, transparency requirements, effective Aug 2025+
- **Consumer Rights Directive** (2011/83/EU): Right of withdrawal (14 days), pre-contractual information
- **Unfair Contract Terms Directive** (93/13/EEC): Individually non-negotiated terms may be unfair
- **Digital Services Act** (Reg. 2022/2065): Platform content moderation obligations
- **Representative Actions Directive** (2020/1828/EU): EU-wide collective redress from June 2023

### Collective Redress Landscape
- **Representative Actions Directive**: Qualified entities can bring cross-border collective actions
- **Regulatory parallelism**: DPA enforcement findings become evidence for civil claims
- **Most sensitive**: GDPR consent, automated decision-making (Art.22), data transfers (Ch.V), transparency
- **Damages**: Actual damages + GDPR administrative fines; no US-style punitive damages
- **Key risk**: Regulatory finding → private follow-on action (especially post-DPA decision)

### AI Act Key Obligations (for reference)
- **Prohibited AI** (Art.5): Social scoring, real-time biometric in public, etc.
- **High-risk** (Art.6, Annex III): HR, credit, insurance, law enforcement, etc.
- **Transparency** (Art.50): Chatbot disclosure, deepfake labeling, emotion recognition disclosure
- **GPAI** (Art.51-56): General-purpose AI model obligations (systemic risk models)

## United Kingdom

### Key Frameworks
- **UK GDPR** + **Data Protection Act 2018**: Post-Brexit data protection; largely mirrors EU GDPR
- **Consumer Rights Act 2015**: Unfair terms test, digital content quality rights
- **UK AI Regulation**: Sector-specific, no horizontal AI act yet; DSIT framework (2023)
- **Competition and Markets Authority (CMA)**: Foundation model market study, active enforcement

### Collective Action Landscape
- **Competition Act 1998, s.47B**: Opt-out collective proceedings in Competition Appeal Tribunal
- **Representative actions** (CPR 19.8): Opt-in, limited but growing
- **Group Litigation Orders (GLOs)**: For mass claims with common issues
- **Key trend**: Data breach GLOs (e.g., various NHS, BA, Marriott claims)
- **Damages**: Compensatory; no US-style punitive; costs-shifting (loser pays) deters frivolous claims

### Data Transfer
- **UK adequacy**: Independent adequacy decisions (UK Extension to EU SCCs, UK IDTA)
- **International Data Transfer Agreement (IDTA)**: UK-specific transfer mechanism

## Australia

### Key Frameworks
- **Australian Consumer Law (ACL)** (Schedule 2, Competition and Consumer Act 2010): Misleading conduct, unfair contract terms, consumer guarantees
- **Privacy Act 1988** + **APPs**: Data protection; significant reform underway (Privacy Act Review)
- **AI Ethics Framework**: Voluntary principles (2024); no binding AI-specific law yet

### Class Action Landscape
- **Federal Court + State Supreme Courts**: Active class action jurisdiction
- **Part IVA Federal Court of Australia Act 1976**: Open class (opt-out) class actions
- **Litigation funders**: Active market, fueling growth in class actions
- **Common claims**: Misleading conduct (ACL §18), unfair contract terms (ACL §23-28), privacy breach
- **Key trend**: Shareholder class actions, data breach claims, consumer product claims
- **No arbitration culture**: Class action waivers generally unenforceable in consumer contracts

### Unfair Contract Terms
- **ACL §23-28**: Standard form consumer/small business contracts; unfair terms are VOID (not just voidable)
- **Penalties**: Civil penalties for unfair terms (from Nov 2023 amendments)
- **Key implication**: Unilateral amendment, asymmetric termination, broad indemnities may be void

## Canada

### Key Frameworks
- **PIPEDA** (federal) + provincial laws (AB, BC, QC): Privacy and data protection
- **Competition Act**: Deceptive marketing, abuse of dominance
- **Consumer Protection Act (QC)**, **Consumer Protection Act (ON)**, **BPCPA (BC)**: Provincial consumer laws
- **AIDA** (Artificial Intelligence and Data Act): Proposed, not yet enacted

### Class Action Landscape
- **Provincial class action statutes**: All provinces have class proceedings acts
- **Quebec**: Most plaintiff-friendly; opt-out, broad standing, no costs risk
- **Ontario**: Active jurisdiction, certification threshold moderate
- **BC**: Similar to Ontario
- **Common claims**: Privacy breach, consumer protection, product liability, securities
- **Damages**: Compensatory + punitive (capped for most provinces); aggregate damages available

---

## Arbitration & Class Action Defenses

### Enforceability by Jurisdiction

| Jurisdiction | Arbitration Clause | Class Action Waiver | Opt-Out Requirement |
|-------------|-------------------|--------------------|--------------------|
| US (federal) | Strong (*Concepcion*) | Strong (*Italian Colors*) | Recommended 30-day opt-out |
| US (California) | Strong but unconscionability risk | Weaker; public injunction exception | Required for enforceability |
| US (New York) | Strong | Strong | Recommended |
| EU | Weak for B2C (Unfair Terms Directive) | N/A (Representative Actions) | N/A |
| UK | Weak for B2C (Consumer Rights Act) | N/A (GLOs) | N/A |
| Australia | Weak for B2C (unfair terms risk) | Generally unenforceable | N/A |
| Canada (QC) | Unenforceable for B2C | Unenforceable | N/A |
| Canada (ON/BC) | Varies; consumer protection limits | Uncertain | N/A |
| Singapore | Strong (*SIAC*) | N/A | N/A |

### Minimum Class Action Defense Package
1. Conspicuous arbitration clause with 30-day opt-out window
2. Class action waiver with clear language
3. Small claims court carve-out
4. Opt-out consent logging (timestamped)
5. Subscription/billing disclosures at point of purchase (screenshot-logged)
6. Version control for all ToS/policy changes with diff tracking
7. Marketing claim substantiation file
8. Incident response timeline documentation
9. Abuse governance audit trail

---

## Sanctions & Export Control

### Key Regimes
- **US**: OFAC SDN List, EAR (Export Administration Regulations), ITAR
- **EU**: EU Sanctions Regulations (consolidated list)
- **UK**: OFSI (Office of Financial Sanctions Implementation)
- **AU**: DFAT Consolidated List
- **SG**: Strategic Goods (Control) Act, MAS sanctions

### AI-Specific Export Controls
- **US BIS**: Controls on advanced AI chips, model weights (evolving)
- **Entity List**: Check for upstream suppliers and downstream customers
- **Deemed export**: Providing AI capabilities to sanctioned-country nationals may trigger

### Geo-Fencing Requirements
- Block access from comprehensively sanctioned jurisdictions (currently: Cuba, Iran, North Korea, Syria, Russia/Crimea/DNR/LNR)
- IP-based + account-based verification
- Log all access attempts from flagged regions
