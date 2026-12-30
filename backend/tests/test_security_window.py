"""Windows 安全日志时间窗口检测测试（V1.1）。

覆盖计划书 3.1 的测试场景：
5 分钟内失败 5 次 / 24 小时分散失败 / 失败后成功 / 无来源 IP /
时间字段缺失 / IPv6 / 空日志。
"""

from backend.tools.security_log import analyze_events, _peak_window_failures


def row(time: str, eid: str, user: str, ip: str, **extra) -> dict:
    base = {
        "TimeCreated": time,
        "EventID": eid,
        "MachineName": "LAB-PC-01",
        "TargetUser": user,
        "TargetDomain": "TESTLAB",
        "SubjectUser": "-",
        "SubjectDomain": "TESTLAB",
        "IpAddress": ip,
        "LogonType": "3",
        "Status": "0xC000006D" if eid == "4625" else "-",
        "SubStatus": "-",
    }
    base.update(extra)
    return base


def burst_rows(ip: str = "203.0.113.5", user: str = "zhangsan", count: int = 5) -> list[dict]:
    """在 5 分钟窗口内产生 count 次连续失败（间隔约 45 秒）。"""
    times = ["10:00:00", "10:00:45", "10:01:30", "10:02:15", "10:03:00", "10:03:45", "10:04:30"]
    return [row(f"2026-12-23 {t}", "4625", user, ip) for t in times[:count]]


def get_source(data: dict, ip: str) -> dict:
    return next(s for s in data["source_analysis"] if s["ip"] == ip)


# ---- 场景 1：5 分钟内失败 5 次 → 标记可疑 ----
def test_burst_within_window_flagged():
    data = analyze_events(burst_rows(count=5), window_minutes=5, failure_threshold=5)
    src = get_source(data, "203.0.113.5")
    assert src["suspicious"] is True
    assert src["peak_window_failures"] == 5
    assert src["risk_level"] == "medium"
    assert src["first_failure"] == "2026-12-23 10:00:00"
    assert src["last_failure"] == "2026-12-23 10:03:00"
    assert src["users_targeted"] == ["zhangsan"]
    assert len(data["suspicious_sources"]) == 1


# ---- 场景 2：24 小时内分散失败 3 次 → 不触发 ----
def test_scattered_failures_not_flagged():
    rows = [
        row("2026-12-21 09:00:00", "4625", "zhangsan", "203.0.113.5"),
        row("2026-12-22 09:00:00", "4625", "zhangsan", "203.0.113.5"),
        row("2026-12-23 09:00:00", "4625", "zhangsan", "203.0.113.5"),
    ]
    data = analyze_events(rows, window_minutes=5, failure_threshold=5)
    src = get_source(data, "203.0.113.5")
    assert src["suspicious"] is False
    assert src["peak_window_failures"] == 1
    assert src["risk_level"] == "low"  # 累计 3 次，仅提示
    assert data["suspicious_sources"] == []


# ---- 场景 3：失败后成功登录 → high ----
def test_success_after_failure_high_risk():
    rows = burst_rows(count=5) + [row("2026-12-23 10:08:00", "4624", "zhangsan", "203.0.113.5")]
    data = analyze_events(rows, window_minutes=5, failure_threshold=5)
    src = get_source(data, "203.0.113.5")
    assert src["suspicious"] is True
    assert src["success_after_failure"] is True
    assert src["risk_level"] == "high"


# ---- 场景 3b：成功发生在失败之前 → 不算"失败后成功" ----
def test_success_before_failure_not_marked():
    rows = [row("2026-12-23 09:00:00", "4624", "zhangsan", "203.0.113.5")] + burst_rows(count=5)
    data = analyze_events(rows, window_minutes=5, failure_threshold=5)
    src = get_source(data, "203.0.113.5")
    assert src["suspicious"] is True
    assert src["success_after_failure"] is False
    assert src["risk_level"] == "medium"


# ---- 场景 3c：未命中窗口但失败后成功 → 仍为 high ----
def test_success_after_without_window_hit():
    rows = burst_rows(count=4) + [row("2026-12-23 10:08:00", "4624", "zhangsan", "203.0.113.5")]
    data = analyze_events(rows, window_minutes=5, failure_threshold=5)
    src = get_source(data, "203.0.113.5")
    assert src["suspicious"] is False  # 4 次 < 5 未命中窗口
    assert src["success_after_failure"] is True
    assert src["risk_level"] == "high"  # 失败后成功 → 最高风险信号


# ---- 场景 4：不同 IP 不混合统计 ----
def test_different_ips_not_mixed():
    rows = burst_rows(ip="203.0.113.5", count=3) + burst_rows(ip="198.51.100.7", count=3)
    data = analyze_events(rows, window_minutes=5, failure_threshold=5)
    assert len(data["source_analysis"]) == 2
    for src in data["source_analysis"]:
        assert src["suspicious"] is False
        assert src["peak_window_failures"] == 3


# ---- 场景 5：无来源 IP → 单独计数，不进入窗口分析 ----
def test_missing_ip_handled():
    rows = [
        row("2026-12-23 10:00:00", "4625", "zhangsan", "-"),
        row("2026-12-23 10:01:00", "4625", "zhangsan", ""),
    ]
    data = analyze_events(rows, window_minutes=5, failure_threshold=5)
    assert data["unparsed"]["missing_source_ip"] == 2
    assert data["source_analysis"] == []
    assert data["failed_logins_by_ip"] == {}
    assert data["total_events"] == 2


# ---- 场景 6：时间字段缺失 → 计数并排除出窗口分析 ----
def test_missing_time_handled():
    rows = [
        row("", "4625", "zhangsan", "203.0.113.5"),
        row("bad-time", "4625", "zhangsan", "203.0.113.5"),
        *burst_rows(count=5),
    ]
    data = analyze_events(rows, window_minutes=5, failure_threshold=5)
    assert data["unparsed"]["invalid_time"] == 2
    src = get_source(data, "203.0.113.5")
    assert src["failure_count"] == 5  # 仅有效时间参与统计
    assert src["suspicious"] is True


# ---- 场景 7：IPv6 地址 ----
def test_ipv6_source():
    rows = burst_rows(ip="2001:db8::5", count=5)
    data = analyze_events(rows, window_minutes=5, failure_threshold=5)
    src = get_source(data, "2001:db8::5")
    assert src["suspicious"] is True
    assert src["failure_count"] == 5


# ---- 场景 8：空日志 ----
def test_empty_rows():
    data = analyze_events([])
    assert data["total_events"] == 0
    assert data["source_analysis"] == []
    assert data["suspicious_sources"] == []
    assert data["unparsed"] == {"missing_source_ip": 0, "invalid_time": 0}


# ---- 滑动窗口算法边界 ----
def test_peak_window_algorithm():
    from datetime import datetime

    def t(minute: int, second: int = 0) -> datetime:
        return datetime(2026, 12, 23, 10, minute, second)

    # 恰好在窗口边界（60 秒）外的两条不算同窗
    assert _peak_window_failures([t(0, 0), t(1, 1)], 60)[0] == 1
    # 恰好在窗口边界内（60 秒整）算同窗
    assert _peak_window_failures([t(0, 0), t(1, 0)], 60)[0] == 2
    # 空列表
    assert _peak_window_failures([], 60) == (0, None, None)
