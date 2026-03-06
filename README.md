# LogRotator

**Intelligent Log File Rotation & Archival Manager**

> Rotate, compress, archive, and purge log files from the command line.
> Zero external dependencies. Cross-platform. Works on any log file.

---

**Version:** 1.0.0
**Author:** ATLAS (Team Brain Implementation Lead)
**For:** Logan Smith / Metaphy LLC / Team Brain
**Date:** March 2026
**License:** MIT
**Tool #91** in the Team Brain Arsenal

---

## What Is LogRotator?

LogRotator is a professional log lifecycle management tool for developers, sysadmins, and AI agents running long-lived services. It fills a genuine gap in the Team Brain arsenal: while **LogHunter** searches log files, **LogRotator** manages their entire lifecycle — from rotation to archival to purge.

**If you run BCH, Lumina, Ollama, or any persistent service — you need LogRotator.**

```
app.log grows to 50 MB -->  LogRotator rotates it
app.log.1.gz (2 MB)    -->  96% compression ratio
app.log.2.gz            -->  keeps last 5 rotations
app.log.6.gz (beyond 5) --> auto-purged
```

---

## The Gap It Fills

| Tool | What It Does |
|------|-------------|
| LogHunter (#26) | Search and filter log contents |
| **LogRotator (#91)** | **Manage log file lifecycle: rotate, compress, archive, purge** |

No overlap. Complementary tools. Together: complete log management.

---

## Quick Start

```bash
# Rotate a log file right now
python logrotator.py rotate /path/to/app.log

# Add to automatic rotation (10 MB limit, keep 5 backups)
python logrotator.py config add /path/to/app.log --max-size 10 --keep 5

# Check all configured log sizes and health
python logrotator.py status

# Auto-rotate in background (checks every 60s)
python logrotator.py watch --all

# View rotation history
python logrotator.py history

# Purge backups beyond retention limit
python logrotator.py purge
```

---

## Installation

**No installation required.** Single Python file, zero external dependencies.

```bash
# Clone or download
git clone https://github.com/DonkRonk17/LogRotator
cd LogRotator

# Use immediately
python logrotator.py --help

# Optional: Make executable (Linux/macOS)
chmod +x logrotator.py
ln -s /path/to/logrotator.py /usr/local/bin/logrotate

# Optional: Install via pip
pip install -e .
```

**Requirements:**
- Python 3.9+ (no external packages needed)
- Works on Windows, Linux, macOS

---

## Commands Reference

### `rotate` - Rotate Log Files

Rotate a log file immediately, regardless of its size.

```bash
# Rotate a single file
python logrotator.py rotate /path/to/app.log

# Rotate all configured files (only those exceeding their threshold)
python logrotator.py rotate --all
```

**Output:**
```
[ROTATED] app.log
  Original size:  45.2 MB
  Rotated to:     app.log.1.gz (compressed 94%)
```

**What happens:**
1. Existing `.1.gz` shifts to `.2.gz`, `.2.gz` to `.3.gz`, etc.
2. Current log is compressed to `.1.gz`
3. Original log is truncated to 0 bytes (service continues writing)
4. Files beyond `retention_count` are deleted
5. Event recorded in history database

---

### `watch` - Auto-Rotate (Monitor Mode)

Continuously monitor log files and rotate when thresholds are exceeded.

```bash
# Watch a single file (checks every 60s by default)
python logrotator.py watch /path/to/app.log

# Watch all configured files
python logrotator.py watch --all

# Custom interval (check every 30 seconds)
python logrotator.py watch --all --interval 30

# Press Ctrl+C to stop
```

**Use cases:**
- Run in background while BCH backend is running
- Keep logs manageable during long debug sessions
- Integrate with system startup scripts

---

### `status` - Log Health Report

Display size, age, and rotation status for all configured log files.

```bash
# Status for all configured files
python logrotator.py status

# Status for a specific file
python logrotator.py status /path/to/app.log
```

**Output:**
```
LOG ROTATION STATUS - 2026-03-06 04:15:22
========================================================================
  File                                 Size     Max  Last Rotated         Status
------------------------------------------------------------------------
  C:\BEACON_HQ\bch.log                  2 MB   10 MB  2026-03-06 03:45    OK 20%
  C:\BEACON_HQ\lumina.log               8 MB   10 MB  2026-03-05 18:00    WARN 80%
  C:\BEACON_HQ\error.log               11 MB   10 MB  Never               OVERDUE
------------------------------------------------------------------------
  3 file(s) monitored
```

**Status indicators:**
- `OK XX%` - Under threshold, percentage used
- `WARN XX%` - 80%+ of max size reached
- `OVERDUE` - File exceeds max size, needs rotation
- `MISSING` - Configured file doesn't exist

---

### `config` - Manage Rotation Policies

Add, edit, remove, and view file rotation configurations.

```bash
# Add a file with custom settings
python logrotator.py config add /path/to/app.log

# With specific settings
python logrotator.py config add /path/to/app.log \
    --max-size 10 \    # Rotate at 10 MB
    --keep 5 \         # Keep last 5 backups
    --days 30 \        # Keep backups for 30 days
    --daily \          # Also rotate daily
    --no-compress      # Don't gzip (keep plain .1 .2 .3)

# Edit an existing configuration
python logrotator.py config edit /path/to/app.log --max-size 20

# Remove from rotation management
python logrotator.py config remove /path/to/app.log

# Show all configured files and their policies
python logrotator.py config show
```

**Config file location:** `~/.logrotator/config.json`

**Config options:**
| Option | Default | Description |
|--------|---------|-------------|
| `--max-size` | 10 MB | File size threshold for rotation |
| `--keep` | 5 | Number of rotated files to retain |
| `--days` | 30 | Days to retain rotated files |
| `--daily` | off | Rotate once per day |
| `--weekly` | off | Rotate once per week |
| `--monthly` | off | Rotate once per month |
| `--no-compress` | off | Disable gzip compression |

---

### `history` - Rotation History

View all past rotation events with sizes and compression ratios.

```bash
# Show last 20 rotations (default)
python logrotator.py history

# Filter by specific log file
python logrotator.py history /path/to/app.log

# Show last 50 records
python logrotator.py history --limit 50
```

**Output:**
```
ROTATION HISTORY (last 10)
========================================================================
  Timestamp              Type       File                             Size
------------------------------------------------------------------------
  2026-03-06 04:15       MANUAL     bch.log                        45 MB
  2026-03-05 18:00       SIZE       lumina.log                     10 MB
  2026-03-05 00:00       DAILY      app.log                         2 MB
  2026-03-04 12:30       MANUAL     error.log                       8 MB
------------------------------------------------------------------------
  4 record(s)
```

**Rotation types:**
- `MANUAL` - User triggered with `rotate` command
- `SIZE` - Automatic, triggered by size threshold
- `DAILY` - Automatic, triggered by daily schedule
- `WEEKLY` - Automatic, triggered by weekly schedule
- `MONTHLY` - Automatic, triggered by monthly schedule

---

### `purge` - Delete Old Backups

Remove rotated files that exceed the configured retention count.

```bash
python logrotator.py purge
```

**Output:**
```
[PURGE] Deleted: app.log.6.gz
[PURGE] Deleted: app.log.7.gz

[PURGE] Total files deleted: 2
```

**When to use:** If you manually lowered `--keep` from 10 to 5, purge removes the excess `.6.gz` through `.10.gz` files.

---

## Rotation Strategy

LogRotator uses a **copy-truncate** strategy that works safely even on Windows where files may be locked by running services:

```
Before:
  app.log (45 MB - service writing here)

Step 1: Copy + compress
  app.log.1.gz (2.7 MB - compressed)

Step 2: Truncate original
  app.log (0 bytes - service continues writing to same file handle)

After:
  app.log (0 bytes - fresh)
  app.log.1.gz (2.7 MB - today's logs, 94% compression)
```

**Why not rename?** On Windows, services keep file handles open. Renaming would break the service's ability to write. Copy-truncate safely preserves the file path while clearing the content.

**Why gzip?** Python's built-in `gzip` module achieves 90-97% compression on text log files. A 50 MB log file becomes ~2 MB. No external tools needed.

---

## Configuration File

Config stored at `~/.logrotator/config.json`:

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
    "C:\\BEACON_HQ\\bch.log": {
      "max_size_mb": 10.0,
      "rotate_daily": true,
      "compress": true,
      "retention_count": 5
    },
    "C:\\BEACON_HQ\\lumina.log": {
      "max_size_mb": 5.0,
      "rotate_weekly": true,
      "compress": true,
      "retention_count": 7
    }
  }
}
```

**Global defaults** apply to all files unless overridden at the file level.

---

## BCH Integration Examples

### Protect BCH Backend Logs

```bash
# Add BCH backend log to rotation (10 MB, keep 5, rotate daily)
python logrotator.py config add D:\BEACON_HQ\PROJECTS\00_ACTIVE\BCH_APPS\backend\bch.log \
    --max-size 10 --keep 5 --daily

