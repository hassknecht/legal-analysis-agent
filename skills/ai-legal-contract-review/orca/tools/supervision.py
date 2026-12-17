"""One event at a time, under the docket lock. Workers never own the ledger."""
from pathlib import Path, PurePosixPath
import json
import os
from . import decision as d, workflow, intake, pipeline, guard_logic, relay, orca_transport

ROOT = Path(__file__).resolve().parents[1]
need, read = d.need, d.read
STATES = ('pass', 'return', 'missing', 'conflict')


def digest(obj):
    return d.sha(json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False).encode())


def person(reader, s, host=None):
    used = [r['reader'] for r in s['sealed'].values()]
    used += [r['reader'] for r in s.get('guard', {}).get('history', [])]
    if host and host.get('owner'):
        used.append(host['owner'])
    ident = workflow.identity(reader)
    need(ident not in ('unique-session-id','session-id','reader') and
         ident not in {workflow.identity(x) for x in used}, 'independent fresh session required')


def validate(c, s, hashed):
    g = s.get('guard', {})
    if 'delivery' in g:
        need(g['state']=='reviewed' and g.get('history') and not g.get('assigned'), 'incomplete supervision')
    for name, value in g.get('files', {}).items():
        need(hashed([c / name]) == value, 'supervision record changed: ' + name)
    if 'delivery' in g:
        need(current(c, hashed) == g['delivery'], 'reviewed delivery changed, renew the review')
    if 'locked' in g:
        need(candidate(c, hashed) == g['locked'], 'candidate changed during supervision')


def obligations(c):
    return read(c/'control/scan.json')['mandate']


def record(c, s, positive=True):
    g = s.get('guard', {})
    ids = list(g.get('items', obligations(c)))
    rows = {}
    for key, item in g.get('ratings', {}).items():
        closed = item['state'] != 'return'
        ok = item['state'] == 'pass'
        rows[key] = dict(done=closed, known=ok, verified=ok,
                         fresh=closed and key not in g.get('pending_verification', []))
    r, proofs = guard_logic.assess(ids, rows, g.get('changed', []), g.get('edges', []), positive)
    r['state'] = g.get('state', 'plan')
    r['delivery_checked'] = 'delivery' in g
    r['mandatory'] = len(ids)
    r['pending'] = {key:item['state'] for key,item in g.get('ratings', {}).items()
                    if item['state'] != 'pass'}
    r['reminders'] = g.get('reminders', [])
    r['jobs'] = [i['job'] for i in g.get('history', [])]
    if 'delivery' not in g or r['pending']:
        r['ready'] = r['positive_ready'] = False
        if not r['blockers']:
            r['blockers'].append(['guard','no unqualified reviewed delivery'])
    return r, proofs


def refcheck(c, row, allow_empty, cache):
    refs = row['refs']
    need(isinstance(refs,list) and (allow_empty or refs), 'literal evidence required')
    for ref in refs:
        name, anchor, quote = ref['file'], ref['anchor'], ref['quote']
        path = PurePosixPath(name)
        need(not path.is_absolute() and str(path)==name and '..' not in path.parts
             and path.parts and path.parts[0]=='inputs' and path.suffix.lower() in
             ('.txt','.text','.md','.docx','.csv','.json'), 'use a frozen text or Word source')
        if name not in cache:
            cache[name] = pipeline.project(c/name)
        need(d.label(quote) and anchor in cache[name] and cache[name][anchor].count(quote)==1,
             'quote missing or ambiguous at the specified location')


def actions(c, hashed):
    f = c/'out/questions.json'
    need(not f.is_symlink(), 'unsafe questions')
    return dict(draft=hashed([c/'draft']), questions=hashed([f]) if f.exists() else None)


def candidate(c, hashed):
    return dict(**actions(c, hashed), answers=hashed([c/'out/answers.json']),
                resolution=hashed([c/'resolution.json']))


def current(c, hashed):
    return dict(**candidate(c, hashed), opinion=hashed([c/'out/opinion.md']))


def sheet(c):
    f = c/'out/questions.json'
    return intake.questions(read(f)) if f.exists() else {}


def _write_text(f, text):
    need(not f.is_symlink(), 'symlink')
    if f.exists():
        need(f.read_text(encoding='utf-8') == text, 'preserve existing opinion before export')
        return
    tmp = f.with_suffix('.new')
    with tmp.open('x', encoding='utf-8') as out:
        out.write(text)
        out.flush()
        os.fsync(out.fileno())
    tmp.replace(f)


def _author(c, s):
    return read(c/'host/evidence.json') if 'joined' in s else {}


