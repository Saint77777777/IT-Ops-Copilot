"""Windows 安全日志分析工具（V1.1：时间窗口检测版）。

统计 4624/4625/4720/4722/4725/4726 等事件，并按来源 IP 做
滑动时间窗口的失败检测：只有短时间窗口内的连续失败才标记为可疑，
分散在数天内的零星失败不触发告警。

只读分析 sample_events.csv（IT-Audit-Toolkit 模拟数据），
不连接任何真实域控制器。
"""

from collections import Counter
from datetime import datetime, timedelta

from backend.config import DATA_DIR
from backend.tools.csv_utils import parse_date, read_csv


def _peak_window_failures(
    times: list[datetime], window_seconds: int
) -> tuple[int, datetime | None, datetime | None]:
    """滑动窗口统计：返回窗口内的最大失败次数与该窗口的起止时间。

    Args:
        times: 已按时间升序排序的失败时间列表
        window_seconds: 窗口长度（秒）
    """
    if not times:
        return 0, None, None
    best_count = 0
    best_start: datetime | None = None
    best_end: datetime | None = None
    left = 0
    for right in range(len(times)):
        while left < right and (times[right] - times[left]).total_seconds() > window_seconds:
            left += 1
        count = right - left + 1
        if count > best_count:
            best_count = count
            best_start, best_end = times[left], times[right]
    return best_count, best_start, best_end


def analyze_events(
    rows: list[dict[str, str]],
    event_id: str = "all",
    target_user: str = "",
    window_minutes: int = 5,
    failure_threshold: int = 5,
    limit: int = 100,
) -> dict:
    """对已解析的事件行做完整分析（纯函数，便于测试）。

    Args:
        rows: CSV 解析后的事件行
        event_id: 事件 ID 过滤（仅作用于返回的事件明细列表）
        target_user: 按目标账号过滤（仅作用于返回的事件明细列表）
        window_minutes: 滑动时间窗口长度（分钟）
        failure_threshold: 窗口内失败次数阈值，达到即标记可疑
        limit: 返回事件明细上限
    """
    window_seconds = max(window_minutes, 1) * 60
    threshold = max(failure_threshold, 1)

    event_counter: Counter[str] = Counter()
    failed_by_user: Counter[str] = Counter()
    failed_by_ip: Counter[str] = Counter()
    success_by_user: Counter[str] = Counter()
    events: list[dict] = []

    # 按来源 IP 聚合的失败/成功时间线（仅含时间与来源有效的事件）
    fail_times_by_ip: dict[str, list[datetime]] = {}
    success_times_by_ip: dict[str, list[datetime]] = {}
    users_by_ip: dict[str, set[str]] = {}
    missing_source_ip = 0
    invalid_time = 0

    for row in rows:
        eid = (row.get("EventID") or "").strip()
        user = (row.get("TargetUser") or "").strip()
        ip = (row.get("IpAddress") or "").strip()
        event_counter[eid] += 1

        parsed_time = parse_date(row.get("TimeCreated"))
        if parsed_time is None:
            invalid_time += 1

        has_source = bool(ip) and ip != "-"
        if eid == "4625":
            failed_by_user[user] += 1
            if not has_source:
                missing_source_ip += 1
            else:
                failed_by_ip[ip] += 1
                if parsed_time is not None:
                    fail_times_by_ip.setdefault(ip, []).append(parsed_time)
                    users_by_ip.setdefault(ip, set()).add(user)
        elif eid == "4624":
            success_by_user[user] += 1
            if has_source and parsed_time is not None:
                success_times_by_ip.setdefault(ip, []).append(parsed_time)

        events.append(
            {
                "time": (row.get("TimeCreated") or "").strip(),
                "event_id": eid,
                "machine": (row.get("MachineName") or "").strip(),
                "target_user": user,
                "subject_user": (row.get("SubjectUser") or "").strip(),
                "ip": ip,
                "logon_type": (row.get("LogonType") or "").strip(),
                "status": (row.get("Status") or "").strip(),
            }
        )

    # ---- 逐来源 IP 时间窗口分析 ----
    source_analysis: list[dict] = []
    for ip in sorted(set(fail_times_by_ip) | set(failed_by_ip)):
        times = sorted(fail_times_by_ip.get(ip, []))
        peak, window_start, window_end = _peak_window_failures(times, window_seconds)
        suspicious = peak >= threshold

        success_after = False
        if times and success_times_by_ip.get(ip):
            first_failure = times[0]
            success_after = any(t > first_failure for t in success_times_by_ip[ip])

        if success_after:
            # 失败之后出现成功登录：无论是否命中窗口，都是最高风险信号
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
                "failure_count": len(times),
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

    # 可疑来源优先，其后按失败次数降序
    source_analysis.sort(key=lambda s: (not s["suspicious"], -s["failure_count"]))

    if event_id and event_id != "all":
        events = [e for e in events if e["event_id"] == str(event_id)]
    if target_user:
        events = [e for e in events if e["target_user"] == target_user]

    return {
        "total_events": sum(event_counter.values()),
        "event_summary": dict(event_counter.most_common()),
        "failed_logins_by_user": dict(failed_by_user.most_common(10)),
        "failed_logins_by_ip": dict(failed_by_ip.most_common(10)),
        "analysis_params": {"window_minutes": window_minutes, "failure_threshold": threshold},
        "unparsed": {"missing_source_ip": missing_source_ip, "invalid_time": invalid_time},
        "source_analysis": source_analysis,
        "suspicious_sources": [s for s in source_analysis if s["suspicious"]],
        "events": events[:limit],
    }


def analyze_security_logs(
    event_id: str = "all",
    target_user: str = "",
    limit: int = 100,
    window_minutes: int = 5,
    failure_threshold: int = 5,
) -> dict:
    """安全日志统计分析（读取 CSV 后调用 analyze_events）。

    Args:
        event_id: 事件 ID 过滤，all | 4624 | 4625 | 4720 | 4722 | 4725 | 4726
        target_user: 按目标账号过滤（精确匹配）
        limit: 返回事件明细上限
        window_minutes: 滑动时间窗口长度（分钟）
        failure_threshold: 窗口内失败次数阈值
    """
    rows = read_csv(DATA_DIR / "sample_events.csv")
    return analyze_events(
        rows,
        event_id=event_id,
        target_user=target_user,
        window_minutes=window_minutes,
        failure_threshold=failure_threshold,
        limit=limit,
    )
