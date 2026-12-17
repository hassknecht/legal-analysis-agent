"""Single-paragraph checks against independently specified terms and local structure."""
from itertools import combinations
import re

from tools.decision import label, need, sha


# These are lexical boundaries, not conversions. A complete value still has to
# match literally, including grouping, sign, denomination and unit.
_CURRENCY = (r'(?:人民币|新台币|港币|美元|美金|欧元|英镑|日元|港元|澳元|加元|韩元|'
             r'US\$|HK\$|CA\$|A\$|CN¥|[$¥￥€£₩₹]|USD|RMB|CNY|HKD|EUR|GBP|JPY|AUD|CAD|SGD)')
_DIGITS = r'[\d零〇一二两三四五六七八九十百千万亿兆壹贰叁肆伍陆柒捌玖拾佰仟萬億]'
_UNIT = (rf'(?:{_CURRENCY}|[%％‰‱]|个百分点|基点|元整|元|圆|角|分钟|分|个?(?:工作日|自然日)|'
         r'日|天|周|个月|月|季度|年|小时|秒|次|笔|份|件|倍|个|人|股|单|套|张|台|'
         r'(?:percent(?:age points?)?|bps|days?|weeks?|months?|years?|hours?|'
         r'calendar days?|business days?|dollars?|million|billion|thousand)(?![a-z]))')
_VALUE = re.compile(
    rf'(?:(?:{_CURRENCY}|[-−－+＋负]|百分之|千分之|万分之)\s*){{0,3}}'
    rf'(?:[.．]\d+|{_DIGITS}+(?:[.,，．点٫٬’\x27]{_DIGITS}+|[ \u00a0\u202f]\d{{3}}(?!\d))*)'
    rf'(?:[eE][-+]?\d+)?(?:\s+[百千万亿萬億]+)?(?:\s*{_UNIT})?(?:\s*{_CURRENCY})?'
    rf'(?:(?<=[元圆角])(?:\s*{_DIGITS}+角)?(?:\s*{_DIGITS}+分)?)?'
    rf'(?:\s*(?:[/／]|每|per\s+)\s*{_UNIT})*', re.I)
_NEGATIVE = re.compile(
    r'(?:(?:不|未|无|非|勿|莫|免|禁止|严禁|拒绝|禁止其)'
    r'(?:应当|应|须|需|需要|得|能|可|可以|享有|有权|权|负有|负|必|再|予|于|允许|同意|'
    r'承担|擅自|自行|直接|间接|另行|单独|继续|要求|义务|有|被){0,3}|'
    r'(?<![a-z])(?:not|no|never|without|cannot|[a-z]+n[\x27’]t|prohibited from|'
    r'not (?:be )?required to|no (?:obligation|duty|right|authority) to|'
    r'not entitled to|not permitted to|not allowed to))$', re.I)


def _negated(text, end):
    while end and text[end-1].isspace():
        end -= 1
    # Inspect only the immediate qualifier, avoiding a full scan of the
    # paragraph for every occurrence. All listed qualifiers fit in 48 chars.
    return _NEGATIVE.search(text, max(0, end-48), end)


def _occurrences(text, phrase):
    i = text.find(phrase)
    while i >= 0:
        yield i, i + len(phrase)
        i = text.find(phrase, i + 1)


class _Matches:
    """One index for presence, authorization and protection checks on this text."""

    def __init__(self, text):
        self.text = text
        self.in_value = {i for m in _VALUE.finditer(text) for i in range(m.start()+1, m.end())}
        self.cache = {}

    def whole(self, start, end):
        def word(c):
            return c.isascii() and (c.isalnum() or c == '_')
        s = self.text
        if start in self.in_value or end in self.in_value:
            return False
        if start and word(s[start-1]) and word(s[start]):
            return False
        if end < len(s) and word(s[end-1]) and word(s[end]):
            return False
        return not _negated(s, start)

    def hits(self, phrase):
        if phrase not in self.cache:
            self.cache[phrase] = [(a, b) for a, b in _occurrences(self.text, phrase)
                                  if self.whole(a, b)]
        return self.cache[phrase]

    def ranges(self, terms):
        return [p for t in terms for p in self.hits(t)]

    def protected(self, phrase):
        # Keep even overlapping occurrences. A surviving substring of a
        # different value or a negated phrase cannot discharge the lock.
        return tuple(self.whole(a, b) for a, b in _occurrences(self.text, phrase))


