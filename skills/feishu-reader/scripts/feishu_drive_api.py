#!/usr/bin/env python3
"""
飞书云盘 API 客户端 — 通过 Open API 读取飞书云盘文件夹、文档、表格内容。
无需浏览器登录，完全自动化。

Usage:
  python feishu_drive_api.py list-folder <folder_token>
  python feishu_drive_api.py read-doc <document_id>
  python feishu_drive_api.py download <file_token> [--output <path>]
  python feishu_drive_api.py file-info <file_token>
  python feishu_drive_api.py check-permissions
  python feishu_drive_api.py from-url <feishu_url>

Environment variables (auto-detected from lark-mcp process if not set):
  FEISHU_APP_ID       - Feishu app ID
  FEISHU_APP_SECRET   - Feishu app secret
  FEISHU_USER_TOKEN   - User access token (optional, for user-level access)
"""

import argparse
import json
import os
import re
import subprocess
import sys
from urllib.parse import urlparse, parse_qs
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


# ──────────────────────────────────────────
# Credential Management
# ──────────────────────────────────────────

def _extract_from_lark_mcp():
    """Extract app_id, app_secret, user_token from running lark-mcp process."""
    try:
        result = subprocess.run(
            ["ps", "aux"], capture_output=True, text=True, timeout=5
        )
        for line in result.stdout.split("\n"):
            if "lark-mcp" not in line or "grep" in line:
                continue
            # Extract -a <app_id>
            m_app = re.search(r"-a\s+(\S+)", line)
            # Extract -s <app_secret>
            m_secret = re.search(r"-s\s+(\S+)", line)
            # Extract -u <user_token>
            m_user = re.search(r"-u\s+(\S+)", line)
            if m_app and m_secret:
                return {
                    "app_id": m_app.group(1),
                    "app_secret": m_secret.group(1),
                    "user_token": m_user.group(1) if m_user else None,
                }
    except Exception:
        pass
    return None


def get_credentials():
    """Get Feishu credentials from env vars or lark-mcp process."""
    app_id = os.environ.get("FEISHU_APP_ID")
    app_secret = os.environ.get("FEISHU_APP_SECRET")
    user_token = os.environ.get("FEISHU_USER_TOKEN")

    if not app_id or not app_secret:
        extracted = _extract_from_lark_mcp()
        if extracted:
            app_id = app_id or extracted["app_id"]
            app_secret = app_secret or extracted["app_secret"]
            user_token = user_token or extracted.get("user_token")

    if not app_id or not app_secret:
        print("Error: Cannot find Feishu credentials.", file=sys.stderr)
        print("Set FEISHU_APP_ID and FEISHU_APP_SECRET, or ensure lark-mcp is running.", file=sys.stderr)
        sys.exit(1)

    return app_id, app_secret, user_token


def get_tenant_token(app_id: str, app_secret: str) -> str:
    """Get tenant access token."""
    data = json.dumps({
        "app_id": app_id,
        "app_secret": app_secret,
    }).encode()

    req = Request(
        "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urlopen(req, timeout=10) as resp:
        result = json.loads(resp.read())
        if result.get("code") != 0:
            raise RuntimeError(f"Failed to get tenant token: {result.get('msg')}")
        return result["tenant_access_token"]


# ──────────────────────────────────────────
# API Request Helper
# ──────────────────────────────────────────

def api_request(method: str, endpoint: str, token: str, data=None, params=None):
    """Make a Feishu Open API request."""
    url = f"https://open.feishu.cn/open-apis{endpoint}"
    if params:
        qs = "&".join(f"{k}={v}" for k, v in params.items())
        url += f"?{qs}"

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    body = json.dumps(data).encode() if data else None
    req = Request(url, data=body, headers=headers, method=method)

    try:
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())
    except HTTPError as e:
        error_body = e.read().decode()
        try:
            return json.loads(error_body)
        except json.JSONDecodeError:
            return {"code": e.code, "msg": error_body}


def download_file(token: str, file_token: str, output_path: str):
    """Download a file from Feishu drive."""
    url = f"https://open.feishu.cn/open-apis/drive/v1/medias/{file_token}/download"
    headers = {"Authorization": f"Bearer {token}"}
    req = Request(url, headers=headers, method="GET")

    try:
        with urlopen(req, timeout=120) as resp:
            with open(output_path, "wb") as f:
                while True:
                    chunk = resp.read(8192)
                    if not chunk:
                        break
                    f.write(chunk)
            return {"success": True, "path": output_path, "size": os.path.getsize(output_path)}
    except HTTPError as e:
        error_body = e.read().decode()
        try:
            return json.loads(error_body)
        except json.JSONDecodeError:
            return {"code": e.code, "msg": error_body}