def _phase(c, s, g, hashed):
    if 'items' not in g:
        return 'plan'
    if 'joined' not in s:
        return 'await_join'
    if 'evidence' not in g:
        return 'evidence'
    active = actions(c, hashed)
    if (active['questions'] or any((c/'draft').iterdir())) and g.get('actions') != active:
        return 'action' if not g.get('action_count') else 'recheck'
    if not (c/'out/answers.json').exists():
        return 'await_answers'
    if 'ratings' not in g:
        return 'final'
    if g.get('pending_verification'):
        return 'verify'
    if any(v['state']=='return' for v in g['ratings'].values()):
        return 'escalated' if 'changed' in g else 'repair'
    return 'reviewed'


def _message(c, s, g, phase, hashed):
    ids = g.get('items', obligations(c))
    fmt = dict(reader='unique-session-id', items={})
    req = dict(snapshot=s['snapshot'], phase=phase, items=ids, output='reports/',
               sources=['brief.md','inputs/','scope.json','control/scan.json'])
    if phase=='plan':
        fmt.update(add={}, edges=[])
        fmt['items'] = {'ID': {'criterion':'minimum test','sources':['inputs/file.txt']}}
    else:
        req.update(plan=g['plan'], edges=g['edges'], union=s['joined'])
        req['sources'].extend(['control/union.json','reports/primary.json','reports/reviewer.json'])
        req['readings'] = {k:v['hash'] for k,v in s['sealed'].items()}
        fmt['items'] = {'ID':dict(state='pass|return|missing|conflict',reason='support and contrary evidence',
                         refs=[dict(file='inputs/file.txt',anchor='L1',quote='exact text')],
                         effect='decision affected', defect='return only, see prompt', keep='preserve', action='repair', criterion='close when')}
    if phase in ('action','recheck','final','repair','verify'):
        req.update(evidence=g['evidence'], proposed=actions(c, hashed), questions=sheet(c))
        req['sources'].append('draft/')
        if req['proposed']['questions']:
            req['sources'].append('out/questions.json')
    if phase in ('final','repair','verify'):
        req['sources'].append('resolution.json')
        req['candidate'] = candidate(c, hashed)
        if 'locked' not in g:
            answers = read(c/'out/answers.json')
            need(isinstance(answers,dict) and set(answers)==set(ids) and all(d.label(v) for v in answers.values()),
                 'answer every mandate item in out/answers.json')
            g.update(answers=answers, locked=req['candidate'])
        req['answers'] = g['answers']
        req['previous_action'] = g.get('action_result', {})
    if phase in ('repair','verify'):
        subset = ([k for k,v in g['ratings'].items() if v['state']=='return']
                  if phase=='repair' else g['pending_verification'])
        req['items'] = {k:ids[k] for k in subset}
        req['tickets'] = {k:g['ratings'][k] for k in subset}
        req['answers'] = {k:g['answers'][k] for k in subset}
        if phase=='repair':
            fmt['items'] = {'ID':dict(text='corrected answer',reason='why',refs=[
                                dict(file='inputs/file.txt',anchor='L1',quote='exact text')])}
        else:
            req['repair'] = g['repair']
    return req, fmt


def _plan(c, g, reply, items):
    new = reply.get('add', {})
    need(isinstance(new,dict) and not set(new).intersection(items), 'cannot replace original obligations')
    for k,v in new.items():
        d.token(k)
        need(all(d.label(v[p]) for p in ('question','effect','source','criterion')), 'unsupported addition')
    plan = {**reply['items'], **new}
    for row in plan.values():
        need(d.label(row['criterion']) and isinstance(row['sources'],list), 'test and materials required')
        for name in row['sources']:
            p = PurePosixPath(name)
            need(not p.is_absolute() and p.parts and p.parts[0]=='inputs' and '..' not in p.parts and
                 str(p)==name and (c/name).is_file(), 'unknown source, record gaps separately')
    edges = reply['edges']
    guard_logic.assess(list(plan), {}, edges=edges)
    g.update(items={**items,**new}, plan=plan, edges=edges)


def _notify(g, name, rows, owner):
    groups = {}
    for key,v in rows.items():
        if v['state']!='return':
            continue
        fingerprint = digest([owner, v['action'].strip(), v['criterion'].strip(), v['refs']])
        group = groups.setdefault(fingerprint, dict(owner=owner,job=name,ids=[],details={}))
        group['ids'].append(key)
        group['details'][key] = v
    if groups:
        g['reminders'] = list(groups.values())
    else:
        g['reminders'] = []


