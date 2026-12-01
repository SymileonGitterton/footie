#!/usr/bin/env python3
"""Fetch the current Premier League season from the FPL API and write fixtures.json.

fixtures.json is a plain, source-independent format:
{
  "fetched_at": "...",
  "teams":     [{"id": 1, "name": "Arsenal", "short": "ARS"}, ...],
  "played":    [{"home": 1, "away": 2, "hg": 2, "ag": 1}, ...],
  "remaining": [{"home": 3, "away": 4, "gw": 14}, ...]
}
Only fixtures marked finished count as played. Anything else (not started,
in progress, postponed with no gameweek) is treated as remaining.
"""
import json
import sys
import urllib.request
from datetime import datetime, timezone

API = "https://fantasy.premierleague.com/api/"
UA = {"User-Agent": "Mozilla/5.0 (footie run-in solver)"}


def get(path):
    req = urllib.request.Request(API + path, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def normalise(bootstrap, fixtures):
    teams = [{"id": t["id"], "name": t["name"], "short": t["short_name"]}
             for t in bootstrap["teams"]]
    played, remaining = [], []
    for f in fixtures:
        if f.get("finished") and f.get("team_h_score") is not None:
            played.append({"home": f["team_h"], "away": f["team_a"],
                           "hg": f["team_h_score"], "ag": f["team_a_score"]})
        else:
            remaining.append({"home": f["team_h"], "away": f["team_a"],
                              "gw": f.get("event")})
    return {"fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "teams": teams, "played": played, "remaining": remaining}


def main(out="fixtures.json"):
    data = normalise(get("bootstrap-static/"), get("fixtures/"))
    n = len(data["teams"])
    total = len(data["played"]) + len(data["remaining"])
    if n != 20 or total != n * (n - 1):
        sys.exit(f"unexpected data: {n} teams, {total} fixtures - not overwriting {out}")
    tmp = out + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(data, fh, indent=1)
    import os
    os.replace(tmp, out)
    print(f"{out}: {len(data['played'])} played, {len(data['remaining'])} remaining")


if __name__ == "__main__":
    main(*sys.argv[1:])
