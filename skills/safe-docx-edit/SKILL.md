---
name: safe-docx-edit
description: "Safely modify .docx files by injecting content via direct ZIP string manipulation, preserving tracked changes, formatting, and byte-level integrity. Use when python-docx or lxml would corrupt the file."
---

# Safe DOCX Edit

## When to Use This Skill

Use this skill whenever you need to **modify an existing .docx file** and any of the following apply:
- The document contains **tracked changes** (revisions/insertions/deletions)
- The document has **complex formatting** that must be preserved exactly
- Previous attempts with `python-docx` resulted in **corrupted files** that Word cannot open
- You need to **append content** (e.g., an appendix, new clauses) to an existing contract or document

## Why python-docx and lxml Corrupt Files

| Library | Root Cause |
|---------|-----------|
| **python-docx `.save()`** | Re-serializes ALL XML via lxml, which changes quote style (`"` → `'`), line endings (`\r\n` → `\n`), namespace declarations, and can break tracked change markers |
| **lxml `etree.tostring()`** | Adds redundant `xmlns:w=` declarations on injected child elements; changes XML declaration format |
| **Modifying existing paragraphs** | Paragraphs with tracked changes (`<w:ins>`, `<w:del>`) contain complex XML that breaks when cleared or modified via `.clear()` or direct child removal |
| **python-docx re-compression** | `zipfile.ZipFile('w', ZIP_DEFLATED)` re-compresses all entries with different deflate parameters, changing every file's compressed bytes |

## The Solution: 3-Step Safe Edit

### Step 1: Read original XML as raw string
```python
import zipfile
with zipfile.ZipFile('original.docx', 'r') as z:
    doc_xml = z.read('word/document.xml').decode('utf-8')
```

### Step 2: Build new XML as plain strings and inject via string insertion
```python
# Build XML paragraphs as raw strings — NO lxml, NO python-docx
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'

def make_paragraph(text, bold=False):
    escaped = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    rpr = '<w:rPr><w:b/><w:bCs/></w:rPr>' if bold else ''
    return f'<w:p><w:r>{rpr}<w:t xml:space="preserve">{escaped}</w:t></w:r></w:p>'

# Inject before </w:body> (i.e., before <w:sectPr)
new_content = '\r\n'.join([make_paragraph('New text here')])
idx = doc_xml.rfind('<w:sectPr')
new_xml = doc_xml[:idx] + new_content + '\r\n' + doc_xml[idx:]

# Write modified XML to temp file
import os
os.makedirs('/tmp/word', exist_ok=True)
with open('/tmp/word/document.xml', 'wb') as f:
    f.write(new_xml.encode('utf-8'))
```

### Step 3: Update ZIP using system `zip` command (preserves all other entries byte-for-byte)
```bash
# Copy original file (byte-for-byte)
cp original.docx output.docx

# Update ONLY document.xml — all other ZIP entries remain untouched
cd /tmp && zip /path/to/output.docx word/document.xml
```

## Critical Rules

1. **NEVER use python-docx `.save()`** on files with tracked changes
2. **NEVER use lxml `etree.tostring()`** to serialize the final output — it changes quotes, line endings, and namespaces
3. **NEVER modify existing paragraphs** — only APPEND new content or INSERT before `<w:sectPr`
4. **ALWAYS use `\r\n`** line endings in injected XML (matching Word's format)
5. **ALWAYS use system `zip` command** to update the archive (not Python's zipfile for writing)
6. **ALWAYS escape XML entities** in text: `&` → `&amp;`, `<` → `&lt;`, `>` → `&gt;`
7. **New XML elements inherit namespaces** from the root `<w:document>` — do NOT add `xmlns:w=` on child elements

## Font Matching

Before injecting content, detect the document's fonts:

```python
import zipfile
from lxml import etree  # OK for READ-ONLY analysis

with zipfile.ZipFile('original.docx', 'r') as z:
    doc_bytes = z.read('word/document.xml')

tree = etree.fromstring(doc_bytes)
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'

# Find font from first content paragraph's run
for p in tree.iter(f'{{{W}}}p'):
    for r in p.iter(f'{{{W}}}r'):
        rFonts = r.find(f'.//{{{W}}}rFonts')
        if rFonts is not None:
            font = rFonts.get(f'{{{W}}}eastAsia', 'unknown')
            print(f"Font: {font}")
            break
    break
```

Then use the detected font in your `<w:rPr>`:
```xml
<w:rPr>
  <w:rFonts w:ascii="楷体" w:eastAsia="楷体" w:hAnsi="楷体" w:cs="楷体"/>
</w:rPr>
```

## Common XML Patterns

### Page break
```xml
<w:p><w:r><w:br w:type="page"/></w:r></w:p>
```

### Plain text paragraph
```xml
<w:p><w:r><w:rPr>FONT_RPR_HERE</w:rPr><w:t xml:space="preserve">Text here</w:t></w:r></w:p>
```

### Bold paragraph
```xml
<w:p><w:r><w:rPr>FONT_RPR<w:b/><w:bCs/></w:rPr><w:t xml:space="preserve">Bold text</w:t></w:r></w:p>
```

### Centered paragraph
```xml
<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:rPr>...</w:rPr><w:t>Centered</w:t></w:r></w:p>
```

### Font size (in half-points: 24 = 12pt, 28 = 14pt, 21 = 10.5pt)
```xml
<w:sz w:val="24"/><w:szCs w:val="24"/>
```

### Empty paragraph (spacing)
```xml
<w:p/>
```

## Validation Checklist

After generating the file, always verify:

```python
import zipfile
from lxml import etree  # OK for read-only validation

f = 'output.docx'

# 1. ZIP integrity
with zipfile.ZipFile(f, 'r') as z:
    assert z.testzip() is None, "ZIP corrupt"

# 2. XML well-formed
with zipfile.ZipFile(f, 'r') as z:
    etree.fromstring(z.read('word/document.xml'))

# 3. Tracked changes preserved
with zipfile.ZipFile(f, 'r') as z:
    tree = etree.fromstring(z.read('word/document.xml'))
    W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    ins = len(tree.findall(f'.//{{{W}}}ins'))
    dels = len(tree.findall(f'.//{{{W}}}del'))
    print(f"Tracked changes: {ins} ins, {dels} del")

# 4. Content present
with zipfile.ZipFile(f, 'r') as z:
    doc = z.read('word/document.xml').decode()
    assert 'YOUR_KEY_TEXT' in doc
```

## Complete Example: Append an Appendix to a Contract

See `scripts/safe_docx_append.py` for a complete working example.

```bash
python scripts/safe_docx_append.py \
  --input contract.docx \
  --output contract_final.docx \
  --title "附件一：服务执行计划" \
  --items "1. 第一条内容" "2. 第二条内容"
```
