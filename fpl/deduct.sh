#!/bin/sh
# Add, change or remove points deductions, then rebuild the table.
#
#   ~/footie/fpl/deduct.sh
#
# Opens adjustments.json in vi. Each deduction looks like:
#   {"team": "Man City", "points": 10, "note": "Premier League ruling, 3 Mar 2027"}
#   - team:   name as the page shows it, or the 3-letter FPL code (MCI); case doesn't matter
#   - points: the deduction as a positive number; several entries for one club add up
#   - note:   optional, shown when you hover over the red marker on the page
# To remove all deductions, leave the list empty: "deductions": []
#
# After you save and quit vi, the file is checked. If something's wrong you're told
# what, and can edit again. When it's valid, the table is rebuilt and published.
set -e
cd "$(dirname "$0")"
WEB="${FOOTIE_WEB:-/var/www/peterarnold.design/html/footie}"
PY="${PYTHON:-./venv/bin/python}"
EDIT="${FOOTIE_EDITOR:-vi}"
FILE=adjustments.json

if [ ! -f "$FILE" ]; then
    cat > "$FILE" <<'EOF'
{
  "deductions": [
    {"team": "CLUB NAME", "points": 0, "note": "reason and date"}
  ]
}
EOF
    echo "Created $FILE - replace CLUB NAME, points and note."
fi

while :; do
    "$EDIT" "$FILE"
    # check the file against this season's clubs before doing a full update
    if "$PY" - "$FILE" <<'EOF'
import json, sys
import solve
try:
    teams = json.load(open("fixtures.json"))["teams"]
except FileNotFoundError:
    sys.exit("fixtures.json is missing - run update.sh once first")
try:
    d = solve.load_deductions(sys.argv[1], teams)
except json.JSONDecodeError as e:
    sys.exit(f"{sys.argv[1]} isn't valid JSON: {e}  (check for a missing comma or quote)")
except (KeyError, ValueError, TypeError) as e:
    sys.exit(f"{sys.argv[1]}: each deduction needs \"team\" and a whole-number \"points\" ({e})")
names = {t["id"]: t["name"] for t in teams}
if d:
    for tid, x in d.items():
        print(f"  {names[tid]}: -{x['points']}" + (f"  ({x['note']})" if x["note"] else ""))
else:
    print("  no deductions")
EOF
    then
        break
    fi
    printf "Edit again? [Y/n] "
    read ans
    case "$ans" in [nN]*) echo "Nothing published. The page still shows the previous results."; exit 1 ;; esac
done

echo "Rebuilding the table..."
./update.sh "$WEB"
echo "Done - reload the page."
