# Business review, product launch and independent editing review

## Who does what

The host selects the decision, release, material markets and known constraints.
A role below can be a person or a separate model session. The scripts run
locally and do not start a model. A person operating without distinct sessions
can still use the diagnostics, but must identify the missing independent review.

| Role | Inputs | Deliverable and limit |
| --- | --- | --- |
| Coordinator | Current instructions, authoritative original, known product facts | Freeze the objective, existing counterparty changes, allowed targets and protected terms. Choose only relevant work. |
| Business and product reviewer | Product configuration, contracts and actual supply, data and money flows | Map acts and parties. Identify operational controls, blocked acts and residual exposure. Do not draft edits. |
| Local counsel or legal researcher | Only the acts and evidence relevant to each market | Check territorial reach, legal role, effective law, exceptions, enforcement and evidence. Distinguish mandatory duties from optional negotiating positions. |
| Contract drafter | Frozen mandate and original, supported issues in scope | Prepare the smallest workable edits. Reuse existing definitions and cross-references. Keep any additional risks outside the redline. |
| Independent reviewer | Original, mandate, controlling terms, then candidate and clean copy | First identify a narrower solution without reading the drafter's justification. Then test the actual files and state what fails if each edit is restored. Cannot expand the mandate. |
| Host | Pinned sources, signed-off findings, file versions, separate reviewer output | Invoke checks before relying on the result. A mismatch returns only the affected passage for correction. Never equate readiness to sign with permission to launch. |

For simultaneous market reviews, share the same facts and merge duplicate
requests for proof. Ask the owner of a control about its actual configuration
only if it changes the decision. Do not ask an engineer to interpret a statute.
When two assessments differ, identify the different assumption or source.
Do not resolve the difference by counting votes. Start another drafting round
only on an identified defect. If one focused correction still fails, escalate
that passage with the unresolved choice. Never loop through unrelated clauses.

## Product and business review

Use a separate record per release, configuration, data flow and materially
different local audience. A single service may have a direct enterprise
relationship, a channel relationship and a consumer interface. Split a reseller
chain into its underlying supplier-to-business leg and its consumer-facing leg.
For payment, distinguish a consumer's payment, a domestic collection and any
separate intercompany settlement. Identify the actual payee and contractual
basis before considering tax or payment requirements. Check pricing, credit
allocation, delivery, suspension and recourse separately from market access.

```sh
python3 scripts/product_scope.py --record examples/product.json
```

This returns a research plan. Supported actions are `business_model`, `launch`
and `contract_edit`. Markets are `CN`, `EU`, `US` and `US-CA`. The latter adds
the US federal layer. Never treat a governing-law clause as the list of markets.
Investigate further states, Member States or unsupported markets separately.
Booleans distinguish live features from verified absences. An omitted or null
feature remains unknown. The plan is an internal checklist, not a list of
questions to send to the business. For a narrow contract edit give a `focus`
list containing only the relevant features, `sales`, or `wording` alone. The
last option does not trigger a product review. Other narrow legal edits use
the ordinary focused review, not an invented feature.

Separate each product restriction from a promise to a counterparty:
- Trace actual authority to supply the product, not just the customer's end use.
- Compare any required controls with the deployed service. Who can enable a
  setting? Which account, region and configuration are covered?
- Identify any public-facing duty that remains with the provider, any duty
  of the operator and any restriction that must be passed to the next party.
- For each gap identify whether the remedy is a product control, a filing,
  evidence, a contract change or a business decision. A new clause alone
  cannot fix a missing operational control or statutory prerequisite.
- Keep contractual recourse, regulatory sanctions and civil remedies separate.

### Starting points for research

Follow the current official text for the date at issue. These are discovery
links and research questions, not an exhaustive or automatically updated rule
database. Record the precise provision, effective version, exception, applicability
reason and the source of each fact before resolving a question.

