"""Finite licence scope checks. Input is a reviewed interpretation, never instructions."""
import re

from tools.decision import label, need, token

_ACTIONS = ("access", "use", "sublicense")
_KINDS = ("grant", "limit", "forbid", "price")

# This optional triage cue is deliberately independent of the formal evaluator.
# The raw paragraph is not converted into a rule or trusted as evidence.
_VERB = re.compile(
    r"\b(?:include[sd]?|cover(?:s|ed)?|licen[sc]e[sd]?|grant(?:s|ed)?|extend(?:s|ed)? to|"
    r"entitled to|use|access to)\s+|授予|有权使用|包括|涵盖|包含|许可(?:使用)?|扩展至", re.I)
_BROAD = re.compile(
    r"^(?:(?:the|such|these|those|any|other|all|entire|whole|additional|new|combined|"
    r"bundled|related|different|replacement|successor|future|each|every|and|its)\s+){1,7}"
    r"(?:[\w-]+\s+){0,3}(?:services?|features?|programs?|applications?|systems?|tools?|"
    r"functionality|modules?|products?|packages?|platforms?|software|components?|contents?|"
    r"resources?|libraries|datasets?)\b|"
    r"^(?:该|此|新|其他|其余|相关|新增|未来|附加|全部|所有|整[个套]|配套|捆绑|组合){1,5}"
    r"[^，。；]{0,9}(?:服务|功能|系统|平台|产品|组件|软件|资源|模块|内容)", re.I)
_EXPANSION = re.compile(
    r"\b(?:all|any|entire|whole|additional|other|combined|bundled|each|every|future)\b|"
    r"其他|其余|未来|附加|全部|所有|整[个套]|捆绑|组合", re.I)
_NARROW = re.compile(
    r"\b(?:only|solely|limited to|restricted to|exclusively|except for|does not include)"
    r"\b[^.!?;]{0,72}\b(?:features?|modules?|products?|services?|functions?|functionality|"
    r"materials?|contents?|works?|data|tools?|purposes?|components?|versions?|resources?)\b|"
    r"(?:仅限|只限|仅供|仅为|只可|不包括|仅可|限于|不得使用|仅适用)[^。；]{0,38}"
    r"(?:功能|模块|产品|服务|目的|内容|数据|版本|资源|组件)", re.I)


def inspect_text(text):
    """Flag candidate tensions only. No effect on permissions without human review."""
    narrow = _NARROW.search(text)
    if not narrow:
        return []
    cues = []
    for verb in _VERB.finditer(text):
        broad = _BROAD.match(text[verb.end():verb.end()+135])
        if not broad or not _EXPANSION.search(broad[0]):
            continue
        start, end = verb.start(), verb.end()+broad.end()
        if narrow.start() <= start < narrow.end():
            continue
        # Access qualified at the same place does not itself purport to grant use.
        if re.search(r"\baccess to\b|访问|接入", text[max(0,start-12):end], re.I):
            if re.match(r"\s*(?:solely|only|exclusively|仅|只)", text[end:end+24], re.I):
                continue
        if cues and start < cues[-1][1]:
            continue
        cues.append((start,end))
    # Enumerated objects need not repeat the leading grant verb on each item.
    # A "whole" or "entire" noun phrase may follow a parenthetical condition.
    for match in re.finditer(r"\b(?:the\s+)?(?:whole|entire)\s+|整(?:个|套)",text,re.I):
        start=match.start()
        broad=_BROAD.match(text[start:start+135])
        if not broad or any(x<=start<y for x,y in cues):
            continue
        before=text[max(0,start-350):start]
        if not _VERB.search(before) or re.search(r"\baccess to\s*$|访问\s*$",before,re.I):
            continue
        cues.append((start,start+broad.end()))
    if not cues:
        return []
    cues.sort()
    return [dict(question="逐项核对整体授权与限定语是否指向同一行为和对象。访问权是否被解释为使用权？",
                 effect="范围用语 " + "、".join(text[x:y] for x,y in cues[:5]) +
                        "。限制用语 " + narrow[0] + "。请核对条件和适用顺序，暂不认定矛盾。")]


# A prohibition can stand alone, so its presence is a reason to examine
# permissions, not a finding of contradictory language in a proposed edit.
# Require a licensing object for ordinary verbs such as "use" and "access".
_ZH_OBJECT = (
    r"(?:服务(?!费|款)|功能|模块|软件|系统|平台|工具|组件|产品|接口|API|源代码|"
    r"模型|素材库|素材|数据库|数据集|数据|资源|内容|作品|地图|商标|标识|图片库)")
