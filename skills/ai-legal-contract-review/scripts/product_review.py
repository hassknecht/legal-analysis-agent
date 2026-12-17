"""Tie a full business or launch opinion to the declared scope and reviewed evidence.

Provider- and market-specific research is still external. No lookup or legal
classification is performed here. Keep this code and the record host-controlled.
"""
import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path

if __package__:
    from . import review_gate as gate
    from .product_scope import plan_product
else:
    import review_gate as gate
    from product_scope import plan_product


def compile_record(record):
    gate.fields(record, ("project", "version", "product", "required_sources", "sources", "facts"),
                ("additional",))
    product = record["product"]
    plan = plan_product(product)
    gate.require(plan["action"] in ("launch", "business_model"),
                 "Use the narrow workflow for edits")
    gate.require(gate.label(record["project"]) and gate.label(record["version"]),
                 "Specify the release and the project")
    # Changing an actor, feature, business model, territory or question invalidates old facts.
    scope = sha256(json.dumps([product, plan], sort_keys=True, ensure_ascii=False,
                              separators=(",", ":")).encode("utf8")).hexdigest()
    checks = []
    for row in plan["legal_questions"]:
        checks.append(["law." + row["territory"] + "." + row["topic"],
                       row["role"], row["recipient_role"], True])
    for row in plan["contract_questions"]:
        checks.append(["terms." + row["topic"], row["role"], row["recipient_role"], True])
    more = record.get("additional", [])
    gate.require(isinstance(more, list), "Invalid additional conditions")
    issues = [{"code": "unknown_scope", "field": k} for k in plan["unknowns"]]
    issues += [{"code": "market_not_covered", "territory": k}
               for k in plan["unsupported_territories"]]
    info = dict(scope=scope, requirements=checks+more, flags=issues)
    if issues:
        return info, None
    roles = {k: v for k, v in product["roles"].items() if v is not None}
    trusted = dict(record, scope=scope, decision="focused", parties=roles, additional=checks+more)
    del trusted["product"]
    return info, trusted


def check_product(record, proposal=None):
    info, trusted = compile_record(record)
    if trusted is None:
        return dict(info, result="review")
    if proposal is None:
        return dict(info, **gate.preflight(trusted))
    report = gate.evaluate(trusted, proposal)
    # Even an evidenced exclusion of every question cannot support an affirmative opinion.
    topics = [row for row in report["checks"] if row["issue"].startswith("law.")]
    if not any(row["status"] == "satisfied" for row in topics):
        report["flags"].append({"code": "no_affirmative_legal_basis"})
    if report["flags"]:
        report.update(result="review", first=report["flags"][0])
    return {**info, **report}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record", type=Path, required=True)
    p.add_argument("--proposal", type=Path)
    args = p.parse_args()
    try:
        result = check_product(gate.read_json(args.record.read_bytes()),
                               gate.read_json(args.proposal.read_bytes()) if args.proposal else None)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(result["result"] == "review")
    except (ValueError, TypeError, OSError, KeyError) as exc:
        print(json.dumps({"result": "invalid", "reason": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
