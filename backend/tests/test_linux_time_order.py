"""Linux 认证日志时间排序测试（V1.1）。

覆盖计划书 3.2 的测试场景：
先失败后成功 / 先成功后失败 / 不同 IP 隔离 / IPv6 /
时间格式异常 / 空日志 / sudo 提取 / 不可解析行 / 跨年 / ISO 格式。
"""

from backend.tools.linux_log_analyzer import _parse_log_time, analyze_linux_log
from datetime import datetime

# syslog 行模板（无年份）
FAIL = "Dec 28 {t} lab-pc01 sshd[100]: Failed password for {user} from {ip} port {port} ssh2"
OK = "Dec 28 {t} lab-pc01 sshd[100]: Accepted password for {user} from {ip} port {port} ssh2"
SUDO = "Dec 28 {t} lab-pc01 sudo: {user} : TTY=pts/0 ; PWD=/root ; USER=root ; COMMAND={cmd}"


def burst(ip: str, user: str = "lisi", start_h: int = 3, count: int = 5) -> list[str]:
    """每 10 秒一次失败，共 count 次。"""
    out = []
    for i in range(count):
        sec = (start_h * 3600) + i * 10
        t = f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"
        out.append(FAIL.format(t=t, user=user, ip=ip, port=40000 + i))
    return out


def get_source(data: dict, ip: str) -> dict:
    return next(s for s in data["source_analysis"] if s["ip"] == ip)


# ---- 场景 1：同 IP 先失败后成功 → 识别 ----
def test_success_after_failure_detected():
    lines = burst("203.0.113.9", count=4) + [
        OK.format(t="03:25:30", user="lisi", ip="203.0.113.9", port=53005)
    ]
    data = analyze_linux_log("\n".join(lines))
    src = get_source(data, "203.0.113.9")
    assert src["success_after_failure"] is True
    assert src["risk_level"] == "high"
    assert src["failed_attempts"] == 4
    assert src["successful_attempts"] == 1
    assert src["first_failure"] == "2026-12-28 03:00:00"
    assert src["last_failure"] == "2026-12-28 03:00:30"


# ---- 场景 2：同 IP 先成功后失败 → 不识别 ----
def test_success_before_failure_not_marked():
    lines = [OK.format(t="03:00:00", user="lisi", ip="203.0.113.9", port=51000)] + burst(
        "203.0.113.9", count=4, start_h=4
    )
    data = analyze_linux_log("\n".join(lines))
    src = get_source(data, "203.0.113.9")
    assert src["success_after_failure"] is False
    assert src["risk_level"] != "high"


# ---- 场景 3：不同 IP 不混合 ----
def test_different_ips_not_mixed():
    # IP-A 先失败后成功；IP-B 只有失败。时序上交叉出现
    lines = [
        FAIL.format(t="03:00:00", user="a", ip="203.0.113.5", port=1),
        FAIL.format(t="03:00:10", user="b", ip="198.51.100.7", port=2),
        OK.format(t="03:00:20", user="a", ip="203.0.113.5", port=3),
        FAIL.format(t="03:00:30", user="b", ip="198.51.100.7", port=4),
    ]
    data = analyze_linux_log("\n".join(lines))
    a = get_source(data, "203.0.113.5")
    b = get_source(data, "198.51.100.7")
    assert a["success_after_failure"] is True
    assert b["success_after_failure"] is False
    assert a["failed_attempts"] == 1
    assert b["failed_attempts"] == 2


# ---- 场景 4：IPv6 ----
def test_ipv6_source():
    lines = burst("2001:db8::5", count=5)
    data = analyze_linux_log("\n".join(lines))
    src = get_source(data, "2001:db8::5")
    assert src["failed_attempts"] == 5
    assert src["suspicious"] is True
    assert src["risk_level"] == "medium"


