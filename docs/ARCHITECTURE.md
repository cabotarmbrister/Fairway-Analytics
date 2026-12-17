# Architecture

## Goals that shaped the design

- **Local-first and free.** Single-user desktop app, SQLite file in the user's app-data folder,
  no network access at all.
- **Testable statistics.** All maths lives in pure functions over pandas DataFrames.
- **Safe data.** Every write is a transaction, imports are previewed before commit, and backups
  are automatic.

## Layers

```
 ui/ (PySide6 pages, dialogs)  ──uses──►  ui/actions.py (workflows: dialogs + services)
        │                                        │
        │ reads DataBundle                       ▼
        ▼                                services/  (validation, CRUD, import/export, backup)
 charts/ (Matplotlib)  ◄── DataFrames ──  analytics/ (pure pandas, no I/O)
                                                 ▲
                                    services.RoundService.load_frames()
                                                 │
                                   repositories/ ─► models/ (SQLAlchemy ORM) ─► SQLite
```

| Layer | Responsibility | Depends on |
|---|---|---|
| `models` | Table definitions, constraints, relationships | SQLAlchemy |
| `database` | Engine creation, `PRAGMA foreign_keys`, `session()` transaction scope, migrations | models |
| `repositories` | Query helpers (get, list, find duplicates, tees, last pars) | models |
| `services` | Business rules: validation, round CRUD, import preview/commit, export, template, backup, sample data | repositories |
| `analytics` | Statistics on DataFrames | pandas only |
| `charts` | Drawing; hover tooltips | matplotlib, analytics |
| `ui` | Screens and dialogs | everything above |

`AppContext` (in `ui/app_context.py`) owns the services and a cached `DataBundle` (rounds, holes and
per-round summary). Any change calls `ctx.notify_changed()`, which clears the cache and emits a
Qt signal. Pages mark themselves dirty and re-render when next visible, which keeps every screen
consistent after an import, edit, delete or restore without needless redraws.

## Database schema

```
courses                     rounds                              hole_stats
-------                     ------                              ----------
id PK                       id PK                               id PK
name                        course_id FK → courses (RESTRICT)   round_id FK → rounds (CASCADE)
name_key UNIQUE             played_on DATE                      hole_number 1..18
created_at                  tee_name                            par 3..6
                            holes_played  CHECK IN (9, 18)       strokes ≥ 1
                            notes                               putts NULL | ≥ 0
                            fingerprint (indexed)               fairway_hit NULL | bool  (CHECK par ≥ 4)
                            is_sample                           green_in_regulation NULL | bool
                            created_at, updated_at              penalty_strokes NULL | ≥ 0
                                                                notes
                                                                UNIQUE (round_id, hole_number)
```

- `courses.name_key` is the case- and whitespace-folded name, so "Pine Valley" and
  "pine  valley " are one course.
- Unused courses are removed when their last round is deleted or edited away.
- `rounds.is_sample` marks synthetic demo rounds so the UI can label them and remove them in one click.
- `rounds.fingerprint` is a SHA-256 of date, course, tee, hole count and every hole's
  par/strokes/putts/FIR/GIR/penalties (notes excluded). It identifies already-imported rounds.

## Import pipeline

1. **Read**: `.xlsx` (Rounds + Holes sheets; header row found automatically; friendly header
   aliases accepted) or CSV (combined one-row-per-hole, or separate rounds/holes files).
2. **Parse and validate**: each cell is parsed with a clear message that includes the sheet and row
   number. `services.validation.validate_round` applies the same rules as the manual editor.
3. **Classify** against the database:
   - `duplicate`: same fingerprint as a stored round (or earlier in the same file) → skipped
   - `conflict`: same date, course and hole count as a stored round, but different numbers →
     skipped by default, or replaces the stored round if the user ticks the box
   - `invalid`: listed with reasons and skipped; valid rounds in the same file still import
   - `new`
4. **Preview**: the user reviews counts and messages.
5. **Commit**: one transaction. Either every accepted round is written or none are.

## Migration strategy

The schema version lives in SQLite's header (`PRAGMA user_version`), managed by
`database/migrations.py`:

- A new database is created at the latest version with `create_all`.
- On open, each pending step in `MIGRATIONS` runs in order inside one transaction, then
  `user_version` is bumped. A failure rolls back and leaves the file untouched.
- A database from a *newer* app version is refused with a friendly message instead of being damaged.
- To change the schema: edit the models, add `_migrate_to_v2(conn)` with the equivalent
  `ALTER TABLE` or table-rebuild SQL, register it as `MIGRATIONS[2]`, and add a test that upgrades a
  v1 file. The daily automatic backup provides an extra safety net.

Alembic was considered but not used: a single-user embedded database with a handful of tables
doesn't need its tooling, and this keeps both the dependencies and the packaged app small.

## Data location

| OS | Path |
|---|---|
| Windows | `%LOCALAPPDATA%\FairwayAnalytics\fairway_analytics.db` |
| macOS | `~/Library/Application Support/FairwayAnalytics/` |
| Linux | `$XDG_DATA_HOME/fairway-analytics/` |

The same folder holds `backups/` (daily `auto_YYYY-MM-DD.db`, the 10 most recent kept, plus
`before-restore_*.db` safety copies) and `fairway_analytics.log`. Set `FAIRWAY_DATA_DIR` to override
the location (the tests do this).

## UI navigation

Sidebar: **Dashboard · Round History · Analytics · Data & Import**, plus a persistent
**+ Add a round** button. Round Details opens from History, Data or after adding a round, and its
Back button returns to History. Keyboard shortcuts: Ctrl+1…4 switch pages, Ctrl+N adds a round,
Ctrl+I imports.
