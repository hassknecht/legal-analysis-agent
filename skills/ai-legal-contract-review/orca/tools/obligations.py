"""Review evidence for one flow of services. Never infer a payment from sales."""
from tools.decision import label, need

# This order matches Duty.Record. Roles are principals, not evidence providers.
DIRECTIONS = {
    'framework': ('provider', 'customer'),
    'supply': ('supplier', 'provider'),
    'contract': ('provider', 'customer'),
    'regulatory': ('provider', 'customer'),
    'downstream': ('customer', 'end_user'),
    'authorization': ('customer', 'provider'),
    'flow_down': ('provider', 'customer'),
    'undertaking': ('supplier', 'provider'),
    'performance': ('supplier', 'provider'),
    'payment': ('provider', 'supplier'),
    'payment_basis': ('provider', 'supplier'),
    'payment_regulatory': ('provider', 'supplier'),
}
ROLES = ('supplier', 'provider', 'customer', 'end_user')
SCOPE = ('project', 'version', 'scope')


def _b(v):
    return 'true' if v else 'false'


def evaluate(data):
    """Return decision-specific blockers and closed Lean check statements."""
    need(isinstance(data, dict), 'obligations object')
    for k in SCOPE + ROLES + ('reviewer',):
        need(label(data.get(k)) and data[k] == data[k].strip(), 'invalid ' + k)
    need(len({data[k] for k in ROLES}) == len(ROLES), 'ambiguous chain actors')
    decision = data.get('decision')
    need(decision in ('framework', 'activation', 'settlement'), 'decision')
    evidence = data.get('evidence')
    need(isinstance(evidence, list), 'evidence list')
    signals = {k: set() for k in DIRECTIONS}
    ignored, lines, index = [], [], {}

    def key(values):
        ids = [index.setdefault(v, len(index) + 1) for v in values]
        return '⟨' + ','.join(map(str, ids)) + '⟩'

    for n, row in enumerate(evidence):
        need(isinstance(row, dict) and type(row.get('verified')) is bool, 'verified boolean')
        kind = row.get('kind')
        need(isinstance(kind, str) and kind in DIRECTIONS, 'unknown evidence kind')
        need(row.get('value') in ('yes', 'no'), 'evidence polarity')
        for k in SCOPE + ('actor', 'recipient', 'source'):
            need(label(row.get(k)), 'missing evidence ' + k)
        want = tuple(data[k] for k in SCOPE + DIRECTIONS[kind]) + (kind,)
        got = tuple(row[k] for k in SCOPE + ('actor', 'recipient')) + (kind,)
        matches = row['verified'] and want == got
        lines.append(f'example : Duty.matchesKey {key(want)} {key(got)} '
                     f'{_b(row["verified"])} = {_b(matches)} := by decide')
        if matches:
            signals[kind].add(row['value'])
        else:
            ignored.append(n)
    states = {}
    for k, values in signals.items():
        states[k] = 'conflict' if len(values) > 1 else next(iter(values), 'unknown')
        lines.append(f'example : Duty.resolve {_b("yes" in values)} {_b("no" in values)} '
                     f'= .{states[k]} := by decide')

    needed, blockers = [], []
    if decision == 'framework':
        needed = ['framework']
    elif decision == 'activation':
        needed = ['framework', 'supply', 'contract', 'regulatory', 'downstream',
                  'authorization', 'flow_down', 'performance']
        if states['flow_down'] == 'yes':
            needed.append('undertaking')
    else:
        needed = ['payment']
        if states['payment'] == 'yes':
            needed.extend(['payment_basis', 'payment_regulatory'])

    for k in needed:
        if states[k] != 'yes' and not (k in ('payment', 'flow_down') and states[k] == 'no'):
            blockers.append(k + ': ' + states[k])
    status = ('notTriggered' if decision == 'settlement' and states['payment'] == 'no'
              else 'pending' if blockers else 'met')
    marks = ','.join('.' + states[k] for k in DIRECTIONS)
    lines.append(f'example : Duty.assess .{decision} ⟨{marks}⟩ = .{status} := by decide')
    return {'decision': decision, 'status': status, 'states': states,
            'needed': needed, 'ignored_indices': ignored, 'blockers': blockers}, lines
