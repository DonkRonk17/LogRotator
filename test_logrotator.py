"""
test_logrotator.py - Comprehensive Test Suite for LogRotator
=============================================================

15+ unit tests, 5+ integration tests.
Bug Hunt Protocol: BUILD -> TEST -> BREAK -> OPTIMIZE

Test Coverage:
  - ConfigManager: load, save, add, remove, get_policy, defaults
  - HistoryDB: record, last_rotation, get_history
  - RotationEngine: should_rotate, rotate_file, rotate_all, purge, status
  - CLI: all commands via main()
  - Edge cases: empty files, missing files, compressed/uncompressed, retention

Author: ATLAS (Team Brain)
For: Logan Smith / Metaphy LLC
"""

import gzip
import json
import os
import sys
import tempfile
import shutil
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch
import unittest

# Ensure we import from parent directory
sys.path.insert(0, str(Path(__file__).parent))
import logrotator as lr


# ---------------------------------------------------------------------------
# TEST HELPERS
# ---------------------------------------------------------------------------

class TempDir:
    """Context manager for a temporary directory."""
    def __enter__(self):
        self.path = Path(tempfile.mkdtemp())
        return self.path

    def __exit__(self, *args):
        shutil.rmtree(str(self.path), ignore_errors=True)


def make_log_file(path: Path, size_bytes: int = 1024, content: str = "LOG ENTRY\n") -> Path:
    """Create a log file of approximately the given size."""
    with open(path, "w") as f:
        written = 0
        while written < size_bytes:
            f.write(content)
            written += len(content)
    return path


def make_config(tmpdir: Path) -> lr.ConfigManager:
    """Create a ConfigManager pointing to tmpdir."""
    cfg_path = tmpdir / "config.json"
    return lr.ConfigManager(config_path=cfg_path)


def make_db(tmpdir: Path) -> lr.HistoryDB:
    """Create a HistoryDB pointing to tmpdir."""
    db_path = tmpdir / "history.db"
    return lr.HistoryDB(db_path=db_path)


# ---------------------------------------------------------------------------
# UNIT TESTS: ConfigManager
# ---------------------------------------------------------------------------

class TestConfigManager(unittest.TestCase):

    def test_default_config_created_when_missing(self):
        """ConfigManager creates defaults when no file exists."""
        with TempDir() as d:
            cfg = make_config(d)
            g = cfg.get_global()
            self.assertTrue(g["compress"])
            self.assertEqual(g["retention_count"], 5)
            self.assertEqual(g["retention_days"], 30)

    def test_add_file_saves_and_loads(self):
        """add_file persists to disk and is reloadable."""
        with TempDir() as d:
            cfg = make_config(d)
            log_path = str(d / "app.log")
            cfg.add_file(log_path, max_size_mb=20.0, retention_count=3)
            # Reload
            cfg2 = make_config(d)
            files = cfg2.get_files()
            norm = str(Path(log_path).resolve())
            self.assertIn(norm, files)
            self.assertEqual(files[norm]["max_size_mb"], 20.0)
            self.assertEqual(files[norm]["retention_count"], 3)

    def test_remove_file(self):
        """remove_file deletes from config."""
        with TempDir() as d:
            cfg = make_config(d)
            cfg.add_file("/var/log/app.log")
            removed = cfg.remove_file("/var/log/app.log")
            self.assertTrue(removed)
            self.assertNotIn("/var/log/app.log", cfg.get_files())

    def test_remove_nonexistent_returns_false(self):
        """Removing a file not in config returns False."""
        with TempDir() as d:
            cfg = make_config(d)
            self.assertFalse(cfg.remove_file("/does/not/exist.log"))

    def test_get_policy_inherits_global_defaults(self):
        """get_policy fills None fields from global config."""
        with TempDir() as d:
            cfg = make_config(d)
            log_path = str(d / "app.log")
            cfg.add_file(log_path, max_size_mb=5.0)
            policy = cfg.get_policy(log_path)
            # max_size_mb set explicitly
            self.assertEqual(policy["max_size_mb"], 5.0)
            # retention_count inherited from global (5)
            self.assertEqual(policy["retention_count"], 5)
            # compress inherited from global (True)
            self.assertTrue(policy["compress"])

    def test_get_policy_file_overrides_global(self):
        """File-level policy overrides global defaults."""
        with TempDir() as d:
            cfg = make_config(d)
            log_path = str(d / "app.log")
            cfg.add_file(log_path, compress=False, retention_count=10)
            policy = cfg.get_policy(log_path)
            self.assertFalse(policy["compress"])
            self.assertEqual(policy["retention_count"], 10)

    def test_corrupt_config_falls_back_to_defaults(self):
        """Corrupt JSON config falls back to defaults without crashing."""
        with TempDir() as d:
            cfg_path = d / "config.json"
            cfg_path.write_text("{corrupt json here!!!")
            cfg = lr.ConfigManager(config_path=cfg_path)
            g = cfg.get_global()
            self.assertEqual(g["retention_count"], 5)  # default

    def test_set_global(self):
        """set_global updates global config."""
        with TempDir() as d:
            cfg = make_config(d)
            cfg.set_global(retention_count=10, compress=False)
            g = cfg.get_global()
            self.assertEqual(g["retention_count"], 10)
            self.assertFalse(g["compress"])

    def test_multiple_files_independent(self):
        """Multiple files have independent policies."""
        with TempDir() as d:
            cfg = make_config(d)
            log_a = str(d / "a.log")
            log_b = str(d / "b.log")
            cfg.add_file(log_a, max_size_mb=5.0)
            cfg.add_file(log_b, max_size_mb=50.0)
            self.assertEqual(cfg.get_policy(log_a)["max_size_mb"], 5.0)
            self.assertEqual(cfg.get_policy(log_b)["max_size_mb"], 50.0)


