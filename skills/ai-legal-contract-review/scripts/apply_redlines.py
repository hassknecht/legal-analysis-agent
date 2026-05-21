#!/usr/bin/env python3
"""
apply_redlines.py - Generate a Word document with tracked changes (redlines).

Takes an original .docx and a redlines JSON file, produces a new .docx with
proper OOXML tracked changes (w:ins / w:del) that appear in Word's Review mode.
The original document formatting is fully preserved.

Usage:
    python apply_redlines.py <original.docx> <redlines.json> [output.docx]

If output path is omitted, defaults to <original>_redlined.docx

JSON format:
{
  "redlines": [
    {
      "operation": "replace",          // replace | delete | insert_after
      "section": "Section 10.2",       // for reference only
      "original": "three (3) months",  // exact text to find
      "replacement": "twelve (12) months",
      "tier": "P0",                    // optional metadata
      "rationale": "Below market standard",
      "fallback": "six (6) months"
    }
  ]
}

Dependencies: pip install python-docx lxml
"""

import json
import sys
import copy
import os
from datetime import datetime, timezone
from pathlib import Path

from lxml import etree
from docx import Document

# OOXML namespaces
NSMAP = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
}
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

# Revision metadata
AUTHOR = "AI Legal Contract Review"
REVISION_ID_START = 100


