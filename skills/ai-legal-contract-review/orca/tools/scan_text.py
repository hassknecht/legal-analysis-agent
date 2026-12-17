"""Read-only review aids for whole documents, including paragraphs with no edits.

Run: python3 tools/scan_text.py FILE [FILE ...]
Exit 0 means scanned (there may be alerts), 1 requires a separate extraction or
manual comparison, 2 means unreadable input. Never infer legal approval.
The report includes verbatim excerpts and must stay with the case.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile
from zlib import error as CompressionError

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
W_STRICT = "{http://purl.oclc.org/ooxml/wordprocessingml/main}"
TEXT_LIMIT = 16 * 1024 * 1024
DOCX_LIMIT = 64 * 1024 * 1024

# A cue is an invitation to inspect the clause and its references. It does not
# classify an obligation, establish assent, or recommend changing any text.
TOPICS = {
    "onward_license": r"\b(?:sub[- ]?licen[cs](?:e[sd]?|ing)|sub[- ]?licen[cs]able)\b|再许可|分许可|转授权|转许可",
    "third_party_use": r"\b(?:provide|allow|permit|make available)\b[^.;]{0,100}\b(?:third[ -]part(?:y|ies)|contractors?|affiliates?)\b[^.;]{0,38}\b(?:access|use)\b|(?:向|允许|许可)[^。；]{0,25}(?:第三方|关联方|承包商)[^。；]{0,30}(?:使用|接入|访问)",
    "public_content": r"\bpublicly (?:disclose|display|distribute|share|publish)\b[^.;]{0,38}\b(?:content|outputs?|materials?|works?)\b|公开(?:展示|披露|传播|发布)[^。；]{0,16}(?:内容|作品|成果|输出)",
    "permission": r"\b(?:grants?|granted|licen[cs](?:e[sd]?|ing)|sublicen[cs]\w*|authori[zs]\w+|permits?|permitted|permissions?|consents?|approvals?|entitled|may|rights?)\b|授权|许可|批准|同意|有权|转授|允许",
    "scope": r"\b(?:any|all|solely|only|entire|limitations?|restrictions?|unlimited|scope|worldwide|affiliates?|third[ -]part(?:y|ies)|successors?|replacements?|usage|quotas?|credits?)\b|范围|全部|所有|任何|仅限|仅供|不受限|不限|第三方|关联方|额度|用量|积分",
    "charges": r"\b(?:charges?|fees?|additional|free|pricing|prices?|costs?|overage|surcharges?|payable|payment|royalt(?:y|ies))\b|收费|费用|付费|免费|价款|另付|无偿|超额|成本",
    "inclusion": r"\b(?:includ\w+|deemed|inclusion|extend(?:s|ed)?|incorporat\w+|bundl\w+|renam\w+|inseparable|separat\w+)\b|包括|包含|视为|涵盖|纳入|捆绑|合并|更名|不可分",
    "exception": r"\b(?:except\w*|unless|notwithstanding|without|subject to|provided that|other than|if|excluding|excluded|to the extent|as amended)\b|除非|除外|但书|但是|尽管|另有|不包括|前提|条件|例外|如有|若",
    "duration": r"\b(?:terms?|renew\w*|terminat\w*|expir\w*|perpetu\w*|surviv\w*|days?|months?|years?|effective date|duration|following|until)\b|期限|有效期|生效|届满|续期|续约|终止|解除|持续|永久|工作日|日内|到期",
}
TOPICS = {name: re.compile(expr, re.I) for name, expr in TOPICS.items()}

# Cues deliberately avoid most proper names, abbreviations, decimals, ellipses
# and numbered labels. Split phrases need human inspection across paragraphs.
FORMS = {
    "joined_words": re.compile(
        r"\b(?:a|an|the|any|such|in|on|of|to|for|as|and|or|by|here|there|that|where|under|is|are|with)[A-Z][a-z]{2,}\b"
        r"|\b[a-z]{3,}(?:The|Any|All|Each|If|Unless|This|That|Where|For|Payment|Pricing|Services|Terms|Fees|Scope|License|Rights|Subject|Notwithstanding)\b"
    ),
    "missing_space": re.compile(r"[a-z]{2}[.!?](?=[A-Z][a-z])"),
    "leading_punctuation": re.compile(r"^(?:[。；，、：！？,;:!?]|\.(?![.\d]))"),
    "repeated_punctuation": re.compile(r"(?:[,;:，；、。]{2,}|(?<!\.)\.\.(?!\.))"),
    "broken_start": re.compile(
        r"^(?:in|at|of|to|for|on|by|from|with|and|or)\s+(?:shall|will|should|may|must|is|are|has|have)\b"
        r"|^(?:shall|will|must|is deemed to)\s+\w"
    ),
    "dangling_end": re.compile(
        r"(?:\b(?:and|or|the|to|by|from|shall|will|must|including|subject to|provided that)|"
        r"(?:以及|并且|应当|包括但不限于|则应|或者|但不得))$"
    ),
}
URI = re.compile(r"(?:\b(?:https?://|www\.)|(?<!\S)\S+@)\S+", re.I)
CLAUSE = re.compile(r"\b(?:shall|may|will|must|is|are|means|agrees?|agreed)\b|[应须将]|不得|可以", re.I)


def excerpt(text, pos):
    return text[max(pos - 38, 0):pos + 86]


def inspect_line(pid, text, result):
    # Preserve offsets on the visible, left-trimmed paragraph.
    visible = URI.sub(lambda m: " " * len(m.group()), text)
    def flag(code, off):
        result["alerts"].append({"id": pid, "code": code, "offset": off,
                                 "excerpt": excerpt(text, off)})
    for code, pattern in FORMS.items():
        match = pattern.search(visible)
        if match:
            flag(code, match.start())
    if (len(text) >= 100 and re.search(r"[A-Za-z\u4e00-\u9fff]$", visible)
            and CLAUSE.search(visible) and not FORMS["dangling_end"].search(visible)):
        flag("possible_truncation", len(text)-1)
    for left, right in ("()", "（）", "[]", "“”", "《》", "【】"):
        if visible.count(left) != visible.count(right):
            flag("uneven_delimiters", max(visible.rfind(left), visible.rfind(right)))
            break
    hits = {topic: m.start() for topic, regex in TOPICS.items() if (m := regex.search(visible))}
    if hits:
        result["anchors"].append({"id": pid, "topics": list(hits), "offsets": hits,
                                  "excerpt": excerpt(text, min(hits.values())),
                                  "rights": {k:excerpt(text,v) for k,v in hits.items() if
                                             k in ("onward_license","third_party_use","public_content")}})


def extract_docx(data, result):
    """Project standard inline revisions. Count body paragraphs including empty cells."""
    with ZipFile(BytesIO(data)) as archive:
        part = "word/document.xml"
        if archive.namelist().count(part) != 1 or archive.getinfo(part).file_size > TEXT_LIMIT:
            raise ValueError("Missing, ambiguous or oversized main document.")
        xml = archive.read(part)
    if b"<!DOCTYPE" in xml.replace(b"\x00", b"").upper():
        raise ValueError("DTD not accepted.")
    root = ET.fromstring(xml)
    ns = W_STRICT if root.tag == W_STRICT+"document" else W
    body = root.find(ns+"body")
    if body is None:
        raise ValueError("No document body.")
    result["projection"] = "docx_inline_accepted"
    result["limitations"].append("仅投影正文及表格的行内修订。另查版式、页眉页脚、批注、脚注及图形。")
    excluded = {"del", "moveFrom", "pPr", "rPr", "tblPr", "trPr", "tcPr", "drawing",
                "pict", "object", "txbxContent", "altChunk", "delText", "instrText"}
    extra = {"fldChar", "fldSimple", "instrText", "txbxContent", "altChunk", "sym",
             "vanish", "webHidden", "cellDel", "cellMerge", "oMath", "AlternateContent"}
    tags = {el.tag.rsplit("}", 1)[-1] for el in body.iter()}
    if tags & extra or any(body.find(".//"+ns+prop+"//"+ns+"del") is not None
                            for prop in ("pPr", "trPr")):
        result["status"] = "manual"
        result["limitations"].append("含字段、隐藏内容、段落标记修订或复杂结构。须另用排版软件接受修订后核对原件。")
    ids = {p: f"p{i}" for i, p in enumerate(body.iter(ns+"p"), 1)}
    # Iterative walk avoids recursion and duplicate extraction of text boxes.
    def walk(start):
        stack = [start]
        while stack:
            node = stack.pop()
            tag = node.tag.removeprefix(ns)
            if tag in excluded or node.tag.endswith("}AlternateContent"):
                continue
            if tag == "tr" and node.find(ns+"trPr/"+ns+"del") is not None:
                continue
            if tag == "tc" and node.find(ns+"tcPr/"+ns+"cellDel") is not None:
                continue
            yield tag, node
            if tag != "p" or start is node:
                stack.extend(reversed(node))
    special = {"tab": "\t", "br": "\n", "cr": "\n", "noBreakHyphen": "‑"}
    for tag, p in walk(body):
        if tag == "p":
            text = "".join((n.text or "") if k == "t" else special.get(k, "")
                           for k, n in walk(p))
            yield ids[p], text


def scan(path):
    path = Path(path)
    report = dict(file=path.name, sha256=None, status="scanned", paragraph_count=0,
                  alerts=[], anchors=[], limitations=[], semantic_verified=False)
    try:
        suffix = path.suffix.lower()
        if not path.is_file():
            raise ValueError("Not a regular file.")
        if suffix == ".pdf":
            digest = sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1048576), b""):
                    digest.update(chunk)
            report["sha256"] = digest.hexdigest()
            report["status"] = "manual"
            report["limitations"].append("请逐页核对 PDF，提取正文或做 OCR 后扫描文本，并回对表格、签字和页码。")
            return report
        if suffix not in (".txt", ".text", ".md", ".docx"):
            raise ValueError("Expected DOCX, UTF-8 plain text, Markdown or PDF.")
        limit = DOCX_LIMIT if suffix == ".docx" else TEXT_LIMIT
        if path.stat().st_size > limit:
            raise ValueError("Not a file or exceeds size limit.")
        data = path.read_bytes()
        report["sha256"] = sha256(data).hexdigest()
        if suffix == ".docx":
            rows = extract_docx(data, report)
        else:
            report["projection"] = "utf8_lines"
            rows = ((f"L{i}", line) for i, line in enumerate(data.decode("utf-8-sig").splitlines(), 1))
        for pid, raw in rows:
            text = raw.strip()
            if text:
                report["paragraph_count"] += 1
                inspect_line(pid, text, report)
        if not report["paragraph_count"]:
            report["status"] = "manual"
            report["limitations"].append("未提取到可核对文字。请核对原件。")
    except (OSError, ValueError, BadZipFile, ET.ParseError, RuntimeError, NotImplementedError,
            LookupError, EOFError, CompressionError) as exc:
        report["status"] = "invalid"
        report["limitations"].append(type(exc).__name__ + " 请核对文件类型、编码及可读性。")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    files = [scan(path) for path in args.files]
    print(json.dumps({"semantic_verified": False, "files": files}, ensure_ascii=False, indent=2))
    return max({"scanned": 0, "manual": 1, "invalid": 2}[r["status"]] for r in files)


if __name__ == "__main__":
    raise SystemExit(main())
