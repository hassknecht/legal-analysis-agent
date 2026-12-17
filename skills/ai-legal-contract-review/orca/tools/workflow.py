"""Decision levels, independent evidence and non-destructive review queues."""
from pathlib import Path
import re,unicodedata
from tools import decision as d

def identity(value):
    d.need(d.label(value),'empty identity')
    # Account aliases must be resolved by the host. Never trust a label as a signature.
    s=unicodedata.normalize('NFKC',value).strip().casefold()
    d.need(s and all(not unicodedata.category(ch).startswith('C') for ch in s),'invalid identifier')
    return s

def independent(state,host):
    owner=identity(host.get('owner'))
    for role in ('primary','reviewer'):
        d.need(owner!=identity(state['sealed'][role]['reader']),role+' cannot attest')

def level(config,scope):
    route=scope['route']
    choice=scope.get('level','auto')
    deep=scope.get('high_risk',False)
    d.need(type(deep) is bool and choice in ('auto','quick','standard','deep'),'review level')
    if route=='quick':
        d.need(not deep and choice in ('auto','quick'),'select a substantive route for legal analysis')
        return 'quick'
    d.need(choice!='quick','use quick route for extraction')
    if deep or scope.get('register') or route in config['levels']['deep']:
        d.need(choice!='standard','high-risk decision requires deep review')
        return 'deep'
    return 'standard' if choice=='auto' else choice

def attestation(c,state):
    # The independent reviewer confirms THIS digest in a controlled external ledger.
    return dict(snapshot=state['snapshot'],issues=state['joined'],
                reports={k:r['hash'] for k,r in sorted(state['sealed'].items())},
                owner=d.read(c/'host/evidence.json')['owner'],
                evidence=d.sha((c/'host/evidence.json').read_bytes()),
                resolution=d.sha((c/'resolution.json').read_bytes()),
                files={str(f.relative_to(c)):d.sha(f.read_bytes())
                       for n in ['draft','out','host'] for f in sorted((c/n).rglob('*'))
                       if f.is_file() and f.name!='.DS_Store'},
                product_proposal=(d.sha((c/'product-proposal.json').read_bytes())
                   if (c/'product-proposal.json').exists() else None))

def trust(c,state,scope,root):
    # Access control for this independently maintained copy belongs to its issuer.
    independent(state,d.read(c/'host/evidence.json'))
    if not scope.get('register'):
        return 'distinct_declared_ids'
    path=Path(scope['register'])
    d.need(path.is_absolute() and not path.is_symlink() and
           not path.resolve().is_relative_to(root.resolve()),'external register required')
    d.need(d.read(path)==attestation(c,state),'independent register missing or different')
    return 'external_record_matched'

def queue(rows,files):
    """One visit per unambiguous location, never treat two findings as interchangeable."""
    index={}
    for key,value in rows.items():
        anchor=value['source'].strip()
        match=re.fullmatch(r'(?:(.+?)\s+)?([pL][0-9]+)',anchor)
        version=re.match(r'^(?:host|primary|reviewer|scan)_([0-9a-f]{12})_',key)
        pair=('single',key)
        if match:
            path,position=match.groups()
            if not path and len(files)==1:
                path=next(iter(files))
            if path in files and not path.lower().endswith('.pdf'):
                pair=(version[1] if version else '',path,position)
                anchor=path+' '+position
        if pair not in index:index[pair]=dict(source=anchor,ids=[])
        index[pair]['ids'].append(key)
    return list(index.values())

def preview(c,s,scope):
    scan=d.read(c/'control/scan.json')
    basics=dict(level=s['level'],snapshot=s['snapshot'],legal_approval=False,
                evidence_checked=False,proof='not run by summary',checks=scan['checks'])
    if s['level']=='quick':
        return dict(**basics,status='EXTRACT_ONLY',files=scan['files'])
    d.need('joined' in s,'seal both and join first')
    rows=d.read(c/'control/union.json')
    visits=queue(rows,scan['files'])
    return dict(**basics,status='DEEP_REVIEW_REQUIRED' if s['level']=='deep' else 'ADVISORY_ONLY',
                reports={role:d.read(c/'reports'/(role+'.json'))['answer'] for role in s['sealed']},
                findings=len(rows),locations=len(visits),worklist=visits,
                protected=scope['protected'],unresolved=[k for k,row in
                d.read(c/'resolution.json')['issues'].items() if row['state']=='unresolved'])
