"""Single-paragraph literal withdrawal checks against independently pinned terms."""
from tools.decision import label, need, sha


def _occurrences(text, phrase):
    i = text.find(phrase)
    while i >= 0:
        yield i, i + len(phrase)
        i = text.find(phrase, i + 1)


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


def _apply(source, patches, omit=None):
    out, cursor = [], 0
    for start, end, value, i in patches:
        if i != omit:
            out.extend((source[cursor:start], value))
            cursor = end
    return ''.join(out) + source[cursor:]


def _inside(start, end, ranges):
    return start == end or any(a <= start and end <= b for a, b in ranges)


def _bounded(source, text, patches, criteria):
    # A single broad replacement must not swallow unrelated words between
    # separate authorized targets. Newly inserted language is bounded too.
    def locations(name, s):
        return [pos for literal in criteria[name] for pos in _occurrences(s, literal)]
    old = locations('forbidden', source)
    new = locations('required', text)
    for group in criteria.get('equivalents', []):
        for literal in group:
            new.extend(_occurrences(text, literal))
    locks = locations('preserve', source)
    delta = 0
    for start, end, value, _ in patches:
        if any(a < end and start < b for a, b in locks):
            return False
        if not _inside(start, end, old):
            return False
        if not _inside(start + delta, start + delta + len(value), new):
            return False
        delta += len(value) - (end - start)
    return True


def evaluate(data):
    need(isinstance(data, dict) and label(data.get('reviewer')), 'independent reviewer')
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
    need(data['forbidden'] or data['required'] or data['preserve'] or groups, 'empty instructions')
    need(all(w in source for w in data['preserve']), 'missing protected source term')
    need(not set(data['forbidden']).intersection(data['required'] + data['preserve']),
         'contradictory instructions')

    def targets(text):
        return (all(w in text for w in data['required']) and
                all(any(w in text for w in group) for group in groups) and
                all(w not in text for w in data['forbidden']))

    def preserved(text):
        return all(source.count(w) == text.count(w) for w in data['preserve'])

    def safe(text):
        return targets(text) and preserved(text)

    def cost(patches):
        return sum(end - start + len(value) for start, end, value, _ in patches)

    patches = _patches(source, data.get('edits'))
    after = _apply(source, patches)
    exact = candidate == after
    in_scope = _bounded(source, after, patches, data)
    flags = {'candidate_mismatch': exact, 'targets_not_met': targets(candidate),
             'protected_terms_changed': preserved(candidate), 'out_of_scope': in_scope}
    blockers = [name for name, ok in flags.items() if not ok]
    withdrawal = []
    for i in range(len(patches)):
        restored = _apply(source, patches, omit=i)
        withdrawal.append(safe(restored))
        if withdrawal[-1]:
            blockers.append('unnecessary edit ' + str(i))

    # Include the unmodified source even if an agent forgot to propose it.
    options = data.get('alternatives', [])
    need(isinstance(options, list), 'alternatives array')
    costs = []
    for n, edits in enumerate([[]] + options):
        other = _patches(source, edits)
        text = _apply(source, other)
        valid = safe(text) and _bounded(source, text, other, data)
        costs.append((cost(other), valid))
        if valid and cost(other) < cost(patches):
            blockers.append('keep original' if n == 0 else 'cheaper alternative ' + str(n-1))

    def b(x):
        return 'true' if x else 'false'
    outcomes = '[' + ','.join(map(b, withdrawal)) + ']'
    alternatives = '[' + ','.join(f'({n},{b(ok)})' for n, ok in costs) + ']'
    values = ','.join(map(b, flags.values()))
    plan = f'⟨{values},{cost(patches)},{len(patches)},{outcomes},{alternatives}⟩'
    lines = [f'example : LocalEdit.passes {plan} = {b(not blockers)} := by decide']
    return dict(status='review' if blockers else 'localPass', blockers=blockers,
                source_sha256=sha(source.encode()), candidate_sha256=sha(candidate.encode()),
                changed_characters=cost(patches), withdrawal_safe=withdrawal,
                alternatives=costs, checks=dict(exact=exact, targets=targets(candidate),
                preserved=preserved(candidate), in_scope=in_scope)), lines
