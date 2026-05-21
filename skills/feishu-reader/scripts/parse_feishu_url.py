#!/usr/bin/env python3
"""
飞书 URL 解析器 — 从飞书链接中提取 token 和类型信息。
Usage: python parse_feishu_url.py <url>
"""
import sys, json, re
from urllib.parse import urlparse, parse_qs

def parse_feishu_url(url: str) -> dict:
    result = {"url": url, "token": None, "type": None, "app_token": None,
              "table_id": None, "view_id": None, "is_valid": False}
    try:
        parsed = urlparse(url)
        path = parsed.path.strip("/")
        parts = path.split("/")
        if not any(d in (parsed.hostname or "") for d in ["feishu.cn", "larksuite.com", "lark.wiki"]):
            result["error"] = f"Not a Feishu domain: {parsed.hostname}"
            return result
        type_map = {"docx": "docx", "docs": "doc", "sheets": "sheet", "base": "bitable",
                    "wiki": "wiki", "mindnote": "mindnote", "slides": "slides", "file": "file", "drive": "folder"}
        if len(parts) >= 3 and parts[0] == "drive" and parts[1] == "folder":
            result.update(type="folder", token=parts[2], is_valid=True)
        elif len(parts) >= 2 and parts[0] in type_map:
            result.update(type=type_map[parts[0]], token=parts[1].split("?")[0], is_valid=True)
        if result["type"] == "bitable" and result["token"]:
            result["app_token"] = result["token"]
            q = parse_qs(parsed.query)
            if "table" in q: result["table_id"] = q["table"][0]
            frag = parsed.fragment
            if frag:
                m = re.search(r"tbl\w+", frag)
                if m: result["table_id"] = m.group()
                m = re.search(r"vew\w+", frag)
                if m: result["view_id"] = m.group()
    except Exception as e:
        result["error"] = str(e)
    return result

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python parse_feishu_url.py <url>"); sys.exit(1)
    results = [parse_feishu_url(u) for u in sys.argv[1:]]
    print(json.dumps(results[0] if len(results) == 1 else results, ensure_ascii=False, indent=2))