def _consume(c, s, g, req, reply, name):
    phase, items, rows = req['phase'],req['items'],reply['items']
    need(isinstance(rows,dict) and rows and set(rows) <= set(items), 'unknown or empty result')
    partial = set(rows)!=set(items)
    if partial:
        need(isinstance(reply.get('remaining'),list) and all(isinstance(k,str) for k in reply['remaining'])
             and len(set(reply['remaining']))==len(reply['remaining']), 'unique remaining ids required')
        need(phase!='plan' and d.label(reply.get('boundary')) and
             set(reply.get('remaining',[]))==set(items)-set(rows), 'explicit partial handoff required')
    cache = {}
    if phase=='plan':
        _plan(c,g,reply,items)
        return
    for k,v in rows.items():
        need(d.label(v['reason']), 'explain each finding')
        if phase=='repair':
            need(d.label(v['text']) and v['text'].strip()!=g['answers'][k].strip(), 'no actual revision')
            refcheck(c,v,True,cache)
        else:
            need(v['state'] in STATES and d.label(v['effect']), 'invalid disposition')
            if v['state']=='return':
                need(v.get('defect') in ('missing_answer','wrong_rule','unsupported','contradiction','scope','unnecessary'),
                     'identify the material defect before returning a task')
                need(all(d.label(v[f]) for f in ('keep','action','criterion')), 'incomplete repair ticket')
            refcheck(c,v,v['state'] in ('missing','return'),cache)
            if v['state']=='pass':
                need(set(g['plan'][k]['sources']) <= {ref['file'] for ref in v['refs']},
                     'review every decisive source')
    completed = g.pop('partial',{})
    rows = {**completed, **rows}
    if partial:
        g.update(partial=rows,boundary=reply['boundary'])
        return
    g.pop('boundary',None)
    if phase=='evidence':
        g.update(evidence=rows)
        _notify(g,name,rows,'settle')
    elif phase in ('action','recheck'):
        g['action_count'] = g.get('action_count',0)+1
        g['action_result'] = rows
        _notify(g,name,rows,'settle')
        if g['reminders']:
            g['rejected_actions'] = req['proposed']
        else:
            g.update(actions=req['proposed'])
            g.pop('rejected_actions', None)
    elif phase=='repair':
        g['changed'] = list(rows)
        g['repair'] = rows
        g['answers'] = {**g['answers'], **{k:v['text'] for k,v in rows.items()}}
        g['pending_verification'] = guard_logic.assess(list(g['items']),{},g['changed'],g['edges'])[0]['affected']
        g['reminders'] = []
    else:
        g.setdefault('ratings',{}).update(rows)
        g.pop('pending_verification', None)
        _notify(g,name,rows,'repair' if phase=='final' else 'human')


def _status(c, s, **extra):
    r, _ = record(c,s)
    return dict(**r, **extra)