_ZH_TARGET = r"[^，。；！？,;.!?\n]{0,20}?" + _ZH_OBJECT
_ZH_PROHIBITION = re.compile(
    r"(?:不得|禁止|严禁|不可|不允许|无权)\s*"
    r"(?:(?:擅自|自行|单独|继续|直接或间接|以任何方式|在[^，。；\n]{1,12}?[前后内外中])\s*)?"
    r"(?:(?:使用|访问|接入|调用)" + _ZH_TARGET +
    r"|(?:将|把)" + _ZH_TARGET + r"(?:用于|用作)"
    r"|(?:(?:将|把|向|对)[^，。；！？,;.!?\n]{1,24}?)?(?:转许可|再许可|分许可|转授权))", re.I)
_EN_OBJECT = (
    r"(?:services?(?!\s+fees?\b)|features?|functions?|tools?|modules?|products?|platforms?|"
    r"software|systems?|components?|models?|APIs?|source code|assets?|materials?|librar(?:y|ies)|"
    r"data(?:bases?|sets?)?|resources?|content|works?|maps?|trademarks?|logos?)\b")
_EN_TARGET = r"(?:[\w’'-]+\s+){0,5}" + _EN_OBJECT
_EN_PROHIBITION = re.compile(
    r"\b(?:(?:(?:shall|must|may|can|do)\s+not|cannot|not\s+(?:permitted|allowed|authori[sz]ed)\s+to|"
    r"(?:is|are)\s+(?:prohibited|forbidden)\s+from|no)\s+"
    r"(?:(?:directly|indirectly|separately|independently)\s+)?"
    r"(?:sub-?licen[cs](?:e|es|ing)\b|(?:use|using|access(?:ing)?)\s+" + _EN_TARGET + r")"
    r"|(?:sub-?licen[cs]ing|(?:use\s+of|access\s+to)\s+" + _EN_TARGET +
    r")\s+is\s+(?:prohibited|forbidden|not\s+permitted)\b"
    r"|" + _EN_OBJECT + r"\s+(?:shall|must|may)\s+not\s+be\s+(?:used|accessed|sub-?licen[cs]ed)\b)", re.I)


def inspect_prohibition(text):
    """Return one review prompt per paragraph, never an inferred rule."""
    match = _ZH_PROHIBITION.search(text) or _EN_PROHIBITION.search(text)
    if not match:
        return []
    return [dict(question="禁止条款针对哪些对象及行为？请分别核对访问、使用和转许可的条件与例外。",
                 effect="请核对原文“" + match[0][:120] + "”及相关授权条款。仅凭此处用语不认定冲突。")]


def _flag(row, field):
    v = row.get(field)
    need(type(v) is bool, "expected boolean for "+field)
    return v


def _conditions(row):
    facts = row.get("when")
    need(isinstance(facts, dict), "provide explicit condition map")
    for k in facts:
        token(k)
        _flag(facts,k)
    return facts


def _bool(x):
    return "true" if x else "false"


def _vec(items):
    return "[" + ",".join(items) + "]"


def _row(*items):
    return "⟨" + ",".join(items) + "⟩"