def make_revision_attrs(rev_id: int) -> dict:
    """Create standard revision attributes."""
    return {
        f"{W}id": str(rev_id),
        f"{W}author": AUTHOR,
        f"{W}date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def make_del_element(text: str, rev_id: int, rpr_elem=None) -> etree._Element:
    """Create a w:del element wrapping w:r > w:delText."""
    del_elem = etree.SubElement(
        etree.Element("dummy"), f"{W}del", make_revision_attrs(rev_id)
    )
    # detach from dummy
    del_elem.getparent().remove(del_elem)

    run = etree.SubElement(del_elem, f"{W}r")
    if rpr_elem is not None:
        run.append(copy.deepcopy(rpr_elem))
    del_text = etree.SubElement(run, f"{W}delText")
    del_text.set(
        "{http://www.w3.org/XML/1998/namespace}space", "preserve"
    )
    del_text.text = text
    return del_elem


def make_ins_element(text: str, rev_id: int, rpr_elem=None) -> etree._Element:
    """Create a w:ins element wrapping w:r > w:t."""
    ins_elem = etree.SubElement(
        etree.Element("dummy"), f"{W}ins", make_revision_attrs(rev_id)
    )
    ins_elem.getparent().remove(ins_elem)

    run = etree.SubElement(ins_elem, f"{W}r")
    if rpr_elem is not None:
        run.append(copy.deepcopy(rpr_elem))
    t_elem = etree.SubElement(run, f"{W}t")
    t_elem.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t_elem.text = text
    return ins_elem


def get_paragraph_text(para_elem) -> str:
    """Extract full text from a paragraph element."""
    texts = []
    for t in para_elem.iter(f"{W}t"):
        if t.text:
            texts.append(t.text)
    return "".join(texts)


def get_run_text(run_elem) -> str:
    """Extract text from a single run element."""
    texts = []
    for t in run_elem.iter(f"{W}t"):
        if t.text:
            texts.append(t.text)
    return "".join(texts)


def get_run_rpr(run_elem):
    """Get the rPr (run properties) element from a run, if any."""
    rpr = run_elem.find(f"{W}rPr")
    return rpr


def find_and_replace_in_paragraph(para_elem, original: str, replacement: str,
                                   rev_id_base: int) -> bool:
    """
    Find `original` text in paragraph runs and replace with tracked changes.
    Returns True if replacement was made.

    Strategy:
    1. Concatenate all run texts to find the target string position.
    2. Map character positions back to specific runs.
    3. Replace affected runs with w:del (original) + w:ins (replacement).
    """
    runs = para_elem.findall(f".//{W}r")
    if not runs:
        return False

    # Build character-to-run mapping
    char_map = []  # [(run_elem, char_index_in_run)]
    full_text = ""
    for run in runs:
        run_text = get_run_text(run)
        for i, ch in enumerate(run_text):
            char_map.append((run, i))
        full_text += run_text

    # Find the target text
    start_pos = full_text.find(original)
    if start_pos == -1:
        return False

    end_pos = start_pos + len(original)

    # Identify affected runs
    if not char_map:
        return False

    # Get run properties from the first affected run for formatting preservation
    first_affected_run = char_map[start_pos][0]
    rpr = get_run_rpr(first_affected_run)

    # Collect runs that are affected (fully or partially)
    affected_runs = []
    run_boundaries = []  # (run_elem, run_start_in_fulltext, run_end_in_fulltext)

    pos = 0
    for run in runs:
        run_text = get_run_text(run)
        run_len = len(run_text)
        run_start = pos
        run_end = pos + run_len
        pos = run_end

        # Check if this run overlaps with the target range
        if run_end > start_pos and run_start < end_pos:
            affected_runs.append(run)
            run_boundaries.append((run, run_start, run_end))

    if not affected_runs:
        return False

    # Determine the insertion point (before the first affected run)
    first_affected = affected_runs[0]
    parent = first_affected.getparent()
    insert_index = list(parent).index(first_affected)

    # Handle partial runs: text before and after the target in boundary runs
    first_run_start = run_boundaries[0][1]
    last_run_end = run_boundaries[-1][2]

    prefix_text = full_text[first_run_start:start_pos]
    suffix_text = full_text[end_pos:last_run_end]

    # Remove all affected runs
    for run in affected_runs:
        if run.getparent() is not None:
            run.getparent().remove(run)

    # Insert: prefix run (if any) + w:del + w:ins + suffix run (if any)
    current_index = insert_index

    # Prefix (unmodified text before the target in the first affected run)
    if prefix_text:
        prefix_run = etree.Element(f"{W}r")
        if rpr is not None:
            prefix_run.append(copy.deepcopy(rpr))
        prefix_t = etree.SubElement(prefix_run, f"{W}t")
        prefix_t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        prefix_t.text = prefix_text
        parent.insert(current_index, prefix_run)
        current_index += 1

    # w:del (the original text as deletion)
    del_elem = make_del_element(original, rev_id_base, rpr)
    parent.insert(current_index, del_elem)
    current_index += 1

    # w:ins (the replacement text as insertion) — skip for "delete" operations
    if replacement is not None:
        ins_elem = make_ins_element(replacement, rev_id_base + 1, rpr)
        parent.insert(current_index, ins_elem)
        current_index += 1

    # Suffix (unmodified text after the target in the last affected run)
    if suffix_text:
        suffix_run = etree.Element(f"{W}r")
        if rpr is not None:
            suffix_run.append(copy.deepcopy(rpr))
        suffix_t = etree.SubElement(suffix_run, f"{W}t")
        suffix_t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        suffix_t.text = suffix_text
        parent.insert(current_index, suffix_run)

    return True


def find_paragraph_containing(body, text: str):
    """Find the first paragraph element containing the given text."""
    for para in body.iter(f"{W}p"):
        if text in get_paragraph_text(para):
            return para
    return None


def insert_after_paragraph(body, anchor_text: str, new_text: str,
                           rev_id: int) -> bool:
    """Insert a new paragraph after the one containing anchor_text, as tracked insertion."""
    anchor_para = find_paragraph_containing(body, anchor_text)
    if anchor_para is None:
        return False

    parent = anchor_para.getparent()
    index = list(parent).index(anchor_para)

    # Create w:ins wrapping an entire paragraph
    ins_elem = etree.Element(f"{W}ins", make_revision_attrs(rev_id))
    new_para = etree.SubElement(ins_elem, f"{W}p")
    new_run = etree.SubElement(new_para, f"{W}r")
    new_t = etree.SubElement(new_run, f"{W}t")
    new_t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    new_t.text = new_text

    parent.insert(index + 1, ins_elem)
    return True


def apply_redlines(doc_path: str, redlines_json: str, output_path: str) -> dict:
    """
    Apply redlines to a document.

    Returns a summary dict with applied/skipped counts and details.
    """
    # Load redlines
    with open(redlines_json, "r", encoding="utf-8") as f:
        data = json.load(f)

    redlines = data.get("redlines", [])
    if not redlines:
        return {"error": "No redlines found in JSON file"}

    # Load document
    doc = Document(doc_path)
    body = doc.element.body

    results = {"applied": [], "skipped": [], "total": len(redlines)}
    rev_id = REVISION_ID_START

    for i, redline in enumerate(redlines):
        op = redline.get("operation", "replace")
        original = redline.get("original", "")
        replacement = redline.get("replacement", "")
        section = redline.get("section", f"Redline #{i+1}")

        success = False

        if op == "replace":
            if not original:
                results["skipped"].append({
                    "index": i, "section": section,
                    "reason": "Missing 'original' text"
                })
                continue

            # Search all paragraphs (including in tables, headers, footers)
            for para in body.iter(f"{W}p"):
                para_text = get_paragraph_text(para)
                if original in para_text:
                    success = find_and_replace_in_paragraph(
                        para, original, replacement, rev_id
                    )
                    if success:
                        break

        elif op == "delete":
            if not original:
                results["skipped"].append({
                    "index": i, "section": section,
                    "reason": "Missing 'original' text"
                })
                continue

            for para in body.iter(f"{W}p"):
                para_text = get_paragraph_text(para)
                if original in para_text:
                    success = find_and_replace_in_paragraph(
                        para, original, None, rev_id
                    )
                    if success:
                        break

        elif op == "insert_after":
            anchor = redline.get("anchor", redline.get("original", ""))
            if not anchor or not replacement:
                results["skipped"].append({
                    "index": i, "section": section,
                    "reason": "Missing 'anchor' or 'replacement' text"
                })
                continue
            success = insert_after_paragraph(body, anchor, replacement, rev_id)

        else:
            results["skipped"].append({
                "index": i, "section": section,
                "reason": f"Unknown operation: {op}"
            })
            continue

        if success:
            results["applied"].append({
                "index": i, "section": section, "operation": op
            })
            rev_id += 2  # Each replacement uses 2 IDs (del + ins)
        else:
            results["skipped"].append({
                "index": i, "section": section,
                "reason": f"Text not found: '{original[:60]}...'" if len(original) > 60
                          else f"Text not found: '{original}'"
            })

    # Save
    doc.save(output_path)

    results["output_path"] = output_path
    results["applied_count"] = len(results["applied"])
    results["skipped_count"] = len(results["skipped"])

    return results


def main():
    if len(sys.argv) < 3:
        print("Usage: python apply_redlines.py <original.docx> <redlines.json> [output.docx]")
        print()
        print("Generates a Word document with tracked changes from a redlines JSON file.")
        print("The original document formatting is fully preserved.")
        print()
        print("JSON format:")
        print('  {"redlines": [{"operation": "replace", "original": "old text",')
        print('    "replacement": "new text", "section": "Section 1.1"}]}')
        print()
        print("Operations: replace, delete, insert_after")
        sys.exit(1)

    doc_path = sys.argv[1]
    json_path = sys.argv[2]

    if not os.path.exists(doc_path):
        print(f"Error: Document not found: {doc_path}")
        sys.exit(1)
    if not os.path.exists(json_path):
        print(f"Error: JSON file not found: {json_path}")
        sys.exit(1)

    if len(sys.argv) >= 4:
        output_path = sys.argv[3]
    else:
        stem = Path(doc_path).stem
        output_path = str(Path(doc_path).parent / f"{stem}_redlined.docx")

    print(f"Applying redlines...")
    print(f"  Original:  {doc_path}")
    print(f"  Redlines:  {json_path}")
    print(f"  Output:    {output_path}")
    print()

    results = apply_redlines(doc_path, json_path, output_path)

    if "error" in results:
        print(f"Error: {results['error']}")
        sys.exit(1)

    print(f"Results:")
    print(f"  Total redlines:   {results['total']}")
    print(f"  Applied:          {results['applied_count']}")
    print(f"  Skipped:          {results['skipped_count']}")
    print()

    if results["applied"]:
        print("Applied:")
        for item in results["applied"]:
            print(f"  ✅ [{item['operation']}] {item['section']}")

    if results["skipped"]:
        print("Skipped:")
        for item in results["skipped"]:
            print(f"  ⚠️  {item['section']}: {item['reason']}")

    print(f"\nOutput saved to: {output_path}")


if __name__ == "__main__":
    main()
