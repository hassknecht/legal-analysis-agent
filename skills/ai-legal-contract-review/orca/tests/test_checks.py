"""Exercise the actual command line offline in disposable kit copies."""

from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


KIT = Path(__file__).resolve().parents[1]
SKILL = "ai-legal-contract-review"
VENDOR = Path("vendor/legal-analysis-agent")
SOURCE = VENDOR / "skills" / SKILL
REVISION = "ec3ce75e3941ac5ff011d7944395500b3f57dfcc"


class OfflineChecks(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory(prefix="orca-tests-")
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.kit = self.work / "示例 kit"
        self.script = self.kit / "tools/checks.py"
        self.script.parent.mkdir(parents=True)
        shutil.copyfile(KIT / "tools/checks.py", self.script)
        src = KIT / SOURCE if (KIT / SOURCE).exists() else KIT.parent
        self.ref_source = src
        shutil.copytree(src, self.kit / SOURCE, ignore=shutil.ignore_patterns("__pycache__", "orca"))
        self.source = self.kit / SOURCE
        self.runtime = self.kit / ".runtime" / SKILL

    def cli(self, *args, expected=0):
        # No Git on PATH. The process runs from outside the kit directory.
        env = dict(os.environ, PATH="", PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", self.script, *args],
            cwd=self.work, env=env, capture_output=True, encoding="utf-8", timeout=60,
        )
        self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
        return result

    def test_help_and_missing_install(self):
        self.assertIn("demo", self.cli("--help").stdout)
        self.assertIn("product-scope", self.cli("run", "--help").stdout)
        self.assertIn("setup", self.cli("test", expected=2).stderr)
        self.assertFalse(self.runtime.exists())

    def test_default_setup_uses_only_pinned_files(self):
        for extra in (".git/config", ".env", "scripts/apply_redlines.py", "scripts/__pycache__/other.pyc"):
            path = self.source / extra
            path.parent.mkdir(exist_ok=True)
            path.write_text("private", encoding="utf-8")
        self.assertIn(REVISION, self.cli("setup").stdout)
        installed = sorted(p.relative_to(self.runtime) for p in self.runtime.rglob("*") if p.is_file())
        self.assertEqual(len(installed), 18)
        self.assertIn(Path("verification/Review.lean"), installed)
        for name in installed:
            data = (self.runtime / name).read_bytes()
            self.assertEqual(data, (self.ref_source / name).read_bytes())

    def test_source_verification_precedes_install_and_run(self):
        repo = (self.kit / VENDOR).rename(self.work / "本地仓库")
        self.cli("setup", "--source", repo)
        script = self.runtime / "scripts/review_gate.py"
        original = script.read_bytes()
        source = repo / "skills" / SKILL
        proof = source / "verification/Review.lean"
        proof.write_bytes(b"unreviewed changes")
        self.assertIn("SHA-256", self.cli("setup", "--source", repo, expected=2).stderr)
        self.assertEqual(script.read_bytes(), original)
        script.write_bytes(b'raise SystemExit(99)')
        self.assertIn("SHA-256", self.cli("run", "review", "--help", expected=2).stderr)
        self.cli("setup", "--source", self.ref_source)
        self.assertEqual(script.read_bytes(), original)

    def test_rejects_redirected_destination(self):
        target = self.work / "unrelated"
        target.mkdir()
        (self.kit / ".runtime").symlink_to(target, target_is_directory=True)
        self.assertIn("符号链接", self.cli("setup", expected=2).stderr)
        self.assertEqual(list(target.iterdir()), [])

    def test_ignores_unverified_tests_and_imports(self):
        self.cli("setup")
        for extra in ("tests/test_untrusted.py", "scripts/json.py", "scripts/__init__.py"):
            (self.runtime / extra).write_text("raise RuntimeError('unexpected import')", encoding="utf-8")
        result = self.cli("test")
        self.assertIn("Ran 68 tests", result.stderr)
        self.assertIn("OK", result.stderr)

    def test_review_forwards_flags_relative_paths_and_exit_codes(self):
        self.cli("setup")
        examples = self.runtime / "examples"
        record = shutil.copyfile(examples / "record.json", self.work / "记录 1.json")
        digest = sha256(record.read_bytes()).hexdigest()
        args = ("run", "review", "--record", record.name)
        plan = json.loads(self.cli(*args, "--plan", "--sha256", digest).stdout)
        self.assertEqual(plan["result"], "plan")
        self.assertEqual(plan["record_sha256"], digest)
        review = self.cli(*args, "--proposal", examples / "proposal.json", expected=1)
        self.assertEqual(json.loads(review.stdout)["first"]["code"], "missing_source")
        invalid = self.cli(*args, "--plan", "--sha256", "0" * 64, expected=2)
        self.assertEqual(json.loads(invalid.stdout)["result"], "invalid")
        self.assertEqual(sha256(record.read_bytes()).hexdigest(), digest)

    def test_product_and_scope_are_distinct(self):
        self.cli("setup")
        product = self.runtime / "examples/product.json"
        scope = json.loads(self.cli("run", "product-scope", "--record", product).stdout)
        self.assertEqual(scope["result"], "plan")
        self.assertIn("features.minors", scope["unknowns"])
        release = dict(project="Test", version="1", product=json.loads(product.read_bytes()),
                       required_sources={"policy": "1"}, sources={}, facts=[])
        path = self.work / "release.json"
        path.write_text(json.dumps(release), encoding="utf-8")
        report = json.loads(self.cli("run", "product", "--record", path, expected=1).stdout)
        self.assertEqual(report["result"], "review")
        self.assertIn({"code": "unknown_scope", "field": "features.minors"}, report["flags"])

    def test_demo_and_redline(self):
        self.cli("setup")
        self.assertIn("--assessment", self.cli("run", "redline", "--help").stdout)
        result = self.cli("demo")
        self.assertEqual(result.stdout.count("checks_met"), 2)
        self.assertIn("excess_markup", result.stdout)
        self.assertEqual(list(self.work.rglob("*.docx")), [])


if __name__ == "__main__":
    unittest.main()
