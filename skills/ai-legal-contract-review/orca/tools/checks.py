#!/usr/bin/env python3
"""本地运行固定版本的合同、产品和 Word 修订检查。setup 优先使用随附文件。"""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


URL = "https://github.com/hassknecht/legal-analysis-agent.git"
REVISION = "ec3ce75e3941ac5ff011d7944395500b3f57dfcc"
SKILL = "ai-legal-contract-review"
KIT = Path(__file__).resolve().parents[1]
VENDOR = KIT / "vendor" / "legal-analysis-agent"
RUNTIME = KIT / ".runtime" / SKILL
COMMANDS = {
    "review": "review_gate.py",
    "product-scope": "product_scope.py",
    "product": "product_review.py",
    "redline": "redline_review.py",
}

# Paths are relative to skills/ai-legal-contract-review at REVISION.
# Only the read-only checks and their fixtures, guides and proof are needed.
DIGESTS = {
    "scripts/docx_review.py": "3b62d8334deeab64e8cb9b346d123dc30782190427c2076d8e97e9b17d2afd12",
    "scripts/product_review.py": "7cd09e5d9e88261e1726499ba3045aa4a8572534a8d216a8bcabc75275273599",
    "scripts/product_scope.py": "f746f338dd8a8ac88d17a72801e00aa7286b45713c676fd7fe94af84bdfcb37e",
    "scripts/redline_review.py": "d2017093d5ad6fccb6c14f9e6abf0ff386d9d5c4bae2bcd8d5398f13544252a4",
    "scripts/review_gate.py": "e1422d08cca5f10b65a59aed1f5f7106c6eb6b90f8504f1ffe63b915675810f1",
    "scripts/text_checks.py": "a03e94b690b2ac3273506612975908b566261859654fd2637268fb2975b1e4ff",
    "tests/test_docx_review.py": "9918e1f14a79bef61608101415d0261bcd67d7b30e7d3e8335ea4f1650df9e9f",
    "tests/test_product_review.py": "766de6c964a03ee22bcbbf6af60269feee928e7d65ee3575559da471516310e4",
    "tests/test_product_scope.py": "1d977bcbf49b0c9078d15246567f7cd265eb45ea4486d4e6ab9f1455031b516a",
    "tests/test_redline_review.py": "c90d9100aaf4df7cd7202b9c6ac135ab092a5f6837a34a76c7e739793c77313d",
    "tests/test_review_gate.py": "1ec10defc47712bbd8bf2b5a8a9242190e7459841b2542f0dc79d3342783f830",
    "tests/test_text_checks.py": "eec5fab3d0657c67968a8ccaffcf09f476ebdadc6013a6c3a6769c7addf08f50",
    "examples/product.json": "21d65a9f3cb0df361cfd5b6e0da5969695b72ddef7ea6cbc5ec21de70017c5a5",
    "examples/proposal.json": "62dc31614d28bf796bfa0abf1bbc8a8c14ed9bb64ffae16a5f5a2bbab4daf427",
    "examples/record.json": "6aa0e1604f089949bdbd94299b3fcc6fcb4cc7c15823b36781ebd27553bd348c",
    "references/review-gate.md": "ed81f23bf32ec56d3037f82e73cc5c0dc450f271261f1d069333712e3e9d104e",
    "references/scoped-workflows.md": "696fa11936784cc9b26c8c62cfa9818eb72888d56230e47dae49931ba97cf134",
    "verification/Review.lean": "a4defa7e6bfcf374690a64caf3a3f7512d2c0bf1a738335d279fa8e670fa4187",
}


class CheckError(Exception):
    """安装或演示未满足预期条件。"""


def verified_files(read):
    files = {}
    for name, expected in DIGESTS.items():
        data = read(name)
        if sha256(data).hexdigest() != expected:
            raise CheckError(f"{name} 的 SHA-256 与指定版本不符。请核对来源并重新执行 setup。")
        files[name] = data
    return files


def local_files(root):
    def read(name):
        path = root / name
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
            raise CheckError(f"缺少常规文件 {path}。请执行 setup 安装指定版本。")
        return path.read_bytes()

    return verified_files(read)


