# ARCHITECTURE.md - LogRotator
## Phase 3: Architecture Design per Build Protocol V1.0

**Project:** LogRotator - Intelligent Log File Rotation & Archival Manager
**Builder:** ATLAS (Team Brain Implementation Lead)
**Date:** March 6, 2026

---

## System Architecture Overview

```
CLI Entry Point (main)
    |
    +-- [CommandRouter]
    |       +-- rotate   -> RotationEngine.rotate_file()
    |       +-- watch    -> RotationEngine.watch()
    |       +-- status   -> RotationEngine.status()
    |       +-- config   -> ConfigManager.add/show/remove/edit()
    |       +-- history  -> HistoryDB.query()
    |       +-- purge    -> RotationEngine.purge()
    |       +-- version  -> print version
    |
    +-- [ConfigManager]
    |       |-- Config file: ~/.logrotator/config.json
    |       |-- Per-file rotation policies
    |       |-- Global defaults
    |       +-- Schema validation
    |
    +-- [RotationEngine]  <-- Core
    |       |-- Size-based rotation (> N bytes)
    |       |-- Time-based rotation (daily/weekly/monthly)
    |       |-- Atomic rename strategy (no data loss)
    |       |-- gzip compression (stdlib)
    |       |-- Retention enforcement (keep last N)
    |       +-- Watch mode (poll interval)
    |
    +-- [HistoryDB (SQLite)]
    |       |-- ~/.logrotator/history.db
    |       |-- Records every rotation event
    |       |-- Queryable: by file, by date, by size
    |       +-- Used for: status, history, purge decisions
    |
    +-- [StatusReporter]
            |-- Scan all configured logs
            |-- Report: size, age, last rotation, next rotation
            +-- ASCII table output (no Unicode, Windows-safe)
```

---

## Core Components

### 1. ConfigManager
**Purpose:** Manage per-file rotation policies persisted as JSON.

**Config Structure:**
```json
{
  "global": {
    "compress": true,
    "retention_count": 5,
    "retention_days": 30,
    "poll_interval_seconds": 60,
    "archive_dir": null
  },
  "files": {
    "/path/to/app.log": {
      "max_size_mb": 10,
      "rotate_daily": false,
      "rotate_weekly": false,
      "compress": true,
      "retention_count": 5,
      "retention_days": 30
    }
  }
}
```

**Location:** `~/.logrotator/config.json`

### 2. RotationEngine
**Purpose:** Execute log rotation with zero data loss.

**Rotation Algorithm (Size-Based):**
```
1. Check file size >= max_size_bytes
2. Generate rotated filename: app.log -> app.log.1.gz (or .1 if no compress)
3. Shift existing rotated files: .1 -> .2, .2 -> .3, etc.
4. Atomic rename: app.log -> app.log.tmp (OS atomic)
5. Create new empty app.log (service continues writing here)
6. Compress: app.log.tmp -> app.log.1.gz (gzip stdlib)
7. Purge: remove files beyond retention_count
8. Record event in HistoryDB
```

**Copy-Truncate Strategy (for locked files on Windows):**
```
1. Copy app.log -> app.log.1.gz (compressed copy)
2. Truncate app.log to 0 bytes (service continues writing)
3. Record event in HistoryDB
```

**Rotation Algorithm (Time-Based):**
```
1. Check last rotation timestamp from HistoryDB
2. If time since last rotation >= rotation_interval: rotate
3. Same process as size-based after this point
```

**Watch Mode:**
```python
while True:
    for logfile in config.files:
        if should_rotate(logfile, config):
            rotate_file(logfile, config)
    time.sleep(poll_interval)
```

### 3. HistoryDB (SQLite)
**Schema:**
```sql
CREATE TABLE rotations (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    log_path    TEXT NOT NULL,
    rotated_to  TEXT NOT NULL,        -- path of rotated file
    original_size_bytes INTEGER,
    compressed_size_bytes INTEGER,
    rotation_type TEXT,               -- SIZE, TIME, MANUAL
    timestamp   TEXT NOT NULL,        -- ISO 8601
    success     INTEGER DEFAULT 1
);
```

### 4. StatusReporter
**Output format:**
```
LOG ROTATION STATUS - 2026-03-06 04:10 AM
==========================================
File                Size    Age   Last Rotation    Next Rotation    Status
app.log             45 MB   3d    2026-03-03        2026-03-06 *NOW* OVERDUE
bch.log             2 MB    1h    2026-03-06        (at 10 MB)       OK
lumina.log          8 MB    6h    2026-03-06        (at 10 MB)       OK
--
3 files monitored | 1 action pending
```

---

## Rotation Naming Strategy

```
Rotated files use timestamp-based names for clarity:
  app.log                 <- current (service writes here)
  app.log.2026-03-06.gz   <- today's rotation
  app.log.2026-03-05.gz   <- yesterday's rotation
  app.log.2026-03-04.gz   <- two days ago

OR sequential numbering (simpler, logrotate-compatible):
  app.log.1.gz            <- most recent rotation
  app.log.2.gz            <- previous rotation
  app.log.3.gz            <- oldest kept rotation

Default: sequential (--timestamp flag for date-based)
```

---

## Error Handling Strategy

| Error | Strategy |
|-------|----------|
| File not found | Clear error, skip file, continue with others |
| Permission denied | Report with path, suggest sudo/admin |
| Disk full during compression | Delete partial .gz, report error, leave original |
| File locked (Windows) | Fall back to copy-truncate strategy |
| Config parse error | Use defaults, warn user, proceed |
| SQLite locked | Retry 3x with 100ms backoff |
| Invalid file path | Validate on config add, not on rotation |

---

## File Layout

```
LogRotator/
├── logrotator.py              # Main tool (single file, stdlib only)
├── test_logrotator.py         # Comprehensive test suite (15+ unit, 5+ integration)
├── README.md                  # 400+ lines
├── EXAMPLES.md                # 10+ working examples
├── CHEAT_SHEET.txt            # Quick reference
├── LICENSE                    # MIT
├── requirements.txt           # (empty - stdlib only)
├── setup.py                   # pip installable
├── .gitignore
├── BUILD_COVERAGE_PLAN.md     # Phase 1
├── BUILD_AUDIT.md             # Phase 2
├── ARCHITECTURE.md            # Phase 3 (this file)
├── BUILD_REPORT.md            # Phase 8
└── branding/
    └── BRANDING_PROMPTS.md    # DALL-E prompts
```

---

## Design Principles Applied

1. **Delta Simplicity:** Size comparison (file.stat().st_size > threshold) - no ML needed
2. **Zero Dependencies:** gzip, json, pathlib, argparse, sqlite3, shutil, time, datetime
3. **Single File:** All logic in logrotator.py
4. **Windows Safe:** pathlib everywhere, copy-truncate for locked files, ASCII output
5. **Atomic Operations:** Rename before compress to prevent data loss during crash
6. **Graceful Degradation:** Per-file errors don't stop rotation of other files

---

*Built by ATLAS for Logan Smith / Metaphy LLC / Team Brain*
