#!/usr/bin/env bash
# Plant small bugs in the code that looks after people's work, and count how many the
# tests notice. Needs Linux, and runs every week in CI. See ops/quality.md.
#
# It works on a copy. Prints the score, and fails below the floor. The survivors are in
# build/mutants.txt: read them, for they point at what nobody tests.
set -euo pipefail
FLOOR=${FLOOR:-82}
OUT=$PWD/build; mkdir -p "$OUT"
WORK=$(mktemp -d); cp -r safari_ui safari_apps tests spec scripts packaging ./*.md LICENSE \
  Makefile pyproject.toml uv.lock "$WORK"; cd "$WORK"
sed -i '/^filterwarnings/d' pyproject.toml
cat >> pyproject.toml <<'TOML'

[tool.mutmut]
source_paths = ["safari_apps/cards/cards.py", "safari_apps/cards/merge.py", "safari_apps/writer/files.py", "safari_ui/folders.py", "safari_apps/dos/files.py", "safari_apps/memo/app.py", "safari_apps/fed/drafts.py"]
also_copy = ["safari_ui", "safari_apps", "tests", "spec", "scripts", "packaging", "README.md", "CHANGELOG.md", "LICENSE"]
pytest_add_cli_args_test_selection = ["tests/test_cards.py", "tests/test_writer.py", "tests/test_memo.py", "tests/test_dos.py", "tests/test_failures.py", "tests/test_properties.py", "tests/test_fed.py"]
TOML
uv sync -q; uv pip install -q mutmut==3.10.0
.venv/bin/mutmut run > "$OUT/mutmut.log" 2>&1 || { tail -20 "$OUT/mutmut.log"; exit 1; }
.venv/bin/mutmut results --all true > results.txt
: > "$OUT/mutants.txt"
for m in $(grep ': survived' results.txt | cut -d: -f1); do
  { echo "## $m"; .venv/bin/mutmut show "$m" | grep -E '^[+-][^+-]' || true; } >> "$OUT/mutants.txt"
done
total=$(grep -cE ': [a-z]' results.txt); lived=$(grep -cE ': (survived|no tests)' results.txt || true)
score=$(( 100 * (total - lived) / total ))
echo "$((total - lived)) of $total planted bugs were caught: $score%"
[ "$score" -ge "$FLOOR" ]
