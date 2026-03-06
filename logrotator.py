#!/usr/bin/env python3
"""
LogRotator - Intelligent Log File Rotation & Archival Manager
==============================================================

Rotate, compress, archive, and purge log files from the command line.
Zero external dependencies. Cross-platform. Works on any log file.

Usage:
    python logrotator.py rotate app.log
    python logrotator.py watch app.log
    python logrotator.py status
    python logrotator.py config add app.log --max-size 10 --keep 5
    python logrotator.py history
    python logrotator.py purge

Author: ATLAS (Team Brain Implementation Lead)
For:    Logan Smith / Metaphy LLC
Date:   March 2026
Version: 1.0.0
License: MIT
"""

import argparse
import gzip
import json
import os
import shutil
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------------------------

VERSION = "1.0.0"
DATA_DIR = Path.home() / ".logrotator"
CONFIG_PATH = DATA_DIR / "config.json"
DB_PATH = DATA_DIR / "history.db"

DEFAULT_GLOBAL = {
    "compress": True,
    "retention_count": 5,
    "retention_days": 30,
    "poll_interval_seconds": 60,
    "archive_dir": None,
}

DEFAULT_FILE_POLICY = {
    "max_size_mb": 10.0,
    "rotate_daily": False,
    "rotate_weekly": False,
    "rotate_monthly": False,
    "compress": None,           # None = inherit from global
    "retention_count": None,    # None = inherit from global
    "retention_days": None,     # None = inherit from global
    "enabled": True,
}


# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now_local_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def human_size(size_bytes: int) -> str:
    """Format bytes as human-readable string."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 ** 2:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 ** 3:
        return f"{size_bytes / (1024**2):.1f} MB"
    else:
        return f"{size_bytes / (1024**3):.2f} GB"


def truncate_path(path: str, maxlen: int = 40) -> str:
    """Truncate path for display."""
    if len(path) <= maxlen:
        return path
    return "..." + path[-(maxlen - 3):]


def safe_print(msg: str) -> None:
    """Print with encoding safety for Windows cp1252 terminals."""
    try:
        print(msg)
    except UnicodeEncodeError:
        print(msg.encode("ascii", errors="replace").decode("ascii"))


# ---------------------------------------------------------------------------
# DATA DIRECTORY INIT
# ---------------------------------------------------------------------------

def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# CONFIG MANAGER
# ---------------------------------------------------------------------------

class ConfigManager:
    """Manage per-file rotation policies stored as JSON."""

    def __init__(self, config_path: Path = CONFIG_PATH):
        self.path = config_path
        self._data: dict = {}
        self._load()

    def _default_config(self) -> dict:
        return {"global": DEFAULT_GLOBAL.copy(), "files": {}}

    def _load(self) -> None:
        ensure_data_dir()
        if not self.path.exists():
            self._data = self._default_config()
            return
        try:
            with open(self.path, encoding="utf-8") as f:
                self._data = json.load(f)
            # Ensure required keys exist
            if "global" not in self._data:
                self._data["global"] = DEFAULT_GLOBAL.copy()
            if "files" not in self._data:
                self._data["files"] = {}
        except (json.JSONDecodeError, OSError):
            safe_print(f"[WARN] Config file corrupt or unreadable, using defaults: {self.path}")
            self._data = self._default_config()

    def _save(self) -> None:
        ensure_data_dir()
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2)
        tmp.replace(self.path)

    def get_global(self) -> dict:
        merged = DEFAULT_GLOBAL.copy()
        merged.update(self._data.get("global", {}))
        return merged

    def get_files(self) -> dict:
        return self._data.get("files", {})

    def get_policy(self, log_path: str) -> dict:
        """Get effective policy for a file, merging global defaults."""
        global_cfg = self.get_global()
        norm_path = str(Path(log_path).resolve())
        file_cfg = self._data.get("files", {}).get(norm_path, {})

        policy = DEFAULT_FILE_POLICY.copy()
        policy.update(file_cfg)

        # Resolve None values from global
        if policy["compress"] is None:
            policy["compress"] = global_cfg.get("compress", True)
        if policy["retention_count"] is None:
            policy["retention_count"] = global_cfg.get("retention_count", 5)
        if policy["retention_days"] is None:
            policy["retention_days"] = global_cfg.get("retention_days", 30)

        return policy

    def add_file(self, log_path: str, **kwargs) -> None:
        """Add or update a file's rotation policy."""
        norm_path = str(Path(log_path).resolve())
        existing = self._data["files"].get(norm_path, DEFAULT_FILE_POLICY.copy())
        existing.update({k: v for k, v in kwargs.items() if v is not None})
        self._data["files"][norm_path] = existing
        self._save()

    def remove_file(self, log_path: str) -> bool:
        norm_path = str(Path(log_path).resolve())
        if norm_path in self._data["files"]:
            del self._data["files"][norm_path]
            self._save()
            return True
        return False

    def set_global(self, **kwargs) -> None:
        for k, v in kwargs.items():
            if v is not None:
                self._data["global"][k] = v
        self._save()


