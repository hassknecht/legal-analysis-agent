"""Read-only comparison of inline revisions in the main Word document.

Scope: transitional word/document.xml, ordered paragraphs (including tables),
plain runs and hyperlink text. No rendering, package validation, comparison of
formatting, numbering, link targets, comments, headers, footers or other parts.
Moves, fields, content controls, drawings, nested and structural revisions need
human review. Revision metadata records continuity, not proof of authorship.
"""
from pathlib import Path
import re
import struct
from typing import NamedTuple
import xml.etree.ElementTree as ET
import zipfile
import zlib


_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MAIN = "word/document.xml"
_MIB = 1024 * 1024
_MAX_XML = 8 * _MIB
_BLOCKS = {"body": {"p", "tbl"}, "tbl": {"tr"}, "tr": {"tc"}, "tc": {"p", "tbl"}}
_PROPERTIES = {"pPr", "rPr", "tblPr", "tblGrid", "trPr", "tcPr", "tblPrEx", "sectPr"}
_MARKERS = {"bookmarkStart", "bookmarkEnd", "proofErr", "permStart", "permEnd",
            "commentRangeStart", "commentRangeEnd", "commentReference", "lastRenderedPageBreak"}
_SPECIAL = {"tab": "\t", "br": "\n", "cr": "\n", "noBreakHyphen": "\u2011", "softHyphen": "\xad"}


class _Issue(Exception):
    """Report only stable codes and locators, never raw parser errors or file paths."""

    def __init__(self, code, locator=None):
        self.code = code
        self.locator = locator


class _BoundedTree(ET.TreeBuilder):
    def __init__(self):
        super().__init__()
        self.depth = self.count = 0

    def doctype(self, name, pubid, system):
        raise _Issue("unsupported_docx")

    def start(self, tag, attrs):
        self.count += 1
        self.depth += 1
        if self.count > 150_000 or self.depth > 64:
            raise _Issue("docx_limit")
        return super().start(tag, attrs)

    def end(self, tag):
        self.depth -= 1
        return super().end(tag)


def _main_xml(path):
    # Never extract files, load auxiliary parts or follow relationships.
    with Path(path).open("rb") as source:
        if source.seek(0, 2) > 32 * _MIB:
            raise _Issue("docx_limit")
        with zipfile.ZipFile(source) as package:
            entries = package.infolist()
            if len(entries) > 4096 or sum(e.file_size for e in entries) > 128 * _MIB:
                raise _Issue("docx_limit")
            if len({e.filename.casefold() for e in entries}) != len(entries):
                raise _Issue("invalid_docx")
            info = package.getinfo(_MAIN)
            if info.file_size > _MAX_XML:
                raise _Issue("docx_limit")
            if info.flag_bits & 1 or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise _Issue("unsupported_docx")
            with package.open(info) as stream:
                data = stream.read(_MAX_XML + 1)
    if len(data) > _MAX_XML:
        raise _Issue("docx_limit")
    return data


def _body(path):
    """Return the bounded main body or raise _Issue without document content."""
    try:
        root = ET.fromstring(_main_xml(path), parser=ET.XMLParser(target=_BoundedTree()))
    except (OSError, ValueError, LookupError, RuntimeError, EOFError, struct.error,
            ET.ParseError, zipfile.BadZipFile, zlib.error) as exc:
        raise _Issue("invalid_docx") from exc
    if root.tag != _W + "document" or len(root) != 1 or root[0].tag != _W + "body":
        raise _Issue("unsupported_docx")
    return root[0]


def _content(parent):
    """Ignore formatting only after ruling out property and paragraph-mark revisions."""
    if (parent.text or "").strip():
        raise _Issue("unsupported_docx")
    for child in parent:
        if not child.tag.startswith(_W) or (child.tail or "").strip():
            raise _Issue("unsupported_docx")
        tag = child.tag[len(_W):]
        if tag in _PROPERTIES:
            for sub in child.iter():
                name = sub.tag.rsplit("}", 1)[-1]
                if (name in {"ins", "del", "cellIns", "cellDel", "cellMerge", "numberingChange",
                             "p", "r", "t", "delText"} or name.startswith("move")
                        or name.endswith("Change") or (sub.text or "").strip()):
                    raise _Issue("unsupported_docx")
        elif tag in _MARKERS and not len(child) and not (child.text or "").strip():
            continue
        else:
            yield tag, child


