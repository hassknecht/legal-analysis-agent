#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
id="${1:-example01}"
python3 legal.py init "$id" contract
cp examples/sample.txt "matters/$id/inputs/terms.txt"
echo '虚构演示。只判断客户是否可以要求单独的预测模块。未授权改价或修改合同。以所给文字为限，不检索外部资料。' >"matters/$id/brief.md"
python3 legal.py freeze "$id"
python3 legal.py status "$id"
