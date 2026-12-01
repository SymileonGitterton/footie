# footie v2: Premier League best/worst finish

FPL API → `fetch.py` → `fixtures.json` → `solve.py` (OR-tools CP-SAT) → `results.json` → Apache serves `index.html` + `results.json`.

`update.sh` does one fetch, solve and publish. It runs in three ways:
- **When someone opens the page**: the page asks the refresh service (`server.py`) for a check, and keeps asking every 30 s for 5 minutes. The service checks FPL at most once every 25 s however many people ask.
- **Every 3 hours from cron**, as a backup.
- **By hand**: `~/footie/fpl/update.sh /var/www/peterarnold.design/html/footie`

Only one update runs at a time, whoever starts it.

## Files
- `fetch.py`: FPL `bootstrap-static/` + `fixtures/` → `fixtures.json`. A match counts once FPL marks it provisionally finished (the final whistle). It records when each result first appeared, and won't overwrite the last good file if the data doesn't look like a 20-club season.
- `solve.py`: for each club, CP-SAT picks win/draw/loss in every remaining fixture to minimise or maximise the number of clubs above it. Ranking is on points; GD then goals scored only break a points tie, and a tie involving a club with games left counts as winnable either way.
- `server.py`: refresh service on 127.0.0.1:8765. `POST /refresh` starts an update; `GET /status` reports it.
- `footie.service`: systemd unit that keeps `server.py` running as `peter`.
- `index.html`: the page.
- `test_solve.py`: checks the solver against brute force and times a full season.

## Setup on the droplet
Already done: clone to `~/footie`, make the venv, install `ortools`, and create `/var/www/peterarnold.design/html/footie`.

1. Publish the page and do an update by hand:
   ```sh
   cd ~/footie/fpl && chmod +x update.sh
   cp index.html /var/www/peterarnold.design/html/footie/
   ./update.sh /var/www/peterarnold.design/html/footie
   ```
2. Start the refresh service:
   ```sh
   sudo cp footie.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now footie
   curl -s localhost:8765/status
   ```
3. Forward `/footie/api/` to it. Add these lines inside the `<VirtualHost *:443>` block of
   `/etc/apache2/sites-available/peterarnold.design-le-ssl.conf`, above any other `ProxyPass` lines:
   ```
   ProxyPass        /footie/api/ http://127.0.0.1:8765/
   ProxyPassReverse /footie/api/ http://127.0.0.1:8765/
   ```
   Then `sudo apache2ctl configtest && sudo systemctl reload apache2`.
4. Backup cron job:
   ```sh
   (crontab -l 2>/dev/null; echo '17 */3 * * * $HOME/footie/fpl/update.sh /var/www/peterarnold.design/html/footie >> $HOME/footie/fpl/update.log 2>&1') | crontab -
   ```

## After changing the code
```sh
cd ~/footie && git pull
cp fpl/index.html /var/www/peterarnold.design/html/footie/
sudo systemctl restart footie
```

## Points deductions
FPL only knows match results, so deductions are kept in `adjustments.json` next to `solve.py` on the droplet. It isn't in git, so a pull never overwrites it.

To add, change or remove a deduction, run:
```sh
~/footie/fpl/deduct.sh
```
It opens a copy of the file in vi, with instructions and an example at the top as `#` comment lines (they're ignored). When you save and quit, it checks the copy and lists the deductions. If something's wrong (unknown club, missing quote), it says what and offers to reopen vi; give up and the live file is untouched. Only a valid copy replaces the live file, and then the table is rebuilt and published.

Each deduction looks like this (a trailing comma is fine):
```json
{"team": "Man City", "points": 10, "note": "Premier League ruling, 3 Mar 2027"}
```
- `team`: the club's name as the page shows it, or its three-letter FPL code (MCI). Case doesn't matter.
- `points`: the deduction as a positive number. Several entries for one club add up.
- `note`: optional; shown when you hover over the red marker beside the points.

To remove all deductions, leave the list empty: `"deductions": []`.

## Checking on it
- `systemctl status footie`: is the refresh service running?
- `curl -s localhost:8765/status`: when it last ran an update, and the last error if any.
- `tail ~/footie/fpl/update.log`: cron runs.