def _run(run, deleted):
    for tag, node in _content(run):
        if len(node):
            raise _Issue("unsupported_docx")
        if tag == ("delText" if deleted else "t"):
            yield node.text or ""
        elif tag in _SPECIAL and not node.text and node.get(_W + "type", "textWrapping") == "textWrapping":
            yield _SPECIAL[tag]
        else:
            raise _Issue("unsupported_docx")


class _Revision(NamedTuple):
    kind: str
    number: int
    attrs: dict
    text: str


def _inline(parent, seen, revision=None):
    for tag, node in _content(parent):
        if tag == "r":
            yield from _run(node, revision == "del")
        elif tag == "hyperlink":
            yield from _inline(node, seen, revision)
        elif tag in {"ins", "del"} and revision is None:
            raw = node.get(_W + "id", "")
            if not re.fullmatch(r"[0-9]{1,10}", raw) or not node.get(_W + "author", "").strip():
                raise _Issue("ambiguous_revision")
            number = int(raw)
            if number in seen:
                raise _Issue("ambiguous_revision")
            seen.add(number)
            text = "".join(_inline(node, seen, tag))
            if not text:
                raise _Issue("ambiguous_revision")
            yield _Revision(tag, number, node.attrib, text)
        else:
            raise _Issue("unsupported_docx")


class _Paragraph(NamedTuple):
    baseline: str
    accepted: str
    old: list
    removed: int
    inserted: int


def _project(parts, old_ids):
    """Reject only fresh revisions to reconstruct the original accepted text."""
    baseline, accepted, old = [], [], []
    offset = removed = inserted = 0
    for part in parts:
        if isinstance(part, _Revision):
            if old_ids is None or part.number in old_ids:
                # Anchor in the restored text so edits before an old mark do not move it.
                old.append((offset, part))
                if part.kind == "del":
                    continue
                part = part.text
            elif part.kind == "ins":
                inserted += len(part.text)
                accepted.append(part.text)
                continue
            else:
                removed += len(part.text)
                baseline.append(part.text)
                offset += len(part.text)
                continue
        baseline.append(part)
        accepted.append(part)
        offset += len(part)
    return _Paragraph("".join(baseline), "".join(accepted), old, removed, inserted)


def _check_fixed_layout(body):
    """Keep exact table order, current widths and any no-op grid history.

    Only a duplicate of the current grid may be accepted automatically.
    Normalize these narrow cases in memory, after verification. The normal
    unsupported-content checks still run on every other node.
    """
    grids, histories, breaks = [], [], []
    def widths(grid):
        if (grid.tag != _W+"tblGrid" or grid.attrib or not len(grid)
                or (grid.text or "").strip() or (grid.tail or "").strip()):
            raise _Issue("unsupported_docx")
        for col in grid:
            if (col.tag != _W+"gridCol" or set(col.attrib) != {_W+"w"} or len(col)
                    or not re.fullmatch(r"[0-9]{1,10}", col.get(_W+"w", ""))
                    or (col.text or "").strip() or (col.tail or "").strip()):
                raise _Issue("unsupported_docx")
        return tuple(col.get(_W+"w") for col in grid)

    for table in body.iter(_W+"tbl"):
        nodes = table.findall(_W+"tblGrid")
        if len(nodes) > 1:
            raise _Issue("unsupported_docx")
        history = None
        if nodes:
            grid = nodes[0]
            changes = grid.findall(_W+"tblGridChange")
            if changes:
                change = changes[0]
                if (len(changes) != 1 or grid[-1] is not change or len(change) != 1
                        or set(change.attrib) != {_W+"id"}
                        or not re.fullmatch(r"[0-9]{1,10}", change.get(_W+"id", ""))
                        or (change.text or "").strip() or (change.tail or "").strip()):
                    raise _Issue("unsupported_docx")
                grid.remove(change)
                if widths(change[0]) != widths(grid):
                    raise _Issue("unsupported_docx")
                history = change.get(_W+"id")
            grids.append(widths(grid))
        else:
            grids.append(None)
        histories.append(history)

    # A page break is acceptable only in an otherwise empty paragraph and
    # only if that same physical paragraph retains it in all three copies.
    for n, para in enumerate(body.iter(_W+"p"), 1):
        runs = [e for e in para if e.tag != _W+"pPr"]
        if runs and all(r.tag == _W+"r" for r in runs):
            parts = [e for r in runs for e in r if e.tag != _W+"rPr"]
            if (len(parts) == 1 and parts[0].tag == _W+"br"
                    and parts[0].attrib == {_W+"type":"page"}
                    and not len(parts[0]) and not (parts[0].text or "").strip()
                    and not (parts[0].tail or "").strip()):
                breaks.append(n)
                next(r for r in runs if parts[0] in r).remove(parts[0])
    return grids, histories, breaks