def step(c, s, a, save, hashed, now):
    """At most one receipt per call. Persist the assignment before dispatch."""
    g = s.setdefault('guard',dict(history=[],files={}))
    path = c/'control/state.json'
    def commit():
        save(path,s)
    def bind(f):
        g['files'][str(f.relative_to(c))] = hashed([f])
    def next_job():
        return 'G'+str(len(g['history'])+1)
    def stage():
        return _phase(c,s,g,hashed)
    phase = stage()
    if 'delivery' in g:
        return _status(c,s,opinion='out/opinion.md')
    if 'rejected_actions' in g:
        if g['action_count']>=2:
            phase='escalated'
        elif actions(c,hashed)==g['rejected_actions']:
            phase='revise_actions'
        elif not (actions(c,hashed)['questions'] or any((c/'draft').iterdir())):
            phase='recheck'
    if 'assigned' in g:
        need(phase==g['assigned']['phase'], 'stage changed before receipt')
    g['state'] = phase
    if phase in ('await_join','await_answers','revise_actions','escalated'):
        if phase=='await_answers':
            f = c/'control/answers-template.json'
            if not f.exists():
                save(f,{k:'' for k in g['items']})
        commit()
        return _status(c,s,next=phase)
    if phase=='reviewed':
        validate(c,s,hashed)
        text = '\n\n'.join('## '+k+'  '+g['items'][k]['question']+'\n\n'+g['answers'][k]
                           for k in g['items']) + '\n'
        f = c/'out/opinion.md'
        _write_text(f,text)
        g['delivery'] = current(c,hashed)
        commit()
        return _status(c,s,opinion='out/opinion.md')
    name = next_job()
    request = 'control/'+name+'.json'
    output = 'reports/'+name+'.json'
    req,fmt = _message(c,s,g,phase,hashed)
    if g.get('partial'):
        req['items'] = {k:v for k,v in req['items'].items() if k not in g['partial']}
        req['boundary'] = g['boundary']
        req['completed'] = list(g['partial'])
        req['prior_results'] = g['partial']
        for key in ('answers','tickets','repair'):
            if key in req:
                req[key] = {k:v for k,v in req[key].items() if k in req['items']}
    if phase in ('repair','verify'):
        for part in ('evidence','previous_action','plan'):
            req[part] = {k:v for k,v in req[part].items() if k in req['items']}
        req['sources'] = [x for x in req['sources'] if not x.startswith('reports/')]
    req.update(job=name, output=output, history=digest(g['history']))
    req['target'] = digest(req)
    req['format'] = dict(**fmt, **{k:req[k] for k in ('snapshot','job','target')})
    prompt = 'repair' if phase=='repair' else 'guard'
    req['prompt'] = 'prompts/'+prompt+'.md'
    if 'assigned' not in g:
        need(not (c/output).exists(), 'unsolicited result')
        if (c/request).exists():
            need(read(c/request)==req,'conflicting assignment')
        else:
            save(c/request,req)
        bind(c/request)
        g['assigned'] = dict(job=name,phase=phase,target=req['target'],created=now())
        commit()
    task = g['assigned']
    need(read(c/request)==req and task['target']==req['target'], 'stale assignment')
    spec = (f"案件目录 matters/{c.name}/。仅按 {req['prompt']} 和该案件 {request} 工作。"
            f"仅写本案 {output}，不得读取任务外的材料或改动其他文件。")
    def limited(spec,task):
        if 'capacity' in task:
            return spec+' 新会话。按本次核定预算处理，单次最多 '+str(task['units'])+' 个工作单元。达到上限时按任务书记录未完成范围并交接。'
        return spec
    out = c/output
    need(not out.is_symlink(), 'unsafe report')
    jobs = orca_transport._load(c/'control')['jobs']
    native = task.get('agent')
    if not native:
        need(name not in jobs, 'unbound dispatch')
    info = dict(job=name,request=request,output=output,instruction=spec)
    if not out.exists():
        if native:
            return _status(c,s,**info,next='inspect' if name not in jobs or jobs[name]['stage']!='sent' else 'wait')
        if not a.run:
            return _status(c,s,**info,next='manual_or_dispatch')
        need(a.provider_approved,'provider and folder approval required')
        file = c/'control'/('budget_'+name+'.json')
        if not file.exists():
            return _status(c,s,**info,next='need_budget',budget_path=str(file.relative_to(c)))
        budget = read(file)
        need('cost' in budget['run'],'supply the run cost ceiling and estimate')
        limit = relay.capacity(budget)
        if limit['action']=='hold':
            return _status(c,s,**info,next='hold',capacity=limit)
        bind(file)
        # A planning pass is one unit. For other stages one ID is the conservative default.
        if limit['action']=='handoff':
            reset={**budget,'session':{k:[v[0],0,*v[2:]] for k,v in budget['session'].items()}}
            units=relay.capacity(reset)['remaining']
        else:
            units=limit['remaining']
        task.update(agent=a.agent,capacity=limit,units=units)
        commit()
        receipt=relay.launch(c,name,a.agent,limited(spec,task),True)
        return _status(c,s,**info,next='wait',receipt=receipt,capacity=limit)
    if native:
        rec = relay.confirm(c,name,native,limited(spec,task))
        need(rec['output_sha256']==d.sha(out.read_bytes()),'wrong output')
        task['receipt'] = {k:rec[k] for k in ('run','task','dispatch','output_sha256')}
    before = hashed([out])
    reply = read(out)
    need(all(reply[k]==req[k] for k in ('job','target','snapshot')), 'wrong job or version')
    person(reply['reader'],s,_author(c,s))
    if native and phase!='plan':
        need(len(reply['items'])<=task['units'],'worker exceeded declared unit limit')
    _consume(c,s,g,req,reply,name)
    need(before==hashed([out]), 'worker result changed')
    validate(c,s,hashed)
    bind(out)
    task.update(reader=reply['reader'],submitted=now(),mode='native' if native else 'manual')
    if g.get('partial'):
        task['remaining'] = reply['remaining']
    if g.get('reminders') and g['reminders'][0]['job']==name:
        f = c/'control'/('tickets_'+name+'.json')
        save(f,g['reminders'])
        bind(f)
    g['history'].append(g.pop('assigned'))
    commit()
    # On completion, materialize the next request now. No duplicate native launch.
    return step(c,s,a,save,hashed,now)
