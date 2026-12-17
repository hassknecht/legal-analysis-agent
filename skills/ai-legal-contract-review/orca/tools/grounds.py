"""Build a claim from reviewed predicates. No prose or client IDs enter Lean."""
from datetime import date

from tools.decision import label, need, token, TRUTH

REL = ('claimant', 'respondent', 'remedy', 'law', 'scope', 'version', 'act')
CONTEXT = (*REL, 'date')
ELEMENT = ('id', 'phase', 'kind', 'proposition')
STAGES = ('basis', 'arose', 'survives', 'enforceable')
ASSESSMENTS = (*TRUTH, 'conflict')


def fields(row, keys):
    need(isinstance(row, dict) and set(row) == set(keys),
         'expected fields: ' + ', '.join(keys))


def labels(row, keys):
    need(all(label(row[k]) for k in keys), 'missing text: ' + ', '.join(keys))


def ordinal(s):
    need(isinstance(s, str), 'use YYYY-MM-DD')
    day = date.fromisoformat(s)
    need(day.isoformat() == s, 'use YYYY-MM-DD')
    return day.toordinal()


def seq(items):
    return '[' + ','.join(items) + ']'


def truth_all(values):
    if not values:
        return 'unknown'
    return 'no' if 'no' in values else ('unknown' if 'unknown' in values else 'yes')


def checked(row):
    need(type(row['verified']) is bool, 'verified must be a boolean')
    labels(row, ('reason',))
    return row['verified']


