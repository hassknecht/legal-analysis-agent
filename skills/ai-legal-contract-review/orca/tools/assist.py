"""Organize a joined docket and import individual attestations, without doing I/O."""
from copy import deepcopy
import json
import re

from tools import decision as d

_AUTHORITY = {'authorized', 'exactApproval'}
_COMMON = ('supported', 'reviewed')
_VERSION = re.compile(r'^(?:host|primary|reviewer|scan)_([0-9a-f]{12})_')
# Keep the actual document and exact location in the key. A bare document,
# page, row number, or list of soft alerts is not a single paragraph anchor.
_ANCHOR = re.compile(
    r'(?:[\s,，:#](?:[pL]\d+|(?:paragraph|para\.?|clause|article)\s+\d+(?:\.\d+)*)'
    r'|[§¶]\s*\d+(?:\.\d+)*|第\s*[一二三四五六七八九十百零〇\d.]+\s*[条款段行项])',
    re.I,
)


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                      allow_nan=False)


def _hash(value):
    return d.sha(_canonical(value).encode('utf-8'))


def _key(issue_id, row):
    source = row['source'].strip()
    match = _ANCHOR.search(source)
    if not match or match.end() != len(source) or not source[:match.start()].strip():
        return ('single', issue_id)
    if re.search(r'\.pdf[\s,，:#]+p\d+$', source, re.I):
        return ('single', issue_id)
    # Do not coalesce different risks, parties, directions, or source versions.
    # Unknown extensions, including party IDs, are also part of the match.
    version = _VERSION.match(issue_id)
    return ('same', version[1] if version else '', _canonical(dict(
        row, source=source, question=row['question'].strip().rstrip('?？').rstrip(),
        effect=row['effect'].strip())))


def _group(rows):
    groups = {}
    for issue_id, row in rows.items():
        d.need(d.label(issue_id) and isinstance(row, dict) and
               all(d.label(row.get(k)) for k in ('source', 'question', 'effect')),
               'invalid joined issue')
        key = _key(issue_id, row)
        if key not in groups:
            groups[key] = dict(id=f'g{len(groups)+1}', source=row['source'], ids=[], items=[])
        group = groups[key]
        group['ids'].append(issue_id)
        group['items'].append(dict(id=issue_id, source=row['source'], question=row['question'],
                                   effect=row['effect'], detail=deepcopy({
                                       k: v for k, v in row.items()
                                       if k not in {'source', 'question', 'effect'}})))
    return list(groups.values())


def prepare(rows, resolutions, host):
    """Return display groups and an editable, per-issue form for the current register."""
    d.need(isinstance(rows, dict) and isinstance(resolutions, dict) and isinstance(host, dict),
           'expected issue, resolution and host objects')
    snapshot = resolutions.get('snapshot')
    d.need(d.label(snapshot) and snapshot == host.get('snapshot'), 'wrong snapshot')
    issues = resolutions.get('issues')
    records = host.get('records')
    d.need(isinstance(issues, dict) and set(rows) == set(issues), 'issue coverage mismatch')
    d.need(isinstance(records, dict), 'missing host records')
    groups = _group(rows)
    entries = {}
    for key, row in rows.items():
        prior = issues[key]
        d.need(isinstance(prior, dict) and prior.get('state') in d.EXITS, 'invalid prior state')
        proof = prior.get('proof', {})
        d.need(isinstance(proof, dict) and set(proof) <= set(d.FLAGS), 'invalid prior proof')
        facts = {fact: dict(ref=ref) for fact, ref in proof.items()}
        for fact in _COMMON + d.EXITS[prior['state']]:
            if fact not in facts:
                facts[fact] = (dict(ref='') if fact in _AUTHORITY else
                               dict(locator=row['source'], reason='', verified=False))
        reason = prior.get('reason', '')
        d.need(isinstance(reason, str), 'invalid prior reason')
        entries[key] = dict(id=key, state=prior['state'], reason='' if reason == '待核' else reason,
                            facts=facts)
    binding = _hash([snapshot, rows, issues, records, host.get('owner') if records else None])
    return groups, dict(snapshot=snapshot, binding=binding, issues=entries)