# ──────────────────────────────────────────
# URL Parser
# ──────────────────────────────────────────

def parse_feishu_url(url: str) -> dict:
    """Parse a Feishu URL to extract token and type."""
    result = {
        "url": url, "token": None, "type": None,
        "app_token": None, "table_id": None, "is_valid": False,
    }
    try:
        parsed = urlparse(url)
        path = parsed.path.strip("/")
        parts = path.split("/")

        if not any(d in (parsed.hostname or "") for d in ["feishu.cn", "larksuite.com"]):
            result["error"] = f"Not a Feishu domain: {parsed.hostname}"
            return result

        if len(parts) >= 3 and parts[0] == "drive" and parts[1] == "folder":
            result.update(type="folder", token=parts[2].split("?")[0], is_valid=True)
        elif len(parts) >= 2:
            type_map = {
                "docx": "docx", "docs": "doc", "sheets": "sheet",
                "base": "bitable", "wiki": "wiki", "file": "file",
            }
            if parts[0] in type_map:
                result.update(type=type_map[parts[0]], token=parts[1].split("?")[0], is_valid=True)
                if result["type"] == "bitable":
                    result["app_token"] = result["token"]
                    q = parse_qs(parsed.query)
                    if "table" in q:
                        result["table_id"] = q["table"][0]
    except Exception as e:
        result["error"] = str(e)
    return result


# ──────────────────────────────────────────
# Commands
# ──────────────────────────────────────────

def cmd_check_permissions(args):
    """Check if the app has required drive permissions."""
    app_id, app_secret, user_token = get_credentials()
    tenant_token = get_tenant_token(app_id, app_secret)

    print(f"App ID: {app_id}")
    print(f"Tenant token: {tenant_token[:20]}...")
    print(f"User token: {'Yes' if user_token else 'No'}")
    print()

    # Test drive API with a dummy folder token
    result = api_request("GET", "/drive/v1/files", tenant_token, params={
        "folder_token": "root", "page_size": "1",
    })

    code = result.get("code", -1)
    if code == 0:
        print("✅ drive:drive scope is available (tenant token)")
    elif code == 99991672:
        print("❌ App missing drive scope")
        violations = result.get("error", {}).get("permission_violations", [])
        needed = [v["subject"] for v in violations]
        print(f"   Required scopes: {', '.join(needed)}")
        print()
        print("   🔧 Fix: Open the Feishu developer console and add the scope:")
        print(f"   https://open.feishu.cn/app/{app_id}/auth")
        print(f"   Add one of: drive:drive:readonly, drive:drive, or space:document:retrieve")
        print()
        print("   After adding the scope, the API will work automatically.")
    elif code == 99991679:
        print("⚠️  Scope exists but user authorization required")
        print("   The app has the scope, but the user needs to re-authorize.")
    else:
        print(f"❓ Unexpected response: code={code}, msg={result.get('msg', 'unknown')}")

    # Test with user token if available
    if user_token:
        print()
        result = api_request("GET", "/drive/v1/files", user_token, params={
            "folder_token": "root", "page_size": "1",
        })
        code = result.get("code", -1)
        if code == 0:
            print("✅ drive scope available via user token")
        elif code == 20005:
            print("⚠️  User token expired — needs re-authorization")
        else:
            print(f"❌ User token drive access failed: code={code}")


