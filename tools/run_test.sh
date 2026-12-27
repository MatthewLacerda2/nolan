#!/bin/sh
# Runs one test file and prints its result; everything else it printed is in .gates/<name>.log.
#
#   sh tools/run_test.sh tests/pure_cars.py   # plain Python ($PYTHON, which make sets, or python3)
#   sh tools/run_test.sh tests/test_cars.py   # headless Blender ($BLENDER, or the one on PATH)
#   PART=2/8 sh tools/run_test.sh tests/pure_cars.py   # the second of its eight parts (tools/run_tests.py)
#
# Exit 1 when a test fails, the script dies or the log has no OK line. Each file's result is
# printed in one go, so files that run at once do not mix their lines.
file=$1
name=$(basename "$file" .py)
log=.gates/$name.log
run=$(dirname "$0")/run_tests.py
part=${PART:-1/1}
mkdir -p .gates

case $name in
    pure_*) ${PYTHON:-python3} "$run" -- "$file" "$part" ;;
    # --python-exit-code: a script that dies (an import error, say) fails instead of exiting 0
    *) ${BLENDER:-blender} -b --factory-startup --python-exit-code 1 -P "$run" -- "$file" "$part" ;;
esac > "$log" 2>&1
status=$?

if [ $status -eq 0 ] && grep -q '^OK' "$log"; then
    # the slowest test: what no number of parts makes shorter
    slowest=$(sed -n '/^Slowest test durations/,/^Ran /s/^\([0-9.]*s\)  *\(test_[^ ]*\).*/, \2 \1/p' "$log" | head -1)
    echo "test: $file ok ($(grep '^Ran ' "$log")$slowest)"
    exit 0
fi
hint=
if [ "${name#pure_}" != "$name" ] && grep -qE "No module named '(bpy|bmesh|mathutils)" "$log"; then
    hint="
test: $file imports Blender; a test that needs it goes in tests/test_${name#pure_}.py"
fi
echo "test: $file FAILED (exit $status); read $log
$(grep -E '^(FAIL|ERROR): |^Ran |^FAILED|Error: |^run_tests: |Traceback' "$log" | head -40)$hint"
exit 1