def _explanation(value):
    return d.label(value) and value.strip() not in ('待核', '待确认', '待补充', '待定')


def _record(snapshot, key, fact, item, register, existing):
    d.need(isinstance(item, dict), 'one record per fact')
    if set(item) == {'ref'}:
        ref = d.token(item['ref'])
        d.need(d.matching_ref(ref, existing, fact, key), 'wrong or unverified independent reference')
        return ref
    d.need(fact not in _AUTHORITY, 'approval requires a separately registered reference')
    d.need(set(item) == {'locator', 'reason', 'verified'} and item['verified'] is True,
           'verify each fact separately')
    d.need(_explanation(item['locator']) and _explanation(item['reason']),
           'each verified fact needs a locator and reason')
    ref = 'ev_' + _hash([snapshot, key, fact])[:32]
    d.need(ref not in register, 'evidence ID collision')
    register[ref] = dict(issue=key, fact=fact, **item)
    return ref


def apply(rows, resolutions, host, checklist):
    """Return updated copies. A rejected change never writes to either input."""
    _, template = prepare(rows, resolutions, host)
    d.need(isinstance(checklist, dict) and set(checklist) == set(template) and
           all(checklist[k] == template[k] for k in ('snapshot', 'binding')), 'stale checklist')
    entries = checklist['issues']
    d.need(isinstance(entries, dict) and set(entries) == set(rows), 'checklist coverage mismatch')
    result, updated = deepcopy(resolutions), deepcopy(host)
    recorded = {(record['issue'], record['fact']) for record in host['records'].values()}
    for key, baseline in template['issues'].items():
        entry = entries[key]
        d.need(isinstance(entry, dict) and set(entry) == set(baseline) and entry['id'] == key,
               'wrong issue or unsupported fields')
        if _canonical(entry) == _canonical(baseline):
            continue
        d.need(_explanation(host.get('owner')), 'enter independent owner in host register first')
        d.need(not host.get('delivery', {}).get('checked'), 'delivery already attested')
        state, reason, facts = entry['state'], entry['reason'], entry['facts']
        d.need(isinstance(state, str) and state in d.EXITS, 'invalid disposition')
        d.need(baseline['state'] in ('unresolved', state), 'cannot replace prior disposition')
        d.need(not baseline['reason'] or reason == baseline['reason'], 'cannot overwrite prior reason')
        d.need(isinstance(reason, str) and ((state == 'unresolved' and not reason)
                                            or _explanation(reason)), 'explain disposition')
        issue = result['issues'][key]
        proof = issue.setdefault('proof', {})
        d.need(isinstance(facts, dict) and set(proof) <= set(facts) <= set(d.FLAGS),
               'missing prior proof or unsupported fact')
        for fact, item in facts.items():
            prior = baseline['facts'].get(fact)
            if fact in proof:
                d.need(item == prior, 'cannot overwrite prior proof')
                continue
            if prior is not None and _canonical(item) == _canonical(prior):
                continue
            if (key, fact) in recorded:
                d.need(isinstance(item, dict) and set(item) == {'ref'},
                       'reference the existing evidence instead of replacing it')
            proof[fact] = _record(template['snapshot'], key, fact, item,
                                  updated['records'], host['records'])
        d.need(all(d.matching_ref(ref, updated['records'], fact, key) for fact, ref in proof.items()),
               'invalid proof reference')
        if state != 'unresolved':
            d.need(all(f in proof for f in _COMMON + d.EXITS[state]),
                   'missing individual evidence for ' + key)
        issue['state'] = state
        if reason:
            issue['reason'] = reason
    return result, updated
