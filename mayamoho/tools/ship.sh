#!/bin/bash
# Test, sync the submission files, commit and push. Usage: bash mayamoho/tools/ship.sh "title" "body"   (offline tool)
set -euo pipefail
cd "$(dirname "$0")/../.."
code=$(tr -d '\r\n' < team_code)
python -B mayamoho/tools/release.py
python -B -m unittest discover -s mayamoho/tests
python -B -m unittest discover -s tests
python -B mayamoho/tools/release.py --check
python -B run.py --bot "release/$code.py" --check --all
git add bot.py mayamoho release
git commit -m "$1" -m "${2:-}"
git push
git status -sb