def cmd_list_folder(args):
    """List files in a Feishu drive folder."""
    app_id, app_secret, user_token = get_credentials()
    tenant_token = get_tenant_token(app_id, app_secret)

    # Try tenant token first, then user token
    token = tenant_token
    all_files = []
    page_token = None

    while True:
        params = {"folder_token": args.folder_token, "page_size": "50"}
        if page_token:
            params["page_token"] = page_token

        result = api_request("GET", "/drive/v1/files", token, params=params)
        code = result.get("code", -1)

        # If tenant token fails, try user token
        if code != 0 and token == tenant_token and user_token:
            token = user_token
            result = api_request("GET", "/drive/v1/files", token, params=params)
            code = result.get("code", -1)

        if code != 0:
            print(json.dumps({
                "success": False,
                "error": result.get("msg", "Unknown error"),
                "code": code,
                "fix_instructions": _get_fix_instructions(code, app_id),
            }, ensure_ascii=False, indent=2))
            sys.exit(1)

        data = result.get("data", {})
        files = data.get("files", [])
        all_files.extend(files)

        if not data.get("has_more"):
            break
        page_token = data.get("page_token")

    output = {
        "success": True,
        "folder_token": args.folder_token,
        "total": len(all_files),
        "files": [{
            "token": f.get("token"),
            "name": f.get("name"),
            "type": f.get("type"),
            "created_time": f.get("created_time"),
            "modified_time": f.get("modified_time"),
            "url": f.get("url"),
            "owner_id": f.get("owner_id"),
        } for f in all_files],
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


def cmd_read_doc(args):
    """Read document content via API."""
    app_id, app_secret, user_token = get_credentials()
    tenant_token = get_tenant_token(app_id, app_secret)
    token = tenant_token

    result = api_request("GET", f"/docx/v1/documents/{args.document_id}/raw_content", token)
    code = result.get("code", -1)

    if code != 0 and user_token:
        token = user_token
        result = api_request("GET", f"/docx/v1/documents/{args.document_id}/raw_content", token)
        code = result.get("code", -1)

    if code != 0:
        print(json.dumps({
            "success": False,
            "error": result.get("msg", "Unknown error"),
            "code": code,
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    content = result.get("data", {}).get("content", "")
    print(json.dumps({
        "success": True,
        "document_id": args.document_id,
        "content": content,
    }, ensure_ascii=False, indent=2))


def cmd_file_info(args):
    """Get file metadata."""
    app_id, app_secret, user_token = get_credentials()
    tenant_token = get_tenant_token(app_id, app_secret)
    token = tenant_token

    result = api_request("GET", f"/drive/v1/metas/batch_query", token, data={
        "request_docs": [{"doc_token": args.file_token, "doc_type": "file"}],
    })
    code = result.get("code", -1)

    if code != 0 and user_token:
        token = user_token
        result = api_request("GET", f"/drive/v1/metas/batch_query", token, data={
            "request_docs": [{"doc_token": args.file_token, "doc_type": "file"}],
        })
        code = result.get("code", -1)

    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_download(args):
    """Download a file from Feishu drive."""
    app_id, app_secret, user_token = get_credentials()
    tenant_token = get_tenant_token(app_id, app_secret)
    token = tenant_token

    output_path = args.output or f"/tmp/feishu_download_{args.file_token}"
    result = download_file(token, args.file_token, output_path)

    if not result.get("success") and user_token:
        result = download_file(user_token, args.file_token, output_path)

    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_from_url(args):
    """Parse a Feishu URL and execute the appropriate action."""
    parsed = parse_feishu_url(args.url)

    if not parsed["is_valid"]:
        print(json.dumps({"success": False, "error": f"Invalid Feishu URL: {parsed.get('error', 'unknown')}"}, ensure_ascii=False, indent=2))
        sys.exit(1)

    print(f"Type: {parsed['type']}, Token: {parsed['token']}", file=sys.stderr)

    if parsed["type"] == "folder":
        args.folder_token = parsed["token"]
        cmd_list_folder(args)
    elif parsed["type"] in ("docx", "doc", "wiki"):
        args.document_id = parsed["token"]
        cmd_read_doc(args)
    else:
        args.file_token = parsed["token"]
        cmd_file_info(args)


# ──────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────

def _get_fix_instructions(code: int, app_id: str) -> str:
    if code == 99991672:
        return (
            f"App missing drive scope. Add 'drive:drive:readonly' at: "
            f"https://open.feishu.cn/app/{app_id}/auth"
        )
    elif code == 99991679:
        return "User token lacks drive scope. Re-authorize the user with drive permissions."
    elif code == 20005:
        return "Access token expired. Re-authorize or refresh the token."
    return "Unknown error. Check Feishu Open Platform documentation."


# ──────────────────────────────────────────
# Main
# ──────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Feishu Drive API Client")
    sub = parser.add_subparsers(dest="command", required=True)

    # check-permissions
    cp = sub.add_parser("check-permissions", help="Check API permissions")
    cp.set_defaults(func=cmd_check_permissions)

    # list-folder
    lf = sub.add_parser("list-folder", help="List files in folder")
    lf.add_argument("folder_token", help="Folder token from URL")
    lf.set_defaults(func=cmd_list_folder)

    # read-doc
    rd = sub.add_parser("read-doc", help="Read document content")
    rd.add_argument("document_id", help="Document ID")
    rd.set_defaults(func=cmd_read_doc)

    # file-info
    fi = sub.add_parser("file-info", help="Get file metadata")
    fi.add_argument("file_token", help="File token")
    fi.set_defaults(func=cmd_file_info)

    # download
    dl = sub.add_parser("download", help="Download file")
    dl.add_argument("file_token", help="File token")
    dl.add_argument("--output", "-o", help="Output file path")
    dl.set_defaults(func=cmd_download)

    # from-url
    fu = sub.add_parser("from-url", help="Auto-detect and process Feishu URL")
    fu.add_argument("url", help="Feishu URL")
    fu.set_defaults(func=cmd_from_url)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
