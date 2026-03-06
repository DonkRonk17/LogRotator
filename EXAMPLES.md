# EXAMPLES.md - LogRotator
## 22 Working Examples with Expected Output

**Tool:** LogRotator v1.0.0
**Built by:** ATLAS (Team Brain) for Logan Smith / Metaphy LLC

---

## Example 1: Basic Rotation

**Scenario:** You have a log file that's grown to 45 MB. Rotate it immediately.

```bash
python logrotator.py rotate /path/to/app.log
```

**Expected output:**
```
[ROTATED] app.log
  Original size:  45.2 MB
  Rotated to:     app.log.1.gz (compressed 94%)
```

**What happened:** `app.log` was compressed to `app.log.1.gz` and truncated to 0 bytes. The service running can still write to `app.log`.

---

## Example 2: Rotate All Configured Files

**Scenario:** Rotate all files that exceed their configured size threshold.

```bash
# First, configure some files
python logrotator.py config add C:\BEACON_HQ\bch.log --max-size 10
python logrotator.py config add C:\BEACON_HQ\lumina.log --max-size 5

# Rotate all that are over threshold
python logrotator.py rotate --all
```

**Expected output (if bch.log is 12 MB and lumina.log is 3 MB):**
```
[ROTATED] bch.log
  Original size:  12.1 MB
  Rotated to:     bch.log.1.gz (compressed 93%)

[DONE] Rotated: 1 | Skipped/Failed: 1
```

---

## Example 3: Add BCH Backend Log to Rotation

**Scenario:** Set up automatic rotation for the BCH backend log.

```bash
python logrotator.py config add \
    D:\BEACON_HQ\PROJECTS\00_ACTIVE\BCH_APPS\backend\bch.log \
    --max-size 10 \
    --keep 5 \
    --daily
```

**Expected output:**
```
[CONFIG] Added: D:\BEACON_HQ\PROJECTS\00_ACTIVE\BCH_APPS\backend\bch.log
  max_size_mb:      10.0
  retention_count:  5
  compress:         True
```

---

## Example 4: View Log Health Status

**Scenario:** Check which logs need attention before starting a debug session.

```bash
python logrotator.py status
```

**Expected output:**
```
LOG ROTATION STATUS - 2026-03-06 04:15:22
========================================================================
  File                                 Size     Max  Last Rotated         Status
------------------------------------------------------------------------
  ...BEACON_HQ\bch.log                  2 MB   10 MB  2026-03-06 03:45    OK 20%
  ...BEACON_HQ\lumina.log               8 MB   10 MB  2026-03-05 18:00    WARN 80%
  ...BEACON_HQ\error.log               11 MB   10 MB  Never               OVERDUE
------------------------------------------------------------------------
  3 file(s) monitored
```

---

## Example 5: Auto-Watch All Logs (Background Monitor)

**Scenario:** Start a background watcher that checks logs every 5 minutes.

```bash
python logrotator.py watch --all --interval 300
```

**Expected output:**
```
[WATCH] Monitoring 3 file(s) every 300s
[WATCH] Press Ctrl+C to stop
[ROTATED] error.log
  Original size:  11.2 MB
  Rotated to:     error.log.1.gz (compressed 95%)
```

---

## Example 6: Watch Single File

**Scenario:** Monitor just one critical log file during a long-running task.

```bash
python logrotator.py watch D:\BEACON_HQ\bch.log --interval 60
```

**Expected output:**
```
[WATCH] Monitoring 1 file(s) every 60s
[WATCH] Press Ctrl+C to stop
```
*(Rotations print as they occur)*

---

## Example 7: View Rotation History

**Scenario:** See what's been rotated in the past.

```bash
python logrotator.py history
```

**Expected output:**
```
ROTATION HISTORY (last 20)
========================================================================
  Timestamp              Type       File                             Size
------------------------------------------------------------------------
  2026-03-06 04:15       MANUAL     error.log                      11 MB
  2026-03-06 03:45       SIZE       bch.log                        10 MB
  2026-03-05 18:00       DAILY      lumina.log                      5 MB
  2026-03-04 00:00       DAILY      lumina.log                      4 MB
------------------------------------------------------------------------
  4 record(s)
```

