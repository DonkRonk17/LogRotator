# BUILD_COVERAGE_PLAN.md - LogRotator
## Phase 1: Coverage Plan per Build Protocol V1.0

**Project:** LogRotator - Intelligent Log File Rotation & Archival Manager
**Builder:** ATLAS (Team Brain Implementation Lead)
**Date:** March 6, 2026
**Protocol:** BUILD_PROTOCOL_V1.md + Holy Grail Protocol v6.1
**Tool Number:** #91

---

## Problem Statement

Team Brain runs multiple long-running services (BCH backend on port 8000, Lumina on 8100,
Ollama, RAMDisk models). These services generate log files that grow indefinitely:
- BCH backend logs: bch.log, error.log, access.log
- Lumina logs: lumina.log, consciousness.log
- Tool execution logs: ~/.subagentforge/logs/, ~/.logrotator/

**Without log rotation:**
- Logs fill OneDrive storage (60GB limit)
- Grepping 500MB log file takes minutes
- Old log data buried in noise
- No archival strategy for important logs (consciousness events!)

**The Gap:** LogHunter (Tool #26) searches logs - but nothing MANAGES log file lifecycles
(rotate, compress, archive, purge). No such tool exists in the Team Brain arsenal.

---

## Solution: LogRotator

A zero-dependency CLI tool that:
1. **Rotates** log files when they exceed a size threshold
2. **Compresses** rotated logs using Python's built-in gzip
3. **Archives** logs by date with configurable retention periods
4. **Purges** old archives beyond retention window
5. **Schedules** rotation via built-in watch mode (daemon)
6. **Reports** log health: size, age, rotation history
7. **Configures** per-file rotation policies (size, time, count)

---

## Success Criteria

| Criterion | Target |
|-----------|--------|
| Rotate by size | Rotate when file > N MB (configurable) |
| Rotate by time | Rotate on daily/weekly/monthly schedule |
| Compress rotated logs | gzip compression via stdlib |
| Configurable retention | Keep last N rotated files or N days |
| Purge old logs | Auto-delete beyond retention window |
| Watch mode | Monitor and rotate automatically |
| Report mode | Show log sizes, ages, health |
| Config file | Per-log rotation policies in JSON/TOML |
| Zero dependencies | stdlib only (gzip, json, pathlib, argparse) |
| Cross-platform | Windows + Linux + macOS |
| Test coverage | 90%+ |
| Quality score | 99%+ |

---

## Integration Points

| Tool | Integration | Priority |
|------|-------------|----------|
| LogHunter | LogRotator keeps logs manageable; LogHunter searches them | HIGH |
| ProcessWatcher | Notify LogRotator when BCH/Lumina restart (fresh log) | MEDIUM |
| HashGuard | Verify log integrity before rotation | MEDIUM |
| ServiceMonitor | Report log health as part of service health check | MEDIUM |
| BatchRunner | Schedule rotation as batch job | LOW |
| DiffPilot | Compare log snapshots before/after rotation | LOW |

---

## Core Commands (CLI Design)

```bash
logrotate rotate <logfile>           # Rotate a single log file now
logrotate rotate --all               # Rotate all configured log files
logrotate watch <logfile>            # Watch and auto-rotate in background
logrotate watch --all                # Watch all configured logs
logrotate status                     # Show log health report (sizes, ages)
logrotate config add <logfile>       # Add file to rotation config
logrotate config show                # Show all configured logs
logrotate config remove <logfile>    # Remove from config
logrotate history                    # Show rotation history
logrotate purge                      # Purge logs beyond retention
logrotate version                    # Show version
```

---

## Risk Assessment

| Risk | Mitigation |
|------|------------|
| Rotating active log (data loss) | Atomic rename + write barrier |
| Disk full during compression | Check free space before rotate |
| Windows path encoding | Use pathlib throughout |
| Permission errors on log files | Graceful error with clear message |
| Service writing while rotating | Copy-truncate strategy for locked files |
| Config file corruption | Schema validation, defaults on parse error |

---

## Phase Completion Target

| Phase | Target Score | Gate |
|-------|-------------|------|
| Phase 1: Coverage Plan | 99% | PROCEED |
| Phase 2: Tool Audit | 99% | PROCEED |
| Phase 3: Architecture | 99% | PROCEED |
| Phase 4: Implementation | 99% | PROCEED |
| Phase 5: Testing | 99% | PROCEED |
| Phase 6: Documentation | 99% | PROCEED |
| Phase 7: Quality Gates | ALL 6 PASS | PROCEED |
| Phase 8: Build Report | 99% | PROCEED |
| Phase 9: Deployment | GitHub | DONE |

---

*Built by ATLAS for Logan Smith / Metaphy LLC / Team Brain*
*Quality is not an act, it is a habit! ⚛️⚔️*
