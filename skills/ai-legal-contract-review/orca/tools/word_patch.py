"""Apply exact, local, tracked phrase edits to a transitional Word document.

Only this module creates files. It grants no approval. No external relationships
are dereferenced. Unsupported targets and ambiguous edits fail before writing.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
from difflib import SequenceMatcher
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from xml.dom import minidom as dom
from xml.parsers.expat import ExpatError
from zipfile import BadZipFile, ZipFile

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MAIN = "word/document.xml"
INLINE = {"ins", "del"}
PROPERTY = {"rPrChange", "pPrChange", "sectPrChange", "tblPrChange", "tcPrChange",
            "trPrChange", "tblGridChange", "tblPrExChange"}
SPECIAL = {"tab": "\t", "br": "\n", "cr": "\n", "noBreakHyphen": "‑", "softHyphen": "\xad"}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def name(e):
    return e.localName if e.namespaceURI == W else ""


def children(e):
    return [x for x in e.childNodes if x.nodeType == x.ELEMENT_NODE]


def text(e):
    return "".join(n.data for n in e.childNodes if n.nodeType in (n.TEXT_NODE, n.CDATA_SECTION_NODE))


def view(el, reject=()):
    """Accept older inline revisions. Optionally reject only the supplied new IDs."""
    k = name(el)
    if k in {"pPr", "rPr", "drawing", "pict", "object", "instrText"}:
        return ""
    if k in INLINE and ((k == "del") != (el.getAttributeNS(W,"id") in reject)):
        return ""
    if k in ("t", "delText"):
        return text(el)
    if k in SPECIAL:
        return SPECIAL[k]
    return "".join(view(x, reject) for x in children(el) if name(x) != "p")


def paragraphs(doc):
    bodies = doc.getElementsByTagNameNS(W, "body")
    require(len(bodies) == 1, "expected one Word body")
    return {f"p{i}":p for i,p in enumerate(bodies[0].getElementsByTagNameNS(W, "p"), 1)}


def plain_run(r):
    nodes = children(r)
    return (name(r) == "r" and any(name(n) == "t" for n in nodes)
            and all(name(n) in ("t", "rPr") for n in nodes)
            and not any(name(n) in ("vanish", "webHidden", "rPrChange", "specVanish")
                        for n in r.getElementsByTagName("*")))


def segment(r, value, deleted=False):
    new = r.cloneNode(False)
    for item in children(r):
        if name(item) == "rPr":
            new.appendChild(item.cloneNode(True))
    n = r.ownerDocument.createElementNS(W, "w:delText" if deleted else "w:t")
    n.setAttribute("xml:space", "preserve")
    n.appendChild(r.ownerDocument.createTextNode(value))
    new.appendChild(n)
    return new


def tokens(a):
    # Keep CJK ideographs separately editable. Preserve all whitespace verbatim.
    return re.findall(r"[A-Za-z0-9_]+|\s+|[^A-Za-z0-9_\s]", a)


def replace_at(p, start, old, new, revision):
    end = start + len(old)
    pos = 0
    hits = []
    for i, r in enumerate(children(p)):
        val = view(r)
        if val and start < pos+len(val) and end > pos:
            require(plain_run(r), "edit overlaps existing revision, field or nonplain run")
            require(not hits or i == hits[-1][0]+1, "edit crosses a non-text marker")
            hits.append((i, r, pos, val))
        pos += len(val)
    require(hits and view(p)[start:end] == old, "span changed during replacement")
    first = hits[0][1]
    def add(node):
        p.insertBefore(node, first)
    def pieces(lo, hi, deleted=False):
        for _,r,base,val in hits:
            a, b = max(lo,base), min(hi,base+len(val))
            if b > a:
                yield segment(r,val[a-base:b-base],deleted)
    for n in pieces(hits[0][2],start):
        add(n)
    a, b = tokens(old), tokens(new)
    offsets = [start]
    for token in a:
        offsets.append(offsets[-1]+len(token))
    for op,i,j,u,v in SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        left,right = offsets[i],offsets[j]
        if op == "equal":
            for n in pieces(left,right):
                add(n)
        if op in ("delete","replace"):
            add(revision("del", pieces(left,right,True)))
        if op in ("insert","replace"):
            style = next((r for _,r,base,val in hits if base <= left < base+len(val)),hits[-1][1])
            add(revision("ins", [segment(style, "".join(b[u:v]))]))
    for n in pieces(end,hits[-1][2]+len(hits[-1][3])):
        add(n)
    for _,r,_,_ in hits:
        p.removeChild(r)


def accept(doc):
    changed = False
    for e in reversed(list(doc.getElementsByTagName("*"))):
        k = name(e)
        if k in PROPERTY or k in ("del","trackRevisions"):
            e.parentNode.removeChild(e)
        elif k == "ins":
            for child in list(e.childNodes):
                e.parentNode.insertBefore(child,e)
            e.parentNode.removeChild(e)
        else:
            continue
        changed = True
    return changed


def parse(xml):
    require(b"<!DOCTYPE" not in xml.replace(b"\x00",b"").upper(), "DTD not supported")
    doc = dom.parseString(xml)
    # Report all incompatible revision classes, since fixing the first one
    # alone may still leave paragraph or row deletions that change the clean
    # document. Never print the text, authors, comments or source identifiers.
    unsupported = defaultdict(int)
    first_error = None
    for e in doc.getElementsByTagName("*"):
        k = name(e)
        if k in INLINE:
            parent = name(e.parentNode)
            if parent not in ("p","hyperlink"):
                first_error = first_error or "nested or structural revision"
                kind = {"trPr": "table row", "sdtContent": "content control"}.get(parent, "structural")
                if parent == "rPr" and name(e.parentNode.parentNode) == "pPr":
                    kind = "paragraph mark"
                unsupported[kind + " " + k] += 1
            elif not all(name(r) == "r" for r in children(e)):
                first_error = first_error or "complex existing revision"
                unsupported["complex inline " + k] += 1
        elif k.startswith("move") or k in ("cellDel","cellIns","cellMerge","numberingChange",
                                           "conflictIns","conflictDel","altChunk"):
            first_error = first_error or "complex revision or imported content"
            unsupported["move, structural conflict or import"] += 1
    if unsupported:
        counts = ", ".join(f"{kind}={count}" for kind, count in sorted(unsupported.items()))
        raise ValueError(f"{first_error} ({counts}). Review existing revisions in Word before editing.")
    return doc


def encode(doc):
    return doc.toxml(encoding="UTF-8", standalone=True)


def load(package):
    require(len(package) <= 64*1024**2, "input exceeds package size limit")
    with ZipFile(BytesIO(package)) as z:
        entries = z.infolist()
        names = {n.filename.casefold() for n in entries}
        require(len(names)==len(entries)<=4096 and MAIN in z.namelist(), "invalid Word archive")
        require(sum(i.file_size for i in entries) <= 128*1024**2, "archive too large")
        require(not any(n.startswith("_xmlsignatures/") or n.endswith("vbaproject.bin") for n in names),
                "signed or macro package")
        return {i.filename:z.read(i) for i in entries}


def archive(parts):
    out = BytesIO()
    with ZipFile(out,"w",compression=8) as z:
        for k,v in parts.items():
            z.writestr(k,v)
    return out.getvalue()


def patch(original, patches, revised, clean, author="Legal Review", original_sha256=None):
    src,red,final = map(Path,(original,revised,clean))
    require(len({f.resolve() for f in (src,red,final)})==3, "three distinct paths required")
    require(not red.exists() and not final.exists(), "output already exists")
    require(isinstance(author,str) and author.strip() and len(author)<=128, "invalid author")
    require(isinstance(patches,list) and 0<len(patches)<=200, "expected a nonempty edit list")
    require(src.stat().st_size<=64*1024**2, "input exceeds package size limit")
    raw = src.read_bytes()
    digest = sha256(raw).hexdigest()
    require(original_sha256 is None or original_sha256==digest, "unexpected original digest")
    parts = load(raw)
    docs = {k:parse(xml) for k,xml in parts.items() if k.startswith("word/") and k.endswith(".xml")}
    doc = docs[MAIN]
    require(doc.documentElement.getAttribute("xmlns:w")==W, "expected transitional w namespace")
    next_id = max((int(v) for d in docs.values() for n in d.getElementsByTagName("*")
                   if (v:=n.getAttributeNS(W,"id")).isascii() and v.isdecimal()),default=0)+1
    ids = []
    date = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    def revision(kind,runs):
        rid = str(next_id+len(ids))
        ids.append(rid)
        mark = doc.createElementNS(W,"w:"+kind)
        for k,v in (("id",rid),("author",author),("date",date)):
            mark.setAttributeNS(W,"w:"+k,v)
        for r in runs:
            mark.appendChild(r)
        return mark
    pp = paragraphs(doc)
    expected = {k:view(p) for k,p in pp.items()}
    before = dict(expected)
    jobs = defaultdict(list)
    for edit in patches:
        require(isinstance(edit,dict) and set(edit)=={"paragraph","old","new"}, "invalid edit keys")
        pid,old,new = (edit[k] for k in ("paragraph","old","new"))
        require(isinstance(pid,str) and pid in pp, "missing paragraph")
        require(all(isinstance(v,str) and len(v)<=4096 and not re.search(r"[\x00-\x1f]",v)
                    for v in (old,new)) and old and old!=new, "invalid phrase")
        p = pp[pid]
        ancestor = p.parentNode
        while name(ancestor) in ("tbl","tc","tr"):
            ancestor = ancestor.parentNode
        require(name(ancestor)=="body",pid+" is not ordinary body or table text")
        require(not any(name(e) in ("fldChar","fldSimple","instrText","sdt","p","sym")
                        or e.localName=="AlternateContent" for e in p.getElementsByTagName("*")),
                pid+" contains fields or complex text")
        start = before[pid].find(old)
        require(start>=0 and before[pid].find(old,start+1)<0,pid+" missing or ambiguous phrase")
        jobs[pid].append((start,old,new))
    for pid,changes in jobs.items():
        limit = len(before[pid])
        for start,old,new in sorted(changes,reverse=True):
            require(start+len(old)<=limit,pid+" overlapping edits")
            replace_at(pp[pid],start,old,new,revision)
            expected[pid] = expected[pid][:start]+new+expected[pid][start+len(old):]
            limit=start
    parts[MAIN]=encode(doc)
    marked=parse(parts[MAIN])
    require({k:view(p,ids) for k,p in paragraphs(marked).items()}==before, "rollback failed")
    require({k:view(p) for k,p in paragraphs(marked).items()}==expected, "projection mismatch")
    redbytes = archive(parts)
    for k,tree in docs.items():
        if accept(tree):
            parts[k]=encode(tree)
    require({k:view(p) for k,p in paragraphs(parse(parts[MAIN])).items()}==expected, "clean mismatch")
    cleanbytes=archive(parts)
    written=[]
    try:
        for path,data in [(red,redbytes),(final,cleanbytes)]:
            with path.open("xb") as f:
                written.append(path)
                f.write(data)
    except OSError:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    return dict(original_sha256=digest,revised_sha256=sha256(redbytes).hexdigest(),
                clean_sha256=sha256(cleanbytes).hexdigest(),phrases=len(patches),
                paragraphs=list(jobs),revision_ids=ids,rollback_verified=True,
                visible_text_verified=True,legal_approval=False)


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("original","edits","revised","clean"):
        a.add_argument(n,type=Path)
    a.add_argument("--author",default="Legal Review")
    a.add_argument("--original-sha256")
    args=a.parse_args()
    try:
        edits=json.loads(args.edits.read_text(encoding="utf-8"))
        result=patch(args.original,edits,args.revised,args.clean,args.author,args.original_sha256)
    except (OSError,ValueError,KeyError,ExpatError,RuntimeError,BadZipFile) as exc:
        a.error(str(exc))
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
