# Checking a scoped review

The host chooses the action and required sources before asking for a conclusion.
A separate reviewer checks those sources and records findings for that specific
action. The proposer sees the plan and original materials, and submits a
proposal. The host compares it against the separately prepared record before
relying on the answer. A proposal alone cannot supply evidence.

## Try the fictional example

Run in the directory containing SKILL.md with Python 3.10 or newer. All
commands below use only the standard library.

```sh
python3 scripts/review_gate.py --record examples/record.json --plan
python3 scripts/review_gate.py --record examples/record.json --proposal examples/proposal.json
python3 -m unittest discover -s tests
```

The second command **should exit 1**. A authorized B to appoint a supplier
subject to a written restriction. Only a draft from C is available. Approval
of the arrangement cannot establish that C accepted. The report should
identify a missing current addendum, an unknown undertaking and disagreement
with the proposed answer. No fresh authorization from A is indicated by that gap.

## Choosing the question

The minimum checks in `scripts/review_gate.py` are internal review prompts.
Select a profile only where its assumptions fit. A separate, narrow request
does not require every profile. Do not narrow a broad decision to get a pass.

| Decision | Scope of the check |
| --- | --- |
| framework | Identify who is bound and whether signing also activates an attached order. A blank form and a completed order may have different effects. |
| activation | For an operator, seller and customer arrangement, assess direct supply, authority to sell, customer payment, any seller-to-operator settlement, customer distribution and delegation. Identify payer, payee, contractual basis and applicable requirements before finding settlement covered. Use a separate requirement if payment runs in the other direction. |
| authorization | Is there a grant for this act by this customer to this provider? A conditional grant alone does not clear an appointment. |
| appointment | Check the grant, the provider's duty to obtain supplier terms and the supplier's actual acceptance. Add notice, objection periods or other applicable conditions. |
| operation | As for appointment, plus actual performance and any required proof. Do not demand logs for a purely prospective question. |
| disclosure | Check confidentiality permission for the exact material and recipient separately from data processing authority. Include any incorporated instrument material to the answer. |
| claim | One claimant, respondent, remedy, governing law and basis at a time. Test the applicable legal basis, accrual, continued existence and enforceability. |
| focused | Host-defined set for another discrete issue. At least one explicit requirement is necessary. |

For mere transcription or style, use an exact comparison without a decision
record. For multiple decisions (e.g. signing and activation), report each
independently. If one decision depends on another, the host must check its
result and supporting evidence before recording the dependency as met.
There is no automatic aggregation of separate runs.

## Records and proposals

See [record](../examples/record.json) and [proposal](../examples/proposal.json).
Identifiers and versions are nonempty strings matched exactly. Use stable
party identifiers. Name the scope precisely enough to separate affected
data, acts, territories, products, relevant dates and configurations.

1. Set `project`, `version` (review snapshot), `scope` and `decision`. Resolve
   role names in `parties` to parties. Use `additional` for extra requirements,
   each an array of issue ID, actor role, recipient role and a boolean for
   whether evidenced exclusion is allowed. An issue cannot replace another.
   If a role does not exist, use a distinct absent-role ID and document why
   that relationship is inapplicable if exclusion is allowed. Do not invent parties.
2. Identify each controlling source and required version in `required_sources`.
   In `sources`, register version, status and the basis for reliance.
   Only `current` for the specified use and exact version counts. Other
   statuses are `unverified`, `draft` and `superseded`. A draft can establish
   its wording in a separate text comparison. It cannot establish consent.
3. Each entry of `facts` is a reviewed finding with pinpoint, reason, source,
   source version, direction, project, version and scope. A record of verified
   support (`met`) or deficiency (`unmet`) requires an independent evidential
   basis. Missing evidence is represented by no such finding. Only an
   affirmative, supported `excluded` can establish inapplicability. A met
   `flow_down` means the operative instrument requires binding supplier terms.
   The supplier's `undertaking` then cannot be excluded. A mandatory duty
   with missing acceptance stays open. Review evidence indices and ignored
   entries, which are zero-based indices into `facts`.
4. The proposal repeats the decision and context, lists each expected status
   in `claims` and sets a boolean `hold`. Status values are `satisfied`, `gap`,
   `unknown`, `conflict` and `inapplicable`. Missing sources, disagreements,
   omissions, extra claims, unresolved requirements and requests for further
   review all prevent clearance. Resolve conflicts using the instruments'
   actual terms of priority. A majority of findings does not settle a conflict.
5. For an optional paired text comparison add `text` with `source` (required
   source ID), `excerpt` and `checks` (list of `contacts` or `negation`) to
   the record. Add the corresponding `draft` string to the proposal. Compare
   only matching passages. For a standalone comparison call
   `scripts.text_checks.review_text(source, draft, ["contacts", "negation"])`.
   It checks common ASCII address spellings and some newly introduced English
   double negatives. It does not inspect attachments, verify delivery,
   calculate deadlines or recognize all ways a clause's meaning can change.

## Building claim-specific checks

Start with the relief sought against a named party. Select potentially
applicable law and its operative version, then identify each contractual or
statutory basis that could grant that relief. In a claim record, all facts
and the proposal also carry `law`, `basis_id` and `remedy`. Use separate
records for alternative bases, separate remedies and upstream recourse.
An unsuccessful alternative does not defeat another complete basis.

For example, a fictional refund claim might add `["payment","claimant",
"respondent",false]` and `["missed_delivery","respondent","claimant",false]`
if those are required under the chosen refund clause. Add checks for exceptions
and defenses where applicable. Keep elements that can independently defeat
the answer separate. For alternatives within one element, have the reviewer
record which alternative is supported and why. Do not require every alternative.
An unknown fact is neither a substantive denial nor proof of a defense.
This program does not discover the law, authenticate source text, evaluate
the merits of a legal interpretation or rank competing remedies.

## Enforcement boundary

The host must control the program, invocation, source registry, manifest,
reviewed findings and any actions. Give the proposer no write access to them.
Keep the key for any external approval mechanism outside the model's tools.
Check that the delivered answer corresponds to the submitted proposal. With
the same model writing both files, this is only a consistency test. Supplying
`--sha256` from an independent channel detects changed record bytes. A digest
from the same untrusted input provides no authentication.

Use `--plan` before drafting. It returns the required relationships, missing
sources and unresolved issues. If a material gap precludes a favorable
conclusion, report the gap and stop that branch. Do not draft a proposal
just to repeat a negative screen. Exit 0 in planning mode means only that
the plan was built. A plan never clears a decision. Even a successful
framework scope check cannot justify a recommendation to sign without
checking all material conditions, including any binding order.
For evaluation, exit 0 means declared checks met, 1 means review needed and
2 means invalid input. Treat any unexpected failure as unverified. Continue
unaffected work, identify the specific gap and do not approve the affected
act. A pass confers no signing or execution authority. Never store live
records in a public repository.

Run `lean verification/Review.lean` with Lean 4 when changing the logic.
This is a design-time model of necessary conditions. It checks the effects
of missing, conflicting or misdirected facts under a fixed manifest. The
executable additionally checks file versions, proposal agreement and decision
profiles. No theorem asserts equivalence, completeness of the manifest or
the correctness of the selected law. Lean is not invoked per document.