def _patch(source, edit):
    need(isinstance(edit, dict) and set(edit) <= {'old', 'new', 'start'}, 'edit fields')
    old, new = edit.get('old'), edit.get('new')
    need(isinstance(old, str) and isinstance(new, str) and old != new, 'no-op or invalid edit')
    start = edit.get('start')
    if 'start' not in edit:
        first = source.find(old)
        need(old and first >= 0 and source.find(old, first + 1) < 0, 'anchor missing or ambiguous')
        start = first
    need(type(start) is int and 0 <= start <= len(source) and source.startswith(old, start),
         'anchor mismatch')
    # Ignore unchanged context supplied solely for disambiguation.
    a = 0
    common = min(len(old), len(new))
    while a < common and old[a] == new[a]:
        a += 1
    b = 0
    while a + b < common and old[-b-1] == new[-b-1]:
        b += 1
    return start, start + len(old), start + a, start + len(old) - b, new[a:len(new)-b]


def _patches(source, edits):
    need(isinstance(edits, list), 'edits array')
    anchors = sorted((*_patch(source, e), i) for i, e in enumerate(edits))
    for left, right in zip(anchors, anchors[1:]):
        need(left[1] <= right[0] and left[0] != right[0], 'overlapping source anchors')
    edits = [a[2:] for a in anchors]
    for left, right in zip(edits, edits[1:]):
        need(left[1] <= right[0] and left[0] != right[0], 'overlapping edits')
    return edits


def _apply(source, patches):
    out, cursor = [], 0
    for start, end, value, _ in patches:
        out.extend((source[cursor:start], value))
        cursor = end
    return ''.join(out) + source[cursor:]


def _inside(start, end, ranges):
    return start == end or any(a <= start and end <= b for a, b in ranges)


def _structures(source, entries):
    """Check independent local instructions, never inferred from edits."""
    need(isinstance(entries, list), 'structure array')
    windows = []
    for item in entries:
        need(isinstance(item, dict) and set(item) == {'start', 'old', 'new', 'authority'}
             and all(label(item[k]) for k in ('old', 'new', 'authority')), 'structure fields')
        left, right, a, b, _ = _patch(source, {k: item[k] for k in ('start', 'old', 'new')})
        # Require unchanged context on each interior side. Paragraph edges
        # can serve as anchors, but a complete rewrite cannot anchor itself.
        need((left < a or left == 0) and (b < right or right == len(source))
             and (left < a or b < right), 'missing structure context')
        windows.append((left, right, item['new']))
    windows.sort()
    need(all(u[1] <= v[0] for u, v in zip(windows, windows[1:])), 'overlapping structure')
    return windows


def _structured(source, patches, windows):
    # Project from original offsets. A matching fragment elsewhere in the
    # revised paragraph is insufficient. Reject edits spanning a window edge.
    for left, right, expected in windows:
        local = []
        for a, b, value, i in patches:
            if left <= a and b <= right:
                local.append((a-left, b-left, value, i))
            elif a < right and left < b:
                return False
        if _apply(source[left:right], local) != expected:
            return False
    return True


_MARK = r'[，、；：。！？,;:.!?]'
_GLUE = re.compile(rf'[ \t]*(?:{_MARK}[ \t]*)?'
                   r'(?:(?:并且|并|且|及|以及|和|与|或者|或|and|or)[ \t]*)?'
                   rf'(?:{_MARK}[ \t]*)?', re.I)


def _covered(index, start, end, ranges, authorized):
    if _inside(start, end, ranges):
        return True
    if not authorized:
        return False

    def glue(a, b):
        if a == b:
            return True
        # Never treat a decimal or grouping mark as sentence punctuation.
        if not index.whole(a, b):
            return False
        return bool(_GLUE.fullmatch(index.text, a, b))

    # Extra material may only flank a single covered interval. Do not join
    # two unrelated grants or accept arbitrary words from a structural goal.
    return glue(start, end) or any(
        a < end and start < b and glue(start, max(start, a)) and glue(min(end, b), end)
        for a, b in ranges)


def _bounded(before, after, patches, criteria, windows):
    old = before.ranges(criteria['forbidden'])
    new = after.ranges(criteria['required'])
    for group in criteria.get('equivalents', []):
        new.extend(after.ranges(group))
    locks = [pos for w in criteria['preserve'] for pos in _occurrences(before.text, w)]
    delta = 0
    for start, end, value, _ in patches:
        if any(a < end and start < b for a, b in locks):
            return False
        authorized = any(a <= start and end <= b for a, b, _ in windows)
        # An empty range alone must not let a connector split a value, or
        # let its deletion merge two values into one.
        at = start + delta
        if start == end and start in before.in_value and not _inside(at, at + len(value), new):
            return False
        if not value:
            # Dropping one digit, unit or negator can change an obligation
            # without inserting anything. A target elsewhere is insufficient.
            merged = at in after.in_value
            if merged and not _inside(start, end, old):
                return False
            left = merged or start in before.in_value
            right = merged or end in before.in_value
            if _negated(before.text, end) and before.text[end:end+1].isalnum():
                right = True
            if (left or right) and not any(a <= at <= b and (not left or a < at)
                                           and (not right or at < b) for a, b in new):
                return False
        if not _covered(before, start, end, old, authorized):
            return False
        if not _covered(after, at, at + len(value), new, authorized):
            return False
        delta += len(value) - (end - start)
    return True


