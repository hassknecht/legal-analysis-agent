"""Opt-in comparisons of paired short excerpts. Never rewrite the submitted text."""
from collections import Counter
import re


# Common ASCII mailboxes only. Preserve literal hyphens across PDF line breaks.
# Avoid joining a preceding prose line with an address simply because it wraps.
_BREAK = r"[ \t]*\n[ \t]*"
_LOCAL = r"[a-z0-9_%+.\-']+"
_LABEL = r"[a-z0-9-]+"
_MAIL = re.compile(
    rf"(?<![a-z0-9_%+.\-'!#$&*/=?^~]){_LOCAL}(?:(?<=-){_BREAK}{_LOCAL})*"
    rf"(?:{_BREAK})?@(?:{_BREAK})?{_LABEL}(?:(?<=-){_BREAK}{_LABEL})*"
    rf"\.(?:{_BREAK})?(?:{_LABEL}\.)*[a-z]{{2,63}}(?![a-z0-9_-])",
    re.IGNORECASE | re.ASCII,
)


def _addresses(text: str) -> tuple[set[str], set[str]]:
    plain, uncertain = set(), set()
    for match in _MAIL.finditer(text):
        raw = match.group()
        local, host = re.sub(_BREAK, "", raw).split("@")
        if local.startswith(".") or local.endswith(".") or ".." in local:
            continue
        if any(label.startswith("-") or label.endswith("-") for label in host.split(".")):
            continue
        address = local + "@" + host.lower()
        # A check against an unbroken occurrence in the same excerpt can resolve
        # a possible discretionary hyphen. Never propose a silently altered spelling.
        (uncertain if re.search("-" + _BREAK, raw) else plain).add(address)
    return plain | uncertain, uncertain - plain


def _contacts(source: str, draft: str) -> list[dict]:
    expected, wrapped = _addresses(source)
    if not expected:
        return []
    observed, _ = _addresses(draft)
    missing, extra = expected - observed, observed - expected
    if missing or extra:
        return [{
            "code": "contact_mismatch" if extra else "contact_missing",
            "message": "Compare recipient spellings against the original, including line breaks.",
            "source_only": sorted(missing), "draft_only": sorted(extra),
            "check_wrap": bool(wrapped),
        }]
    if wrapped:
        return [{"code": "contact_ambiguous",
                 "message": "Check line-end hyphens against an unbroken original before relying on the address.",
                 "wrapped": sorted(wrapped)}]
    return []


# Short legal subjects only. Avoid matching a second obligation later in a sentence.
_NOUN = r"(?:(?:the|its|a)\s+)?[a-z][a-z'-]*"
_DOUBLE = re.compile(
    rf"\bneither\s+(?:of\s+(?:the\s+)?parties|{_NOUN}(?:\s+nor\s+{_NOUN})?)"
    r"\s+(?:is|are|was|were|shall|will|may|can|must|does|do)\s+not\b"
    r"(?!\s+(?:only|merely|just)\b)",
    re.IGNORECASE,
)


def _negation(source: str, draft: str) -> list[dict]:
    def norm(text):
        return " ".join(text.lower().split())

    existing = Counter(norm(m.group()) for m in _DOUBLE.finditer(source))
    for match in _DOUBLE.finditer(draft):
        phrase = norm(match.group())
        if existing[phrase]:
            existing[phrase] -= 1
        else:
            return [{"code": "double_negation",
                     "message": "Review a newly introduced possible double negative in context.",
                     "excerpt": match.group()}]
    return []


def review_text(source: str, draft: str, checks: list[str]) -> list[dict]:
    """Use only on matching excerpts. No alerts is not proof of correctness."""
    handlers = {"contacts": _contacts, "negation": _negation}
    findings = []
    for name in dict.fromkeys(checks):
        if name not in handlers:
            raise ValueError(f"Unsupported text check: {name}")
        findings.extend(handlers[name](source.replace("\r\n", "\n"), draft.replace("\r\n", "\n")))
    return findings
