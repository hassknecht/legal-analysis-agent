"""Read-only company facts, positions and bounded suggestions for a successor case."""
import argparse
from datetime import date
import json
from pathlib import Path

from tools import decision as d, workflow

AXES = ('entity', 'product', 'region', 'direction')
CONTEXT = set(AXES) | {'exceptions', 'as_of', 'valid_until'}
ROW = set(AXES) | {'id', 'kind', 'topic', 'value', 'exceptions', 'case', 'approved',
                   'approved_by', 'approved_on', 'effective_from', 'valid_until',
                   'source', 'supersedes'}
KINDS = {'fact': 'facts', 'position': 'positions'}


def _date(value):
    day = date.fromisoformat(value)
    d.need(day.isoformat() == value, 'use YYYY-MM-DD')
    return day


def _labels(values):
    return all(d.label(x) and x == x.strip() and x not in ('*', '全部')
               and x.casefold() != 'all' for x in values)


def _exceptions(values):
    d.need(isinstance(values, list) and _labels(values) and len(set(values)) == len(values),
           'explicit list of distinct exceptions required')
    return sorted(values)


def _context(c, scope):
    p = scope['precedent']
    d.need(c.name == scope['case'] and isinstance(p, dict) and
           CONTEXT <= set(p) <= CONTEXT | {'library'}, 'precedent scope')
    d.need(_labels(p[k] for k in AXES), 'specific product, entity, region and direction required')
    d.need(_date(p['as_of']) <= _date(p['valid_until']), 'invalid review period')
    return dict(p, exceptions=_exceptions(p['exceptions']))


def _external(path, root):
    path = Path(path)
    d.need(path.is_absolute() and '..' not in path.parts and
           not any(x.is_symlink() for x in (path, *path.parents)) and
           not path.resolve().is_relative_to(root.resolve()) and
           path.is_file() and path.stat().st_nlink == 1,
           'regular private file outside the kit required')
    return path


def _check_source(row, library, root):
    s = row['source']
    d.need(isinstance(s, dict) and set(s) == {'file', 'locator', 'sha256'} and
           _labels([s['file'], s['locator']]) and Path(s['file']).name == s['file'],
           'source must name a file and precise locator')
    f = _external(library.parent / s['file'], root)
    d.need(f != library and d.sha(f.read_bytes()) == s['sha256'], 'source hash mismatch')


def _active(catalog, p):
    """A replacement continues to retire its predecessor after its own expiry."""
    d.need(type(catalog.get('version')) is int and catalog['version'] == 1 and
           isinstance(catalog['records'], list), 'catalog version or records')
    rows, seen = {}, set()
    for r in catalog['records']:
        # A concession in a single matter is never a company rule.
        if r.get('approved') is not True or 'case' not in r or r['case'] is not None:
            continue
        key = d.token(r['id'])
        d.need(key not in seen, 'duplicate approved identifier')
        seen.add(key)
        if any(r.get(k) != p[k] for k in AXES) or _exceptions(r['exceptions']) != p['exceptions']:
            continue
        d.need(set(r) == ROW and r['kind'] in KINDS and
               _labels([r['topic'], r['value'], r['approved_by']]), 'invalid approved record')
        approved, start, end = (_date(r[k]) for k in ('approved_on','effective_from','valid_until'))
        d.need(max(approved, start) <= end and isinstance(r['supersedes'], list),
               'invalid approval window or supersession')
        if max(approved, start) <= date.today():
            rows[key] = r
    retired = set()
    for key, r in rows.items():
        for other in r['supersedes']:
            old = rows.get(d.token(other))
            d.need(old and old['kind'] == r['kind'] and old['topic'] == r['topic'] and
                   old['effective_from'] < r['effective_from'] and old['approved_on'] <= r['approved_on'],
                   'replacement must identify an earlier record of the same scope and topic')
            retired.add(other)
    for key in sorted(set(rows) - retired):
        yield rows[key]


