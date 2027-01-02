#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
rev=$(git rev-parse --verify --end-of-options "${1:-HEAD}^{commit}")
for name in meaning606 meaning612 meaning618 statute624 replay630; do
    git cat-file -e "$rev:tests/test_exam_${name}.py"
    git cat-file -e "$rev:evaluation/datasets/exam_auto${name: -3}.json"
done
git show "$rev:tools/test_auto600.sh" | bash -s -- "$rev"
printf 'PASS 601-630 %s\n' "$rev"