# ---------------------------------------------------------------------------
# HISTORY DATABASE
# ---------------------------------------------------------------------------

class HistoryDB:
    """SQLite-backed rotation history."""

    def __init__(self, db_path: Path = DB_PATH):
        self.path = db_path
        self._conn: sqlite3.Connection | None = None
        self._init()

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            ensure_data_dir()
            self._conn = sqlite3.connect(str(self.path))
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def _init(self) -> None:
        conn = self._get_conn()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS rotations (
                id                    INTEGER PRIMARY KEY AUTOINCREMENT,
                log_path              TEXT NOT NULL,
                rotated_to            TEXT NOT NULL,
                original_size_bytes   INTEGER,
                compressed_size_bytes INTEGER,
                rotation_type         TEXT,
                timestamp             TEXT NOT NULL,
                success               INTEGER DEFAULT 1,
                error_msg             TEXT
            )
        """)
        conn.commit()

    def record(self, log_path: str, rotated_to: str, original_size: int,
               compressed_size: int | None, rotation_type: str,
               success: bool = True, error_msg: str = "") -> None:
        conn = self._get_conn()
        conn.execute("""
            INSERT INTO rotations
              (log_path, rotated_to, original_size_bytes, compressed_size_bytes,
               rotation_type, timestamp, success, error_msg)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (log_path, rotated_to, original_size, compressed_size,
              rotation_type, now_iso(), 1 if success else 0, error_msg))
        conn.commit()

    def last_rotation(self, log_path: str) -> dict | None:
        conn = self._get_conn()
        row = conn.execute("""
            SELECT * FROM rotations
            WHERE log_path = ? AND success = 1
            ORDER BY timestamp DESC LIMIT 1
        """, (log_path,)).fetchone()
        return dict(row) if row else None

    def get_history(self, log_path: str | None = None, limit: int = 50) -> list[dict]:
        conn = self._get_conn()
        if log_path:
            rows = conn.execute("""
                SELECT * FROM rotations WHERE log_path = ?
                ORDER BY timestamp DESC LIMIT ?
            """, (log_path, limit)).fetchall()
        else:
            rows = conn.execute("""
                SELECT * FROM rotations
                ORDER BY timestamp DESC LIMIT ?
            """, (limit,)).fetchall()
        return [dict(r) for r in rows]

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None


# ---------------------------------------------------------------------------
# ROTATION ENGINE
# ---------------------------------------------------------------------------