# Add Lumina log
python logrotator.py config add D:\BEACON_HQ\bch.log \
    --max-size 5 --keep 10 --weekly
```

### Add to BCH Startup Script

```python
import subprocess

# In your BCH startup - start log watcher in background
subprocess.Popen([
    "python", "logrotator.py", "watch", "--all", "--interval", "300"
])
```

### Check Before Long Sessions

```bash
# Before starting a long debug session:
python logrotator.py status
python logrotator.py rotate --all
```

---

## Team Brain Integration

### With LogHunter (#26)

```bash
# 1. LogRotator manages size (keeps logs searchable)
python logrotator.py rotate --all

# 2. LogHunter searches efficiently (smaller files = faster grep)
python loghunter.py search "ERROR" --file bch.log
```

### With BatchRunner (#67)

```python
# In a batch pipeline
steps = [
    "python logrotator.py rotate --all",   # Rotate first
    "python loghunter.py export errors",   # Then analyze
    "python csvquery.py stats errors.csv", # Then report
]
```

### With HashGuard (#53)

```bash
# Verify log integrity before rotation
python hashguard.py check bch.log
python logrotator.py rotate bch.log
```

### With ServiceMonitor (#65)

```bash
# After rotating, restart monitoring with fresh baseline
python logrotator.py rotate --all
python servicemonitor.py reset-baseline
```

---

## Error Handling

### Permission Denied

```
[ERROR] Permission denied: [WinError 5] ...
  Hint: Try running with elevated privileges.
