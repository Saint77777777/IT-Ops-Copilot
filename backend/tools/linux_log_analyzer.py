"""Linux 认证日志（auth.log）分析工具（V1.1：时间排序版）。

解析 SSH 登录成功/失败与 sudo 记录，按来源 IP 做滑动时间窗口检测：
短时间窗口内连续失败达到阈值标记可疑；只有失败之后出现的成功登录
才判定为 success_after_failure（暴力破解成功特征，risk=high）。

时间解析：
- 支持 syslog 格式（如 "Dec 28 03:12:45"，无年份）与 ISO 格式
  （如 "2026-12-28T03:12:45"）；
- syslog 无年份，按 log_year（默认当前年份）推断；解析结果若在未来
  （如 1 月分析上一年 12 月的轮转日志），自动回退一年；
- 无法解析时间的行单独计数，不参与时序分析；
- 完全无法识别的行单独计数（unparseable_lines）。

支持传入日志文本（POST /api/analyze/linux-log），
不传则分析内置示例 data/sample_linux_auth.log；
日志轮转场景可拼接多个文件内容后传入。
"""

import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from backend.config import DATA_DIR
from backend.tools.security_log import _peak_window_failures

# IPv4 / IPv6 通配（十六进制、点、冒号）
_IP = r"(?P<ip>[0-9A-Fa-f:.]+)"
# syslog 时间戳："Dec 28 03:12:45"（时间部分宽容匹配，有效性由 _parse_log_time 判定）
_SYSLOG_TS = r"(?P<ts>[A-Za-z]{3}\s+\d{1,2}\s+\S+)"
# ISO 时间戳："2026-12-28T03:12:45" / "2026-12-28 03:12:45"（同样宽容）
_ISO_TS = r"(?P<ts>\d{4}-\d{2}-\d{2}[T ]\S+)"

_FAILED_BODY = r"\S+\s+sshd\[\d+\]:\s+Failed password for (?:invalid user )?(?P<user>\S+) from " + _IP + r" port \d+"
_ACCEPTED_BODY = r"\S+\s+sshd\[\d+\]:\s+Accepted (?:password|publickey) for (?P<user>\S+) from " + _IP + r" port \d+"
_SUDO_BODY = r"\S+\s+sudo:\s+(?P<user>\S+)\s+:.*COMMAND=(?P<command>.+)"

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(rf"^{_SYSLOG_TS}\s+{_FAILED_BODY}"), "ssh_failed"),
    (re.compile(rf"^{_SYSLOG_TS}\s+{_ACCEPTED_BODY}"), "ssh_success"),
    (re.compile(rf"^{_SYSLOG_TS}\s+{_SUDO_BODY}"), "sudo"),
    (re.compile(rf"^{_ISO_TS}\s+{_FAILED_BODY}"), "ssh_failed"),
    (re.compile(rf"^{_ISO_TS}\s+{_ACCEPTED_BODY}"), "ssh_success"),
    (re.compile(rf"^{_ISO_TS}\s+{_SUDO_BODY}"), "sudo"),
]

_MONTHS = {
    m: i
    for i, m in enumerate(
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        start=1,
    )
}


def _parse_log_time(ts: str, log_year: int, now: datetime) -> datetime | None:
    """解析时间戳文本；支持 syslog（无年份）与 ISO 两种格式。"""
    ts = ts.strip()
    # ISO 格式（含 T 或空格分隔）
    if ts[:4].isdigit():
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(ts, fmt)
            except ValueError:
                continue
        return None
    # syslog 格式："Dec 28 03:12:45"
    m = re.match(r"^([A-Za-z]{3})\s+(\d{1,2})\s+(\d{2}):(\d{2}):(\d{2})$", ts)
    if not m:
        return None
    month = _MONTHS.get(m.group(1).capitalize())
    if month is None:
        return None
    try:
        parsed = datetime(log_year, month, int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)))
    except ValueError:
        return None
    # 跨年回退：解析结果在未来（如 1 月分析上一年 12 月的轮转日志）
    if parsed > now:
        try:
            parsed = parsed.replace(year=log_year - 1)
        except ValueError:
            pass
    return parsed