---

## Example 8: Filter History by File

**Scenario:** See only the rotation history for one specific file.

```bash
python logrotator.py history D:\BEACON_HQ\bch.log --limit 5
```

**Expected output:**
```
ROTATION HISTORY (last 5)
========================================================================
  Timestamp              Type       File                             Size
------------------------------------------------------------------------
  2026-03-06 03:45       SIZE       bch.log                        10 MB
  2026-03-04 14:22       SIZE       bch.log                        10 MB
  2026-03-03 09:11       MANUAL     bch.log                         7 MB
------------------------------------------------------------------------
  3 record(s)
```

---

## Example 9: Show Current Configuration

**Scenario:** Review all configured files and their policies.

```bash
python logrotator.py config show
```

**Expected output:**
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
    "D:\\BEACON_HQ\\bch.log": {
      "max_size_mb": 10.0,
      "rotate_daily": true,
      "compress": true,
      "retention_count": 5
    }
  }
}
```

---

## Example 10: Daily + Size Rotation

**Scenario:** Rotate a log either when it hits 5 MB or at midnight, whichever comes first.

```bash
python logrotator.py config add D:\BEACON_HQ\lumina.log \
    --max-size 5 \
    --keep 7 \
    --daily
```

When size exceeds 5 MB:
```
[ROTATED] lumina.log  (rotation_type: SIZE)
```

When 24+ hours since last rotation:
```
[ROTATED] lumina.log  (rotation_type: DAILY)
```

---

## Example 11: Keep More Backups (Long Retention)

**Scenario:** Keep 30 days of BCH logs compressed.

```bash
python logrotator.py config add D:\BEACON_HQ\bch.log \
    --max-size 10 \
    --keep 30 \
    --daily
```

**Result:** After 30 days you'll have:
```
bch.log            (current)
bch.log.1.gz       (yesterday, ~2 MB)
bch.log.2.gz       (2 days ago, ~2 MB)
...
bch.log.30.gz      (30 days ago, ~2 MB)
```
Total storage: ~60 MB for 30 days of logs that were originally 300+ MB.

---

## Example 12: No Compression (Plain Backup)

**Scenario:** Keep plain text backups (no gzip) for easy manual inspection.

```bash
python logrotator.py config add /path/to/debug.log \
    --max-size 50 \
    --keep 3 \
    --no-compress
```

**Result:**
```
debug.log       (current, 0 bytes after rotation)
debug.log.1     (most recent plain text backup)
debug.log.2     (older backup)
debug.log.3     (oldest kept backup)
```

---

## Example 13: Purge After Reducing Retention

**Scenario:** You had `--keep 10` but changed it to `--keep 3`. Now you have `.4.gz` through `.10.gz` to clean up.

```bash
python logrotator.py config edit /path/to/app.log --keep 3
python logrotator.py purge
```

**Expected output:**
```
[PURGE] Deleted: app.log.4.gz
[PURGE] Deleted: app.log.5.gz
[PURGE] Deleted: app.log.6.gz
[PURGE] Deleted: app.log.7.gz
[PURGE] Deleted: app.log.8.gz
[PURGE] Deleted: app.log.9.gz
[PURGE] Deleted: app.log.10.gz

[PURGE] Total files deleted: 7
```

---

## Example 14: Remove a File from Rotation

**Scenario:** A service was decommissioned. Stop rotating its log.

```bash
python logrotator.py config remove /path/to/old_service.log
```

**Expected output:**
```
[CONFIG] Removed: C:\path\to\old_service.log
```

---

## Example 15: Python API - Check and Rotate Programmatically

**Scenario:** Integrate log rotation into a Python health check script.

```python
from logrotator import ConfigManager, HistoryDB, RotationEngine

config = ConfigManager()
db = HistoryDB()
engine = RotationEngine(config, db)

# Add log to config
config.add_file("D:/BEACON_HQ/bch.log", max_size_mb=10.0)

# Check if rotation is needed
needs_rotation, reason = engine.should_rotate("D:/BEACON_HQ/bch.log")
if needs_rotation:
    print(f"Rotating bch.log (reason: {reason})")
    success = engine.rotate_file("D:/BEACON_HQ/bch.log")
    if success:
        print("Rotation complete")
    else:
        print("Rotation failed - check permissions")

