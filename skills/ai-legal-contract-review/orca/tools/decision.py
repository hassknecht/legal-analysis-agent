"""Finite decision certificates. Only typed constants are interpolated into Lean."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FLAGS = ('supported','reviewed','unchanged','wordingFixed','businessOK','operative',
         'sameScope','implemented','afterEffect','authorized','exactApproval','rebutted')
EXITS = {
    'fixed': ('implemented','afterEffect'),
    'existing': ('operative','sameScope','afterEffect','authorized','exactApproval'),
    'accepted': ('authorized','exactApproval'),
    'refuted': ('rebutted',),
    'unresolved': ()
}
STAGES = ('question','rule','application','conclusion')
TRUTH = ('yes','no','unknown')


def need(x, message):
    if not x:
        raise ValueError(message)


def label(x):
    return isinstance(x,str) and x.strip() and x.strip().lower() not in ('todo','tbd','...','待填写','?')


def unique(pairs):
    d=dict(pairs)
    need(len(d)==len(pairs),'duplicate JSON key')
    return d


def read(path):
    need(not path.is_symlink(), 'symlink')
    return json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=unique)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def token(x):
    need(isinstance(x,str) and re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,47}',x),'invalid id')
    return x


def evaluate_paths(paths):
    """Evaluate individual alternatives for examples, without a coverage review."""
    need(isinstance(paths,list) and paths, 'missing basis')
    seen=set()
    states=[]
    expr='.no'
    for p in paths:
        k=token(p['basis_id'])
        need(k not in seen, 'duplicate legal basis')
        seen.add(k)
        parts=[p[name] for name in ('basis','arose','survives','enforceable')]
        need(all(t in TRUTH for t in parts),'invalid finding')
        need(label(p['basis_source']) and label(p['application']), 'missing legal ground or application')
        states.append('no' if 'no' in parts else 'unknown' if 'unknown' in parts else 'yes')
        expr='(eitherPath '+expr+' (outcome '+ ' '.join('.'+x for x in parts)+'))'
    result='yes' if 'yes' in states else 'unknown' if 'unknown' in states else 'no'
    return result,expr


def matching_ref(ref, register, fact, key):
    row=register.get(ref) if isinstance(ref,str) else None
    return bool(isinstance(row,dict) and row.get('issue')==key and row.get('fact')==fact and
                row.get('verified') is True and label(row.get('locator')) and label(row.get('reason')))


def evaluate(required, decisions, register):
    """Host supplies issue scoped evidence from a separate register, including contrary findings."""
    need(isinstance(required,list) and required and len(set(required))==len(required),'missing or duplicate docket')
    need(isinstance(decisions,dict) and isinstance(register,dict),'expected objects')
    index={key:i+1 for i,key in enumerate(sorted(required))}
    blocked=[]
    assertions=[]
    findings={}
    submitted=sorted(decisions)
    ids=[index.get(k,0) for k in submitted]
    match=set(submitted)==set(index)
    assertions.append('example : '+('' if match else '¬ ')+
                      'SameRegister '+str(sorted(index.values()))+' '+str(ids)+' := by decide')
    for key in sorted(set(required)^set(submitted)):
        blocked.append([key,'missing' if key in index else 'unexpected'])
    for key in sorted(set(required)&set(submitted)):
        row=decisions[key]
        status=row['state']
        need(status in EXITS, 'invalid disposition')
        need(label(row['reason']), 'explain each disposition')
        refs=row.get('proof',{})
        need(isinstance(refs,dict) and set(refs)<=set(FLAGS),'unrecognized proof')
        flags={k:matching_ref(refs.get(k),register,k,key) for k in FLAGS}
        required_facts=('supported','reviewed')+EXITS[status]
        missing=[k for k in required_facts if not flags[k]]
        bad=[k for k in refs if not flags[k]]
        if bad:
            blocked.append([key,'unverified references',bad])
        ok=not missing and status!='unresolved'
        if not ok:
            blocked.append([key,status,missing])
        findings[key]=dict(state=status,established=ok and not bad,missing=missing)
        values=[str(index[key]),'.'+status]+[str(flags[k]).lower() for k in FLAGS]
        assertions.append('example : '+('' if ok else '¬ ')+'Resolved ⟨'+','.join(values)+'⟩ := by decide')
    return dict(issues=findings,claim=None,blockers=blocked),assertions


def compare_claim(proposed, final, blockers):
    """Compare the proposal with the coverage-aware result supplied by grounds."""
    need(proposed in TRUTH and final in TRUTH, 'invalid claim result')
    if proposed != final:
        blockers.append(['claim', 'unknown or inconsistent', final])


def certify(assertions, *, executable='lean'):
    """Private evidence and strings never enter the generated program."""
    from tools import lean_build
    source=lean_build.source()
    data=source+'\nopen Docket\n'+'\n'.join(assertions)+'\n'
    report={'sha256':sha(data.encode()),'assertions':len(assertions),'loaded_modules':list(lean_build.MODULES)}
    if not shutil.which(executable):
        return dict(report,status='missing')
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'Current.lean'
        f.write_text(data,encoding='utf-8')
        try:
            r=subprocess.run([executable,str(f)],cwd=ROOT,capture_output=True,text=True,timeout=90)
        except (OSError,subprocess.TimeoutExpired):
            return dict(report,status='unavailable')
    if r.returncode or 'sorry' in (r.stdout+r.stderr):
        return dict(report,status='failed',message=(r.stdout+r.stderr)[:1000])
    return dict(report,status='verified')


def demo():
    key='r'
    reg={k:dict(issue=key,fact=k,verified=True,locator='Fictional annex 3',reason='Recorded in test') for k in FLAGS}
    tests=[]
    for status, facts in [('accepted',['businessOK']),('existing',['unchanged']),('fixed',['wordingFixed']),
                         ('refuted',[]),('unresolved',[]),('accepted',EXITS['accepted']),
                         ('existing',EXITS['existing']),('fixed',EXITS['fixed']),('refuted',['rebutted'])]:
        row=dict(state=status,reason='Demonstration', proof={k:k for k in ['supported','reviewed',*facts]})
        verdict,code=evaluate([key],{key:row},reg)
        tests.append((not verdict['blockers'],code))
    need([passed for passed,_ in tests]==[False]*5+[True]*4,'demo mismatch')
    code=[line for _,batch in tests for line in batch]
    for path in [('yes','yes','unknown','yes'),('no','unknown','unknown','unknown'),('yes',)*4]:
        v=dict(basis_id='one',basis_source='A',application='Facts',**dict(zip(('basis','arose','survives','enforceable'),path)))
        state,expr=evaluate_paths([v])
        code.append('example : '+expr+' = .'+state+' := by decide')
    return dict(assessments=[p for p,_ in tests],certificate=certify(code))