def analyze_linux_log(
    content: str | None = None,
    log_year: int | None = None,
    window_minutes: int = 5,
    failure_threshold: int = 5,
) -> dict:
    """分析 auth.log 文本；content 为空时读取内置示例日志。

    Args:
        content: 日志文本；None 则读取 data/sample_linux_auth.log
        log_year: syslog 时间参考年份；None 取当前年份（跨年自动回退一年）
        window_minutes: 滑动时间窗口长度（分钟）
        failure_threshold: 窗口内失败次数阈值，达到即标记可疑
    """
    if content is None:
        path = DATA_DIR / "sample_linux_auth.log"
        content = Path(path).read_text(encoding="utf-8", errors="ignore")

    now = datetime.now()
    year = log_year if log_year else now.year
    window_seconds = max(window_minutes, 1) * 60
    threshold = max(failure_threshold, 1)

    failed_by_user: Counter[str] = Counter()
    failed_by_ip: Counter[str] = Counter()
    success_by_user: Counter[str] = Counter()
    sudo_commands: list[dict] = []
    events: list[dict] = []

    fail_times_by_ip: dict[str, list[datetime]] = {}
    success_times_by_ip: dict[str, list[datetime]] = {}
    users_by_ip: dict[str, set[str]] = {}
    unparseable_lines = 0
    invalid_time_lines = 0

    for raw_line in content.splitlines():
        line = raw_line.rstrip()
        if not line.strip():
            continue
        matched = False
        for pattern, kind in _PATTERNS:
            m = pattern.match(line)
            if not m:
                continue
            matched = True
            ts = _parse_log_time(m.group("ts"), year, now)
            if ts is None:
                invalid_time_lines += 1
            if kind == "ssh_failed":
                user, ip = m.group("user"), m.group("ip")
                failed_by_user[user] += 1
                failed_by_ip[ip] += 1
                if ts is not None:
                    fail_times_by_ip.setdefault(ip, []).append(ts)
                    users_by_ip.setdefault(ip, set()).add(user)
                events.append({"type": "ssh_failed", "user": user, "ip": ip})
            elif kind == "ssh_success":
                user, ip = m.group("user"), m.group("ip")
                success_by_user[user] += 1
                if ts is not None:
                    success_times_by_ip.setdefault(ip, []).append(ts)
                events.append({"type": "ssh_success", "user": user, "ip": ip})
            else:  # sudo
                entry = {"user": m.group("user"), "command": m.group("command").strip()}
                sudo_commands.append(entry)
                events.append({"type": "sudo", **entry})
            break
        if not matched:
            unparseable_lines += 1

    # ---- 逐来源 IP 时间窗口与时序分析 ----
    source_analysis: list[dict] = []
    for ip in sorted(set(fail_times_by_ip) | set(failed_by_ip)):
        times = sorted(fail_times_by_ip.get(ip, []))
        peak, _, _ = _peak_window_failures(times, window_seconds)
        suspicious = peak >= threshold
        # 关键修复：只有按时间排序后，失败之后出现的成功才算"失败后成功"
        success_after = bool(times) and any(t > times[0] for t in success_times_by_ip.get(ip, []))

        if success_after:
            risk_level = "high"
        elif suspicious:
            risk_level = "medium"
        elif len(times) >= 3:
            risk_level = "low"
        else:
            risk_level = "none"

        source_analysis.append(
            {
                "ip": ip,
                "failed_attempts": len(times),
                "successful_attempts": len(success_times_by_ip.get(ip, [])),
                "window_minutes": window_minutes,
                "peak_window_failures": peak,
                "first_failure": times[0].isoformat(sep=" ") if times else None,
                "last_failure": times[-1].isoformat(sep=" ") if times else None,
                "suspicious": suspicious,
                "risk_level": risk_level,
                "success_after_failure": success_after,
                "users_targeted": sorted(users_by_ip.get(ip, set())),
            }
        )

    risk_order = {"high": 0, "medium": 1, "low": 2, "none": 3}
    source_analysis.sort(key=lambda s: (risk_order[s["risk_level"]], -s["failed_attempts"]))

    return {
        "ssh_success_total": sum(success_by_user.values()),
        "ssh_failed_total": sum(failed_by_user.values()),
        "sudo_total": len(sudo_commands),
        "failed_by_user": dict(failed_by_user.most_common(10)),
        "failed_by_ip": dict(failed_by_ip.most_common(10)),
        "success_by_user": dict(success_by_user.most_common(10)),
        "analysis_params": {"window_minutes": window_minutes, "failure_threshold": threshold, "log_year": year},
        "unparsed": {"unparseable_lines": unparseable_lines, "invalid_time_lines": invalid_time_lines},
        "source_analysis": source_analysis,
        "suspicious_sources": [s for s in source_analysis if s["suspicious"]],
        "sudo_commands": sudo_commands[:20],
        "events": events[:100],
    }