def _read(path, role, old_ids=None):
    paragraphs, shape, seen = [], [], set()

    def visit(block, parent):
        for tag, node in _content(parent):
            if tag not in _BLOCKS[block]:
                raise _Issue("unsupported_docx")
            shape.append(tag)
            if tag == "p":
                try:
                    paragraphs.append(_project(_inline(node, seen), old_ids))
                except _Issue as exc:
                    raise _Issue(exc.code, f"p{len(paragraphs) + 1}") from exc
            else:
                visit(tag, node)
                shape.append("/" + tag)

    try:
        body = _body(path)
        fixed = _check_fixed_layout(body)
        visit("body", body)
        if not paragraphs:
            raise _Issue("unsupported_docx")
    except _Issue as exc:
        raise _Issue(exc.code, exc.locator or role) from exc
    return paragraphs, shape, seen, fixed


def inspect_docx(original, revised, clean=None) -> dict:
    """Compare local file paths, returning changed paragraphs and review flags.

    Paragraph IDs count all body paragraphs in document order, starting at p1.
    Lengths count Unicode code points in new tracked changes, even net-zero edits.
    A flag blocks reliance on the result. Never infer alignment across structural
    changes or count a damaged pre-existing annotation as a new edit.
    """
    rows, flags = [], []
    try:
        source, shape, ids, fixed = _read(original, "original")
        draft, layout, _, copied = _read(revised, "revised", ids)
        if shape != layout or copied != fixed:
            raise _Issue("structure_mismatch", "revised")
        for n, (a, b) in enumerate(zip(source, draft), 1):
            pid = f"p{n}"
            if a.old != b.old:
                flags.append({"code": "old_revision_changed", "id": pid})
                continue
            tracked = b.removed or b.inserted
            if a.accepted != b.baseline:
                flags.append({"code": "silent_edit" if tracked else "missing_tracking", "id": pid})
            if tracked or a.accepted != b.accepted:
                rows.append(dict(id=pid, before=a.accepted, after=b.accepted,
                                 removed=b.removed, inserted=b.inserted))
        if clean is not None:
            final, layout, _, copied = _read(clean, "clean")
            accepted = (fixed[0], [None] * len(fixed[1]), fixed[2])
            if shape != layout or copied != accepted:
                raise _Issue("structure_mismatch", "clean")
            for n, (b, c) in enumerate(zip(draft, final), 1):
                if c.old:
                    flags.append({"code": "clean_has_revisions", "id": f"p{n}"})
                if c.accepted != b.accepted:
                    flags.append({"code": "clean_text_mismatch", "id": f"p{n}"})
    except _Issue as exc:
        flags.append({"code": exc.code, "id": exc.locator})
    return {"paragraphs": rows, "flags": flags}
