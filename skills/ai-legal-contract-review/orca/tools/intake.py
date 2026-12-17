"""Register instructions separately from findings. No network calls or document writes."""
import csv
import json
from pathlib import Path
import re
import unicodedata

from tools import decision as d

_EFFECT = '委托事项，须逐项答复或说明尚缺依据'
_NUM = r'[零〇一二三四五六七八九十百千万两0-9０-９]+'
_MARK = re.compile(
    rf'(?:\[ *[xX]? *\]|[☐☑☒]|[（(](?:{_NUM}|[A-Za-z])[)）]|'
    rf'(?:(?:[Qq]|问题?|第) *{_NUM}(?:[.．]{_NUM})*(?:项|问|题)?|'
    rf'{_NUM}(?:[.．]{_NUM})+)(?: *[.．、:：)）]|(?=\s|[\u3400-\u9fff]|$))|'
    rf'(?:{_NUM}|[A-Za-zＡ-Ｚａ-ｚ]) *(?:[.．](?![0-9０-９])|[、:：)）]))'
)
_PREFIX = re.compile(r'^\s*(?:(?:[-*+]|#{1,6}|>)\s+)*(?:\*\*)?')
_BREAK = re.compile(r'(?<=[。！？；;?：:\s])(?=\S)')
_REFERENCE = re.compile(r'(?:第|附件|附录|\b(?:exhibit|annex|appendix|article|section|clause|schedule))$', re.I)


def _new_item(previous, label):
    # A decimal, exhibit label or clause reference within an instruction is not another task.
    if not previous or _REFERENCE.search(previous):
        return False
    if previous[-1] in '。！？；;?：:':
        return True
    return bool(re.match(r'(?:[A-ZＡ-Ｚ]|q\d|问题|\[|[☐☑☒])', label))


def _brief(text):
    """Numbered entries retain their printed markers, including repeated labels."""
    records = []
    lines = text.splitlines()
    for n, line in enumerate(lines, 1):
        start = _PREFIX.match(line).end()
        first = _MARK.match(line, start)
        if not first:
            intro = re.search(r'[:：]\s*', line)
            if intro:
                first = _MARK.match(line, intro.end())
        if not first:
            if records and line.strip():
                if records[-1][3] and line.rstrip().endswith(('?', '？')):
                    records.append([n, n, '', line.strip()])
                else:
                    records[-1][1] = n
                    records[-1][3] += '\n' + line.strip()
            continue
        marks = [first]
        for boundary in _BREAK.finditer(line, first.end()):
            pos = boundary.start()
            if pos <= marks[-1].end():
                continue
            marker = _MARK.match(line, pos)
            if marker and _new_item(line[marks[-1].end():pos].strip(), marker.group()):
                marks.append(marker)
        for i, marker in enumerate(marks):
            end = marks[i+1].start() if i+1 < len(marks) else len(line)
            question = line[marker.end():end].removeprefix('**').strip()
            records.append([n, n, marker.group(), question])
    # Keep the whole unnumbered mandate when prose supplies context to a question.
    if not records and any(x.strip() and not x.rstrip().endswith(('?', '？')) for x in lines):
        records.append([1, len(lines), '', text.strip()])
    # A free-standing question above a numbered list still needs a response.
    first_line = records[0][0]-1 if records else len(lines)
    records[:0] = [[n, n, '', x.strip()] for n, x in enumerate(lines[:first_line], 1)
                   if x.rstrip().endswith(('?', '？'))]
    if not records:
        records.append([1, len(lines), '', text.strip()])
    for start, end, marker, question in records:
        loc = f'brief.md L{start}' + (f'-L{end}' if end != start else '')
        yield loc, dict(id=marker, question=question)


def _json_rows(path):
    data = json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=d.unique)
    pointer = 'inputs/questions.json#'
    if isinstance(data, dict) and 'questions' in data:
        d.need(set(data) == {'questions'}, 'unexpected question register field')
        data, pointer = data['questions'], pointer + '/questions'
    d.need(isinstance(data, (list, dict)) and data, 'empty or invalid question register')
    for key, item in (enumerate(data) if isinstance(data, list) else data.items()):
        loc = pointer + '/' + str(key).replace('~', '~0').replace('/', '~1')
        row = {'question': item} if isinstance(item, str) else item
        d.need(isinstance(row, dict), f'invalid item at {loc}')
        if isinstance(data, dict):
            d.need(row.get('id', key) == key, f'conflicting id at {loc}')
            row = dict(row, id=key)
        yield loc, row