def _match(p, root):
    result = dict(as_of=p['as_of'], facts=[], positions=[], conflicts=[])
    if 'library' not in p:
        return result
    path = _external(p['library'], root)
    groups = {}
    for r in _active(d.read(path), p):
        bucket = groups.setdefault((r['kind'], r['topic']), {})
        bucket.setdefault(r['value'], []).append(r)
    for (kind, topic), values in sorted(groups.items()):
        rows = [r for entries in values.values() for r in entries]
        error = None
        active = [r for r in rows if date.today() <= _date(r['valid_until'])]
        if not active:
            error = 'expired'
        elif any(max(r['approved_on'], r['effective_from']) > p['as_of'] for r in active):
            error = 'changed_since_review_date'
        elif len({r['value'] for r in active}) > 1:
            error = 'inconsistent'
        else:
            for r in active:
                _check_source(r, path, root)
        if error:
            result['conflicts'].append(dict(kind=kind, topic=topic, reason=error,
                                            ids=sorted(r['id'] for r in rows)))
            continue
        refs = [{k:r[k] for k in ('id','source','approved_by','approved_on','effective_from',
                                   'valid_until','supersedes')} for r in active]
        result[KINDS[kind]].append(dict(topic=topic, value=active[0]['value'], references=refs))
    return result


def _materials(c, name):
    folder = c / name
    d.need(folder.is_dir() and not folder.is_symlink(), 'invalid case folder')
    files = {}
    for f in sorted(folder.rglob('*')):
        d.need(not f.is_symlink(), 'linked material')
        if f.is_file() and f.name != '.DS_Store':
            files[str(f.relative_to(folder))] = d.sha(f.read_bytes())
    return files


def _scope(scope):
    # The lineage and the matter ID change by construction. All other instructions count.
    return {k:v for k,v in scope.items() if k not in ('case','prior','previous')}


def _prior(c, scope, root, matched):
    # Reuse the canonical docket hashes. Do not recursively import a predecessor's advice.
    import legal
    parent = scope['previous']
    old = c.parent / d.token(parent['case'])
    d.need(root.resolve() == legal.ROOT and c.parent == root / 'matters' and old != c and
           not any(x.is_symlink() for x in (old, c, c.parent, old/'control', old/'reports',
                                              old/'host', old/'out')), 'invalid predecessor')
    before = d.read(old/'scope.json')
    d.need(before['case'] == old.name and _scope(before) == _scope(scope),
           'scope or dates changed')
    d.need(not (c/'brief.md').is_symlink() and not (old/'brief.md').is_symlink() and
           (old/'brief.md').read_bytes() == (c/'brief.md').read_bytes() and
           _materials(old,'inputs') == _materials(c,'inputs'), 'instructions or originals changed')
    scan = d.read(old/'control/scan.json')
    d.need({k:v for k,v in scan['precedent'].items() if k != 'carry'} == matched,
           'company facts or positions changed')
    s = d.read(old/'control/state.json')
    union = d.read(old/'control/union.json')
    d.need(s['snapshot'] == parent['snapshot'] == legal.snapshot(old) and
           s['joined'] == parent['issues'] == legal.hashed([old/'control/union.json']) and
           union == scope['prior'] and union, 'predecessor or issues changed')
    audit = d.read(old/'control/audit.json')
    host = d.read(old/'host/evidence.json')
    resolution = d.read(old/'resolution.json')
    cert = audit['certificate']
    d.need(cert['status'] == 'verified' and type(cert['assertions']) is int and
           cert['assertions'] >= len(union) and len(cert['sha256']) == 64 and
           all(ch in '0123456789abcdef' for ch in cert['sha256']), 'missing certificate record')
    d.need(s['snapshot'] == audit['snapshot'] == host['snapshot'] == resolution['snapshot'] and
           scan['level'] == s['level'] == audit['level'] and
           audit['register'] == s['pinned'] == legal.hashed([old/'host/evidence.json']) and
           audit['resolution_sha256'] == legal.hashed([old/'resolution.json']) and
           audit['blockers'] == [] and audit['legal_approval'] is False and
           audit['status'] in ('CHECKED_POSITIVE','CHECKED_NEGATIVE') and
           audit['status'] == 'CHECKED_' + resolution['conclusion'].upper(),
           'no matching checked disposition')
    for role in ('primary','reviewer'):
        f = old/'reports'/(role + '.json')
        report = d.read(f)
        d.need(legal.hashed([f]) == s['sealed'][role]['hash'] and
               report['reader'] == s['sealed'][role]['reader'] and report['role'] == role and
               report['snapshot'] == s['snapshot'], 'sealed reading changed')
    d.need(workflow.identity(s['sealed']['primary']['reader']) !=
           workflow.identity(s['sealed']['reviewer']['reader']), 'duplicate readers')
    d.need(audit['trust'] == s['trust'] == workflow.trust(old,s,before,root) and
           all(host[k] is True for k in ('full_text_checked','scope_checked','decisions_checked')) and
           host['unreviewed_sources'] == [], 'independent evidence missing')
    for ref,row in host['records'].items():
        d.need(row['issue'] in union and row['fact'] in d.FLAGS and
               d.matching_ref(ref,host['records'],row['fact'],row['issue']), 'unverified record')
    if before['protected']:
        d.need(s['delivery'] == legal.delivery(old), 'protected decision changed')
    if before['route'] == 'edit':
        d.need(host['minimality_checked'] is True and s['candidate'] == legal.hashed([old/'draft']) and
               _materials(old,'draft') == _materials(c,'draft'), 'candidate requires fresh review')
    if before['word']:
        d.need(s['attachment'] == legal.hashed([old/'host/assessment.json']), 'Word assessment changed')
    if scan.get('product'):
        # Successor product proposals are assessed after freeze. Never infer equivalence here.
        raise ValueError('product proposal needs fresh review')
    evaluated,_ = d.evaluate(list(union), resolution['issues'], host['records'])
    d.need(not evaluated['blockers'] and evaluated['issues'] == audit['issues'],
           'issue evidence incomplete')
    items = {}
    for key,row in resolution['issues'].items():
        # Do not expose previous proof objects as valid evidence for this snapshot.
        sources = sorted({host['records'][ref]['locator'] for ref in row['proof'].values()})
        items[key] = dict(previous_state=row['state'], previous_reason=row['reason'], sources=sources)
    return dict(status='suggested', reason='confirm each issue independently', items=items,
                dependency=legal.hashed([old/'control/audit.json', old/'control/state.json']),
                confirmation_required=True)