def fetch_files():
    # No checkout, hooks, persistent remote or repo credentials in the installation.
    with TemporaryDirectory(prefix="orca-fetch-") as folder:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env["GIT_TERMINAL_PROMPT"] = "0"

        def git(*args):
            return subprocess.run(
                ["git", "-c", "core.hooksPath=/dev/null", *args], cwd=folder,
                env=env, capture_output=True, check=True, timeout=180,
            ).stdout

        try:
            git("init", "--bare", "--template=", ".")
            git("fetch", "--depth=1", "--no-tags", "--no-recurse-submodules", URL, REVISION)
            return verified_files(lambda name: git("cat-file", "blob", f"{REVISION}:skills/{SKILL}/{name}"))
        except (OSError, subprocess.SubprocessError) as exc:
            raise CheckError(
                "无法从 GitHub 取得指定版本。请检查 Git、网络和仓库访问权限，"
                "或用 setup --source 指定本地仓库目录。"
            ) from exc


def setup(source):
    if source is None and VENDOR.exists():
        source = VENDOR
    if source is None and KIT.parent.name == SKILL:
        source = KIT.parent
    if source is None:
        files = fetch_files()
    else:
        source = source.expanduser()
        root = source / "skills" / SKILL if (source / "skills").is_dir() else source
        files = local_files(root)

    # Verify the entire input before replacing any managed file. Keep unrelated files.
    for directory in (RUNTIME.parent, RUNTIME, *sorted({(RUNTIME / n).parent for n in files})):
        if directory.is_symlink():
            raise CheckError(f"安装目录不能是符号链接 {directory}")
        directory.mkdir(mode=0o700, exist_ok=True)
    with TemporaryDirectory(dir=RUNTIME.parent) as stage:
        for name, data in files.items():
            pending = Path(stage) / "pending"
            pending.write_bytes(data)
            pending.replace(RUNTIME / name)
    print(f"已核验并安装 {len(files)} 个文件。版本 {REVISION}")
    print(f"本地目录 {RUNTIME}")


