# footie v2: Premier League best/worst finish

cron → `fetch.py` (FPL API → `fixtures.json`) → `solve.py` (OR-tools CP-SAT → `results.json`) → Apache serves `index.html` + `results.json`.

## Files
- `fetch.py`: pulls `bootstrap-static/` and `fixtures/` from fantasy.premierleague.com and writes a plain `fixtures.json` (teams, played results, remaining fixtures). It refuses to overwrite if the data doesn't look like a 20-club, 380-fixture season.
- `solve.py`: for each club, CP-SAT chooses win/draw/loss in every remaining fixture to minimise or maximise the number of clubs that finish above it. Ranking is on points. GD then goals scored only break a points tie, and a tie involving a club with games left counts as winnable either way.
- `index.html`: static page that reads `results.json`.
- `update.sh`: the cron entry point.
- `test_solve.py`: checks the solver against brute force on small leagues and times a full season.

## VPS setup (once)
```sh
git clone git@github.com:SymileonGitterton/footie.git ~/footie   # or copy the fpl/ folder up
cd ~/footie/fpl
python3 -m venv venv && ./venv/bin/pip install ortools
./venv/bin/python test_solve.py                    # should report all checks passed
sudo mkdir -p /var/www/html/footie && sudo chown $USER /var/www/html/footie
cp index.html /var/www/html/footie/
./update.sh /var/www/html/footie                   # first real fetch + solve
```

## Cron
Results only change when matches finish, so a few runs a day is plenty:
```
17 */3 * * *  $HOME/footie/fpl/update.sh /var/www/html/footie >> $HOME/footie/fpl/update.log 2>&1
```
