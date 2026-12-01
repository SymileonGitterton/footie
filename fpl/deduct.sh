#!/bin/sh
# Add, change or remove points deductions, then rebuild the table.
#
#   ~/footie/fpl/deduct.sh
#
# Opens a copy of adjustments.json in vi. Instructions and an example are at the
# top of the file, as # comment lines (they're ignored). When you save and quit,
# the copy is checked. Only if it's valid does it replace adjustments.json, after
# which the table is rebuilt and published. If it isn't, you're told why and can
# edit again; give up and the live file is left exactly as it was.
set -e
cd "$(dirname "$0")"
WEB="${FOOTIE_WEB:-/var/www/peterarnold.design/html/footie}"
PY="${PYTHON:-./venv/bin/python}"
EDIT="${FOOTIE_EDITOR:-vi}"
FILE=adjustments.json
TEMPLATE=adjustments.example.json
WORK=.adjustments.editing.json

if [ -f "$FILE" ]; then
    if grep -q '^# footie points deductions' "$FILE"; then
        cp "$FILE" "$WORK"
    elif grep -q '"team"' "$FILE"; then
        # put the instructions back on top of a file that's lost them
        { grep '^#' "$TEMPLATE"; cat "$FILE"; } > "$WORK"
    else
        # no instructions and no deductions: start from the clean template
        cp "$TEMPLATE" "$WORK"
    fi
else
    cp "$TEMPLATE" "$WORK"
fi
trap 'rm -f "$WORK"' EXIT

while :; do
    "$EDIT" "$WORK"
    # check the copy against this season's clubs before touching the live file
    if "$PY" - "$WORK" <<'EOF'
import json, sys
import solve
try:
    teams = json.load(open("fixtures.json"))["teams"]
except FileNotFoundError:
    sys.exit("fixtures.json is missing - run update.sh once first")
try:
    d = solve.load_deductions(sys.argv[1], teams)
except SystemExit as e:
    sys.exit(str(e).replace(sys.argv[1], "adjustments.json"))
except json.JSONDecodeError as e:
    sys.exit(f"That isn't valid: {e}  (check for a missing comma, quote or bracket)")
except (KeyError, ValueError, TypeError, AttributeError) as e:
    sys.exit(f"Each deduction needs \"team\" and a whole-number \"points\" ({e})")
names = {t["id"]: t["name"] for t in teams}
print("Deductions:")
if d:
    for tid, x in d.items():
        print(f"  {names[tid]}: -{x['points']}" + (f"  ({x['note']})" if x["note"] else ""))
else:
    print("  none")
EOF
    then
        break
    fi
    printf "Edit again? [Y/n] "
    read ans || ans=n
    case "$ans" in
        [nN]*) echo "Nothing changed. adjustments.json and the page are as they were."; exit 1 ;;
    esac
done

if [ -f "$FILE" ] && cmp -s "$WORK" "$FILE"; then
    echo "No changes."
    exit 0
fi
mv "$WORK" "$FILE"
echo "Saved. Rebuilding the table..."
./update.sh "$WEB"
echo "Done - reload the page."