class RotationEngine:
    """Core log rotation logic."""

    def __init__(self, config: ConfigManager, db: HistoryDB):
        self.config = config
        self.db = db

    # ---- Decision logic ------------------------------------------------

    def should_rotate_by_size(self, log_path: Path, policy: dict) -> bool:
        """Return True if file exceeds max_size_mb."""
        if not log_path.exists():
            return False
        max_bytes = int(policy["max_size_mb"] * 1024 * 1024)
        return log_path.stat().st_size >= max_bytes

    def should_rotate_by_time(self, log_path: str, policy: dict) -> bool:
        """Return True if time-based rotation is due."""
        if not any([policy.get("rotate_daily"), policy.get("rotate_weekly"),
                    policy.get("rotate_monthly")]):
            return False

        last = self.db.last_rotation(log_path)
        if not last:
            return True  # Never rotated - rotate now

        try:
            last_ts = datetime.fromisoformat(last["timestamp"].replace("Z", "+00:00"))
        except (ValueError, KeyError):
            return True

        elapsed_days = (datetime.now(timezone.utc) - last_ts).total_seconds() / 86400

        if policy.get("rotate_daily") and elapsed_days >= 1:
            return True
        if policy.get("rotate_weekly") and elapsed_days >= 7:
            return True
        if policy.get("rotate_monthly") and elapsed_days >= 30:
            return True
        return False

    def should_rotate(self, log_path: str, policy: dict | None = None) -> tuple[bool, str]:
        """Return (should_rotate, reason)."""
        p = policy or self.config.get_policy(log_path)
        path = Path(log_path)

        if not path.exists():
            return False, "file_not_found"

        if self.should_rotate_by_size(path, p):
            return True, "SIZE"

        if self.should_rotate_by_time(log_path, p):
            if p.get("rotate_daily"):
                return True, "DAILY"
            if p.get("rotate_weekly"):
                return True, "WEEKLY"
            if p.get("rotate_monthly"):
                return True, "MONTHLY"

        return False, "none"

    # ---- Rotation logic ------------------------------------------------

    def _get_rotated_name(self, log_path: Path, n: int, compress: bool) -> Path:
        """Generate rotated filename: app.log.1 or app.log.1.gz"""
        suffix = f".{n}.gz" if compress else f".{n}"
        return log_path.with_name(log_path.name + suffix)

    def _shift_existing_rotations(self, log_path: Path, retain: int, compress: bool) -> None:
        """Shift .1 -> .2 -> .3 etc., delete beyond retain count."""
        # Delete if beyond retention
        for n in range(retain, retain + 10):
            candidate = self._get_rotated_name(log_path, n, compress)
            if candidate.exists():
                candidate.unlink()
            # Also try without compression
            candidate_nc = log_path.with_name(log_path.name + f".{n}")
            if candidate_nc.exists():
                candidate_nc.unlink()

        # Shift existing: highest first
        for n in range(retain - 1, 0, -1):
            old = self._get_rotated_name(log_path, n, compress)
            new = self._get_rotated_name(log_path, n + 1, compress)
            if old.exists():
                old.rename(new)
            # Also handle uncompressed variants
            old_nc = log_path.with_name(log_path.name + f".{n}")
            new_nc = log_path.with_name(log_path.name + f".{n + 1}")
            if old_nc.exists():
                old_nc.rename(new_nc)

    def _compress_file(self, source: Path, dest: Path) -> int:
        """Compress source -> dest.gz. Returns compressed size."""
        with open(source, "rb") as f_in:
            with gzip.open(dest, "wb", compresslevel=6) as f_out:
                shutil.copyfileobj(f_in, f_out)
        return dest.stat().st_size

    def rotate_file(self, log_path: str, rotation_type: str = "MANUAL",
                    policy: dict | None = None, verbose: bool = True) -> bool:
        """
        Rotate a single log file.
        Returns True on success, False on failure.
        """
        path = Path(log_path).resolve()
        log_str = str(path)

        if not path.exists():
            if verbose:
                safe_print(f"[ERROR] File not found: {path}")
            return False

        p = policy or self.config.get_policy(log_str)
        compress = p.get("compress", True)
        retain = max(1, int(p.get("retention_count", 5)))

        original_size = path.stat().st_size
        rotated_path = self._get_rotated_name(path, 1, compress)
        compressed_size = None

        try:
            # Shift existing rotated files
            self._shift_existing_rotations(path, retain, compress)

            if compress:
                # Strategy: copy-compress to .1.gz, then truncate original
                # This handles locked files on Windows too
                tmp_copy = path.with_name(path.name + ".rotating")
                shutil.copy2(str(path), str(tmp_copy))
                self._compress_file(tmp_copy, rotated_path)
                tmp_copy.unlink()
                # Truncate original (safe for services still writing)
                with open(str(path), "w") as f:
                    pass  # truncate
                compressed_size = rotated_path.stat().st_size
            else:
                # Atomic rename then create new empty file
                tmp = path.with_name(path.name + ".rotating")
                shutil.copy2(str(path), str(tmp))
                tmp.rename(rotated_path)
                # Create fresh log file
                path.touch()

            self.db.record(
                log_str, str(rotated_path), original_size,
                compressed_size, rotation_type
            )

            if verbose:
                ratio = ""
                if compressed_size and original_size > 0:
                    pct = (1 - compressed_size / original_size) * 100
                    ratio = f" (compressed {pct:.0f}%)"
                safe_print(f"[ROTATED] {path.name}")
                safe_print(f"  Original size:  {human_size(original_size)}")
                safe_print(f"  Rotated to:     {rotated_path.name}{ratio}")
            return True

        except PermissionError as e:
            msg = f"Permission denied: {e}"
            self.db.record(log_str, str(rotated_path), original_size, None,
                           rotation_type, success=False, error_msg=msg)
            if verbose:
                safe_print(f"[ERROR] {msg}")
                safe_print(f"  Hint: Try running with elevated privileges.")
            return False

        except OSError as e:
            msg = f"OS error during rotation: {e}"
            self.db.record(log_str, str(rotated_path), original_size, None,
                           rotation_type, success=False, error_msg=msg)
            if verbose:
                safe_print(f"[ERROR] {msg}")
            # Clean up partial .gz if it exists and original untouched
            if rotated_path.exists() and path.stat().st_size > 0:
                try:
                    rotated_path.unlink()
                except OSError:
                    pass
            return False

    def rotate_all(self, rotation_type: str = "MANUAL",
                   verbose: bool = True) -> tuple[int, int]:
        """Rotate all configured files that need rotation.
        Returns (rotated_count, skipped_count).
        """
        files = self.config.get_files()
        if not files:
            if verbose:
                safe_print("[INFO] No files configured. Use: logrotate config add <file>")
            return 0, 0

        rotated = 0
        skipped = 0
        for log_path, _ in files.items():
            policy = self.config.get_policy(log_path)
            if not policy.get("enabled", True):
                skipped += 1
                continue

            needs_rotation, reason = self.should_rotate(log_path, policy)
            if needs_rotation:
                success = self.rotate_file(log_path, rotation_type=reason,
                                           policy=policy, verbose=verbose)
                if success:
                    rotated += 1
                else:
                    skipped += 1
            else:
                skipped += 1

        return rotated, skipped

    # ---- Watch mode ----------------------------------------------------

    def watch(self, log_paths: list[str] | None = None,
              interval: int | None = None, verbose: bool = True) -> None:
        """
        Continuously monitor and rotate logs.
        If log_paths is None, watches all configured files.
        """
        global_cfg = self.config.get_global()
        poll_interval = interval or global_cfg.get("poll_interval_seconds", 60)

        if log_paths:
            watch_set = {str(Path(p).resolve()) for p in log_paths}
        else:
            watch_set = set(self.config.get_files().keys())

        if not watch_set:
            safe_print("[WARN] No files to watch. Add files with: logrotate config add <file>")
            return

        if verbose:
            safe_print(f"[WATCH] Monitoring {len(watch_set)} file(s) every {poll_interval}s")
            safe_print(f"[WATCH] Press Ctrl+C to stop")

        try:
            while True:
                for log_path in watch_set:
                    policy = self.config.get_policy(log_path)
                    needs, reason = self.should_rotate(log_path, policy)
                    if needs:
                        self.rotate_file(log_path, rotation_type=reason,
                                         policy=policy, verbose=verbose)
                time.sleep(poll_interval)
        except KeyboardInterrupt:
            if verbose:
                safe_print("\n[WATCH] Stopped.")

    # ---- Purge ---------------------------------------------------------

    def purge(self, verbose: bool = True) -> int:
        """Delete rotated files beyond retention_count for all configured logs."""
        files = self.config.get_files()
        total_purged = 0

        for log_path_str in files:
            log_path = Path(log_path_str)
            policy = self.config.get_policy(log_path_str)
            retain = max(1, int(policy.get("retention_count", 5)))
            compress = policy.get("compress", True)

            purged = 0
            for n in range(retain + 1, retain + 50):
                deleted_any = False
                candidate = self._get_rotated_name(log_path, n, compress)
                if candidate.exists():
                    candidate.unlink()
                    purged += 1
                    deleted_any = True
                    if verbose:
                        safe_print(f"[PURGE] Deleted: {candidate.name}")
                # Also uncompressed variant
                candidate_nc = log_path.with_name(log_path.name + f".{n}")
                if candidate_nc.exists():
                    candidate_nc.unlink()
                    purged += 1
                    deleted_any = True
                    if verbose:
                        safe_print(f"[PURGE] Deleted: {candidate_nc.name}")
                # Stop if neither compressed nor uncompressed found for 3 consecutive numbers
                if not deleted_any:
                    # Check if next 2 also missing before giving up
                    next_gz = self._get_rotated_name(log_path, n + 1, compress)
                    next_nc = log_path.with_name(log_path.name + f".{n + 1}")
                    if not next_gz.exists() and not next_nc.exists():
                        break

            total_purged += purged

        if verbose:
            safe_print(f"\n[PURGE] Total files deleted: {total_purged}")
        return total_purged

    # ---- Status --------------------------------------------------------

    def status(self, log_paths: list[str] | None = None) -> None:
        """Print status table for configured (or specified) log files."""
        if log_paths:
            files = {str(Path(p).resolve()): {} for p in log_paths}
        else:
            files = self.config.get_files()

        if not files:
            safe_print("[INFO] No files configured. Use: logrotate config add <file>")
            return

        safe_print(f"\nLOG ROTATION STATUS - {now_local_str()}")
        safe_print("=" * 72)
        safe_print(f"  {'File':<36} {'Size':>8} {'Max':>8} {'Last Rotated':<20} {'Status'}")
        safe_print("-" * 72)

        for log_path_str in files:
            path = Path(log_path_str)
            policy = self.config.get_policy(log_path_str)
            max_mb = policy.get("max_size_mb", 10.0)

            # File existence and size
            if not path.exists():
                size_str = "NOT FOUND"
                status = "MISSING"
                last_str = "-"
            else:
                size_bytes = path.stat().st_size
                size_str = human_size(size_bytes)
                max_bytes = int(max_mb * 1024 * 1024)
                pct = (size_bytes / max_bytes * 100) if max_bytes > 0 else 0

                if pct >= 100:
                    status = "OVERDUE"
                elif pct >= 80:
                    status = f"WARN {pct:.0f}%"
                else:
                    status = f"OK {pct:.0f}%"

                # Last rotation
                last = self.db.last_rotation(log_path_str)
                if last:
                    try:
                        ts = datetime.fromisoformat(last["timestamp"].replace("Z", "+00:00"))
                        last_str = ts.strftime("%Y-%m-%d %H:%M")
                    except (ValueError, KeyError):
                        last_str = last.get("timestamp", "-")
                else:
                    last_str = "Never"

            display_name = truncate_path(log_path_str, 36)
            max_str = f"{max_mb:.0f} MB"
            safe_print(f"  {display_name:<36} {size_str:>8} {max_str:>8} {last_str:<20} {status}")

        safe_print("-" * 72)
        safe_print(f"  {len(files)} file(s) monitored\n")


