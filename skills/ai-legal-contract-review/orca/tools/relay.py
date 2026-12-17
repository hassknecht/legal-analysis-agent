"""Budget, dependency and transport checks. The coordinator holds the case lock."""
from fractions import Fraction
import math
import os
from pathlib import Path
import re

from tools import decision as d, orca_transport as transport, workflow


def _quantity(value, integer=False):
    d.need(type(value) is int or (not integer and type(value) is float and math.isfinite(value)),
           'invalid budget number')
    d.need(value >= 0, 'negative budget')
    return Fraction(str(value))


def capacity(data):
    """Floor conservative observable limits. No inference about hidden model steps."""
    d.need(isinstance(data, dict) and set(data) <= {'session', 'run', 'generation'}, 'budget keys')
    missing, limits, fresh = [], {}, {}
    for scope, required in [('session', ('turns', 'tools', 'context', 'seconds')), ('run', ('seconds',))]:
        entries = data.get(scope)
        if entries is None:
            entries = {}
        d.need(isinstance(entries, dict), 'budget must be an object')
        for key in sorted(set(required) | set(entries)):
            d.token(key)
            name = scope + '.' + key
            row = entries.get(key)
            if row is None:
                missing.append(name)
                continue
            d.need(isinstance(row, list) and len(row) == 4, 'expected limit, used, reserve, unit')
            if None in row:
                missing.append(name)
                continue
            limit, used, reserve, unit = [_quantity(x, key in ('turns', 'tools', 'context')) for x in row]
            d.need(unit > 0, 'unit must be positive')
            limits[name] = max(0, (limit - used - reserve) // unit)
            if scope == 'session':
                fresh[name] = max(0, (limit - reserve) // unit)
    generation = data.get('generation')
    if generation is not None:
        d.need(isinstance(generation, list) and len(generation) == 2, 'expected output limit and need')
    if generation is None or None in generation:
        missing.append('generation')
    else:
        ceiling, wanted = [_quantity(x, True) for x in generation]
        d.need(wanted > 0, 'output need must be positive')
        if wanted > ceiling:
            return dict(action='hold', remaining=0, reasons=['generation'] + missing, limits=limits)
    if missing:
        return dict(action='hold', remaining=None, reasons=missing, limits=limits)
    remaining = min(limits.values())
    reasons = [k for k, n in limits.items() if n == remaining]
    exhausted = any(k.startswith('run.') and not n for k, n in limits.items())
    if remaining:
        action = 'continue'
    elif exhausted or not min(fresh.values()):
        action = 'hold'
    else:
        action = 'handoff'
    return dict(action=action, remaining=remaining, reasons=reasons, limits=limits)


def queue(tasks):
    """Validate an entire DAG and return a deterministic, read-only dispatch frontier."""
    d.need(isinstance(tasks, dict), 'expected jobs keyed by ID')
    result = {k: [] for k in ('ready', 'waiting', 'blocked', 'finished')}
    edges, follows, readers, claims = {}, {}, set(), set()
    states = {'pending', 'running', 'complete', 'partial', 'returned', 'lost', 'failed', 'blocked'}
    for job, row in tasks.items():
        d.token(job)
        d.need(isinstance(row, dict) and isinstance(row.get('state'), str)
               and row.get('state') in states, 'invalid state')
        role = d.token(row.get('role'))
        deps = row.get('depends', [])
        d.need(isinstance(deps, list) and all(isinstance(x, str) and x in tasks for x in deps)
               and len(deps) == len(set(deps)), 'missing or duplicate dependency')
        edges[job] = set(deps)
        reader = row.get('reader')
        if reader is not None:
            reader = workflow.identity(reader)
            d.need(reader not in readers and reader not in {'reader', 'session-id', 'unique-session-id'},
                   'reused or placeholder session')
            readers.add(reader)
        parent = row.get('repair_of') or row.get('handoff_of')
        d.need(not ('repair_of' in row and 'handoff_of' in row), 'ambiguous continuation')
        if 'repair_of' in row or 'handoff_of' in row:
            d.need(isinstance(parent, str) and parent in tasks and parent not in follows, 'duplicate continuation')
            d.need(isinstance(tasks[parent], dict) and tasks[parent].get('role') == role, 'role changed')
            follows[parent] = job
            edges[job].add(parent)
        if 'key' in row and not parent:
            key = (role, d.token(row['key']))
            d.need(key not in claims, 'duplicate role and scope')
            claims.add(key)

    # A topological walk prevents cyclic follow-ups from resetting the repair count.
    unresolved = set(tasks)
    history = {}
    while unresolved:
        batch = sorted(j for j in unresolved if not edges[j] & unresolved)
        d.need(batch, 'dependency cycle')
        for job in batch:
            row = tasks[job]
            parent = row.get('repair_of') or row.get('handoff_of')
            repairs, sources = history.get(parent, (0, frozenset()))
            source = row.get('new_source')
            if source is not None:
                d.need(d.label(source), 'invalid source reference')
                source = workflow.identity(source)
            if 'repair_of' in row:
                repairs += 1
                d.need(repairs <= 2, 'repair limit')
                if repairs == 2:
                    d.need(source and source not in sources, 'second repair requires a new source')
            history[job] = (repairs, sources | ({source} if source else set()))
            state = row['state']
            if state in ('lost', 'failed', 'blocked'):
                group = 'blocked'
            elif state in ('partial', 'returned'):
                group = 'waiting' if job in follows else 'blocked'
            elif state == 'complete':
                group = 'finished'
            elif state == 'running':
                group = 'waiting'
            else:
                group = 'ready'
            for predecessor in sorted(edges[job]):
                actual = tasks[predecessor]['state']
                expected = ('returned' if 'repair_of' in row else 'partial') if predecessor == parent else 'complete'
                if actual != expected:
                    d.need(state in ('pending', 'blocked'), 'premature execution')
                    if actual in ('running', 'pending') and group == 'ready':
                        group = 'waiting'
                    if actual not in ('running', 'pending') or predecessor in result['blocked']:
                        group = 'blocked'
            result[group].append(job)
            unresolved.remove(job)
    return result


def _local(c, name):
    d.need(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9_./-]+', name), 'invalid local path')
    parts = name.split('/')
    d.need(all(p not in ('', '.', '..') for p in parts), 'unsafe local path')
    f = c
    for part in parts:
        f = f / part
        d.need(not f.is_symlink(), 'symlink')
    return f


def _prepare(c, job, agent, spec, create):
    d.token(c.name)
    d.token(job)
    d.need(isinstance(agent, str) and re.fullmatch('[a-z][a-z0-9_-]{0,39}', agent), 'invalid agent')
    d.need(c.is_dir() and not c.is_symlink() and _local(c, 'control').is_dir(), 'invalid case')
    if isinstance(spec, str):
        spec = {'text': spec}
    d.need(isinstance(spec, dict) and set(spec) <= {'text', 'task', 'output'}
           and ('text' in spec) != ('task' in spec), 'expected text or task')
    if 'task' in spec:
        original = _local(c, spec['task'])
        d.need(original.is_file(), 'missing task')
        text = original.read_text(encoding='utf-8')
    else:
        text = spec['text']
    d.need(d.label(text) and '\0' not in text, 'empty task')
    output = spec.get('output', 'reports/' + job + '.json')
    out = _local(c, output)
    d.need((output.startswith('reports/') or (output.startswith('control/') and output.count('/') >= 2))
           and output.endswith('.json') and out.parent.is_dir(), 'unsafe result destination')
    payload = text.encode()
    stamp = d.sha(spec.get('task', '').encode() + b'\0' + payload)
    path = 'control/relay_' + job + '_' + stamp + '.md'
    target = _local(c, path)
    if create:
        d.need(not out.exists(), 'previous output exists')
        if not target.exists():
            with target.open('xb') as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
    d.need(target.is_file() and target.read_bytes() == payload, 'task changed')
    prompt = (f'Read matters/{c.name}/{path} and prompts/native.md. '
              f'Write only matters/{c.name}/{output}. Do not delegate or send case content.')
    return prompt, out


def launch(c: Path, job: str, agent: str, spec, approved: bool):
    """Use only for a job already authorized by the coordinator under its matter lock."""
    d.need(approved is True, 'provider and local folder approval required')
    d.need(c.is_dir() and not c.is_symlink(), 'invalid case')
    record = _local(c, 'control/receipt.json')
    if record.exists():
        ledger = d.read(record)
        jobs = ledger.get('jobs') if isinstance(ledger, dict) else None
        d.need(isinstance(jobs, dict) and job not in jobs and
               all(isinstance(item, dict) and item.get('stage') == 'sent' for item in jobs.values()),
               'duplicate or uncertain dispatch')
    prompt, out = _prepare(c, job, agent, spec, True)
    # Reserve each output once across role IDs, even before a timed-out worker writes.
    marker = c / 'control' / ('relay_dst_' + d.sha(str(out.relative_to(c)).encode()) + '.lock')
    d.need(not marker.is_symlink() and not marker.exists(), 'destination already reserved')
    with marker.open('x', encoding='utf-8') as f:
        f.write(job)
        f.flush()
        os.fsync(f.fileno())
    rec = transport.dispatch(c / 'control', job, agent, prompt)
    d.need(rec.get('stage') == 'sent' and rec.get('agent') == agent
           and rec.get('spec_sha256') == d.sha(prompt.encode()), 'wrong dispatch')
    return {**rec, 'output': str(out.relative_to(c))}


def confirm(c: Path, job: str, agent: str, spec):
    """Re-query Orca on every confirmation. Completion does not validate legal content."""
    prompt, out = _prepare(c, job, agent, spec, False)
    d.need(out.is_file() and out.stat().st_size, 'missing worker output')
    ledger = d.read(_local(c, 'control/receipt.json'))
    d.need(isinstance(ledger, dict) and isinstance(ledger.get('jobs'), dict), 'invalid ledger')
    rec = ledger['jobs'].get(job, {})
    d.need(isinstance(rec, dict) and rec.get('agent') == agent and rec.get('spec_sha256') == d.sha(prompt.encode()),
           'wrong task, output or agent')
    rec = transport.verify(c / 'control', job)
    d.need(rec.get('status') == 'completed' and rec.get('agent') == agent
           and rec.get('spec_sha256') == d.sha(prompt.encode()), 'wrong task, output or agent')
    return {**rec, 'output': str(out.relative_to(c)), 'output_sha256': d.sha(out.read_bytes())}


def inspect(c: Path):
    d.need(c.is_dir() and not c.is_symlink(), 'invalid case')
    return transport.inspect_run(_local(c, 'control'))