# ---------------------------------------------------------------------------
# UNIT TESTS: HistoryDB
# ---------------------------------------------------------------------------

class TestHistoryDB(unittest.TestCase):

    def test_record_and_retrieve(self):
        """Record a rotation and retrieve it via last_rotation."""
        with TempDir() as d:
            db = make_db(d)
            db.record("/var/log/app.log", "/var/log/app.log.1.gz",
                      1024, 100, "MANUAL")
            last = db.last_rotation("/var/log/app.log")
            self.assertIsNotNone(last)
            self.assertEqual(last["log_path"], "/var/log/app.log")
            self.assertEqual(last["original_size_bytes"], 1024)
            self.assertEqual(last["rotation_type"], "MANUAL")
            db.close()

    def test_last_rotation_none_when_no_history(self):
        """last_rotation returns None for files never rotated."""
        with TempDir() as d:
            db = make_db(d)
            self.assertIsNone(db.last_rotation("/var/log/app.log"))
            db.close()

    def test_get_history_returns_all(self):
        """get_history returns all records."""
        with TempDir() as d:
            db = make_db(d)
            for i in range(3):
                db.record(f"/var/log/app{i}.log", f"/var/log/app{i}.log.1.gz",
                          1024 * i, 100, "SIZE")
            records = db.get_history()
            self.assertEqual(len(records), 3)
            db.close()

    def test_get_history_filtered_by_path(self):
        """get_history filters by log_path correctly."""
        with TempDir() as d:
            db = make_db(d)
            db.record("/var/log/a.log", "/var/log/a.log.1.gz", 1024, 100, "SIZE")
            db.record("/var/log/b.log", "/var/log/b.log.1.gz", 2048, 200, "DAILY")
            records = db.get_history(log_path="/var/log/a.log")
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["log_path"], "/var/log/a.log")
            db.close()

    def test_failure_recorded(self):
        """Failed rotations are recorded with success=0."""
        with TempDir() as d:
            db = make_db(d)
            db.record("/var/log/app.log", "/var/log/app.log.1.gz",
                      1024, None, "MANUAL", success=False, error_msg="Permission denied")
            records = db.get_history()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["success"], 0)
            self.assertIn("Permission denied", records[0]["error_msg"])
            db.close()