# ---------------------------------------------------------------------------
# CLI COMMANDS
# ---------------------------------------------------------------------------

def cmd_rotate(args, engine: RotationEngine) -> int:
    if args.all:
        rotated, skipped = engine.rotate_all(rotation_type="MANUAL")
        safe_print(f"\n[DONE] Rotated: {rotated} | Skipped/Failed: {skipped}")
        return 0 if rotated >= 0 else 1
    elif args.logfile:
        success = engine.rotate_file(args.logfile, rotation_type="MANUAL")
        return 0 if success else 1
    else:
        safe_print("[ERROR] Specify a log file or use --all")
        return 2


def cmd_watch(args, engine: RotationEngine) -> int:
    if args.all:
        engine.watch(log_paths=None, interval=args.interval)
    elif args.logfile:
        engine.watch(log_paths=[args.logfile], interval=args.interval)
    else:
        safe_print("[ERROR] Specify a log file or use --all")
        return 2
    return 0


def cmd_status(args, engine: RotationEngine) -> int:
    log_paths = [args.logfile] if getattr(args, "logfile", None) else None
    engine.status(log_paths=log_paths)
    return 0


def cmd_config(args, config: ConfigManager) -> int:
    sub = args.config_cmd

    if sub == "show":
        data = {"global": config.get_global(), "files": config.get_files()}
        safe_print(json.dumps(data, indent=2))
        return 0

    elif sub == "add":
        kwargs = {}
        if args.max_size is not None:
            kwargs["max_size_mb"] = args.max_size
        if args.keep is not None:
            kwargs["retention_count"] = args.keep
        if args.days is not None:
            kwargs["retention_days"] = args.days
        if args.no_compress:
            kwargs["compress"] = False
        if args.daily:
            kwargs["rotate_daily"] = True
        if args.weekly:
            kwargs["rotate_weekly"] = True
        if args.monthly:
            kwargs["rotate_monthly"] = True

        config.add_file(args.logfile, **kwargs)
        norm = str(Path(args.logfile).resolve())
        safe_print(f"[CONFIG] Added: {norm}")
        policy = config.get_policy(norm)
        safe_print(f"  max_size_mb:      {policy['max_size_mb']}")
        safe_print(f"  retention_count:  {policy['retention_count']}")
        safe_print(f"  compress:         {policy['compress']}")
        return 0

    elif sub == "remove":
        norm = str(Path(args.logfile).resolve())
        removed = config.remove_file(norm)
        if removed:
            safe_print(f"[CONFIG] Removed: {norm}")
            return 0
        else:
            safe_print(f"[WARN] Not in config: {norm}")
            return 1

    elif sub == "edit":
        norm = str(Path(args.logfile).resolve())
        kwargs = {}
        if args.max_size is not None:
            kwargs["max_size_mb"] = args.max_size
        if args.keep is not None:
            kwargs["retention_count"] = args.keep
        if args.days is not None:
            kwargs["retention_days"] = args.days
        if args.no_compress:
            kwargs["compress"] = False
        if args.daily:
            kwargs["rotate_daily"] = True
        if args.weekly:
            kwargs["rotate_weekly"] = True

        if not kwargs:
            safe_print("[WARN] No changes specified.")
            return 0
        config.add_file(norm, **kwargs)
        safe_print(f"[CONFIG] Updated: {norm}")
        return 0

    safe_print(f"[ERROR] Unknown config subcommand: {sub}")
    return 2