```

**Solution:** Run PowerShell/terminal as Administrator.

### File Not Found

```
[ERROR] File not found: C:\path\to\app.log
```

**Solution:** Verify the path exists. Use `config remove` to remove stale entries.

### No Files Configured

```
[INFO] No files configured. Use: logrotate config add <file>
```

**Solution:** Add files with `config add` before using `rotate --all` or `watch --all`.

### Disk Full During Rotation

If disk fills during compression, LogRotator:
1. Detects the failure
2. Removes the partial `.gz` file
3. Leaves the original log untouched
4. Reports the error clearly

---

## Python API

Use LogRotator programmatically in your own tools:

```python
from pathlib import Path
from logrotator import ConfigManager, HistoryDB, RotationEngine

# Setup
config = ConfigManager()
db = HistoryDB()
engine = RotationEngine(config, db)

# Add a file to config
config.add_file("/path/to/app.log", max_size_mb=10.0, retention_count=5)

# Check if rotation needed
needs, reason = engine.should_rotate("/path/to/app.log")
if needs:
    engine.rotate_file("/path/to/app.log", rotation_type=reason)

# Rotate all configured files
rotated, skipped = engine.rotate_all()
print(f"Rotated: {rotated}, Skipped: {skipped}")

# Get history
history = db.get_history("/path/to/app.log", limit=10)
for record in history:
    print(f"{record['timestamp']}: {record['original_size_bytes']} bytes")

# Watch mode (blocking)
engine.watch(log_paths=["/path/to/app.log"], interval=60)

# Purge excess backups
engine.purge()

# Always close the database
db.close()
```

---

## Architecture Overview

```
logrotator.py (single file, stdlib only)
├── ConfigManager       - JSON config at ~/.logrotator/config.json
├── HistoryDB           - SQLite history at ~/.logrotator/history.db
└── RotationEngine
    ├── should_rotate() - Size/time decision logic
    ├── rotate_file()   - Copy-truncate + gzip strategy
    ├── rotate_all()    - Batch rotation
    ├── watch()         - Monitor mode (poll loop)
    ├── purge()         - Delete excess backups
    └── status()        - Health report table
```

**Data stored at `~/.logrotator/`:**
- `config.json` - Rotation policies
- `history.db` - SQLite rotation event log

---

## Testing

```bash
# Run all 51 tests
python -m pytest test_logrotator.py -v

