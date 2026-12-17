#!/bin/sh
# Local smoke test. Does not dispatch a worker or open any real matter.
set -eu
umask 077
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1
mode="${1:-demo}"
case "$mode" in
    demo|test|verify) ;;
    *) echo 'Usage: sh start.sh [demo|test|verify]' >&2; exit 2 ;;
esac
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else "Python 3.10+ required")'
if [ -f SHA256SUMS ]; then
  python3 - <<'PY'
from hashlib import sha256
from pathlib import Path
for line in Path('SHA256SUMS').read_text().splitlines():
    expected, name = line.split('  ',1)
    f=Path(name)
    if f.is_symlink() or not f.is_file() or sha256(f.read_bytes()).hexdigest()!=expected:
        raise SystemExit('Unexpected file, verify distribution: '+name)
print('发行文件校验通过')
PY
fi
python3 tools/checks.py setup
if [ "$mode" = test ] || [ "$mode" = verify ]; then
    python3 tools/checks.py test
    python3 -m unittest discover -s tests
fi
if [ "$mode" = verify ]; then
    lean --version
    python3 tools/lean_build.py
    lean .runtime/ai-legal-contract-review/verification/Review.lean
    python3 legal.py demo
    python3 legal.py demo-all
else
    python3 legal.py demo-all --logic-only
    echo '仅完成本地计算。完整证明另运行 sh start.sh verify。'
fi
echo '演示未派发 Gemini 或 Orca 任务，也未作出法律批准。'
