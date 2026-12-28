#!/bin/bash
# Test, sync the submission files, commit and push. Usage: bash mayamoho/tools/ship.sh "title" "body"   (offline tool)
set -e
cd "$(dirname "$0")/../.."; O=mayamoho/out; T=mayamoho/tests
python mayamoho/tools/release.py
(cd $T && python -B -m unittest test_bot.Physics test_bot.Draft test_bot.FleetRule test_bot.Sandbox test_bot.Games.test_no_orders test_bot.Games.test_one_hub_one_drone test_bot.Games.test_every_hub_dark test_bot.Games.test_fallback_is_valid test_bot.Games.test_no_order_is_planned_twice test_bot.Games.test_airborne_drone_may_use_its_reserve test_bot.Games.test_edge_cases_are_clean > ../out/t1.txt 2>&1) & A=$!
(cd $T && python -B -m unittest test_bot.Games.test_public_maps_are_clean test_bot.Games.test_deterministic test_bot.Games.test_renamed_and_mirrored_map test_bot.Games.test_same_result_in_separate_processes > ../out/t2.txt 2>&1) & B=$!
python -B run.py --bot release/DD-2026-8516CE15.py --check --all > $O/check.txt 2>&1 & C=$!
F=0; wait $A || F=1; wait $B || F=1; wait $C || F=1
tail -qn 1 $O/t1.txt $O/t2.txt; grep -E "FAIL|RESULT" $O/check.txt || true; grep -oE "Score: [0-9.]+" $O/check.txt | tr '\n' ' '; echo
[ $F = 0 ] || { echo "NOT PUSHED"; exit 1; }
git add mayamoho release; git commit -q -m "$1" -m "$2" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
git push -q 2>&1 | grep -v "^remote" || true; git status -sb | head -1; git log --oneline -1
