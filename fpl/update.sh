#!/bin/sh
# Cron entry point: fetch the latest fixtures, solve, publish results.json.
# Usage: update.sh /var/www/html/footie
# If the fetch or solve fails, the previously published results.json is left alone.
set -e
WEB="${1:?usage: update.sh <web directory>}"
cd "$(dirname "$0")"
PY="${PYTHON:-./venv/bin/python}"
"$PY" fetch.py fixtures.json
"$PY" solve.py fixtures.json results.json > /dev/null
cp results.json "$WEB/results.json.tmp" && mv "$WEB/results.json.tmp" "$WEB/results.json"