# ---------------------------------------------------------------------------
# UNIT TESTS: RotationEngine - Decision Logic
# ---------------------------------------------------------------------------

class TestShouldRotate(unittest.TestCase):

    def _make_engine(self, tmpdir: Path):
        cfg = make_config(tmpdir)
        db = make_db(tmpdir)
        return lr.RotationEngine(cfg, db), cfg, db

    def test_should_rotate_by_size_true(self):
        """should_rotate_by_size returns True when file exceeds limit."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            log = d / "app.log"
            make_log_file(log, size_bytes=2 * 1024 * 1024)  # 2 MB
            policy = {**lr.DEFAULT_FILE_POLICY, "max_size_mb": 1.0, "compress": True,
                      "retention_count": 5, "retention_days": 30}
            self.assertTrue(engine.should_rotate_by_size(log, policy))
            db.close()

    def test_should_rotate_by_size_false(self):
        """should_rotate_by_size returns False when file is under limit."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            log = d / "small.log"
            make_log_file(log, size_bytes=512)
            policy = {**lr.DEFAULT_FILE_POLICY, "max_size_mb": 10.0, "compress": True,
                      "retention_count": 5, "retention_days": 30}
            self.assertFalse(engine.should_rotate_by_size(log, policy))
            db.close()

    def test_should_rotate_missing_file_returns_false(self):
        """should_rotate returns False for nonexistent file."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            result, reason = engine.should_rotate("/nonexistent/file.log")
            self.assertFalse(result)
            self.assertEqual(reason, "file_not_found")
            db.close()

    def test_should_rotate_by_time_daily_no_history(self):
        """should_rotate_by_time returns True if never rotated and rotate_daily=True."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            policy = {**lr.DEFAULT_FILE_POLICY, "rotate_daily": True, "compress": True,
                      "retention_count": 5, "retention_days": 30}
            self.assertTrue(engine.should_rotate_by_time("/var/log/app.log", policy))
            db.close()

    def test_should_rotate_by_time_daily_recent(self):
        """should_rotate_by_time returns False if rotated less than 1 day ago."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            # Record a rotation 1 hour ago
            db.record("/var/log/app.log", "/var/log/app.log.1.gz", 1024, 100, "DAILY")
            policy = {**lr.DEFAULT_FILE_POLICY, "rotate_daily": True, "compress": True,
                      "retention_count": 5, "retention_days": 30}
            self.assertFalse(engine.should_rotate_by_time("/var/log/app.log", policy))
            db.close()

    def test_should_not_rotate_no_triggers(self):
        """should_rotate returns False when no size or time triggers are met."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            log = d / "tiny.log"
            make_log_file(log, size_bytes=100)
            cfg.add_file(str(log), max_size_mb=10.0)
            result, reason = engine.should_rotate(str(log))
            self.assertFalse(result)
            db.close()


# ---------------------------------------------------------------------------
# INTEGRATION TESTS: Full Rotation
# ---------------------------------------------------------------------------