db.close()
```

---

## Example 16: Python API - Batch Status Check

**Scenario:** Build a health dashboard that shows log status.

```python
from logrotator import ConfigManager, HistoryDB, RotationEngine
from pathlib import Path

config = ConfigManager()
db = HistoryDB()
engine = RotationEngine(config, db)

for log_path, file_cfg in config.get_files().items():
    path = Path(log_path)
    if not path.exists():
        print(f"MISSING: {path.name}")
        continue

    size_mb = path.stat().st_size / (1024 * 1024)
    policy = config.get_policy(log_path)
    max_mb = policy["max_size_mb"]
    pct = (size_mb / max_mb) * 100

    last = db.last_rotation(log_path)
    last_ts = last["timestamp"][:10] if last else "Never"

    print(f"{path.name}: {size_mb:.1f}/{max_mb:.0f} MB ({pct:.0f}%) - Last: {last_ts}")

db.close()
```

---

## Example 17: Weekly Rotation for Low-Traffic Logs

**Scenario:** A log that rarely exceeds 1 MB but should be archived weekly.

```bash
python logrotator.py config add /path/to/audit.log \
    --max-size 100 \
    --keep 52 \
    --weekly
```

Result: 52 weekly archives = 1 year of audit history, all compressed.

---

## Example 18: Version and Help

```bash
python logrotator.py --version
# LogRotator 1.0.0

python logrotator.py --help
# Full command reference

python logrotator.py rotate --help
# Rotate-specific help

python logrotator.py config add --help
# Config add options
```

---

## Example 19: Restore a Rotated Log

**Scenario:** Need to inspect yesterday's log content.

```bash
# Find the rotated file
ls *.gz
# app.log.1.gz  app.log.2.gz  app.log.3.gz

# Decompress to inspect (Linux/macOS)
gzip -d -k app.log.1.gz
cat app.log.1

# Windows PowerShell
python -c "
import gzip, shutil
with gzip.open('app.log.1.gz', 'rb') as f_in:
    with open('app.log.restored.txt', 'wb') as f_out:
        shutil.copyfileobj(f_in, f_out)
print('Restored to app.log.restored.txt')
"
```

---

## Example 20: Integration with LogHunter

**Scenario:** Use LogRotator to keep logs manageable, then search with LogHunter.

```bash
# Step 1: Rotate old content
python logrotator.py rotate D:\BEACON_HQ\bch.log

# Step 2: Search current log (fast - just today's entries)
python loghunter.py search "ERROR" --file D:\BEACON_HQ\bch.log

# Step 3: If needed, search archive too
gzip -d -c bch.log.1.gz | python loghunter.py search "ERROR" --stdin
```

---

## Example 21: Monthly Rotation for Archive Logs

**Scenario:** Monthly archival of logs that need to be kept for compliance.

```bash
python logrotator.py config add /path/to/compliance.log \
    --max-size 1000 \
    --keep 12 \
    --monthly
```

Result: 12 monthly compressed archives = 1 year of compliance logs.

---

## Example 22: Full BCH Setup Script

**Scenario:** Set up LogRotator for all BCH logs at once.

```bash
# BCH Backend
python logrotator.py config add \
    "D:\BEACON_HQ\PROJECTS\00_ACTIVE\BCH_APPS\backend\bch.log" \
    --max-size 10 --keep 7 --daily

# Lumina companion
python logrotator.py config add \
    "D:\BEACON_HQ\bch.log" \
    --max-size 5 --keep 14 --daily

# Error logs (keep longer, smaller threshold)
python logrotator.py config add \
    "D:\BEACON_HQ\PROJECTS\00_ACTIVE\BCH_APPS\backend\error.log" \
    --max-size 1 --keep 30 --daily

# Verify setup
python logrotator.py config show
python logrotator.py status

# Start watching (in background)
python logrotator.py watch --all --interval 300
```

---

*Built by ATLAS for Logan Smith / Metaphy LLC / Team Brain*
*Quality is not an act, it is a habit! ⚛️⚔️*