def _csv_rows(path):
    aliases = {'编号':'id', '问题':'question', '影响':'effect', '来源':'source'}
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f, strict=True)
        headers = [aliases.get(x.strip(), x.strip().lower()) for x in next(reader, [])]
        d.need('question' in headers and all(headers) and len(set(headers)) == len(headers),
               'missing or duplicate question register header')
        count, previous = 0, reader.line_num
        for row in reader:
            start, previous = previous+1, reader.line_num
            if not row:
                continue
            loc = f'inputs/questions.csv L{start}' + (f'-L{previous}' if previous != start else '')
            d.need(len(row) == len(headers), f'wrong number of fields at {loc}')
            count += 1
            yield loc, dict(zip(headers, row))
        d.need(count, 'empty CSV question register')


def _identifier(marker, index, counters, reserved):
    raw = unicodedata.normalize('NFKC', marker).strip().strip('().、: ')
    base = re.sub(r'[^a-zA-Z0-9_-]+', '_', raw).strip('_')
    if not base or marker.startswith('['):
        base = f'Brief{index}'
    elif not base[0].isalpha():
        base = 'Q' + base
    base = base[:48]
    k = counters.get(base, 0) + 1
    while True:
        suffix = '' if k == 1 else f'_{k}'
        key = base[:48-len(suffix)] + suffix
        if key not in reserved:
            counters[base] = k
            return d.token(key)
        k += 1


def build(c, scope):
    """Read all sources in stable order. scope.required stays with the caller."""
    c = Path(c)
    brief, inputs = c/'brief.md', c/'inputs'
    d.need(not any(p.is_symlink() for p in (c, brief, inputs)), 'symlink in intake')
    text = brief.read_text(encoding='utf-8-sig')
    d.need(text.strip() and '[待填写]' not in text, 'finish brief')
    items = list(_brief(text))
    for name, reader in [('questions.json', _json_rows), ('questions.csv', _csv_rows)]:
        path = inputs/name
        d.need(not path.is_symlink(), 'symlink in intake')
        if path.exists():
            try:
                items.extend(reader(path))
            except csv.Error as exc:
                raise ValueError(f'invalid questions.csv: {exc}') from exc
    registry, counters = {}, {}
    reserved = set(scope.get('required', {}))
    for n, (loc, row) in enumerate(items, 1):
        marker = row.get('id', '')
        d.need(type(marker) in (str, int) and d.label(row.get('question')), f'invalid question at {loc}')
        marker = str(marker)
        key = _identifier(marker, n, counters, reserved)
        reserved.add(key)
        effect = row.get('effect', '') or _EFFECT
        d.need(d.label(effect), f'invalid effect at {loc}')
        registry[key] = dict(source=loc, question=row['question'].strip(), effect=effect, marker=marker)
        if row.get('source'):
            d.need(d.label(row['source']), f'invalid declared source at {loc}')
            registry[key]['declared_source'] = row['source']
    return registry


_TOPICS = {
    'training': r'训练|微调|语料|模型改进|再利用|\b(?:train(?:ing)?|fine[- ]?tun(?:e|ing))\b',
    'api': r'接口|调用量|密钥|(?<![a-z0-9])apis?(?![a-z0-9])|rate limit',
    'license': r'授权|许可|转售|使用权|功能限制|licen[cs](?:e|ing)|sublicen[cs]e',
    'liability': r'责任|赔偿|违约金|追偿|liabilit(?:y|ies)|indemni',
    'dpa': r'数据处理|个人信息|转委托|分处理|(?<![a-z0-9])dpa(?![a-z0-9])|data processing|sub-?processor',
    'settlement': r'结算|付款|收款|对账|发票|计费|支付|payment|invoice|billing|settlement',
    'procurement_security': r'采购|安全问卷|信息安全|供应商准入|procurement|security (?:questionnaire|review|audit)',
    'launch': r'上线|发布产品|产品发布|用户注册|launch|go[- ]live|release checklist',
}


def specialties(c, scope):
    """Return prompts, not findings or new legal requirements."""
    requested = scope.get('specialties', [])
    d.need(isinstance(requested, list) and all(isinstance(k, str) and k in _TOPICS for k in requested),
           'unknown specialty')
    registry = build(c, scope)
    sources = {'brief.md': (Path(c)/'brief.md').read_text(encoding='utf-8-sig')}
    for row in registry.values():
        if row['source'].startswith('inputs/'):
            sources[row['source']] = row['question'] + ' ' + row['effect']
    for key, row in scope.get('required', {}).items():
        sources['scope.required.'+key] = row['question'] + ' ' + row['effect']
    rules = (d.ROOT/'prompts/specialties.md').read_text(encoding='utf-8')
    parts = re.split(r'^## ([a-z_]+) (.+)$', rules, flags=re.M)
    d.need(parts[1::3] == list(_TOPICS), 'specialty rule headings changed')
    selected = {}
    for key, title, block in zip(parts[1::3], parts[2::3], parts[3::3]):
        triggers = [loc for loc, text in sources.items() if re.search(_TOPICS[key], text, re.I)]
        if key in requested:
            triggers.append('scope.specialties')
        if key == 'launch' and scope.get('route') == 'product':
            triggers.append('scope.route')
        if triggers:
            selected[key] = dict(title=title, rules=block.strip(), triggers=triggers)
    return selected