class TestRotateFile(unittest.TestCase):

    def _make_engine(self, tmpdir: Path):
        cfg = make_config(tmpdir)
        db = make_db(tmpdir)
        return lr.RotationEngine(cfg, db), cfg, db

    def test_rotate_creates_compressed_backup(self):
        """rotate_file creates .1.gz backup and clears original."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            log = d / "app.log"
            make_log_file(log, size_bytes=2048)

            policy = {**lr.DEFAULT_FILE_POLICY, "max_size_mb": 0.001,
                      "compress": True, "retention_count": 5, "retention_days": 30}
            success = engine.rotate_file(str(log), policy=policy, verbose=False)

            self.assertTrue(success)
            rotated = d / "app.log.1.gz"
            self.assertTrue(rotated.exists())
            self.assertTrue(log.exists())  # original recreated (empty)
            self.assertEqual(log.stat().st_size, 0)  # truncated
            db.close()

    def test_rotated_gz_is_valid_gzip(self):
        """The .gz file produced by rotation is valid gzip."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            log = d / "app.log"
            make_log_file(log, size_bytes=2048, content="HELLO WORLD\n")
            policy = {**lr.DEFAULT_FILE_POLICY, "max_size_mb": 0.001,
                      "compress": True, "retention_count": 5, "retention_days": 30}
            engine.rotate_file(str(log), policy=policy, verbose=False)

            rotated = d / "app.log.1.gz"
            with gzip.open(str(rotated), "rt") as f:
                content = f.read()
            self.assertIn("HELLO WORLD", content)
            db.close()

    def test_rotate_no_compress_creates_plain_backup(self):
        """rotate_file with compress=False creates .1 (plain) backup."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            log = d / "app.log"
            make_log_file(log, size_bytes=2048)
            policy = {**lr.DEFAULT_FILE_POLICY, "max_size_mb": 0.001,
                      "compress": False, "retention_count": 5, "retention_days": 30}
            success = engine.rotate_file(str(log), policy=policy, verbose=False)

            self.assertTrue(success)
            rotated = d / "app.log.1"
            self.assertTrue(rotated.exists())
            db.close()

    def test_rotate_shifts_existing_rotations(self):
        """Second rotation shifts .1 -> .2 before creating new .1."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            log = d / "app.log"
            policy = {**lr.DEFAULT_FILE_POLICY, "max_size_mb": 0.001,
                      "compress": True, "retention_count": 5, "retention_days": 30}

            # First rotation
            make_log_file(log, size_bytes=2048, content="FIRST\n")
            engine.rotate_file(str(log), policy=policy, verbose=False)

            # Second rotation
            make_log_file(log, size_bytes=2048, content="SECOND\n")
            engine.rotate_file(str(log), policy=policy, verbose=False)

            self.assertTrue((d / "app.log.1.gz").exists())
            self.assertTrue((d / "app.log.2.gz").exists())
            db.close()

    def test_rotate_enforces_retention_count(self):
        """Files beyond retention_count are deleted."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            log = d / "app.log"
            policy = {**lr.DEFAULT_FILE_POLICY, "max_size_mb": 0.001,
                      "compress": True, "retention_count": 2, "retention_days": 30}

            # Create 3 rotations
            for i in range(3):
                make_log_file(log, size_bytes=2048)
                engine.rotate_file(str(log), policy=policy, verbose=False)

            # .1.gz and .2.gz should exist, .3.gz should be deleted
            self.assertTrue((d / "app.log.1.gz").exists())
            self.assertTrue((d / "app.log.2.gz").exists())
            self.assertFalse((d / "app.log.3.gz").exists())
            db.close()

    def test_rotate_nonexistent_file_returns_false(self):
        """rotate_file returns False for nonexistent file."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            result = engine.rotate_file("/nonexistent/missing.log", verbose=False)
            self.assertFalse(result)
            db.close()

    def test_rotate_records_history(self):
        """rotate_file records the rotation in HistoryDB."""
        with TempDir() as d:
            engine, cfg, db = self._make_engine(d)
            log = d / "app.log"
            make_log_file(log, size_bytes=2048)
            policy = {**lr.DEFAULT_FILE_POLICY, "max_size_mb": 0.001,
                      "compress": True, "retention_count": 5, "retention_days": 30}
            engine.rotate_file(str(log), policy=policy, verbose=False)

            history = db.get_history(str(log))
            self.assertEqual(len(history), 1)
            self.assertEqual(history[0]["rotation_type"], "MANUAL")
            self.assertTrue(history[0]["success"])
            db.close()


# ---------------------------------------------------------------------------
# INTEGRATION TESTS: rotate_all and purge
# ---------------------------------------------------------------------------

