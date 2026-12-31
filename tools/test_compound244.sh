#!/usr/bin/env bash
# Run the existing suites and compound reasoning checks against the same immutable revision, outside the working tree.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
rev=$(git rev-parse --verify --end-of-options "${1:-HEAD}^{commit}")
git show "$rev:tools/test_subsumption238.sh" | bash -s -- "$rev"
(
    scratch=$(mktemp -d)
    trap 'rm -rf -- "$scratch"' EXIT
    mkdir "$scratch/src"
    git archive "$rev" | tar -xf - -C "$scratch/src"
    cd "$scratch/src"
    unset PYTHONPATH PYTHONHOME PYTEST_ADDOPTS PYTEST_PLUGINS
    export LAW_RAG_ENV_FILE=/dev/null LAW_RAG_LLM_PROVIDER=deterministic
    export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONNOUSERSITE=1
    python3 -m venv "$scratch/venv"
    py="$scratch/venv/bin/python"
    "$py" -m pip --disable-pip-version-check install -q 'pytest>=8,<10' 'python-dotenv>=1,<2'
    "$py" -m pytest -q -rs tests/test_exam_compound244.py
)
printf 'PASS 239-244 %s\n' "$rev"
