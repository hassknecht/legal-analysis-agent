"""Read-only second pass for word-level contract amendments. Python 3.10+.

Run once with --mandate to prepare review, and again with --assessment.
Without an independently controlled mandate and assessment there is no pass.
No code in this program edits a file, grants authority or authenticates a user.
"""
import argparse
from collections import Counter
from difflib import SequenceMatcher
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

if __package__:
    from .docx_review import inspect_docx, _body, _Issue, _W
    from .review_gate import fields, label, require, read_json
else:
    from docx_review import inspect_docx, _body, _Issue, _W
    from review_gate import fields, label, require, read_json

# Latin words and numbers stay intact. Han characters are comparison units,
# not a linguistic segmentation of Chinese. The reviewer picks legal terms.
_UNITS = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*|[0-9]+|.", re.DOTALL)
_WATCH = {
    "condition": r"仅限|仅|除非|除外|但|在.{0,8}范围内|未经|事先|严格|受托处理|一律|合理|书面|重大|直接|实际|不利影响|等|"
                 r"\b(?:unless|except|only|material|reasonable|prior|written|direct|actual|all|any)\b",
    "duty": r"不得|无需|不再|应当|必须|有权|可以|承诺|保证|不|\b(?:may|must|shall|should|not|never|no)\b",
    "money_or_time": r"\d+(?:[.,]\d+)*%?|工作日|自然日|小时|\b(?:days?|hours?|months?|USD|EUR)\b",
    "remedy": r"解除|暂停|赔偿|赔付|退款|责任|\b(?:suspend|terminate|damages|refund|liability)\b",
}
_MAX = 4096


def _digest(path):
    h = sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def _fingerprint(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False).encode("utf-8")).hexdigest()


def _projection(path):
    """Advisory visible-text projection only. Never clear an unsupported file."""
    def visible(node):
        if node.tag in (_W + "del", _W + "moveFrom"):
            return ""
        if node.tag == _W + "t":
            return node.text or ""
        if node.tag in (_W + "tab", _W + "br", _W + "cr"):
            return "\t" if node.tag == _W + "tab" else "\n"
        return "".join(visible(child) for child in node)
    return [visible(p) for p in _body(path).iter(_W + "p")]


def _advisory(original, revised, clean):
    a, b = _projection(original), _projection(revised)
    rows = []
    # No ordinal inference if body paragraph counts differ.
    if len(a) == len(b):
        rows = [dict(id=f"p{i}", before=x, after=y, removed=None, inserted=None)
                for i, (x, y) in enumerate(zip(a, b), 1) if x != y]
    data = dict(original_count=len(a), revised_count=len(b), comparable=len(a) == len(b))
    if clean is not None:
        c = _projection(clean)
        data["clean_count"] = len(c)
        data["nonempty_text_equal"] = ([p for p in b if p.strip()] == [p for p in c if p.strip()])
    return rows, data


def _signals(left, right):
    alerts = {}
    for key, regex in _WATCH.items():
        a, b = (Counter(x.casefold() for x in re.findall(regex, s, re.I)) for s in (left, right))
        if a != b:
            alerts[key] = dict(removed=list((a-b).elements()), added=list((b-a).elements()))
    return alerts


def word_diff(left, right):
    """Suggest narrower marked spans, without guessing the intended legal result."""
    if max(len(left), len(right)) > _MAX:
        return None
    a, b = _UNITS.findall(left), _UNITS.findall(right)
    changes = []
    last_op = None
    gap = None
    for op, i, j, k, n in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            gap = "".join(a[i:j])
            continue
        before, after = "".join(a[i:j]), "".join(b[k:n])
        # A single substitution of consecutive words may mark their inner space.
        if op == last_op == "replace" and gap == " ":
            changes[-1]["old"] += gap + before
            changes[-1]["new"] += gap + after
        else:
            changes.append(dict(old=before, new=after))
        last_op, gap = op, None
    return changes


def _approved_text(original, patches):
    """Independent reviewer spells out minimal replacements against the source."""
    require(isinstance(patches, list) and patches, "No reviewed replacement")
    spans = []
    for change in patches:
        fields(change, ("find", "replace"))
        key, value = change["find"], change["replace"]
        require(isinstance(key, str) and key and isinstance(value, str)
                and key != value, "Invalid replacement")
        pos = original.find(key)
        require(pos >= 0 and original.find(key, pos + 1) == -1, "Anchor absent or ambiguous")
        spans.append((pos, pos + len(key), value))
    out, end = [], 0
    for start, stop, replacement in sorted(spans):
        require(start >= end, "Overlapping replacements")
        out.extend([original[end:start], replacement])
        end = stop
    return "".join(out) + original[end:]


def _scope(mandate, source_hash):
    fields(mandate, ("original_sha256", "drafter", "scope"))
    require(mandate["original_sha256"] == source_hash and label(mandate["drafter"]),
            "Wrong original or missing drafter")
    scope = mandate["scope"]
    require(isinstance(scope, dict), "Expected paragraph instructions")
    for key, entry in scope.items():
        fields(entry, ("goal", "preserve"))
        require(re.fullmatch(r"p[1-9][0-9]*", key) and label(entry["goal"])
                and isinstance(entry["preserve"], list) and all(map(label, entry["preserve"])),
                "Bad paragraph instructions")
    return scope


