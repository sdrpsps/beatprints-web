"""Estimate a shared rendering budget at startup, including Docker limits."""

import os
from pathlib import Path

_CGROUP = Path("/sys/fs/cgroup")
# Budget for the template, decoded cover, font cache and Base64 batch responses.
# This is a sizing heuristic, not a guarantee on peak RSS.
_BYTES_PER_JOB = 448 * 1024 * 1024


def _limit(name: str) -> int | None:
    try:
        value = int((_CGROUP / name).read_text().strip())
    except OSError, ValueError:
        return None
    return value if value > 0 else None


def _cpu_count() -> int:
    cpus = os.process_cpu_count() or 1
    try:
        quota, period = (_CGROUP / "cpu.max").read_text().split()
        if quota == "max":
            return cpus
        quota, period = int(quota), int(period)
    except OSError, ValueError:
        quota = _limit("cpu/cpu.cfs_quota_us")
        period = _limit("cpu/cpu.cfs_period_us")
    if quota and period and quota > 0 and period > 0:
        return min(cpus, max(1, quota // period))
    return cpus


def _memory_bytes() -> int | None:
    limit = _limit("memory.max") or _limit("memory/memory.limit_in_bytes")
    try:
        physical = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except AttributeError, OSError, ValueError:
        return limit
    if physical <= 0:
        return limit
    return min(physical, limit) if limit else physical


def automatic_job_limit(workers: int) -> int:
    """Share host resources across API workers, allowing I/O overlap on one CPU."""
    memory = _memory_bytes()
    if memory is None:
        return 1
    total = min(max(2, _cpu_count()), memory // _BYTES_PER_JOB)
    return max(1, min(4, total // workers))
