# ⛳ Fairway Analytics

**A free, private desktop app for tracking your golf rounds and seeing how your game is changing.**

Record your rounds in a simple Excel spreadsheet (or type them straight into the app) and Fairway
Analytics turns them into a dashboard, trend charts, course comparisons and plain-English
observations about your game.

- **100% free.** No subscription, no account, no ads, no API keys.
- **Private.** Works completely offline. Your data stays on your computer.
- **Honest stats.** Clear definitions, no made-up numbers, and 9-hole and 18-hole rounds are never mixed unfairly.

![Dashboard](docs/screenshots/02_dashboard.png)

---

## For golfers: getting started

### 1. Download and open the app

1. Go to the **[Releases](../../releases)** page of this project.
2. Under the newest release, download **`FairwayAnalytics-…-windows.zip`** (or the `-macos.zip` on a Mac).
3. Find the downloaded file, right-click it and choose **Extract All…**, then **Extract**.
4. Open the extracted **FairwayAnalytics** folder and double-click **FairwayAnalytics.exe**.

> **Windows may show a blue "Windows protected your PC" box** the first time, because the app is
> not signed with a paid certificate. Click **More info → Run anyway**. On a Mac, right-click the
> app and choose **Open** the first time.

Tip: right-click `FairwayAnalytics.exe` → **Send to → Desktop (create shortcut)** to put it on your desktop.

### 2. Add your rounds

There are two ways. Use whichever you like, or both.

**Option A: Excel spreadsheet (good for lots of rounds)**

1. In the app, go to **Data & Import → Get blank Excel template…** and save it somewhere easy to find.
2. Open it in Excel. Read the **Instructions** tab, then fill in:
   - **Rounds** sheet: one row per round (round number, date, course, tees, 9 or 18 holes).
   - **Holes** sheet: one row per hole (the same round number, hole, par, your score, and optionally
     putts, fairway hit, green in regulation and penalties).
3. Save the file, then in the app click **Import spreadsheet** and choose it.
4. You'll see a preview. Click **Import** and you're done.

You can keep adding new rounds to the **same** spreadsheet and import it again later. Rounds that
were already imported are skipped automatically, so nothing gets doubled up.

**Option B: Type a round into the app**

Click **+ Add a round**, pick the date and course, and fill in the scorecard. Once you've played a
course, its pars are filled in for you next time.

### 3. Explore

| Screen | What it shows |
|---|---|
| **Dashboard** | Rounds played, average score, best round, putts, fairways, greens, penalties, plus trend charts. Filter by dates, course or 9/18 holes. |
| **Round History** | Every round in a sortable table. Double-click one to see its hole-by-hole scorecard. |
| **Analytics** | Rolling averages, monthly scoring, best and worst rounds, score distribution, course comparison, par 3/4/5 performance, consistency, penalties, recent vs. earlier rounds, and your toughest holes. |
| **Data & Import** | Import, export to Excel/CSV, back up and restore, add/edit/delete rounds. |

Want to look around before entering your own rounds? Click **Try sample data**. It loads
*synthetic* (made-up) rounds at fictional courses, clearly labelled as sample data, and you can
remove them with one click.

### 4. Keep your data safe

Your rounds are saved automatically and are still there next time you open the app. The app also
keeps a daily automatic backup. For extra safety, use **Data & Import → Back up now…** every so
often and copy the backup file to a USB stick or cloud folder. **Restore from backup…** puts it back.

---

## For developers

### Tech stack

Python 3.10+ · PySide6 (Qt) · SQLite + SQLAlchemy 2 · pandas · openpyxl · Matplotlib · pytest · PyInstaller.
Everything is open source and free, and nothing touches the network.

### Run from source

```powershell
# Windows (PowerShell)
git clone <this repo>
cd dadalytics
.\scripts\setup_dev.ps1        # creates .venv and installs requirements-dev.txt
.\scripts\run.ps1              # or: .\.venv\Scripts\python.exe main.py
```

```bash
# macOS / Linux
./scripts/run.sh               # creates .venv on first run, then launches
```

Manual equivalent: `python -m venv .venv`, activate it, `pip install -r requirements-dev.txt`,
then `python main.py` (or `pip install -e .` and run `fairway-analytics`).

`requirements.lock.txt` pins the exact versions the app was last tested with
(`pip install -r requirements.lock.txt` for a reproducible environment).

> **Windows Smart App Control:** if importing SQLAlchemy fails with *"An Application Control
> policy has blocked this file"*, the setup script reinstalls SQLAlchemy without its optional
> compiled extensions (`DISABLE_SQLALCHEMY_CEXT=1 pip install --no-binary sqlalchemy …`).
> Behaviour is identical.

### Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The suite (63 tests) covers database creation and persistence, constraints and transactions,
create/edit/delete, Excel and CSV import, duplicate and conflict detection, invalid spreadsheet
input, every analytics function against hand-computed values, missing-data handling, 9- vs 18-hole
handling, export round-trips, backup/restore, and headless GUI smoke tests (Qt `offscreen`).

### Build a standalone app

```powershell
.\scripts\build_windows.ps1    # tests, PyInstaller, then release\FairwayAnalytics-<ver>-windows.zip
```

```bash
./scripts/build_macos.sh       # must run on a Mac
```

See [docs/RELEASING.md](docs/RELEASING.md) for publishing a GitHub release (including the CI
workflow that builds Windows and macOS packages automatically).

### Project layout

```
src/fairway_analytics/
  main.py            app entry point (logging, error dialog, startup backup)
  database/          engine, transactional sessions, schema versioning/migrations
  models/            SQLAlchemy ORM tables: Course, Round, HoleStat
  repositories/      query helpers per aggregate
  services/          validation, round CRUD, import/export, template, backup, sample data
  analytics/         pure pandas statistics (no Qt, no DB) - fully unit tested
  charts/            Matplotlib styling, hover-tooltip canvas, chart builders
  ui/                PySide6 window, pages, dialogs, widgets, theme
  resources/         app icon
tests/               pytest suite
scripts/             setup, run, build, asset and screenshot generators
templates/           blank Excel template
sample_data/         SYNTHETIC demo workbook
docs/                architecture, statistics definitions, spreadsheet guide, releasing
```

More detail: [Architecture](docs/ARCHITECTURE.md) · [Statistics definitions](docs/STATISTICS.md) ·
[Spreadsheet guide](docs/SPREADSHEET_GUIDE.md)

### What this app deliberately does *not* do

- It does **not** calculate an official USGA/WHS Handicap Index. That needs course rating, slope
  rating and the WHS rules, which aren't collected yet.
- It does **not** calculate strokes gained, which needs shot-by-shot data.

## License

MIT. See [LICENSE](LICENSE).