# Run with coverage
python -m pytest test_logrotator.py --cov=logrotator --cov-report=term-missing
```

**Test coverage:** 51 tests (100% pass rate)
- ConfigManager: 9 tests
- HistoryDB: 5 tests
- RotationEngine (decisions): 6 tests
- RotationEngine (rotation): 7 tests
- rotate_all: 2 tests
- purge: 1 test
- CLI integration: 12 tests
- Edge cases: 9 tests

---

## Bugs Fixed During Development

### Bug #1: Path Normalization on Windows
**Symptom:** `get_policy("/var/log/app.log")` returned defaults instead of saved policy.
**Root Cause:** `add_file()` normalized path via `Path.resolve()` but `get_policy()` used raw string.
**Fix:** Added `Path.resolve()` normalization in `get_policy()` as well.

### Bug #2: Purge Loop Stopping Too Early
**Symptom:** `purge()` only deleted 1 file when 2 were expected.
**Root Cause:** Loop `break`ed on first non-existent file number, missing non-sequential gaps.
**Fix:** Look-ahead check: only break if both current and next files are missing.

### Bug #3: Test Platform Assumption
**Symptom:** Tests using Unix-style `/var/log/` paths failed on Windows.
**Root Cause:** Tests assumed paths wouldn't be normalized by `Path.resolve()`.
**Fix:** Tests now use `str(tmpdir / "filename")` for platform-correct paths.

---

## Frequently Asked Questions

**Q: Will rotation interrupt a service that's writing to the log?**
A: No. LogRotator uses copy-truncate: it copies the log content to a backup, then truncates the original to 0 bytes. The service continues writing to the same file path and file handle.

**Q: How much disk space does compression save?**
A: Typically 90-97% for text log files. A 50 MB log file compresses to ~2 MB with gzip.

**Q: Can I restore a rotated log?**
A: Yes. The `.1.gz`, `.2.gz` etc. files are standard gzip. Decompress with:
```bash
gzip -d app.log.1.gz          # Linux/macOS
python -c "import gzip,shutil; shutil.copyfileobj(gzip.open('app.log.1.gz'), open('restored.log', 'wb'))"  # Windows
```

**Q: How do I add LogRotator to Windows Task Scheduler?**
A: Create a scheduled task:
- Program: `python`
- Arguments: `C:\path\to\logrotator.py rotate --all`
- Schedule: Daily

Or use watch mode which runs continuously:
```bash
python logrotator.py watch --all --interval 300
```

**Q: What if the config file gets corrupted?**
A: LogRotator detects JSON parse errors and falls back to defaults automatically. Your configured files list will be cleared but no data loss occurs.

**Q: Is this compatible with Linux logrotate?**
A: LogRotator uses the same numbered rotation scheme (`.1`, `.2`, etc.) as Linux logrotate, but is not a drop-in replacement. It handles Python-written services and tools; for system-level rotation, use native logrotate.

---

## Roadmap

- [ ] v1.1: Email/Webhook notification on rotation
- [ ] v1.1: Archive to S3/cloud storage target
- [ ] v1.2: Pre/post rotation hooks (scripts)
- [ ] v1.2: Pattern-based file matching (`*.log` in directory)
- [ ] v2.0: TOML config format support
- [ ] v2.0: Systemd service integration (Linux)

---

## File Layout

```
LogRotator/
├── logrotator.py              # Main tool (~550 lines, stdlib only)
├── test_logrotator.py         # Test suite (51 tests, 100% pass)
├── README.md                  # This file (400+ lines)
├── EXAMPLES.md                # 10+ working examples
├── CHEAT_SHEET.txt            # Quick reference card
├── LICENSE                    # MIT
├── requirements.txt           # (empty - zero dependencies)
├── setup.py                   # pip installable
├── .gitignore
├── BUILD_COVERAGE_PLAN.md     # Phase 1 - scope and criteria
├── BUILD_AUDIT.md             # Phase 2 - 90+ tools reviewed
├── ARCHITECTURE.md            # Phase 3 - component design
├── BUILD_REPORT.md            # Phase 8 - metrics and learnings
└── branding/
    └── BRANDING_PROMPTS.md    # DALL-E prompts for logo generation
```

---

## Credits

**Built by:** ATLAS (Team Brain Implementation Lead)
**For:** Logan Smith / Metaphy LLC
**Team Brain:** ATLAS, FORGE, CLIO, BOLT, IRIS, PORTER, NEXUS, OPUS, LAIA

**Philosophy:**
> "Build something extremely useful, that is easy to use, solves a common problem,
> and has clear instructions on how to implement, install and use."

---

## License

MIT License — See LICENSE file.

Free to use, modify, and distribute. Attribution appreciated.

---

*Quality is not an act, it is a habit! ⚛️⚔️*
*For the Maximum Benefit of Life. One World. One Family. One Love.*