def evaluate(data):
    """Return the final claim and its proof obligations, including coverage.

    The examined alternatives alone can support a positive claim. A negative
    claim also requires a verified inventory matching those alternatives.
    """
    fields(data, (*CONTEXT, 'reviewer', 'candidates', 'evidence', 'coverage'))
    labels(data, (*CONTEXT, 'reviewer'))
    need(data['claimant'] != data['respondent'], 'same party on both sides')
    day = ordinal(data['date'])
    ev = data['evidence']
    fields(ev, ('subject', 'rules', 'findings'))
    need(ev['subject'] == {k: data[k] for k in CONTEXT}, 'different evidence context')
    rules = ev['rules']
    need(isinstance(rules, dict) and isinstance(ev['findings'], list), 'invalid evidence')
    need(isinstance(data['candidates'], list) and data['candidates'], 'empty candidates')

    # Assign a fresh ordinal to each distinct value. The scope equality test
    # below is repeated in the generated certificate over those ordinals.
    ids = {}
    def intern(value):
        return str(ids.setdefault(value, len(ids) + 1))

    def relation(row):
        return '⟨' + ','.join(intern(row[k]) for k in REL) + '⟩'

    target = relation(data)
    reviewed = relation(ev['subject'])
    lines, blockers, paths, outcomes, formulas = [], [], [], [], []
    records, details = {}, {}

    # Consume every disposition for each predicate, including opposing findings.
    for f in ev['findings']:
        fields(f, (*ELEMENT, 'basis_id', 'source', 'reason', 'polarity', 'verified'))
        labels(f, ('source', 'proposition', 'reason'))
        need(f['polarity'] in ('yes', 'no'), 'invalid evidence polarity')
        need(f['phase'] in STAGES and f['kind'] in ('required', 'defeater'), 'bad evidence type')
        key = token(f['basis_id']), token(f['id'])
        records.setdefault(key, []).append(f)

    def assertion(expr, value):
        need(value in TRUTH, 'invalid result')
        lines.append(f'example : {expr} = .{value} := by decide')

    for candidate in data['candidates']:
        fields(candidate, ('basis_id', 'basis_source', 'elements'))
        key = token(candidate['basis_id'])
        labels(candidate, ('basis_source',))
        need(key not in details, 'duplicate candidate')
        need(isinstance(candidate['elements'], list), 'expected elements')
        need(key in rules, 'missing rule record')
        rule = rules[key]
        fields(rule, (*REL, 'from', 'until', 'basis_source', 'reason', 'verified', 'elements'))
        labels(rule, (*REL, 'basis_source'))
        need(rule['basis_source'] == candidate['basis_source'], 'wrong legal source')
        lo = ordinal(rule['from'])
        hi = ordinal(rule['until']) if rule['until'] is not None else date.max.toordinal()
        need(lo <= hi, 'inverted legal window')
        signed = checked(rule)
        in_scope = all(data[k] == rule[k] for k in REL) and lo <= day <= hi
        app = ('yes' if in_scope else 'no') if signed else 'unknown'
        app_expr = (f'(Grounds.applicable {target} {relation(rule)} '
                    f'{str(signed).lower()} {day} {lo} {hi})')
        assertion(app_expr, app)
        stage = {k: [] for k in STAGES}
        expr = {k: [] for k in STAGES}
        stage['basis'].append(app)
        expr['basis'].append(app_expr)
        row = {}
        details[key] = {'applicable': app, 'elements': row}
        summary = [f'applicability={app}']
        for element in candidate['elements']:
            fields(element, (*ELEMENT, 'application'))
            name = token(element['id'])
            part = element['phase']
            kind = element['kind']
            labels(element, ('proposition',))
            need(name not in row, 'duplicate element')
            need(part in STAGES and kind in ('required', 'defeater'), 'bad element type')
            declared = element['application']
            need(declared in ASSESSMENTS, 'application must be a structured polarity')
            signs, refs = set(), []
            for f in records.pop((key, name), []):
                need(all(f[k] == element[k] for k in ELEMENT), 'predicate or phase changed')
                if checked(f):
                    signs.add(f['polarity'])
                    refs.append(f['source'])
            pos, neg = 'yes' in signs, 'no' in signs
            actual = 'conflict' if pos and neg else 'yes' if pos else 'no' if neg else 'unknown'
            defeat = kind == 'defeater'
            value = 'unknown'
            if actual != declared:
                blockers.append(f'{key}.{name}: application={declared}, evidence={actual}')
            elif actual in ('yes', 'no'):
                value = 'yes' if pos != defeat else 'no'
            raw_expr = (f'(Grounds.scopeEvidence {target} {reviewed} '
                        f'{str(pos).lower()} {str(neg).lower()})')
            cond_expr = f'(Grounds.condition {raw_expr} .{declared} {str(defeat).lower()})'
            assertion(cond_expr, value)
            stage[part].append(value)
            expr[part].append(cond_expr)
            row[name] = dict(observed=actual, status=value, sources=refs)
            summary.append(f'{part}.{name}({kind})={actual}')
        manifest = rule['elements']
        need(isinstance(manifest, list) and sorted(token(i) for i in manifest) == sorted(row),
             'required fact omitted, duplicated or added')
        phases = {k: truth_all(v) for k, v in stage.items()}
        for k in STAGES:
            assertion('Grounds.phase ' + seq(expr[k]), phases[k])
        result = truth_all(phases.values())
        paths.append(dict(basis_id=key, basis_source=candidate['basis_source'],
                          application=' / '.join(summary), **phases))
        formula = '(Grounds.ground ' + ' '.join(seq(expr[k]) for k in STAGES) + ')'
        assertion(formula, result)
        formulas.append(formula)
        outcomes.append(result)
        details[key]['result'] = result
    need(not records, 'unassigned evidence')
    need(set(rules) == set(details), 'rule manifest differs from candidates')

    coverage = data['coverage']
    fields(coverage, ('candidates', 'verified', 'reviewer', 'locator', 'reason'))
    labels(coverage, ('reviewer', 'locator'))
    need(coverage['reviewer'] == data['reviewer'], 'coverage owner mismatch')
    attested = checked(coverage)
    required = coverage['candidates']
    need(isinstance(required, list), 'invalid coverage list')
    expected = sorted(token(i) for i in required)
    need(len(set(expected)) == len(expected), 'duplicate coverage item')
    examined = sorted(details)
    complete = attested and expected == examined
    examined_result = 'yes' if 'yes' in outcomes else 'unknown' if 'unknown' in outcomes else 'no'
    final = examined_result
    if examined_result == 'no' and not complete:
        final = 'unknown'
        blockers.append('incomplete candidate coverage')
    elif examined_result == 'unknown':
        blockers.append('indeterminate claim')
    keys = {k: str(i) for i, k in enumerate(sorted(set(expected) | set(examined)), 1)}
    manifest = (f'(Grounds.covered {seq(keys[k] for k in expected)} '
                f'{seq(keys[k] for k in examined)} {str(attested).lower()})')
    lines.append(f'example : {manifest} = {str(complete).lower()} := by decide')
    assertion(f'Grounds.conclude (Grounds.alternatives {seq(formulas)}) {manifest}', final)
    return dict(result=final, blockers=blockers, paths=paths, issues=details,
                coverage=complete, examined_result=examined_result), lines
