#!/bin/sh
# Fetch the latest fixtures, solve, publish results.json.
# Usage: update.sh /var/www/peterarnold.design/html/footie
# Used by cron, by the page's refresh service, and by hand.
# If the fetch or solve fails, the previously published results.json is left alone.
set -e
WEB="${1:?usage: update.sh <web directory>}"
cd "$(dirname "$0")"

# only one update at a time, whoever starts it
exec 9>/tmp/footie.lock
if ! flock -n 9; then
    echo "update already running"
    exit 0
fi

PY="${PYTHON:-./venv/bin/python}"
"$PY" fetch.py fixtures.json
"$PY" solve.py fixtures.json results.json > /dev/null
cp results.json "$WEB/results.json.tmp" && mv "$WEB/results.json.tmp" "$WEB/results.json"