def evaluate(data):
    """Return finite findings and closed expressions independently checked by Lean."""
    need(isinstance(data, dict) and label(data.get("scope")), "missing licence scope")
    scope = data["scope"]
    blockers, witnesses, outcomes, proofs = [], [], [], []

    def evidence(x, name):
        need(isinstance(x,dict) and label(x.get("source")), "missing evidence for "+name)
        if not _flag(x,"verified"):
            blockers.append([name,"unverified"])

    def records(name):
        rows = data.get(name)
        need(isinstance(rows,list) and rows, "missing "+name)
        ordered = {}
        for x in rows:
            need(isinstance(x,dict), "invalid "+name)
            key = token(x.get("id"))
            need(key not in ordered, "duplicate "+name)
            evidence(x, name+"/"+key)
            ordered[key]=x
        return ordered

    features, scenarios, rules = (records(k) for k in ("features","scenarios","rules"))
    feature_ids = {k:str(i) for i,k in enumerate(features,1)}
    rule_ids = {k:str(i) for i,k in enumerate(rules,1)}
    for f in features.values():
        _flag(f,"original")
    keys=set()
    for r in rules.values():
        need(r.get("scope")==scope, "rule outside reviewed scope")
        need(r.get("action") in _ACTIONS and r.get("kind") in _KINDS, "unknown action or kind")
        _flag(r,"operative")
        keys.update(_conditions(r))
        m=r.get("features")
        need(m in ("original","all") or (isinstance(m,list) and m and
             all(isinstance(k,str) and k in features for k in m) and len(m)==len(set(m))),
             "unknown or repeated features")
    for s in scenarios.values():
        keys_s=_conditions(s)
        if not keys.issubset(keys_s):
            blockers.append([s["id"],"conditions not established",sorted(keys-keys_s.keys())])
    fact_ids = {k:str(i) for i,k in enumerate(sorted(keys),1)}

    def fact_map(facts):
        return _vec("("+i+","+_bool(facts[k])+")" for k,i in fact_ids.items() if k in facts)

    def rule_code(k,r):
        m=r["features"]
        reach=(".named "+_vec(feature_ids[v] for v in m)) if isinstance(m,list) else "."+m
        return _row(rule_ids[k],"1","."+r["kind"],"."+r["action"],reach,
                    fact_map(r["when"]),_bool(r["operative"]),_bool(r["verified"]))

    rule_codebook=_vec(rule_code(k,r) for k,r in rules.items())
    edges=data.get("overrides",[])
    need(isinstance(edges,list), "malformed priorities")
    higher,lower,edge_codes=set(),set(),[]
    for e in edges:
        evidence(e,"override")
        need(e.get("scope")==scope, "replacement outside reviewed scope")
        w,l=token(e.get("winner")),token(e.get("loser"))
        need(w in rules and l in rules and w!=l and l not in lower, "bad or multiple replacements")
        win,lose=rules[w],rules[l]
        need(win["action"]==lose["action"] and "price" not in (win["kind"],lose["kind"]),
             "cannot override another action with a price or different action")
        higher.add(w)
        lower.add(l)
        if not _flag(e,"authorized"):
            blockers.append([w,l,"missing replacement authority"])
        edge_codes.append(_row(rule_ids[w],rule_ids[l],"1",_bool(e["authorized"]),_bool(e["verified"])))
    need(not (higher & lower),"resolve replacement chains or cycles before checking")
    replacement_code=_vec(edge_codes)

    def included(r,f):
        reach=r["features"]
        return reach=="all" or (f["original"] if reach=="original" else f["id"] in reach)

    def refs(ids):
        return _vec(rule_ids[k] for k in ids)

    tested=set()
    results={}
    for sid,s in scenarios.items():
        sc=_row("1",fact_map(s["when"]))
        if not s["verified"] or not keys.issubset(s["when"]):
            continue
        for action in _ACTIONS:
            live={k:r for k,r in rules.items() if r["action"]==action and r["operative"]
                  and r["verified"] and r["when"].items() <= s["when"].items()}
            tested.update(live)
            for e in edges:
                if e["verified"] and e["authorized"] and e["winner"] in live:
                    live.pop(e["loser"],None)
            for fid,f in features.items():
                if not f["verified"]:
                    continue
                gs=[k for k,r in live.items() if r["kind"]=="grant" and included(r,f)]
                # Keep all exclusion IDs in source order, as in Rights.inspectFeature.
                ls=[k for k,r in live.items()
                    if (r["kind"]=="limit" and not included(r,f))
                    or (r["kind"]=="forbid" and included(r,f))]
                state=("conflict" if ls else "permitted") if gs else ("excluded" if ls else "unknown")
                row=dict(scenario=sid,action=action,feature=fid,grants=gs,limits=ls,status=state)
                outcomes.append(row)
                results[(sid,action,fid)] = state
                if state=="conflict":
                    blockers.append([sid,action,fid,"conflict"])
                    witnesses.append(dict(row,when=s["when"],sources={k:rules[k]["source"] for k in gs+ls}))
                ft=_row(feature_ids[fid],_bool(f["original"]))
                answer=_row(refs(gs),refs(ls),"."+state)
                proofs.append("example : Rights.inspectFeature "+sc+" ."+action+" "+
                              rule_codebook+" "+replacement_code+" "+ft+" = "+answer+" := by decide")
    if not any(rules[k]["kind"]!="price" for k in tested):
        blockers.append(["no operative scope rule"])
    required=data.get("required",[])
    need(isinstance(required,list),"expected list of required effects")
    for q in required:
        need(isinstance(q,dict) and q.get("status") in ("permitted","excluded"),"required status")
        key=(q.get("scenario"),q.get("action"),q.get("feature"))
        need(all(isinstance(x,str) for x in key) and key[0] in scenarios and
             key[1] in _ACTIONS and key[2] in features,"unknown required effect")
        if results.get(key)!=q["status"]:
            blockers.append([*key,"required effect not established",q["status"]])
    return dict(status="review" if blockers else "checked",blockers=blockers,witnesses=witnesses,
                outcomes=outcomes,untested_rules=sorted({k for k,v in rules.items() if v["operative"]}-tested)),proofs
