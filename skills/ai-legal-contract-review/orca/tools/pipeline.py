"""Join typed module results to the independently sealed issue register."""
from copy import deepcopy
from pathlib import Path
from tools import decision as d, grounds, rights, obligations, minimal, scan_text
from tools.decision import need, read, label
ROOT=Path(__file__).resolve().parents[1]
CHECKS={'grounds':grounds,'rights':rights,'obligations':obligations,'minimal':minimal}

def required(config,scope,scans):
    route=scope['route']
    extra=scope.get('checks',[])
    need(isinstance(extra,list) and all(k in CHECKS for k in extra),'unknown check')
    need(not extra or route!='quick','quick only extracts')
    need('minimal' not in extra or route=='edit','minimal requires edit')
    checks=set(config['checks'][route]) | set(extra)
    if route in config['automatic']['rights'] and any(f.get('tensions') or f.get('prohibitions') for f in scans['files'].values()):
        checks.add('rights')
    if 'rights' in checks and route=='edit':
        checks.add('prior_rights')
    return sorted(checks)

def project(file):
    if file.suffix.lower()=='.docx':
        return dict(scan_text.extract_docx(file.read_bytes(),{'limitations':[]}))
    return {'L'+str(i):line for i,line in enumerate(file.read_text(encoding='utf-8-sig').splitlines(keepends=True),1)}

def diff(case,word):
    suffix='.docx' if word else '.txt'
    a=project(case/('inputs/original'+suffix))
    b=project(case/('draft/revised'+suffix))
    need(list(a)==list(b),'paragraph structure changed, manual review')
    return {k:(a[k],b[k]) for k in a if a[k]!=b[k]}

def effects(before,after):
    need(all(before.get(k)==after.get(k) for k in ('scope','features','scenarios','required')),
         'do not change scope, test cases or expected effects during repair')
    need(before['required'],'declare expected effects')
    need({x['id'] for x in before['scenarios']}=={x['scenario'] for x in before['required']},
         'each scenario needs a test')
    need({x['id'] for x in before['rules']}=={x['id'] for x in after['rules']},
         'retain the reviewed rule inventory, mark changes explicitly')

def derive(data):
    result,_=grounds.evaluate(data)
    return dict(paths=result['paths'],**{k:data[k] for k in ('claimant','respondent','law','remedy')})

def attach(case,scope,config,host,result,proofs):
    scans=read(case/'control/scan.json')
    needed=required(config,scope,scans)
    modules=host.get('modules',{})
    need(isinstance(modules,dict) and set(modules)==set(needed),'module inventory differs from frozen scope')
    reports=result['modules']={}
    blockers=result['blockers']
    if 'grounds' in needed and 'obligations' in needed:
        need(all(modules['grounds'][k]==modules['obligations'][k] for k in ('version','scope')),
             'different scope or version, use separate dockets')
    if 'prior_rights' in needed:
        effects(modules['prior_rights'],modules['rights'])
    for k in needed:
        data=modules[k]
        if k=='minimal':
            changed=diff(case,scope['word'])
            need(isinstance(data,dict) and set(data)==set(changed),'review every changed paragraph exactly once')
            reports[k]={}
            for pid,(before,after) in changed.items():
                row=data[pid]
                need(row['source']==before and row['candidate']==after,'different actual text '+pid)
                need(row['reviewer']==host['owner'],'independent edit reviewer')
                report,lines=minimal.evaluate(row)
                proofs.extend(lines)
                reports[k][pid]=report
                blockers.extend([k,pid,b] for b in report['blockers'])
                if rights.inspect_text(after):
                    blockers.append([k,pid,'review surviving or introduced permission tension'])
            if not changed and not label(host.get('no_change_reason')):
                blockers.append('explain decision to keep original')
            continue
        if k in ('grounds','obligations'):
            need(data['reviewer']==host['owner'],'wrong module reviewer')
        if k in ('rights','prior_rights'):
            need(data.get('required') and data.get('reviewer')==host['owner'],'pin required effects and reviewer')
            need({x['id'] for x in data['scenarios']}=={x['scenario'] for x in data['required']},
                 'each scenario needs a test')
        report,lines=(rights if k=='prior_rights' else CHECKS[k]).evaluate(data)
        proofs.extend(lines)
        reports[k]=report
        for b in report['blockers']:
            if k=='prior_rights' and isinstance(b,list) and ('conflict' in b or 'required effect not established' in b):
                continue
            blockers.append([k,b])
        if k=='rights' and report['untested_rules']:
            blockers.append([k,'untested rules',report['untested_rules']])
        if k=='obligations' and report['status']=='notTriggered':
            blockers.append([k,'no transfer identified, no payment authorization'])
        if k=='grounds' and scope['route']=='claim':
            result['claim']=report['result']
    if 'prior_rights' in reports:
        # Every previously conflicting action must have an express target in the repair.
        expected={(q['scenario'],q['action'],q['feature']) for q in modules['rights']['required']}
        for row in reports['prior_rights']['outcomes']:
            key=(row['scenario'],row['action'],row['feature'])
            if row['status']=='conflict' and key not in expected:
                blockers.append(['rights','missing target for prior conflict',*key])

def run(name,data,logic_only):
    result,proofs=CHECKS[name].evaluate(data)
    cert={'status':'skipped','assertions':len(proofs)} if logic_only else d.certify(proofs)
    return dict(module=name,report=result,certificate=cert,legal_approval=False,
                status='REVIEW' if result['blockers'] or result.get('status')=='notTriggered' else 'CALCULATED')

def demo(logic_only):
    evidence,proofs={},[]
    for name,mod in CHECKS.items():
        data=read(ROOT/'examples'/(name+'.json'))
        if name=='rights':
            counts=[]
            for edits in ((),('merge',),('bundle',),('merge','bundle')):
                trial=deepcopy(data)
                for rule in trial['rules']:
                    if rule['id'] in edits:
                        rule['action']='access'
                r,lines=mod.evaluate(trial)
                counts.append(len(r['witnesses']))
                proofs.extend(lines)
            need(counts==[2,1,1,0] and not r['blockers'],'independent permissions')
            evidence['conflicts_before_first_second_both']=counts
        else:
            r,lines=mod.evaluate(data)
            proofs.extend(lines)
            evidence[name]=r.get('result',r.get('status'))
            need(not r['blockers'],'unexpected demonstration result '+name)
    cert={'status':'skipped','assertions':len(proofs)} if logic_only else d.certify(proofs)
    return dict(fictional=True,results=evidence,certificate=cert,legal_approval=False)