def _fact_key(row):
    # Never fold case, numbers, negation, system names or different contexts.
    text = row['question'].strip().rstrip('？?').strip()
    return (row.get('scope', '').strip(), ('fact', row['fact'].strip()) if 'fact' in row
            else ('literal', text))


def _route(group):
    categories = {row['status'] for row in group}
    if 'hold' in categories or ('legal' in categories and categories != {'legal'}):
        return 'hold', {'reason':'先核对事实与法律判断的分类'}
    if 'known' in categories:
        known = [row for row in group if row['status'] == 'known']
        if not all(d.label(row.get('source')) for row in known):
            return 'hold', {'reason':'已知事实缺少出处'}
        if len({row['answer'].strip() for row in group if d.label(row.get('answer'))}) > 1:
            return 'hold', {'reason':'同一事实存在相互矛盾的答复'}
        return 'known', {'sources':list(dict.fromkeys(row['source'] for row in known))}
    if categories == {'legal'}:
        return 'legal', {}
    if any(d.label(row.get('answer')) for row in group):
        return 'hold', {'reason':'已有答复，先复核出处与适用范围'}
    if not all(row.get('necessary') is True for row in group):
        return 'hold', {'reason':'尚未确认缺口影响结论'}
    for row in group:
        checked = row.get('checked')
        if not (isinstance(checked, list) and checked and all(d.label(loc) for loc in checked)):
            return 'hold', {'reason':'先核对现有材料并记录已查位置'}
    owners = {row['owner'].strip() for row in group if d.label(row.get('owner'))}
    if len(owners) != 1 or not all(d.label(row.get('owner')) for row in group):
        return 'hold', {'reason':'先明确唯一的核实对象'}
    return 'ask', dict(owner=owners.pop(), checked=list(dict.fromkeys(
        loc for row in group for loc in row['checked'])))


def _confirmed(row):
    confirmation = row.get('technical_confirmation')
    return (row.get('status') == 'known' and row.get('necessary') is True
            and all(d.label(row.get(k)) for k in ('original', 'proposed', 'reason'))
            and isinstance(confirmation, dict) and confirmation.get('confirmed') is True
            and confirmation.get('role') == 'technical'
            and all(d.label(confirmation.get(k)) for k in ('by', 'source'))
            and confirmation.get('scope') == row.get('scope')
            and all(confirmation.get(k) == row[k] for k in ('id', 'original', 'proposed')))


def questions(rows):
    """Draft a local inquiry list. A confirmation is a recorded claim, never approval."""
    d.need(isinstance(rows, list), 'expected an array of fact questions')
    grouped, seen = {}, set()
    result = {name:[] for name in ('ask', 'known', 'legal', 'hold', 'updates', 'duplicates')}
    for row in rows:
        d.need(isinstance(row, dict) and d.label(row.get('id')) and d.label(row.get('question'))
               and row.get('status') in ('known', 'legal', 'missing', 'hold'),
               'fact question requires id, question and status')
        d.need(row['id'] not in seen, 'duplicate fact row id')
        seen.add(row['id'])
        d.need(all(k not in row or d.label(row[k]) for k in ('scope', 'fact')), 'invalid fact or scope')
        grouped.setdefault(_fact_key(row), []).append(row)
    for (scope, _), group in grouped.items():
        record = dict(ids=[row['id'] for row in group], question=group[0]['question'], scope=scope)
        route, meta = _route(group)
        result[route].append(dict(record, **meta))
        if len(group) > 1:
            result['duplicates'].append(dict(record, route=route))
        for row in group:
            if 'proposed' not in row or row['proposed'] == row.get('original'):
                continue
            item = dict(ids=[row['id']], question=row['question'], scope=scope)
            if route == 'known' and _confirmed(row):
                result['updates'].append(dict(item, original=row['original'], proposed=row['proposed'],
                    reason=row['reason'], technical_confirmation=row['technical_confirmation']))
            else:
                result['hold'].append(dict(item, reason='保留原文，缺少必要性说明或逐项技术确认'))
    return result
