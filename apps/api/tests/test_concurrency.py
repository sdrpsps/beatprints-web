import pytest

from beatprints_api import concurrency, config


@pytest.fixture
def resources(monkeypatch, tmp_path):
    monkeypatch.setattr(concurrency, "_CGROUP", tmp_path)
    monkeypatch.setattr(concurrency.os, "process_cpu_count", lambda: 12)
    monkeypatch.setattr(
        concurrency.os,
        "sysconf",
        {"SC_PHYS_PAGES": 2**21, "SC_PAGE_SIZE": 4096}.__getitem__,
        raising=False,
    )
    monkeypatch.delenv("MAX_CONCURRENT_JOBS", raising=False)
    monkeypatch.delenv("WEB_CONCURRENCY", raising=False)
    return tmp_path


@pytest.mark.parametrize(
    "cpus,mib,workers,expected",
    [
        (1, 1024, 1, 2),
        (1, 512, 1, 1),
        (8, 1024, 1, 2),
        (8, 1024, 2, 1),
        (8, 8192, 1, 4),
        (3, 8192, 1, 3),
        (1, 512, 3, 1),
    ],
)
def test_automatic_limits(resources, monkeypatch, cpus, mib, workers, expected):
    (resources / "cpu.max").write_text(f"{cpus * 100000} 100000")
    (resources / "memory.max").write_text(str(mib * 1024**2))
    monkeypatch.setenv("WEB_CONCURRENCY", str(workers))
    assert config.load_settings().max_concurrent_jobs == expected


def test_legacy_cgroup_limits(resources):
    (resources / "memory").mkdir()
    (resources / "memory/memory.limit_in_bytes").write_text(str(4 * 1024**3))
    (resources / "cpu").mkdir()
    (resources / "cpu/cpu.cfs_quota_us").write_text("100000")
    (resources / "cpu/cpu.cfs_period_us").write_text("100000")
    assert config.load_settings().max_concurrent_jobs == 2


def test_unlimited_container_uses_host_limits(resources, monkeypatch):
    (resources / "memory.max").write_text("max")
    (resources / "cpu.max").write_text("max 100000")
    monkeypatch.setattr(concurrency.os, "process_cpu_count", lambda: 1)
    assert config.load_settings().max_concurrent_jobs == 2


def test_unknown_memory_falls_back_to_one(resources, monkeypatch):
    def unavailable(_name):
        raise OSError

    monkeypatch.setattr(concurrency.os, "sysconf", unavailable)
    assert config.load_settings().max_concurrent_jobs == 1


@pytest.mark.parametrize("value,expected", [("auto", 4), ("", 4), ("1", 1), ("6", 6)])
def test_optional_override(resources, monkeypatch, value, expected):
    monkeypatch.setenv("MAX_CONCURRENT_JOBS", value)
    assert config.load_settings().max_concurrent_jobs == expected


@pytest.mark.parametrize("value", ["-1", "0", "yes"])
def test_invalid_override(resources, monkeypatch, value):
    monkeypatch.setenv("MAX_CONCURRENT_JOBS", value)
    with pytest.raises(RuntimeError, match="MAX_CONCURRENT_JOBS"):
        config.load_settings()