def cmd_history(args, db: HistoryDB) -> int:
    log_path = getattr(args, "logfile", None)
    limit = getattr(args, "limit", 20) or 20
    records = db.get_history(log_path=log_path, limit=limit)

    if not records:
        safe_print("[INFO] No rotation history found.")
        return 0

    safe_print(f"\nROTATION HISTORY (last {len(records)})")
    safe_print("=" * 72)
    safe_print(f"  {'Timestamp':<22} {'Type':<10} {'File':<28} {'Size':>8}")
    safe_print("-" * 72)
    for r in records:
        ts = r["timestamp"][:16].replace("T", " ")
        rtype = r.get("rotation_type", "?")[:10]
        fname = Path(r["log_path"]).name[:28]
        size = human_size(r["original_size_bytes"]) if r.get("original_size_bytes") else "-"
        ok = "" if r.get("success", 1) else " [FAILED]"
        safe_print(f"  {ts:<22} {rtype:<10} {fname:<28} {size:>8}{ok}")
    safe_print("-" * 72)
    safe_print(f"  {len(records)} record(s)\n")
    return 0


def cmd_purge(args, engine: RotationEngine) -> int:
    purged = engine.purge()
    return 0 if purged >= 0 else 1


# ---------------------------------------------------------------------------
# CLI PARSER
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="logrotate",
        description="LogRotator v{} - Intelligent Log File Rotation & Archival Manager".format(VERSION),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  logrotate rotate app.log
  logrotate rotate --all
  logrotate watch app.log --interval 30
  logrotate watch --all
  logrotate status
  logrotate config add app.log --max-size 10 --keep 5
  logrotate config show
  logrotate history
  logrotate purge