class TestRotateAll(unittest.TestCase):

    def test_rotate_all_respects_size_threshold(self):
        """rotate_all only rotates files that exceed size threshold."""
        with TempDir() as d:
            cfg = make_config(d)
            db = make_db(d)
            engine = lr.RotationEngine(cfg, db)

            # Create 2 files: one big, one small
            big_log = d / "big.log"
            small_log = d / "small.log"
            make_log_file(big_log, size_bytes=2 * 1024 * 1024)
            make_log_file(small_log, size_bytes=100)

            cfg.add_file(str(big_log), max_size_mb=1.0)
            cfg.add_file(str(small_log), max_size_mb=10.0)

            rotated, skipped = engine.rotate_all(verbose=False)
            self.assertEqual(rotated, 1)
            self.assertEqual(skipped, 1)
            self.assertTrue((d / "big.log.1.gz").exists())
            self.assertFalse((d / "small.log.1.gz").exists())
            db.close()

    def test_rotate_all_empty_config(self):
        """rotate_all with no configured files returns (0, 0)."""
        with TempDir() as d:
            cfg = make_config(d)
            db = make_db(d)
            engine = lr.RotationEngine(cfg, db)
            rotated, skipped = engine.rotate_all(verbose=False)
            self.assertEqual(rotated, 0)
            self.assertEqual(skipped, 0)
            db.close()


class TestPurge(unittest.TestCase):

    def test_purge_deletes_beyond_retention(self):
        """purge deletes .gz files beyond retention_count."""
        with TempDir() as d:
            cfg = make_config(d)
            db = make_db(d)
            engine = lr.RotationEngine(cfg, db)

            log = d / "app.log"
            cfg.add_file(str(log), max_size_mb=0.001, retention_count=2)

            # Manually create 4 rotated files
            for n in range(1, 5):
                (d / f"app.log.{n}.gz").write_bytes(b"gz data")

            purged = engine.purge(verbose=False)
            self.assertEqual(purged, 2)  # .3.gz and .4.gz deleted
            self.assertTrue((d / "app.log.1.gz").exists())
            self.assertTrue((d / "app.log.2.gz").exists())
            self.assertFalse((d / "app.log.3.gz").exists())
            self.assertFalse((d / "app.log.4.gz").exists())
            db.close()


# ---------------------------------------------------------------------------
# INTEGRATION TESTS: CLI via main()
# ---------------------------------------------------------------------------