# Keep imports and test discovery in a private copy made from the verified bytes.
# This also excludes additional modules, stale .pyc files and user-added tests.
def execute(root, *args, capture=False, tests=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", PYTHONUTF8="1")
    return subprocess.run(
        [sys.executable, "-S", "-B", "-X", "utf8", *args],
        cwd=root if tests else None, env=env, capture_output=capture,
    )


def invoke(root, command, args, capture=False):
    return execute(root, root / "scripts" / COMMANDS[command], *args, capture=capture)


def example(root, command, args, expected, *flags):
    proc = invoke(root, command, args, capture=True)
    report = json.loads(proc.stdout)
    codes = {item["code"] for item in report.get("flags", [])}
    if (proc.returncode != int(expected == "review") or report.get("result") != expected
            or codes != set(flags)):
        raise CheckError(f"{command} 演示未通过，返回码 {proc.returncode}，结果为 {report}")
    return report


def save_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    return path


def demo_evidence(root):
    record = root / "examples/record.json"
    proposal = root / "examples/proposal.json"
    args = ["--record", record, "--proposal", proposal]
    example(root, "review", args, "review", "missing_source", "unknown", "disagreement")
    print("合同核对 | 供应商只有未签署的草案，无法证明其已作出承诺。结果为 review。")

    # A separate fictional exhibit supplies the missing undertaking.
    data = json.loads(record.read_bytes())
    data["required_sources"]["addendum"] = "3"
    data["sources"]["addendum"] = dict(version="3", status="current", basis="模拟的双方签署件")
    data["facts"].append(dict(
        project=data["project"], version=data["version"], scope=data["scope"],
        issue="undertaking", actor="C", recipient="B", finding="met",
        source="addendum", source_version="3", locator="第 2 条及签署页",
        reason="C 已向 B 书面承诺遵守归档限制。", verified=True,
    ))
    args[1] = save_json(root / "signed.json", data)
    example(root, "review", args, "checks_met")
    print("合同核对 | 补入签署件及对应承诺的核验记录，结果为 checks_met。")


def word_file(path, runs):
    """Create a minimal DOCX package with one fictional paragraph."""
    with ZipFile(path, "w") as package:
        package.writestr("[Content_Types].xml", (
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>'
        ))
        package.writestr("_rels/.rels", (
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="word/document.xml" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"/>'
            '</Relationships>'
        ))
        package.writestr("word/document.xml", (
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f'<w:body><w:p>{runs}</w:p></w:body></w:document>'
        ))
    return path


def demo_redline(root):
    def run(text):
        return f"<w:r><w:t>{text}</w:t></w:r>"

    def change(old, new):
        return (
            f'<w:del w:id="1" w:author="A"><w:r><w:delText>{old}</w:delText></w:r></w:del>'
            f'<w:ins w:id="2" w:author="A">{run(new)}</w:ins>'
        )

    start, end = "乙方应提前", "日书面通知甲方。"
    old, new = start + "15" + end, start + "30" + end
    original = word_file(root / "original.docx", run(old))
    clean = word_file(root / "clean.docx", run(new))
    mandate = save_json(root / "mandate.json", dict(
        original_sha256=sha256(original.read_bytes()).hexdigest(), drafter="A",
        scope={"p1": dict(goal="将通知期延长至 30 日。", preserve=["书面"])},
    ))
    decision = dict(
        outcome="accept", patches=[dict(find="15", replace="30")],
        why="通知期限应与约定的 30 日一致。", if_restored="甲方将少 15 日准备时间。",
        narrower="仅需替换期限数字。",
    )
    for whole in (False, True):
        markup = change(old, new) if whole else run(start) + change("15", "30") + run(end)
        revised = word_file(root / "draft.docx", markup)
        args = ["--original", original, "--revised", revised, "--clean", clean, "--mandate", mandate]
        issues = ["excess_markup"] if whole else []
        initial = example(root, "redline", args, "review", "assessment_missing", "review_missing", *issues)
        assessment = save_json(root / "assessment.json", dict(
            reviewer="B", bundle=initial["bundle"], decisions={"p1": decision},
        ))
        example(root, "redline", [*args, "--assessment", assessment],
                "review" if whole else "checks_met", *issues)
        if whole:
            print("Word 复核 | 清洁稿相同，但整段删除后重写，触发 excess_markup，需退回复核。")
        else:
            print("Word 复核 | 通知期从 15 日改为 30 日，仅标记数字，模拟复核后结果为 checks_met。")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True, title="命令")
    install = actions.add_parser("setup", help="离线安装固定版本，仅缺少随附目录且未指定来源时访问 GitHub")
    install.add_argument("--source", type=Path, metavar="PATH", help="指定本地仓库根目录，离线安装")
    actions.add_parser("test", help="离线运行上游 68 项回归测试")
    actions.add_parser("demo", help="用虚构材料验证证据和 Word 修订检查")
    run = actions.add_parser("run", help="向指定检查脚本传递后续参数")
    run.add_argument("command", choices=COMMANDS)
    run.add_argument("args", nargs=argparse.REMAINDER, help="可传入 --help 查看该脚本的参数")
    args = parser.parse_args(argv)
    if sys.version_info < (3, 10):
        parser.error("需要 Python 3.10 或更高版本。")
    try:
        if args.action == "setup":
            setup(args.source)
            return 0
        files = local_files(RUNTIME)
        with TemporaryDirectory(prefix="orca-check-") as folder:
            root = Path(folder).resolve()
            for name, data in files.items():
                path = root / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(data)
            if args.action == "run":
                return invoke(root, args.command, args.args).returncode
            if args.action == "test":
                return execute(root, "-m", "unittest", "discover", "-s", "tests", tests=True).returncode
            print("以下材料和复核意见均为模拟数据，仅测试程序行为。")
            demo_evidence(root)
            demo_redline(root)
            return 0
    except (OSError, CheckError, ValueError, KeyError) as exc:
        print(f"检查未完成。{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