Built by ATLAS (Team Brain) for Logan Smith / Metaphy LLC
""")
    parser.add_argument("--version", action="version", version=f"LogRotator {VERSION}")

    sub = parser.add_subparsers(dest="command", help="Command to run")

    # rotate
    p_rotate = sub.add_parser("rotate", help="Rotate log file(s) immediately")
    p_rotate.add_argument("logfile", nargs="?", help="Log file to rotate")
    p_rotate.add_argument("--all", action="store_true", help="Rotate all configured files")

    # watch
    p_watch = sub.add_parser("watch", help="Watch and auto-rotate log file(s)")
    p_watch.add_argument("logfile", nargs="?", help="Log file to watch")
    p_watch.add_argument("--all", action="store_true", help="Watch all configured files")
    p_watch.add_argument("--interval", type=int, default=None,
                         help="Poll interval in seconds (default: from config)")

    # status
    p_status = sub.add_parser("status", help="Show log health report")
    p_status.add_argument("logfile", nargs="?", help="Specific log file (optional)")

    # config
    p_config = sub.add_parser("config", help="Manage rotation configuration")
    cfg_sub = p_config.add_subparsers(dest="config_cmd")

    p_cfg_show = cfg_sub.add_parser("show", help="Show current config")  # noqa: F841

    p_cfg_add = cfg_sub.add_parser("add", help="Add/update file rotation policy")
    p_cfg_add.add_argument("logfile", help="Log file path")
    p_cfg_add.add_argument("--max-size", dest="max_size", type=float,
                            help="Max file size in MB before rotation (default: 10)")
    p_cfg_add.add_argument("--keep", type=int, help="Number of rotated files to keep (default: 5)")
    p_cfg_add.add_argument("--days", type=int, help="Days to retain rotated files (default: 30)")
    p_cfg_add.add_argument("--no-compress", action="store_true", help="Disable gzip compression")
    p_cfg_add.add_argument("--daily", action="store_true", help="Also rotate daily")
    p_cfg_add.add_argument("--weekly", action="store_true", help="Also rotate weekly")
    p_cfg_add.add_argument("--monthly", action="store_true", help="Also rotate monthly")

    p_cfg_rm = cfg_sub.add_parser("remove", help="Remove file from config")
    p_cfg_rm.add_argument("logfile", help="Log file path")

    p_cfg_edit = cfg_sub.add_parser("edit", help="Edit existing file policy")
    p_cfg_edit.add_argument("logfile", help="Log file path")
    p_cfg_edit.add_argument("--max-size", dest="max_size", type=float)
    p_cfg_edit.add_argument("--keep", type=int)
    p_cfg_edit.add_argument("--days", type=int)
    p_cfg_edit.add_argument("--no-compress", action="store_true")
    p_cfg_edit.add_argument("--daily", action="store_true")
    p_cfg_edit.add_argument("--weekly", action="store_true")

    # history
    p_hist = sub.add_parser("history", help="Show rotation history")
    p_hist.add_argument("logfile", nargs="?", help="Filter by log file (optional)")
    p_hist.add_argument("--limit", type=int, default=20, help="Max records (default: 20)")

    # purge
    sub.add_parser("purge", help="Purge rotated files beyond retention limit")

    return parser


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 0

    ensure_data_dir()
    config = ConfigManager()
    db = HistoryDB()
    engine = RotationEngine(config, db)

    try:
        if args.command == "rotate":
            return cmd_rotate(args, engine)
        elif args.command == "watch":
            return cmd_watch(args, engine)
        elif args.command == "status":
            return cmd_status(args, engine)
        elif args.command == "config":
            if not args.config_cmd:
                safe_print("[ERROR] Specify a config subcommand: show, add, remove, edit")
                return 2
            return cmd_config(args, config)
        elif args.command == "history":
            return cmd_history(args, db)
        elif args.command == "purge":
            return cmd_purge(args, engine)
        else:
            safe_print(f"[ERROR] Unknown command: {args.command}")
            return 2
    except KeyboardInterrupt:
        safe_print("\n[INTERRUPTED]")
        return 130
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