def _has_target(data):
    return any(data.get(k) for k in ('required', 'forbidden', 'equivalents', 'structure'))


def _cost(patches):
    return sum(end - start + len(value) for start, end, value, _ in patches)


def _assessment(data, *, allow_missing=False):
    need(isinstance(data, dict) and label(data.get('reviewer')), 'independent reviewer')
    need(set(data) <= {'reviewer', 'source', 'candidate', 'edits', 'required', 'forbidden',
                       'preserve', 'structure', 'alternatives', 'equivalents'}, 'minimal fields')
    source, candidate = data.get('source'), data.get('candidate')
    need(label(source) and label(candidate), 'nonempty source and proposed text')
    for name in ('required', 'forbidden', 'preserve'):
        words = data.get(name)
        need(isinstance(words, list) and all(label(w) for w in words)
             and len(set(words)) == len(words), 'invalid ' + name)
    groups = data.get('equivalents', [])
    need(isinstance(groups, list) and
         all(isinstance(group, list) and group and all(label(w) for w in group)
             and len(set(group)) == len(group) for group in groups), 'invalid equivalents')
    windows = _structures(source, data.get('structure', []))
    need(allow_missing or _has_target(data) or data['preserve'],
         'empty instructions')
    need(all(w in source for w in data['preserve']), 'missing protected source term')
    need(not set(data['forbidden']).intersection(data['required'] + data['preserve']),
         'contradictory instructions')

    before = _Matches(source)
    locks = {w: before.protected(w) for w in data['preserve']}

    def inspect(patches, expected=None):
        actual = _apply(source, patches)
        after = _Matches(actual)
        exact = expected is None or expected == actual
        target = after if exact else _Matches(expected)
        targets = (all(target.hits(w) for w in data['required']) and
                   all(any(target.hits(w) for w in group) for group in groups) and
                   all(not target.hits(w) for w in data['forbidden']))
        preserved = all(all(saved) and target.protected(w) == saved for w, saved in locks.items())
        structure = _structured(source, patches, windows)
        in_scope = _bounded(before, after, patches, data, windows if structure else [])
        return dict(candidate_mismatch=exact, targets_not_met=targets,
                    protected_terms_changed=preserved, out_of_scope=in_scope,
                    structure_not_met=structure)

    patches = _patches(source, data.get('edits'))
    cost = _cost(patches)
    flags = inspect(patches, candidate)
    blockers = [name for name, ok in flags.items() if not ok]
    withdrawal = []
    for i in range(len(patches)):
        restored = [p for p in patches if p[3] != i]
        withdrawal.append(all(inspect(restored).values()))
        if withdrawal[-1]:
            blockers.append('unnecessary edit ' + str(i))

    # Include the unmodified source even if an agent forgot to propose it.
    options = data.get('alternatives', [])
    need(isinstance(options, list), 'alternatives array')
    costs = []
    for n, edits in enumerate([[]] + options):
        other = _patches(source, edits)
        valid = all(inspect(other).values())
        costs.append((_cost(other), valid))
        if valid and _cost(other) < cost:
            blockers.append('keep original' if n == 0 else 'cheaper alternative ' + str(n-1))

    def b(x):
        return 'true' if x else 'false'
    outcomes = '[' + ','.join(map(b, withdrawal)) + ']'
    alternatives = '[' + ','.join(f'({n},{b(ok)})' for n, ok in costs) + ']'
    values = ','.join(map(b, flags.values()))
    plan = f'⟨{values},{cost},{len(patches)},{outcomes},{alternatives}⟩'
    lines = [f'example : LocalEdit.passes {plan} = {b(not blockers)} := by decide']
    return dict(status='review' if blockers else 'localPass', blockers=blockers,
                source_sha256=sha(source.encode()), candidate_sha256=sha(candidate.encode()),
                changed_characters=cost, withdrawal_safe=withdrawal,
                alternatives=costs, semantic_review_required=True, structure_count=len(windows),
                checks=dict(exact=flags['candidate_mismatch'], targets=flags['targets_not_met'],
                            preserved=flags['protected_terms_changed'], in_scope=flags['out_of_scope'],
                            structure=flags['structure_not_met'])), lines, inspect, patches


