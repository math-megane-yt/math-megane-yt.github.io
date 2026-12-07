#!/bin/zsh
# 復習プリント（prints/*.tex）を LuaLaTeX で PDF にして docs/exercises/pdf/ へ置く。
# 使い方（website/ で）:  zsh scripts/build_prints.sh          … 全部
#                         zsh scripts/build_prints.sh ep01 b01 … 指定した回だけ
set -e
cd "${0:A:h}/.."
mkdir -p prints/build docs/exercises/pdf /tmp/texmf-var
export TEXMFVAR=/tmp/texmf-var TEXMFCACHE=/tmp/texmf-var

if (( $# )); then ids=("$@"); else ids=(prints/*.tex(:t:r)); fi
fail=0
for id in $ids; do
  if ! (cd prints && lualatex -interaction=nonstopmode -halt-on-error -output-directory=build "$id.tex" >/dev/null \
        && lualatex -interaction=nonstopmode -halt-on-error -output-directory=build "$id.tex" >/dev/null); then
    echo "✗ $id（prints/build/$id.log を確認）"; fail=1; continue
  fi
  cp "prints/build/$id.pdf" "docs/exercises/pdf/${id}_review.pdf"
  warn=$(grep -cE "Overfull|Undefined|Missing character" "prints/build/$id.log" || true)
  echo "✓ $id（警告 $warn 件）"
done
exit $fail
