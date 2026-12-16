"""Independent evidence checks for scoped legal reviews. Standard library, Python 3.10+.

The host, not the proposer, selects the action, parties, record and version.
Run the host in a separate trust domain. A CLI flag alone does not create one.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

if __package__:
    from .text_checks import review_text
else:
    from text_checks import review_text

# (issue, actor role, counterparty role, can be excluded with evidence).
# These are minimum internal review questions, not substantive law.
AUTH = ("authorization", "customer", "provider", False)
FLOW = ("flow_down", "provider", "customer", True)
ACCEPT = ("undertaking", "supplier", "provider", True)
SUPPLY = ("supply", "operator", "customer", False)
PROFILES = {
    "framework": [("signature_scope", "seller", "customer", False),
                  ("order_effect", "seller", "customer", False)],
    "activation": [SUPPLY, ("sale", "seller", "customer", False),
                   ("receipt", "customer", "seller", False),
                   ("settlement", "seller", "operator", True),
                   ("customer_use", "customer", "user", True),
                   ("delegation_review", "operator", "supplier", True)],
    "authorization": [AUTH],
    "appointment": [AUTH, FLOW, ACCEPT],
    "operation": [AUTH, FLOW, ACCEPT, ("performance", "supplier", "provider", False),
                  ("proof", "supplier", "provider", True)],
    "disclosure": [("confidentiality", "provider", "supplier", False),
                   ("processing_authority", "customer", "provider", True)],
    "claim": [("basis", "claimant", "respondent", False),
              ("arose", "claimant", "respondent", False),
              ("survives", "claimant", "respondent", False),
              ("enforceable", "claimant", "respondent", False)],
    "focused": [],
}
CONTEXT = ("project", "version", "scope")
CLAIM_CONTEXT = ("law", "remedy", "basis_id")


def context(record):
    return CONTEXT + (CLAIM_CONTEXT if isinstance(record, dict) and record.get("decision") == "claim" else ())


FINDINGS = {"met":"satisfied", "unmet":"gap", "excluded":"inapplicable"}
STATES = {*FINDINGS.values(), "unknown", "conflict"}
TEXT_CHECKS = {"contacts", "negation"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def label(value):
    return isinstance(value, str) and bool(value.strip()) and value.strip() == value


def fields(obj, required, optional=()):
    require(isinstance(obj, dict) and set(required) <= obj.keys()
            and obj.keys() <= set(required) | set(optional), "Missing or unexpected keys")


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def read_json(data):
    return json.loads(data, object_pairs_hook=unique_object)


def plan(record):
    """Derive mandatory directed relationships before inspecting any model proposal."""
    fields(record, (*context(record), "decision", "parties", "required_sources", "sources", "facts"),
           ("additional", "text"))
    require(all(label(record[k]) for k in context(record)), "Empty record context")
    decision = record["decision"]
    require(label(decision) and decision in PROFILES, "Unsupported decision")
    roles = record["parties"]
    require(isinstance(roles, dict) and all(label(k) and label(v) for k, v in roles.items()),
            "Expected a role to party mapping")
    more = record.get("additional", [])
    require(isinstance(more, list), "Additional requirements must be a list")
    checks = {}
    for entry in PROFILES[decision] + more:
        require(isinstance(entry, (list, tuple)) and len(entry) == 4, "Invalid requirement")
        issue, left, right, optional = entry
        require(all(map(label, (issue, left, right))) and issue not in checks
                and type(optional) is bool, "Bad or duplicated issue")
        require(left in roles and right in roles, "Missing party for " + issue)
        checks[issue] = (roles[left], roles[right], optional)
    require(checks, "An empty review cannot pass")
    if decision == "claim":
        require(roles["claimant"] != roles["respondent"], "Identify two distinct parties")
    return checks


def index_sources(record):
    """Only explicitly designated versions of independently accepted sources count."""
    refs = record["required_sources"]
    require(isinstance(refs, dict) and refs and all(label(k) and label(v) for k,v in refs.items()),
            "Identify required sources and versions")
    sources = record["sources"]
    require(isinstance(sources, dict), "Expected a source registry")
    usable = set()
    for name, doc in sources.items():
        fields(doc, ("version","status","basis"))
        require(label(name) and label(doc["version"]) and label(doc["basis"])
                and doc["status"] in ("current","draft","superseded","unverified"), "Invalid source")
        if doc["status"] == "current" and refs.get(name) == doc["version"]:
            usable.add(name)
    return usable, [name for name in refs if name not in usable]


def resolve_facts(record, checks, usable):
    facts = record["facts"]
    require(isinstance(facts, list), "Expected reviewed facts")
    results = {issue: [] for issue in checks}
    ignored = []
    for index, f in enumerate(facts):
        fields(f, (*context(record),"issue","actor","recipient","finding","source","source_version",
                   "locator","reason","verified"))
        require(type(f["verified"]) is bool and all(label(v) for k,v in f.items() if k != "verified")
                and f["finding"] in FINDINGS, "Invalid fact at index " + str(index))
        key = f["issue"]
        if (not f["verified"] or f["source"] not in usable
                or f["source_version"] != record["required_sources"][f["source"]]
                or any(f[k] != record[k] for k in context(record))
                or key not in checks or checks[key][:2] != (f["actor"], f["recipient"])):
            ignored.append(index)
            continue
        results[key].append(index)
    rows = []
    for issue, (actor, recipient, may_exclude) in checks.items():
        indices = results[issue]
        values = {FINDINGS[facts[i]["finding"]] for i in indices}
        status = "unknown" if not values else next(iter(values)) if len(values)==1 else "conflict"
        clear = status == "satisfied" or (may_exclude and status == "inapplicable")
        rows.append(dict(issue=issue, actor=actor, recipient=recipient, status=status,
                         clear=clear, evidence=indices))
    if record["decision"] in ("appointment", "operation"):
        by_issue = {r["issue"]: r for r in rows}
        if (by_issue["flow_down"]["status"] == "satisfied"
                and by_issue["undertaking"]["status"] == "inapplicable"):
            by_issue["undertaking"]["clear"] = False
    return rows, ignored


def preflight(record):
    """A plan may establish reasons to withhold an opinion, never a positive result."""
    checks = plan(record)
    usable, missing = index_sources(record)
    rows, ignored = resolve_facts(record, checks, usable)
    return {"result": "plan", "requirements": checks, "missing_sources": missing,
            "unresolved": {row["issue"]: row["status"] for row in rows if not row["clear"]},
            "ignored": ignored}


def evaluate(record, proposal):
    """A proposer can raise concerns but cannot promote a fact or change required checks."""
    checks = plan(record)
    usable, missing = index_sources(record)
    rows, ignored = resolve_facts(record, checks, usable)
    fields(proposal, (*context(record),"decision","claims","hold"), ("draft",))
    require(all(proposal[k] == record[k] for k in (*context(record),"decision")), "Wrong case or decision")
    claims = proposal["claims"]
    require(isinstance(claims, dict) and all(label(k) and label(v) and v in STATES
            for k,v in claims.items()) and type(proposal["hold"]) is bool, "Invalid proposal")
    issues = [{"code":"missing_source", "source":s} for s in missing]
    for row in rows:
        k = row["issue"]
        if not row["clear"]:
            code = "exclusion_not_allowed" if row["status"] == "inapplicable" else row["status"]
            issues.append({"code":code, "issue":k})
        if k not in claims:
            issues.append({"code":"omitted", "issue":k})
        elif claims[k] != row["status"]:
            issues.append({"code":"disagreement", "issue":k})
    issues.extend({"code":"outside_scope","issue":k} for k in claims if k not in checks)
    if proposal["hold"]:
        issues.append({"code":"review_requested"})
    if "text" in record:
        spec = record["text"]
        fields(spec, ("source","excerpt","checks"))
        require(label(spec["source"]) and spec["source"] in record["required_sources"]
                and label(spec["excerpt"]) and label(proposal.get("draft")), "Missing text comparison")
        names = spec["checks"]
        require(isinstance(names,list) and names and all(label(x) and x in TEXT_CHECKS for x in names),
                "Invalid text checks")
        issues.extend(review_text(spec["excerpt"], proposal["draft"], names))
    else:
        require("draft" not in proposal, "Text comparison was not configured")
    return {"decision":record["decision"], "result":"review" if issues else "checks_met",
            "first":issues[0] if issues else None, "flags":issues, "checks":rows, "ignored":ignored}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record", type=Path, required=True)
    p.add_argument("--proposal", type=Path)
    p.add_argument("--plan", action="store_true", help="Show host-selected checks before drafting")
    p.add_argument("--sha256", help="Expected record digest supplied independently by the host")
    a = p.parse_args()
    try:
        require(a.plan != bool(a.proposal), "Choose --plan or --proposal")
        raw = a.record.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if a.sha256 is not None:
            require(digest == a.sha256, "Record digest mismatch")
        r = read_json(raw)
        if a.plan:
            out = preflight(r)
        else:
            out = evaluate(r, read_json(a.proposal.read_bytes()))
        out["record_sha256"] = digest
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return int(out["result"] == "review")
    except (KeyError, ValueError, OSError, TypeError) as exc:
        print(json.dumps({"result":"invalid","reason":str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