def _carry(c, scope, root, matched):
    if not scope.get('previous'):
        return dict(status='none', reason='no predecessor', items={})
    if matched['conflicts']:
        return dict(status='recheck', reason='company records require review', items={})
    try:
        return _prior(c, scope, root, matched)
    except (KeyError, AttributeError, TypeError, OSError):
        return dict(status='recheck', reason='predecessor unavailable or incomplete', items={})
    except ValueError as exc:
        return dict(status='recheck', reason=str(exc), items={})


def freeze(c, scope, root):
    """Return data for control/scan.json. No writes to evidence, opinions or the company file."""
    if 'precedent' not in scope:
        return {}
    p = _context(c, scope)
    if not _date(p['as_of']) <= date.today() <= _date(p['valid_until']):
        if 'library' in p:
            _external(p['library'],root)
        matched = dict(as_of=p['as_of'], facts=[], positions=[],
                       conflicts=[dict(reason='case outside review period')])
    else:
        matched = _match(p, root)
    return dict(matched, carry=_carry(c, scope, root, matched))


def carry(c, scope, root):
    """Advisory only. Without an explicit review period no conclusion can be carried."""
    return freeze(c,scope,root).get('carry', dict(status='none', reason='no scope', items={}))


def feedback(c, scope, kind, topic, value, locator, reason):
    """Produce a case-bound proposal only. No grant or approval operation exists."""
    d.need(kind in KINDS and _labels([topic,value,locator,reason]), 'incomplete feedback')
    p = _context(c,scope)
    return dict(status='proposal', case=c.name, approved=False, kind=kind, topic=topic, value=value,
                locator=locator, reason=reason, context={k:p[k] for k in sorted(CONTEXT)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('preview').add_argument('case', type=d.token)
    proposal = sub.add_parser('feedback')
    proposal.add_argument('case', type=d.token)
    proposal.add_argument('kind', choices=KINDS)
    for k in ('topic','value','locator','reason'):
        proposal.add_argument(k)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    c = root/'matters'/args.case
    d.need(not c.parent.is_symlink() and not c.is_symlink(), 'linked matter')
    scope = d.read(c/'scope.json')
    out = (freeze(c,scope,root) if args.command == 'preview' else
           feedback(c,scope,args.kind,args.topic,args.value,args.locator,args.reason))
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError, AttributeError) as exc:
        raise SystemExit(str(exc))
