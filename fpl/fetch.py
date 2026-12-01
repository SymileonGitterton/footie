#!/usr/bin/env python3
"""Fetch the current Premier League season from the FPL API and write fixtures.json.

fixtures.json is a plain, source-independent format:
{
  "fetched_at": "...",                  # when FPL was last asked
  "teams":     [{"id": 1, "name": "Arsenal", "short": "ARS", "code": 3}, ...],   # code = PL badge id
  "played":    [{"id": 12, "home": 1, "away": 2, "hg": 2, "ag": 1,
                 "kickoff": "...", "added_at": "..."}, ...],
  "remaining": [{"id": 13, "home": 3, "away": 4, "gw": 14}, ...]
}

A match counts as played once FPL marks it provisionally finished (the final
whistle), not when bonus points are confirmed, which can be an hour later.
"added_at" is when this script first saw the result; it is carried over from
the previous fixtures.json, and is null for results already present on the
very first run.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

API = os.environ.get("FPL_API", "https://fantasy.premierleague.com/api/")
UA = {"User-Agent": "Mozilla/5.0 (footie run-in solver)"}


def get(path):
    req = urllib.request.Request(API + path, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalise(bootstrap, fixtures, previous=None, now=None):
    now = now or now_iso()
    seen = {}
    if previous:
        seen = {p["id"]: p.get("added_at") for p in previous.get("played", []) if "id" in p}
    first_run = previous is None
    teams = [{"id": t["id"], "name": t["name"], "short": t["short_name"], "code": t.get("code")}
             for t in bootstrap["teams"]]
    played, remaining = [], []
    for f in fixtures:
        done = f.get("finished_provisional") or f.get("finished")
        if done and f.get("team_h_score") is not None and f.get("team_a_score") is not None:
            added = seen[f["id"]] if f["id"] in seen else (None if first_run else now)
            played.append({"id": f["id"], "home": f["team_h"], "away": f["team_a"],
                           "hg": f["team_h_score"], "ag": f["team_a_score"],
                           "kickoff": f.get("kickoff_time"), "added_at": added})
        else:
            remaining.append({"id": f["id"], "home": f["team_h"], "away": f["team_a"],
                              "gw": f.get("event")})
    return {"fetched_at": now, "teams": teams, "played": played, "remaining": remaining}


def main(out="fixtures.json"):
    previous = None
    if os.path.exists(out):
        try:
            with open(out) as fh:
                previous = json.load(fh)
        except (OSError, ValueError):
            previous = None
    data = normalise(get("bootstrap-static/"), get("fixtures/"), previous)
    n = len(data["teams"])
    total = len(data["played"]) + len(data["remaining"])
    if n != 20 or total != n * (n - 1):
        sys.exit(f"unexpected data: {n} teams, {total} fixtures - not overwriting {out}")
    tmp = out + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(data, fh, indent=1)
    os.replace(tmp, out)
    print(f"{out}: {len(data['played'])} played, {len(data['remaining'])} remaining")


if __name__ == "__main__":
    main(*sys.argv[1:])