def evaluate(data):
    report, lines, _, _ = _assessment(data)
    return report, lines


def _skip(data):
    if not _has_target(data):
        return 'missing_target'
    if len(data['edits']) > 8:
        return 'too_many_edits'
    if len(data['source']) > 12000:
        return 'source_too_long'
    if len(data.get('alternatives', [])) > 12:
        return 'too_many_alternatives'
    return None


def _compare(data, baseline, lines, inspect, patches):
    # Use the original offsets and the very same checks as the submitted draft.
    # A single withdrawal from a subset has already been checked at the previous
    # size. Cache booleans only, not paragraph text or the full set of variants.
    source, edits = data['source'], data['edits']
    passed = {}
    best = None
    for size in range(len(edits) + 1):
        for keep in combinations(range(len(edits)), size):
            selected = [p for p in patches if p[3] in keep]
            if size == 0:
                passed[keep] = baseline['alternatives'][0][1]
            elif size == len(edits):
                passed[keep] = all(baseline['checks'].values())
            elif size == len(edits) - 1:
                missing = next(i for i in range(len(edits)) if i not in keep)
                passed[keep] = baseline['withdrawal_safe'][missing]
            else:
                passed[keep] = all(inspect(selected).values())
            if not passed[keep] or any(passed[keep[:i]+keep[i+1:]] for i in range(size)):
                continue
            cost = _cost(selected)
            if any(ok and other < cost for other, ok in baseline['alternatives']):
                continue
            item = (cost, size, keep)
            if best is None or item < best[0]:
                target = _apply(source, selected)
                if label(target):
                    best = item, target
    result = dict(considered=len(passed), semantic_review_required=True,
                  proposed_subset=None, legal_approval=False)
    if best is None:
        return dict(result, status='REVIEW', reason='no_valid_subset'), []
    (_, _, keep), target = best
    subset = [dict(edits[i]) for i in keep]
    removed = [i for i in range(len(edits)) if i not in keep]
    if removed:
        report, proofs = evaluate(dict(data, edits=subset, candidate=target))
    else:
        report, proofs = baseline, lines
    need(not report['blockers'], 'subset replay failed')
    result['proposed_subset'] = dict(kept_indices=list(keep), removed_indices=removed,
                                     edits=subset, candidate=target, report=report)
    return dict(result, status='ADVISORY_ONLY',
                reason='smaller_subset' if removed else 'no_smaller_subset'), proofs


def shortlist(data):
    """Compare only whole edits within one paragraph. Never invent text or write a draft."""
    need(isinstance(data, dict) and isinstance(data.get('edits'), list)
         and isinstance(data.get('source'), str) and isinstance(data.get('alternatives', []), list),
         'edit plan required')
    reason = _skip(data)
    need(reason != 'missing_target', 'independent target required')
    need(not reason, 'too many choices for local enumeration, split by independently reviewed purpose')
    baseline, lines, inspect, patches = _assessment(data)
    need(baseline['checks']['exact'], 'submitted candidate differs from actual edits')
    result, proofs = _compare(data, baseline, lines, inspect, patches)
    return dict(result, original=baseline), proofs


def audit(data):
    """Keep the submitted plan authoritative, even when a smaller plan passes."""
    report, lines, inspect, patches = _assessment(data, allow_missing=True)
    reason = _skip(data) if report['checks']['exact'] else 'candidate_mismatch'
    if reason:
        comparison = dict(status='REVIEW', reason=reason, considered=0,
                          proposed_subset=None, semantic_review_required=True, legal_approval=False)
    else:
        comparison, _ = _compare(data, report, lines, inspect, patches)
        reason = comparison['reason']
        if reason == 'no_smaller_subset':
            comparison['proposed_subset'] = None
        elif reason == 'smaller_subset':
            # Re-certify the *submitted* draft with the extra comparison. This
            # catches edits that can only be dropped together. Never substitute
            # the proof of the advisory subset for the original draft's proof.
            subset = comparison['proposed_subset']['edits']
            options = data.get('alternatives', [])
            if subset and subset not in options:
                report, lines = evaluate(dict(data, alternatives=options + [subset]))
                comparison['added_alternative_index'] = len(options)
    if reason != 'no_smaller_subset':
        report['status'] = 'review'
        report['blockers'].append('shortlist ' + reason)
    report['shortlist'] = comparison
    return report, lines
