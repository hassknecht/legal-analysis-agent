#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
id="${1:-example01}"
python3 legal.py init "$id" contract
cp examples/sample.txt "matters/$id/inputs/terms.txt"
echo '虚构演示。只判断客户是否可以要求单独的预测模块。未授权改价或修改合同。以所给文字为限，不检索外部资料。' >"matters/$id/brief.md"
python3 - "$id" <<'DEMO'
import json,sys
from pathlib import Path
p=Path('matters')/sys.argv[1]/'scope.json'
s=json.loads(p.read_text())
s['protected']={'fee':'原价不变，不得新增收费或免费承诺'}
s['required']={'module':dict(question='客户能否要求独立预测模块',source='terms.txt',effect='可能扩大试用范围')}
p.write_text(json.dumps(s,ensure_ascii=False,indent=2))
DEMO
python3 legal.py freeze "$id"
python3 legal.py status "$id"
