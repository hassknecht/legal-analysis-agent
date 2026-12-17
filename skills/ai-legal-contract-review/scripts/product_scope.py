"""Plan product research only. No findings, permission to launch or authority to edit.

Run with --record FILE. Each record describes one configuration in the named
markets. Split records where actors or features differ. Features take true,
false or null. Omission also means unknown. A contract edit needs an explicit
focus list (feature names, sales, or wording alone).
"""
import argparse
import json
from pathlib import Path
import sys

if __package__:
    from .review_gate import fields, label, read_json, require
else:
    from review_gate import fields, label, read_json, require


LINKS = {
    "CN": "Which operations, users, offerings or data flows connect each actor to mainland China?",
    "EU": "Which establishments, targeting, monitoring or use connect each actor to the EU? "
          "Which national rules need separate research?",
    "US": "Which US presence, customers or conduct engage federal rules? "
          "Which states need separate research beyond this federal review?",
    "US-CA": "Which California activities or residents warrant separate state research?",
}
ROLES = ("provider", "customer", "distributor", "seller", "operator", "user", "consumer",
         "data_recipient")

# Ask about the precise output and role before looking up any applicable rule.
LOCAL_QUESTIONS = {
    ("CN", "generated_content"):
        "Which parties offer generation to the public in mainland China, including via an API? "
        "What outputs are delivered or exported and what marking rules, if any, apply?",
    ("CN", "supply"):
        "Can this provider supply this buyer directly? Separate access from onward public use, "
        "licensing, any applicable filing and intercompany settlement. Who pays whom and why?",
    ("CN", "sharing"):
        "Who publishes or distributes generated content and how do notices, labels and reports work?",
    ("CN", "cross_border_access"):
        "Which data moves or can be accessed across borders, which parties send or receive it, "
        "and which transfer routes or exceptions require confirmation?",
    ("EU", "personal_data"):
        "For accounts, inputs, generation and reuse separately, is anyone identifiable, "
        "who determines purposes and means, and which instructions or authorizations apply?",
    ("EU", "minors"):
        "What rules apply to this service and age group in the relevant Member State, "
        "and is consent the basis actually relied on?",
    ("EU", "payments"):
        "Is the buyer acting as a consumer and what information, withdrawal or refund "
        "rules or exceptions apply to this form of digital supply?",
    ("EU", "sharing"):
        "Who hosts and disseminates content to the public, and which classification, "
        "notice and complaint procedures apply to this functionality?",
    ("US", "minors"):
        "Is the service child-directed or is there actual knowledge of collection from "
        "children, including through integrations? What data are collected by whom?",
    ("US", "payments"):
        "Which offers, renewals, billing disclosures and cancellation flows reach consumers "
        "and what further state rules should be checked?",
    ("US-CA", "personal_data"):
        "Which residents, thresholds and exceptions matter? What are the actual processing and "
        "written purpose, sale, sharing, combination and onward-use limits for each role?",
    ("US-CA", "payments"):
        "Does the actual plan recur or renew and what California enrollment and cancellation "
        "rules must be checked for this buyer?",
    ("EU", "generated_content"):
        "Which steps involve intermediate geometry or meshes, pure rendering, AI-generated "
        "media or output sharing, and do labeling or other duties apply to each actor?",
}

# Each pair asks about public law and contract scope independently. The role
# identifies a candidate for investigation, never a determination of liability.
QUESTIONS = {
    "supply": (
        "Which licensing, export, sanctions or other restrictions, if any, apply to direct supply?",
        "Do upstream licenses cover the product, territories, permitted uses, training and redistribution?"),
    "distribution": (
        "Does the distributor introduce, resell or operate the service, and which duties follow?",
        "Where are the distributor's authority and limits on downstream promises recorded?"),
    "sales": (
        "Who makes the offer, and which sales disclosures or other duties apply to that party?",
        "Which party contracts with the buyer, and do the order and sales terms identify it consistently?"),
    "operation": (
        "Who actually controls delivery, and what duties remain with the operator or seller?",
        "What links seller and operator, who is liable for performance, and what recourse exists?"),
    "launch": (
        "Before this release, what approvals, notices or operating controls, if any, need proof?",
        "Which effective instruments cover this operator, release, territory and support arrangements?"),
    "personal_data": (
        "Who determines purposes and means, and what basis, notice, security or rights duties apply?",
        "Do the data terms reflect actual purposes, instructions, retention and incident handling?"),
    "cross_border_access": (
        "Which data can be accessed from where, by whom, and do transfer restrictions apply?",
        "Do location, remote access and onward transfer terms cover the actual data route?"),
    "downstream_access": (
        "Who enables onward access, for which users, and what duties attach to that conduct?",
        "Which grant permits onward access, and how are any use limits passed on and accepted?"),
    "generated_content": (
        "Who generates and delivers outputs, and do labeling, safety or rights requirements apply?",
        "Are input rights, training restrictions, output licensing and indemnities supported upstream?"),
    "payments": (
        "Who charges whom, and which price, renewal, cancellation or refund rules apply?",
        "Which terms authorize charges and refunds, separately from any seller-operator settlement?"),
    "sharing": (
        "Who hosts user content, who can see it, and do reporting or removal duties apply?",
        "Which licenses, sharing settings and complaint procedures do the user terms cover?"),
    "minors": (
        "Can minors use this service, and which age, consent or safety requirements apply?",
        "How do age terms and any guardian permissions match actual access controls?"),
}
FEATURES = ("personal_data", "cross_border_access", "downstream_access",
            "generated_content", "payments", "sharing", "minors")