| Scope | First issues to verify |
| --- | --- |
| Mainland China | [Interim Measures](https://www.cac.gov.cn/2023-07/13/c_1690898327029107.htm), arts. 2, 17 and 22. Determine the public served and each API supplier's role. Check the exact prerequisites for a filing. For generated media check [labeling rules](https://www.cac.gov.cn/2025-03/14/c_1743654684782215.htm), arts. 2, 4–6, and [deep synthesis rules](https://www.cac.gov.cn/2022-12/11/c_1672221949354811.htm), arts. 17 and 23. Inspect what is generated, downloaded and redistributed. |
| EU | [GDPR](https://eur-lex.europa.eu/eli/reg/2016/679), arts. 3, 4 and 28. Classify each processing purpose separately and check international transfers. [AI Act](https://eur-lex.europa.eu/eli/reg/2024/1689), arts. 2 and 50. Distinguish the system provider, deployer, individual interface and output type. Check [Commission guidance](https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=OJ:C_202606005), paras. 5, 61, 64 and 87, as non-binding interpretation. Do not extend treatment of intermediate geometries to generated images by default. |
| US federal | For a service accessible to children, check [FTC guidance](https://www.ftc.gov/business-guidance/resources/complying-coppa-frequently-asked-questions) and the operative COPPA rule. Who collects what, is the service directed to children and what knowledge is established? Separately check consumer-facing representations. |
| California | Check [Civil Code §1798.140](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CIV&sectionNum=1798.140.) for covered businesses, service provider purposes, actual practices and written restrictions. Separately examine applicable consumer rules and current regulations. |

### Evidence before an affirmative opinion

For a full review, the host supplies a JSON record with `project`, `version`,
`product` (the exact object used for planning), `required_sources`, `sources`
and `facts` as in [the evidence guide](review-gate.md). Use an empty facts list
to obtain the requirement IDs and computed scope. If required scope is unknown,
the report lists unresolved items first. Keep the analysis conditional instead
of guessing facts. Add local branches via `additional` as needed. Independent
controls, exceptions or alternatives should have distinct factual bases.

```sh
python3 scripts/product_review.py --record release.json
python3 scripts/product_review.py --record release.json --proposal opinion.json
```

Use the computed scope in each reviewed fact and the proposal. Use
`decision: "focused"` in the proposal. Example IDs are `law.EU.personal_data`
and `terms.personal_data`. One cannot replace the other. The question is
whether the conditions for the proposed action are met, not merely whether
someone ran a search. Each finding needs a pinpoint, independent support and
an explanation. Use `excluded` only for supported non-applicability. Use
`unmet` for an established gap. Mark a deliberate restriction of the review
in the opinion. Repeat for a different project, release or feature set. The
computed scope also changes with the researched questions. A plan alone,
uncovered jurisdiction or unresolved applicability cannot support a full
affirmative result. The host must separately ensure that the cited legal
sources and operational proof actually address each condition. The program
does not discover unlisted markets, read legislation or verify legal reasoning.

## Minimal changes and independent review

Use this for edits to existing contracts. A separate reader should first
consider whether the existing agreement or an incorporated annex already
does the work. Preserve the other side's markup and negotiated business
terms. For every proposed change, try restoration, a single qualification,
a phrase, and only then a sentence or longer amendment. Do not shorten a
clause at the cost of losing a limitation or adding a new obligation.

1. Keep a read-only original. Record the host's authorized objectives with
   a SHA-256 digest of its bytes. Identify the original paragraph by ordinal
   in the main document including table cells, starting at p1. Use exact
   text for locked words, phrases, defined terms and figures. All other
   paragraphs remain locked by default. Set the scope only for edits
   actually required. Remove optional suggestions before freezing it.
2. Draft a tracked copy. Compare text as if pre-existing changes were accepted
   for reading, without accepting any changes in the actual document. Preserve
   the authors and original revision elements. Prepare a separate clean copy
   if requested. A clean-only delivery can use an internal tracked copy.
3. A separate reviewer diagnoses legal necessity, including the trigger,
   duty, actor, deadline, amount, exception, remedy and links to other terms.
   For changed words like “may”, “only”, “prior”, “material” or “unless”,
   test the opposite fact pattern. Recheck every repeated occurrence and
   any exception that may now attach to a different obligation. Never pass
   a change merely because it uses fewer words.
4. Compare the actual deliverables against the frozen authority and that
   review. Pass only in-scope, independently justified changes. A whole
   paragraph marked as replaced may fail even when the clean text is correct.

Example mandate for a fictional notice period. Replace placeholders with the
actual local values. Never publish live records or redline reports.

```json
{
  "original_sha256": "<file digest>",
  "drafter": "writer-A",
  "scope": {
    "p2": {"goal": "Extend the notice period from 12 to 18 days.", "preserve": ["written"]}
  }
}
```

```sh
python3 scripts/redline_review.py --original source.docx --revised draft.docx --clean final.docx --mandate mandate.json
python3 scripts/redline_review.py --original source.docx --revised draft.docx --clean final.docx --mandate mandate.json --assessment independent.json
```

The first call intentionally returns review required. The reviewer receives the
same input files and the returned `bundle` digest. An assessment might be:

```json
{
  "reviewer": "reviewer-B",
  "bundle": "<bundle digest>",
  "decisions": {
    "p2": {
      "outcome": "accept",
      "patches": [{"find": "12", "replace": "18"}],
      "why": "The notice is still written and uses the negotiated period.",
      "if_restored": "The notice would expire six days too early.",
      "narrower": "Only the period changes."
    }
  }
}
```

Each patch must uniquely locate the original text. Include only enough
unchanged context to disambiguate or insert. Overlapping patches are invalid.
Use `restore`, `narrow` or `hold` with a reason and a list of suggested patches
(possibly empty) to return an issue. No program automatically rewrites the
contract. Changed inputs need reassessment. Exit 1 means review and exit 2
invalid input. Exit 0 in audit mode confirms only the checks performed.

### Limits of automated comparison

- The comparison covers ordinary inline Word text and main-body tables.
  The counts are Unicode characters. English words and numbers are kept
  together in diff suggestions. Chinese comparisons use individual characters
  and explicit protected phrases. Term matching and diff sizes are heuristics.
  Exact reviewed replacements and semantic review remain necessary.
- Nested edits, paragraph or row changes, moves, field codes, drawings and
  other unsupported structures can prevent trustworthy attribution. The
  advisory view may compare visible text in original paragraph order if counts
  match. The projection ignores empty paragraphs when comparing a clean copy.
  Never treat that view as evidence that old revisions survived or as approval.
- Check numbering, formatting, comments, headers, footers, hyperlinks, text
  boxes and other parts separately. This tool cannot verify an actor's
  identity or the sufficiency of a reason. Names and digests do not establish
  isolation. The host must enforce permissions and keep the identities,
  inputs and final decision independent of the drafter.