# ---- 场景 5：时间格式异常 → 单独统计，不影响其余行 ----
def test_invalid_time_counted():
    lines = [
        # 事件行但时间格式错误 → invalid_time_lines
        "Dec 28 xx:yy:zz lab-pc01 sshd[100]: Failed password for bad from 203.0.113.5 port 1 ssh2",
        # 合法格式但不存在的日期（2 月 30 日）→ invalid_time_lines
        "Feb 30 03:00:00 lab-pc01 sshd[100]: Failed password for bad from 203.0.113.5 port 2 ssh2",
        *burst("203.0.113.9", count=3, start_h=5),
    ]
    data = analyze_linux_log("\n".join(lines))
    assert data["unparsed"]["invalid_time_lines"] == 2
    assert data["unparsed"]["unparseable_lines"] == 0
    src = get_source(data, "203.0.113.5")
    assert src["failed_attempts"] == 0  # 无有效时间，不参与时序分析
    assert data["failed_by_ip"].get("203.0.113.5") == 2  # 计数仍保留


# ---- 场景 6：空日志 ----
def test_empty_log():
    data = analyze_linux_log("")
    assert data["ssh_failed_total"] == 0
    assert data["source_analysis"] == []
    assert data["unparsed"] == {"unparseable_lines": 0, "invalid_time_lines": 0}


# ---- 场景 7：sudo 日志正确提取 ----
def test_sudo_extracted():
    lines = [
        SUDO.format(t="03:06:02", user="zhangsan", cmd="/usr/bin/apt update"),
        SUDO.format(t="03:26:01", user="lisi", cmd="/usr/bin/cat /etc/shadow"),
    ]
    data = analyze_linux_log("\n".join(lines))
    assert data["sudo_total"] == 2
    assert data["sudo_commands"][1]["command"] == "/usr/bin/cat /etc/shadow"


# ---- 场景 8：完全不可解析的行 ----
def test_unparseable_lines_counted():
    lines = [
        "this is garbage",
        "Dec 28 03:00:00 lab-pc01 kernel: some kernel message",
        *burst("203.0.113.9", count=2, start_h=6),
    ]
    data = analyze_linux_log("\n".join(lines))
    assert data["unparsed"]["unparseable_lines"] == 2
    assert data["ssh_failed_total"] == 2


# ---- 场景 9：跨年回退（log_year 推断） ----
def test_future_date_rolls_back_year():
    now = datetime(2027, 1, 5)
    # 2027 年解析 "Dec 28" → 2027-12-28 在未来 → 回退 2026-12-28
    parsed = _parse_log_time("Dec 28 03:12:45", 2027, now)
    assert parsed is not None
    assert parsed.year == 2026
    # 显式年份不回退（历史日志）
    parsed2 = _parse_log_time("Dec 28 03:12:45", 2020, now)
    assert parsed2 is not None and parsed2.year == 2020


# ---- 场景 10：ISO 格式日志 ----
def test_iso_format_supported():
    lines = [
        "2026-12-28T03:00:00 lab-pc01 sshd[100]: Failed password for lisi from 203.0.113.9 port 1 ssh2",
        "2026-12-28 03:00:10 lab-pc01 sshd[100]: Failed password for lisi from 203.0.113.9 port 2 ssh2",
        "2026-12-28T03:00:30 lab-pc01 sshd[100]: Accepted password for lisi from 203.0.113.9 port 3 ssh2",
    ]
    data = analyze_linux_log("\n".join(lines))
    src = get_source(data, "203.0.113.9")
    assert src["failed_attempts"] == 2
    assert src["success_after_failure"] is True
    assert src["risk_level"] == "high"


# ---- 场景 11：窗口参数生效 ----
def test_window_params():
    lines = burst("203.0.113.5", count=5)  # 10 秒间隔，5 分钟窗口内
    strict = analyze_linux_log("\n".join(lines), failure_threshold=10)
    assert strict["suspicious_sources"] == []
    loose = analyze_linux_log("\n".join(lines), failure_threshold=3)
    assert get_source(loose, "203.0.113.5")["suspicious"] is True