def _assess(assessment, fingerprint, drafter):
    fields(assessment, ("reviewer", "bundle", "decisions"))
    require(assessment["bundle"] == fingerprint, "Assessment belongs to another version")
    require(label(assessment["reviewer"]) and drafter.casefold() != assessment["reviewer"].casefold(),
            "Separate reviewer required")
    decisions = assessment["decisions"]
    require(isinstance(decisions, dict), "Expected independent decisions")
    for entry in decisions.values():
        fields(entry, ("outcome", "why", "patches"), ("if_restored", "narrower"))
        if entry["outcome"] == "accept":
            require(label(entry.get("if_restored")) and label(entry.get("narrower")),
                    "Explain why restoring the original and making a narrower change do not work")
        require(entry["outcome"] in ("accept", "narrow", "restore", "hold") and label(entry["why"])
                and isinstance(entry["patches"], list), "Incomplete decision")
    return decisions


def _count(term, text):
    # An approved number or Latin word cannot survive merely as a substring.
    latin = r"[A-Za-z0-9_]"
    start = "(?<![A-Za-z0-9_])" if re.match(latin, term[0]) else ""
    end = "(?![A-Za-z0-9_])" if re.match(latin, term[-1]) else ""
    if term[0].isdigit():
        start += r"(?<![0-9][.,])"
    if term[-1].isdigit():
        end += r"(?![.,][0-9])"
    return len(re.findall(start + re.escape(term) + end, text))


def compare_rows(rows, scope, decisions):
    flags, summaries = [], []
    seen = set()

    def flag(code, pid):
        flags.append(dict(code=code, id=pid))

    for row in rows:
        pid, old, new = row["id"], row["before"], row["after"]
        require(pid not in seen, "Duplicate paragraph ID")
        seen.add(pid)
        diff = word_diff(old, new)
        summary = dict(id=pid, removed=row["removed"], inserted=row["inserted"])
        summaries.append(summary)
        if diff is None:
            flag("long_paragraph_review", pid)
            continue
        cut = sum(len(s["old"]) for s in diff)
        add = sum(len(s["new"]) for s in diff)
        summary.update(local_removed=cut, local_inserted=add,
                       changes=diff, watch=_signals(old, new))
        if old == new:
            flag("no_effect", pid)
        if row["removed"] is not None and (row["removed"] > cut or row["inserted"] > add):
            flag("excess_markup", pid)
        if scope is None:
            continue
        if pid not in scope:
            flag("outside_scope", pid)
            continue
        for term in scope[pid]["preserve"]:
            if not _count(term, old) or _count(term, old) != _count(term, new):
                flag("protected_text", pid)
                break
        decision = decisions.get(pid)
        if not decision:
            flag("review_missing", pid)
        elif decision["outcome"] != "accept":
            flag(decision["outcome"], pid)
        elif _approved_text(old, decision["patches"]) != new:
            flag("unapproved_text", pid)

    if scope is not None:
        for pid in sorted(scope.keys() - seen):
            flag("requested_edit_missing", pid)
        for pid in sorted(decisions.keys() - seen):
            flag("unmatched_assessment", pid)
    return summaries, flags


def audit(original, revised, clean=None, mandate=None, assessment=None):
    hashes = {"original": _digest(original), "revised": _digest(revised),
              "clean": _digest(clean) if clean is not None else None}
    scope = _scope(mandate, hashes["original"]) if mandate is not None else None
    bundle = _fingerprint(dict(files=hashes, mandate=mandate))
    decisions = {}
    if assessment is not None:
        require(mandate is not None, "Assessment without mandate")
        decisions = _assess(assessment, bundle, mandate["drafter"])
    report = inspect_docx(original, revised, clean)
    flags, rows = report["flags"], report["paragraphs"]
    result = dict(files=hashes, bundle=bundle, mode="inline")
    # A fallback can surface potential problems even when author-specific
    # attribution is impossible. The strict error always remains blocking.
    if flags and any(x["code"] in ("unsupported_docx", "ambiguous_revision",
                                  "old_revision_changed", "structure_mismatch") for x in flags):
        result["mode"] = "advisory"
        rows = []
        try:
            rows, result["projection"] = _advisory(original, revised, clean)
        except _Issue:
            flags.append({"code": "projection_unavailable"})
    if mandate is None:
        flags.append({"code": "mandate_missing"})
    if assessment is None:
        flags.append({"code": "assessment_missing"})
    summary, more = compare_rows(rows, scope, decisions)
    flags.extend(more)
    for tag, path in (("original", original), ("revised", revised), ("clean", clean)):
        if path is not None and _digest(path) != hashes[tag]:
            flags.append({"code": "input_changed", "id": tag})
    result.update(result="review" if flags else "checks_met", flags=flags, paragraphs=summary)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "revised", "clean", "mandate", "assessment"):
        parser.add_argument("--" + name, type=Path, required=name in ("original", "revised"))
    args = parser.parse_args()
    try:
        def read(path):
            return read_json(path.read_bytes()) if path is not None else None
        result = audit(args.original, args.revised, args.clean, read(args.mandate), read(args.assessment))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(result["result"] == "review")
    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(json.dumps(dict(result="invalid", reason=str(exc))))
        return 2


if __name__ == "__main__":
    sys.exit(main())