class TestCLI(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self._orig_data_dir = lr.DATA_DIR
        self._orig_config_path = lr.CONFIG_PATH
        self._orig_db_path = lr.DB_PATH

        lr.DATA_DIR = Path(self.tmpdir)
        lr.CONFIG_PATH = Path(self.tmpdir) / "config.json"
        lr.DB_PATH = Path(self.tmpdir) / "history.db"

    def tearDown(self):
        lr.DATA_DIR = self._orig_data_dir
        lr.CONFIG_PATH = self._orig_config_path
        lr.DB_PATH = self._orig_db_path
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_version_flag(self):
        """--version flag returns 0."""
        with self.assertRaises(SystemExit) as cm:
            lr.main(["--version"])
        self.assertEqual(cm.exception.code, 0)

    def test_no_args_shows_help(self):
        """No arguments shows help and returns 0."""
        result = lr.main([])
        self.assertEqual(result, 0)

    def test_rotate_single_file(self):
        """rotate <file> command rotates successfully."""
        log = Path(self.tmpdir) / "test.log"
        make_log_file(log, size_bytes=2048)
        result = lr.main(["rotate", str(log)])
        self.assertEqual(result, 0)
        self.assertTrue((Path(self.tmpdir) / "test.log.1.gz").exists())

    def test_rotate_missing_file_returns_error(self):
        """rotate <missing> returns non-zero exit code."""
        result = lr.main(["rotate", "/nonexistent/totally/missing.log"])
        self.assertNotEqual(result, 0)

    def test_config_add_and_show(self):
        """config add then config show displays added file."""
        log = Path(self.tmpdir) / "app.log"
        log.touch()
        lr.main(["config", "add", str(log), "--max-size", "5"])
        # Should succeed (config show prints to stdout)
        result = lr.main(["config", "show"])
        self.assertEqual(result, 0)

    def test_config_remove(self):
        """config remove deletes from config."""
        log = Path(self.tmpdir) / "app.log"
        log.touch()
        lr.main(["config", "add", str(log)])
        result = lr.main(["config", "remove", str(log)])
        self.assertEqual(result, 0)

    def test_history_empty(self):
        """history command returns 0 even with no records."""
        result = lr.main(["history"])
        self.assertEqual(result, 0)

    def test_history_with_record(self):
        """history command displays records after rotation."""
        log = Path(self.tmpdir) / "hist.log"
        make_log_file(log, size_bytes=2048)
        lr.main(["rotate", str(log)])
        result = lr.main(["history"])
        self.assertEqual(result, 0)

    def test_purge_command(self):
        """purge command returns 0."""
        result = lr.main(["purge"])
        self.assertEqual(result, 0)

    def test_status_no_files(self):
        """status with no configured files returns 0."""
        result = lr.main(["status"])
        self.assertEqual(result, 0)

    def test_status_with_file(self):
        """status displays added file."""
        log = Path(self.tmpdir) / "app.log"
        make_log_file(log, size_bytes=1024)
        lr.main(["config", "add", str(log), "--max-size", "10"])
        result = lr.main(["status"])
        self.assertEqual(result, 0)

    def test_rotate_all_no_config(self):
        """rotate --all with empty config returns 0."""
        result = lr.main(["rotate", "--all"])
        self.assertEqual(result, 0)


# ---------------------------------------------------------------------------
# EDGE CASE TESTS
# ---------------------------------------------------------------------------

class TestEdgeCases(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        lr.DATA_DIR = Path(self.tmpdir)
        lr.CONFIG_PATH = Path(self.tmpdir) / "config.json"
        lr.DB_PATH = Path(self.tmpdir) / "history.db"

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_rotate_empty_file(self):
        """Rotating an empty file succeeds (no-op is acceptable)."""
        log = Path(self.tmpdir) / "empty.log"
        log.touch()
        result = lr.main(["rotate", str(log)])
        # Should succeed even on empty file
        self.assertEqual(result, 0)

    def test_human_size_bytes(self):
        """human_size formats bytes correctly."""
        self.assertEqual(lr.human_size(512), "512 B")
        self.assertIn("KB", lr.human_size(2048))
        self.assertIn("MB", lr.human_size(2 * 1024 * 1024))
        self.assertIn("GB", lr.human_size(2 * 1024 * 1024 * 1024))

    def test_truncate_path_short(self):
        """truncate_path leaves short paths unchanged."""
        self.assertEqual(lr.truncate_path("/short/path", 40), "/short/path")

    def test_truncate_path_long(self):
        """truncate_path truncates long paths."""
        long = "/very/long/path/that/exceeds/the/maximum/allowed/length/for/display.log"
        result = lr.truncate_path(long, 40)
        self.assertLessEqual(len(result), 40)
        self.assertTrue(result.startswith("..."))

    def test_now_iso_format(self):
        """now_iso returns valid ISO 8601 format."""
        ts = lr.now_iso()
        self.assertIn("T", ts)
        self.assertTrue(ts.endswith("Z"))

    def test_config_no_args_error(self):
        """config with no subcommand returns non-zero."""
        result = lr.main(["config"])
        self.assertNotEqual(result, 0)

    def test_rotate_no_file_no_all_error(self):
        """rotate with neither file nor --all returns non-zero."""
        result = lr.main(["rotate"])
        self.assertNotEqual(result, 0)

    def test_watch_no_file_no_all_error(self):
        """watch with neither file nor --all returns non-zero."""
        result = lr.main(["watch"])
        self.assertNotEqual(result, 0)

    def test_multiple_rotations_build_history(self):
        """Multiple rotations are all recorded in history."""
        log = Path(self.tmpdir) / "multi.log"
        for _ in range(3):
            make_log_file(log, size_bytes=2048)
            lr.main(["rotate", str(log)])

        result = lr.main(["history"])
        self.assertEqual(result, 0)


# ---------------------------------------------------------------------------
# RUN TESTS
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    unittest.main(verbosity=2)
