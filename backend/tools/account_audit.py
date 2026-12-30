"""账号审计工具：读取 IT-Audit-Toolkit 输出的账号 CSV，做只读统计与筛选。

不复制审计脚本本体，只消费其模拟数据输出（sample_accounts.csv）。
"""

from datetime import datetime

from backend.config import DATA_DIR
from backend.tools.csv_utils import parse_date, read_csv


def audit_accounts(status: str = "all", inactive_days: int = 90, limit: int = 50) -> dict:
    """账号审计：统计总量/启用/禁用，并筛选长期未登录账号。

    Args:
        status: 返回列表的账号状态过滤，all | enabled | disabled
        inactive_days: 长期未登录阈值（天），默认 90
        limit: 返回列表上限
    """
    rows = read_csv(DATA_DIR / "sample_accounts.csv")
    now = datetime.now()

    accounts: list[dict] = []
    enabled_count = 0
    disabled_count = 0
    for row in rows:
        is_enabled = (row.get("Enabled") or "").strip().lower() == "true"
        enabled_count += 1 if is_enabled else 0
        disabled_count += 0 if is_enabled else 1
        last_logon = parse_date(row.get("LastLogonDate"))
        days_inactive = (now - last_logon).days if last_logon else None
        accounts.append(
            {
                "account": (row.get("SamAccountName") or "").strip(),
                "display_name": (row.get("DisplayName") or "").strip(),
                "enabled": is_enabled,
                "department": (row.get("Department") or "").strip(),
                "owner": (row.get("Owner") or "").strip() or None,
                "last_logon": (row.get("LastLogonDate") or "").strip() or None,
                "days_inactive": days_inactive,
                "never_logged_on": last_logon is None,
            }
        )

    threshold = inactive_days if inactive_days and inactive_days > 0 else 90
    inactive = [
        a
        for a in accounts
        if a["never_logged_on"]
        or (a["days_inactive"] is not None and a["days_inactive"] >= threshold)
    ]
    if status == "enabled":
        inactive = [a for a in inactive if a["enabled"]]
    elif status == "disabled":
        inactive = [a for a in inactive if not a["enabled"]]

    # 从未登录的排最前，其后按未登录天数降序
    inactive.sort(key=lambda a: (a["days_inactive"] is None, -(a["days_inactive"] or 10**9)))

    return {
        "total_accounts": len(accounts),
        "enabled_accounts": enabled_count,
        "disabled_accounts": disabled_count,
        "inactive_threshold_days": threshold,
        "inactive_count": len(inactive),
        "inactive_accounts": inactive[:limit],
    }
