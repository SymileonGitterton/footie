"""Check solve.py against brute force on small leagues, and time a full-size one.

Run: python3 test_solve.py
"""
import itertools
import random
import time

import solve


def make_league(n, frac_played, rng):
    teams = [{"id": i, "name": f"T{i}", "short": f"T{i}"} for i in range(1, n + 1)]
    fixtures = [(h, a) for h in range(1, n + 1) for a in range(1, n + 1) if h != a]
    rng.shuffle(fixtures)
    k = int(len(fixtures) * frac_played)
    played = [{"home": h, "away": a, "hg": rng.randint(0, 3), "ag": rng.randint(0, 3)}
              for h, a in fixtures[:k]]
    remaining = [{"home": h, "away": a, "gw": None} for h, a in fixtures[k:]]
    return {"teams": teams, "played": played, "remaining": remaining}


def brute(data, x, best):
    t = solve.table(data)
    rem = data["remaining"]
    results = []
    for outcome in itertools.product((0, 1, 2), repeat=len(rem)):
        pts = {i: r["pts"] for i, r in t.items()}
        for f, o in zip(rem, outcome):
            if o == 0: pts[f["home"]] += 3
            elif o == 2: pts[f["away"]] += 3
            else: pts[f["home"]] += 1; pts[f["away"]] += 1
        above = 0
        for j in t:
            if j == x:
                continue
            if pts[j] != pts[x]:
                above += pts[j] > pts[x]
            elif t[x]["left"] == 0 and t[j]["left"] == 0:
                o = solve.settled_order(t[j], t[x])
                above += (o > 0) if o != 0 else (not best)
            else:
                above += not best
        results.append(1 + above)
    return min(results) if best else max(results)


def test_against_brute_force(trials=150):
    rng = random.Random(1)
    checked = 0
    for _ in range(trials):
        n = rng.choice([4, 5])
        data = make_league(n, rng.uniform(0.4, 1.0), rng)
        if len(data["remaining"]) > 9:
            continue
        if rng.random() < 0.5:   # half the leagues get a points deduction
            data["deductions"] = {rng.randint(1, n): {"points": rng.choice([1, 3, 6, 10]), "note": ""}}
        t = solve.table(data)
        for x in t:
            for best in (True, False):
                want = brute(data, x, best)
                got = solve.extreme_finish(t, data["remaining"], x, best)
                assert got == want, (data, x, best, got, want)
                checked += 1
    print(f"brute-force agreement: {checked} checks passed")


def test_full_season_timing():
    rng = random.Random(7)
    for frac in (0.35, 0.7, 0.95):
        data = make_league(20, frac, rng)
        t0 = time.time()
        res = solve.solve(data)
        for r in res["table"]:
            assert r["best"] <= r["pos"] <= r["worst"] or r["best"] <= r["worst"]
        print(f"20 clubs, {len(data['remaining'])} fixtures left: {time.time() - t0:.1f}s")


def test_load_deductions():
    import json, os, tempfile
    teams = [{"id": 1, "name": "Man City", "short": "MCI"}, {"id": 2, "name": "Everton", "short": "EVE"}]
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "adj.json")
        json.dump({"deductions": [{"team": "man city", "points": 10, "note": "FFP"},
                                  {"team": "MCI", "points": 2, "note": "appeal"}]}, open(p, "w"))
        got = solve.load_deductions(p, teams)
        assert got == {1: {"points": 12, "note": "FFP; appeal"}}, got
        json.dump({"deductions": [{"team": "Man Citty", "points": 10}]}, open(p, "w"))
        try:
            solve.load_deductions(p, teams); raise AssertionError("typo not caught")
        except SystemExit as e:
            assert "Man Citty" in str(e)
        assert solve.load_deductions(os.path.join(d, "missing.json"), teams) == {}
        # comments and trailing commas are allowed; the shipped template means "no deductions"
        open(p, "w").write('# a comment\n{"deductions": [\n  # {"team": "Everton", "points": 1},\n'
                           '  {"team": "EVE", "points": 4},\n]}\n')
        assert solve.load_deductions(p, teams) == {2: {"points": 4, "note": ""}}
        here = os.path.dirname(os.path.abspath(__file__))
        assert solve.load_deductions(os.path.join(here, "adjustments.example.json"), teams) == {}
    data = make_league(4, 1.0, random.Random(2))
    data["deductions"] = {3: {"points": 6, "note": ""}}
    before = solve.table(dict(data, deductions={}))[3]["pts"]
    assert solve.table(data)[3]["pts"] == before - 6
    print("deductions: file parsing and table checks passed")


if __name__ == "__main__":
    test_load_deductions()
    test_against_brute_force()
    test_full_season_timing()
