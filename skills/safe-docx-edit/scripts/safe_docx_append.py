#!/usr/bin/env python3
"""
Safe DOCX Append — Append content to .docx files without corrupting tracked changes.

Uses direct ZIP string manipulation instead of python-docx/lxml serialization.

Usage:
    python safe_docx_append.py --input in.docx --output out.docx --title "附件一" --items "1. xxx" "2. yyy"
    python safe_docx_append.py --input in.docx --output out.docx --content content.txt
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from lxml import etree  # Read-only: font detection + validation only


# ──────────────────────── Font Detection ────────────────────────

def detect_font(docx_path: str) -> dict:
    """Detect the dominant font used in a .docx file (read-only)."""
    W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    with zipfile.ZipFile(docx_path, 'r') as z:
        tree = etree.fromstring(z.read('word/document.xml'))

    font_counts = {}
    for rFonts in tree.iter(f'{{{W}}}rFonts'):
        name = rFonts.get(f'{{{W}}}eastAsia') or rFonts.get(f'{{{W}}}ascii')
        if name:
            font_counts[name] = font_counts.get(name, 0) + 1

    if not font_counts:
        return {'ascii': 'Times New Roman', 'eastAsia': '宋体',
                'hAnsi': 'Times New Roman', 'cs': 'Times New Roman'}

    dominant = max(font_counts, key=font_counts.get)
    return {'ascii': dominant, 'eastAsia': dominant,
            'hAnsi': dominant, 'cs': dominant}


def detect_body_size(docx_path: str) -> str:
    """Detect the most common body text font size (in half-points)."""
    W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    with zipfile.ZipFile(docx_path, 'r') as z:
        tree = etree.fromstring(z.read('word/document.xml'))

    size_counts = {}
    for sz in tree.iter(f'{{{W}}}sz'):
        val = sz.get(f'{{{W}}}val')
        if val:
            size_counts[val] = size_counts.get(val, 0) + 1

    if not size_counts:
        return '21'  # default 10.5pt
    return max(size_counts, key=size_counts.get)


# ──────────────────────── XML Builders ────────────────────────

def _esc(text: str) -> str:
    """Escape XML entities."""
    return (text
            .replace('&', '&amp;')
            .replace('<', '&lt;')
            .replace('>', '&gt;')
            .replace('"', '&quot;'))


def build_rpr(font: dict, bold: bool = False, size: str = None) -> str:
    """Build a <w:rPr> element string."""
    parts = []
    parts.append(f'<w:rFonts w:ascii="{font["ascii"]}" '
                 f'w:eastAsia="{font["eastAsia"]}" '
                 f'w:hAnsi="{font["hAnsi"]}" '
                 f'w:cs="{font["cs"]}"/>')
    if bold:
        parts.append('<w:b/><w:bCs/>')
    if size:
        parts.append(f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>')
    return '<w:rPr>' + ''.join(parts) + '</w:rPr>'


def make_page_break() -> str:
    return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


def make_empty_para() -> str:
    return '<w:p/>'


def make_para(text: str, font: dict, bold: bool = False,
              center: bool = False, size: str = None) -> str:
    """Build a complete <w:p> element string."""
    escaped = _esc(text)
    ppr = '<w:pPr><w:jc w:val="center"/></w:pPr>' if center else ''
    rpr = build_rpr(font, bold=bold, size=size)
    return (f'<w:p>{ppr}'
            f'<w:r>{rpr}<w:t xml:space="preserve">{escaped}</w:t></w:r>'
            f'</w:p>')


# ──────────────────────── Core Logic ────────────────────────

def inject_content(docx_path: str, output_path: str, xml_parts: list[str]):
    """
    Inject XML paragraph strings into a .docx file.

    1. Read original document.xml as raw string
    2. Insert new XML before <w:sectPr (end of body)
    3. Copy original .docx, update only document.xml via system `zip`
    """
    # Step 1: Read raw XML
    with zipfile.ZipFile(docx_path, 'r') as z:
        doc_xml = z.read('word/document.xml').decode('utf-8')

    # Step 2: Build injection string and insert
    injection = '\r\n'.join(xml_parts)
    idx = doc_xml.rfind('<w:sectPr')
    if idx == -1:
        raise ValueError("Cannot find <w:sectPr in document.xml")

    new_xml = doc_xml[:idx] + injection + '\r\n' + doc_xml[idx:]

    # Step 3: Write modified XML to temp location
    tmpdir = tempfile.mkdtemp()
    word_dir = os.path.join(tmpdir, 'word')
    os.makedirs(word_dir)
    xml_path = os.path.join(word_dir, 'document.xml')
    with open(xml_path, 'wb') as f:
        f.write(new_xml.encode('utf-8'))

    # Step 4: Copy original file, update via system zip
    abs_output = os.path.abspath(output_path)
    shutil.copy2(docx_path, abs_output)

    result = subprocess.run(
        ['zip', abs_output, 'word/document.xml'],
        cwd=tmpdir, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"zip command failed: {result.stderr}")

    # Cleanup
    shutil.rmtree(tmpdir)
    return abs_output


# ──────────────────────── Validation ────────────────────────

def validate(docx_path: str, original_path: str = None):
    """Validate the output .docx file."""
    W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    errors = []

    # 1. ZIP integrity
    with zipfile.ZipFile(docx_path, 'r') as z:
        bad = z.testzip()
        if bad:
            errors.append(f"ZIP corrupt at {bad}")

    # 2. XML well-formed
    with zipfile.ZipFile(docx_path, 'r') as z:
        try:
            tree = etree.fromstring(z.read('word/document.xml'))
        except etree.XMLSyntaxError as e:
            errors.append(f"XML parse error: {e}")
            return errors

    # 3. Tracked changes preserved (if original provided)
    if original_path:
        with zipfile.ZipFile(original_path, 'r') as z:
            orig_tree = etree.fromstring(z.read('word/document.xml'))
        orig_ins = len(orig_tree.findall(f'.//{{{W}}}ins'))
        orig_del = len(orig_tree.findall(f'.//{{{W}}}del'))
        new_ins = len(tree.findall(f'.//{{{W}}}ins'))
        new_del = len(tree.findall(f'.//{{{W}}}del'))
        if new_ins != orig_ins or new_del != orig_del:
            errors.append(
                f"Tracked changes mismatch: "
                f"orig={orig_ins}/{orig_del}, new={new_ins}/{new_del}"
            )

    # 4. Non-document.xml files identical (if original provided)
    if original_path:
        with zipfile.ZipFile(original_path, 'r') as zo:
            with zipfile.ZipFile(docx_path, 'r') as zn:
                for name in zo.namelist():
                    if name != 'word/document.xml':
                        if zo.read(name) != zn.read(name):
                            errors.append(f"File modified: {name}")

    return errors


# ──────────────────────── CLI ────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description='Safely append content to .docx files'
    )
    parser.add_argument('--input', '-i', required=True, help='Input .docx file')
    parser.add_argument('--output', '-o', required=True, help='Output .docx file')
    parser.add_argument('--title', '-t', help='Appendix title (centered, bold)')
    parser.add_argument('--preamble', help='Preamble text after title')
    parser.add_argument('--sections', nargs='+',
                        help='Section titles (bold)')
    parser.add_argument('--items', nargs='+',
                        help='Item texts (plain)')
    parser.add_argument('--content', help='Read items from file (one per line)')
    parser.add_argument('--page-break', action='store_true', default=True,
                        help='Add page break before content (default: true)')
    parser.add_argument('--validate', action='store_true', default=True,
                        help='Validate output (default: true)')
    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f"Error: {args.input} not found", file=sys.stderr)
        sys.exit(1)

    # Detect font
    font = detect_font(args.input)
    body_size = detect_body_size(args.input)
    title_size = str(int(body_size) + 3)  # slightly larger for titles
    big_title_size = str(int(body_size) + 7)  # for main title

    print(f"Detected font: {font['eastAsia']}, body size: {body_size} half-pts")

    # Build XML parts
    parts = []

    if args.page_break:
        parts.append(make_page_break())

    if args.title:
        parts.append(make_para(args.title, font, bold=True,
                               center=True, size=big_title_size))
        parts.append(make_empty_para())

    if args.preamble:
        parts.append(make_para(args.preamble, font))

    # Read items from file or args
    items = []
    if args.content:
        with open(args.content) as f:
            items = [line.strip() for line in f if line.strip()]
    elif args.items:
        items = args.items

    for item in items:
        # Lines starting with ## are section headers
        if item.startswith('## '):
            parts.append(make_empty_para())
            parts.append(make_para(item[3:], font, bold=True, size=title_size))
        else:
            parts.append(make_para(item, font))

    if not parts:
        print("Error: No content to add", file=sys.stderr)
        sys.exit(1)

    # Inject
    output = inject_content(args.input, args.output, parts)
    print(f"Output: {output} ({os.path.getsize(output):,} bytes)")

    # Validate
    if args.validate:
        errors = validate(output, args.input)
        if errors:
            print("VALIDATION ERRORS:")
            for e in errors:
                print(f"  - {e}")
            sys.exit(1)
        else:
            print("Validation: PASSED")


if __name__ == '__main__':
    main()
