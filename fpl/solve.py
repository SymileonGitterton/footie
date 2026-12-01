#!/usr/bin/env python3
"""Work out every club's best and worst possible final position.

Reads fixtures.json (from fetch.py) and writes results.json.
Points deductions are read from adjustments.json, if it exists (see
adjustments.example.json).

Rules
- 3 points for a win, 1 for a draw.
- Ranking is by points. Goal difference (then goals scored) only matters when
  points are level.
- Future scorelines are unbounded, so a points tie involving a club that still
  has games to play can be won or lost on goal difference: for a best case we
  assume the club under test wins it, for a worst case that it loses it.
  Only when both clubs have finished their season is a tie settled by their
  actual goal difference, then goals scored. A tie that is still level after
  that counts as winnable both ways.

For each club X, CP-SAT picks a win/draw/loss for every remaining fixture to
minimise (best case) or maximise (worst case) the number of clubs that finish
above X.
"""
import json
import sys
from ortools.sat.python import cp_model

WIN, DRAW = 3, 1


def table(data):
    t = {tm["id"]: {"id": tm["id"], "name": tm["name"], "short": tm["short"], "code": tm.get("code"),
                    "p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "pts": 0, "left": 0}
         for tm in data["teams"]}
    for m in data["played"]:
        h, a = t[m["home"]], t[m["away"]]
        hg, ag = m["hg"], m["ag"]
        h["p"] += 1; a["p"] += 1
        h["gf"] += hg; h["ga"] += ag; a["gf"] += ag; a["ga"] += hg
        if hg > ag:
            h["w"] += 1; a["l"] += 1; h["pts"] += WIN
        elif hg < ag:
            a["w"] += 1; h["l"] += 1; a["pts"] += WIN
        else:
            h["d"] += 1; a["d"] += 1; h["pts"] += DRAW; a["pts"] += DRAW
    for tid, adj in data.get("deductions", {}).items():
        t[tid]["pts"] -= adj["points"]
        t[tid]["deducted"] = adj["points"]
        t[tid]["deduction_note"] = adj.get("note", "")
    for m in data["remaining"]:
        t[m["home"]]["left"] += 1
        t[m["away"]]["left"] += 1
    # last five results per club, oldest first (most recent last)
    order = sorted(data["played"], key=lambda m: (m.get("kickoff") or "", m.get("id") or 0))
    for r in t.values():
        r["form"] = []
    for m in order:
        hg, ag = m["hg"], m["ag"]
        for me, opp, gf, ga, venue in ((m["home"], m["away"], hg, ag, "H"),
                                       (m["away"], m["home"], ag, hg, "A")):
            res = "W" if gf > ga else "L" if gf < ga else "D"
            t[me]["form"].append({"r": res, "gf": gf, "ga": ga, "opp": t[opp]["name"],
                                  "venue": venue, "kickoff": m.get("kickoff")})
    for r in t.values():
        r["form"] = r["form"][-5:]
        r["gd"] = r["gf"] - r["ga"]
        r["max_pts"] = r["pts"] + WIN * r["left"]
    return t


def load_deductions(path, teams):
    """Read adjustments.json -> {team id: {"points": n, "note": str}}.

    Teams are matched by full name or short name, ignoring case. Several entries
    for the same club add up. An unknown club name stops the update, so a typo
    can't silently do nothing.

    The file is JSON with two relaxations, since it's edited by hand: lines
    starting with # are comments, and trailing commas are allowed."""
    import os
    import re
    if not os.path.exists(path):
        return {}
    with open(path) as fh:
        text = "".join(line for line in fh if not line.lstrip().startswith("#"))
    text = re.sub(r",(\s*[\]}])", r"\1", text)   # drop trailing commas
    raw = json.loads(text) if text.strip() else {}
    lookup = {}
    for tm in teams:
        lookup[tm["name"].lower()] = tm["id"]
        lookup[tm["short"].lower()] = tm["id"]
    out = {}
    for d in raw.get("deductions", []):
        key = str(d["team"]).strip().lower()
        if key not in lookup:
            names = ", ".join(sorted(f"{tm['name']} ({tm['short']})" for tm in teams))
            raise SystemExit(f"{path}: no club called {d['team']!r}. Clubs: {names}")
        pts = int(d["points"])
        if pts < 0:
            raise SystemExit(f"{path}: points for {d['team']!r} should be the deduction as a positive number")
        tid = lookup[key]
        cur = out.setdefault(tid, {"points": 0, "note": ""})
        cur["points"] += pts
        note = str(d.get("note", "")).strip()
        if note:
            cur["note"] = f"{cur['note']}; {note}" if cur["note"] else note
    return out


def settled_order(a, b):
    """For two clubs with no games left and equal points: +1 if a is ahead, -1 if b, 0 if level."""
    ka, kb = (a["gd"], a["gf"]), (b["gd"], b["gf"])
    return (ka > kb) - (ka < kb)


def extreme_finish(t, remaining, x, best):
    """Best (or worst) finishing position for club id x."""
    m = cp_model.CpModel()
    pts = {i: [] for i in t}
    for k, f in enumerate(remaining):
        hw, dr, aw = (m.NewBoolVar(f"{s}{k}") for s in "hda")
        m.AddExactlyOne(hw, dr, aw)
        pts[f["home"]] += [WIN * hw, DRAW * dr]
        pts[f["away"]] += [WIN * aw, DRAW * dr]
    final = {}
    for i, r in t.items():
        v = m.NewIntVar(r["pts"], r["max_pts"], f"pts{i}")
        m.Add(v == r["pts"] + sum(pts[i]))
        final[i] = v

    X = t[x]
    above = []
    for j, r in t.items():
        if j == x:
            continue
        closed = X["left"] == 0 and r["left"] == 0
        if closed:
            # both seasons over: points are fixed, compare directly
            if r["pts"] != X["pts"]:
                above.append(int(r["pts"] > X["pts"]))
            else:
                o = settled_order(r, X)
                above.append(int(o > 0) if o != 0 else int(not best))
            continue
        b = m.NewBoolVar(f"above{j}")
        if best:
            # j may only be below x if j's points <= x's (ties go x's way)
            m.Add(final[j] <= final[x]).OnlyEnforceIf(b.Not())
        else:
            # j may only be above x if j's points >= x's (ties go j's way)
            m.Add(final[j] >= final[x]).OnlyEnforceIf(b)
        above.append(b)

    (m.Minimize if best else m.Maximize)(sum(above))
    s = cp_model.CpSolver()
    s.parameters.num_workers = 8
    s.parameters.max_time_in_seconds = 60
    status = s.Solve(m)
    if status != cp_model.OPTIMAL:
        raise RuntimeError(f"solver did not prove optimal for {X['name']} ({s.StatusName(status)})")
    return 1 + round(s.ObjectiveValue())


def solve(data):
    t = table(data)
    rows = sorted(t.values(), key=lambda r: (-r["pts"], -r["gd"], -r["gf"], r["name"]))
    for pos, r in enumerate(rows, 1):
        r["pos"] = pos
        r["best"] = extreme_finish(t, data["remaining"], r["id"], best=True)
        r["worst"] = extreme_finish(t, data["remaining"], r["id"], best=False)
    return {"fetched_at": data.get("fetched_at"),
            "played": len(data["played"]), "remaining": len(data["remaining"]),
            "latest": latest_results(data, t),
            "table": rows}


def latest_results(data, t):
    """The most recently added result(s): everything first seen in the same fetch.

    Falls back to the latest kickoff when no result has an added_at yet (first run)."""
    played = data["played"]
    if not played:
        return {"added_at": None, "results": []}
    stamped = [m for m in played if m.get("added_at")]
    if stamped:
        when = max(m["added_at"] for m in stamped)
        group = [m for m in stamped if m["added_at"] == when]
    else:
        when = None
        last_ko = max((m.get("kickoff") or "") for m in played)
        group = [m for m in played if (m.get("kickoff") or "") == last_ko]
    group.sort(key=lambda m: m.get("kickoff") or "")
    return {"added_at": when,
            "results": [{"home": t[m["home"]]["name"], "away": t[m["away"]]["name"],
                         "hg": m["hg"], "ag": m["ag"]} for m in group]}


def main(src="fixtures.json", out="results.json", adjustments="adjustments.json"):
    with open(src) as fh:
        data = json.load(fh)
    data["deductions"] = load_deductions(adjustments, data["teams"])
    res = solve(data)
    tmp = out + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(res, fh, indent=1)
    import os
    os.replace(tmp, out)
    for r in res["table"]:
        print(f"{r['pos']:2} {r['name']:<16} {r['pts']:3}  best {r['best']:2}  worst {r['worst']:2}")


if __name__ == "__main__":
    main(*sys.argv[1:])