def _scope(record):
    fields(record, ("action",), ("model", "territories", "roles", "features", "focus"))
    action = record["action"]
    require(action in ("business_model", "launch", "contract_edit"), "Unknown action")
    model = record.get("model")
    require(model in (None, "B2B", "B2C", "B2B2C"), "Unknown model")
    roles = record.get("roles", {})
    fields(roles, (), ROLES)
    require(all(v is None or label(v) for v in roles.values()), "Invalid role name")
    features = record.get("features", {})
    fields(features, (), FEATURES)
    require(all(v is None or type(v) is bool for v in features.values()),
            "Features take true, false or null")
    markets = record.get("territories")
    if markets is None:
        markets = []
    require(isinstance(markets, list) and all(map(label, markets)), "Invalid territories")
    focus = record.get("focus")
    if action == "contract_edit":
        require(isinstance(focus, list) and focus
                and all(k in (*FEATURES, "sales", "wording") for k in focus),
                "Identify the topics of the contract edit")
        require("wording" not in focus or focus == ["wording"], "Use wording alone")
    else:
        require("focus" not in record, "Only contract edits use focus")
    return action, model, roles, features, list(dict.fromkeys(markets)), focus


def plan_product(record: dict) -> dict:
    """Return scoped questions. A missing actor stays null even if a related role is known."""
    action, model, roles, features, markets, focus = _scope(record)
    layers = []
    unsupported = []
    for market in markets:
        if market == "US-CA" and "US" not in layers:
            layers.append("US")
        if market not in LINKS:
            unsupported.append(market)
        elif market not in layers:
            layers.append(market)
    legal, contract, gaps, notes = [], [], [], []
    result = dict(result="plan", action=action, model=model, territories=layers,
                  unsupported_territories=unsupported, coverage_notes=notes,
                  unknowns=gaps, legal_questions=legal, contract_questions=contract)
    if focus == ["wording"]:
        contract.append(dict(topic="wording", action="compare_text", role=None, actor=None,
                             recipient_role=None, recipient=None, territories=markets,
                             question="Does the requested wording preserve agreed meaning and references?"))
        return result

    if unsupported:
        notes.append("Which local sources need separate research for the unsupported markets?")
    if model is None:
        gaps.append("model")
    if not markets:
        gaps.append("territories")

    def party(role):
        if role and roles.get(role) is None and "roles." + role not in gaps:
            gaps.append("roles." + role)
        return roles.get(role)

    def ask(topic, act, role, recipient, enabled=True):
        context = dict(topic=topic, action=act, role=role, actor=party(role),
                       recipient_role=recipient, recipient=party(recipient))
        law, terms = QUESTIONS[topic]
        if enabled is True:
            legal.extend(dict(context, territory=t, question=LOCAL_QUESTIONS.get((t, topic), law))
                         for t in layers)
        elif enabled is False:
            terms = "Can this clause still impose a duty or fee despite the disabled feature?"
        else:
            terms = "What triggers this clause, and is the feature enabled for this transaction?"
        contract.append(dict(context, territories=markets, question=terms))

    buyer = {"B2B": "customer", "B2C": "consumer", "B2B2C": "consumer"}.get(model)
    client = "distributor" if model == "B2B2C" else buyer
    if focus is None:
        if model in ("B2B", "B2B2C"):
            ask("supply", "supply_service", "provider", client)
        if model == "B2B2C":
            ask("distribution", "distribute_service", "distributor", "consumer")
    if focus is None or "sales" in focus:
        ask("sales", "offer_service", "seller", buyer)
        if action == "launch":
            ask("launch", "release_service", "operator", buyer)
        else:
            ask("operation", "operate_service", "operator", buyer)

    # A business customer's users may be staff. Do not infer consumer status
    # or onward access from the presence of individual users alone.
    audience = "user" if model == "B2B" else buyer
    onward = {"B2B": "customer", "B2C": "consumer", "B2B2C": "distributor"}.get(model)
    routes = {
        "personal_data": ("process_data", "operator", audience),
        "cross_border_access": ("access_data_abroad", "operator", "data_recipient"),
        "downstream_access": ("grant_access", onward, "consumer" if model == "B2B2C" else "user"),
        "generated_content": ("generate_output", "provider", client),
        "payments": ("charge_buyer", "seller", buyer),
        "sharing": ("host_user_content", "operator", audience),
        "minors": ("allow_access", "operator", audience),
    }
    for topic in FEATURES:
        if focus is not None and topic not in focus:
            continue
        enabled = features.get(topic)
        if enabled is None:
            gaps.append("features." + topic)
        if enabled is True or focus is not None:
            # Even a disabled module can appear in a clause under review.
            # Check that clause without assuming a live regulatory trigger.
            ask(topic, *routes[topic], enabled=enabled)
    if legal:
        notes.append("What law governs each contract, separately from regulatory territorial links?")
        notes.extend(f"{area}: {LINKS[area]}" for area in layers)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = plan_product(read_json(args.record.read_bytes()))
    except (OSError, ValueError) as exc:
        print(json.dumps({"result": "invalid", "reason": str(exc)}))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
