"""Windows 安全日志分析工具：统计 4624/4625/4720/4722/4725/4726 等事件。

只读分析 sample_events.csv（IT-Audit-Toolkit 模拟数据），
不连接任何真实域控制器。
"""

from collections import Counter

from backend.config import DATA_DIR
from backend.tools.csv_utils import read_csv


def analyze_security_logs(event_id: str = "all", target_user: str = "", limit: int = 100) -> dict:
    """安全日志统计分析。

    Args:
        event_id: 事件 ID 过滤，all | 4624 | 4625 | 4720 | 4722 | 4725 | 4726
        target_user: 按目标账号过滤（精确匹配）
        limit: 返回事件明细上限
    """
    rows = read_csv(DATA_DIR / "sample_events.csv")

    event_counter: Counter[str] = Counter()
    failed_by_user: Counter[str] = Counter()
    failed_by_ip: Counter[str] = Counter()
    success_by_user: Counter[str] = Counter()
    events: list[dict] = []

    for row in rows:
        eid = (row.get("EventID") or "").strip()
        user = (row.get("TargetUser") or "").strip()
        ip = (row.get("IpAddress") or "").strip()
        event_counter[eid] += 1
        if eid == "4625":
            failed_by_user[user] += 1
            if ip and ip != "-":
                failed_by_ip[ip] += 1
        elif eid == "4624":
            success_by_user[user] += 1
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

    if event_id and event_id != "all":
        events = [e for e in events if e["event_id"] == str(event_id)]
    if target_user:
        events = [e for e in events if e["target_user"] == target_user]

    # 可疑来源：同一来源 IP 登录失败 >= 3 次
    suspicious = [
        {"ip": ip, "failed_count": n}
        for ip, n in failed_by_ip.most_common()
        if n >= 3
    ]

    return {
        "total_events": sum(event_counter.values()),
        "event_summary": dict(event_counter.most_common()),
        "failed_logins_by_user": dict(failed_by_user.most_common(10)),
        "failed_logins_by_ip": dict(failed_by_ip.most_common(10)),
        "suspicious_sources": suspicious,
        "events": events[:limit],
    }
