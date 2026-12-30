"""高权限账号审计工具：复用 IT-Audit-Toolkit 的风险分析结果 CSV。

sample_privileged_risk.csv 已包含风险类型、详情、建议等级与复核建议，
本工具只做只读读取与筛选，不重复实现风险判定逻辑。
"""

from backend.config import DATA_DIR
from backend.tools.csv_utils import read_csv


def audit_privileged(severity: str = "all", limit: int = 50) -> dict:
    """高权限账号风险查询。

    Args:
        severity: 按建议风险等级过滤，all | High | Medium | Low
        limit: 返回列表上限
    """
    rows = read_csv(DATA_DIR / "sample_privileged_risk.csv")

    items: list[dict] = []
    for row in rows:
        days = (row.get("DaysSinceLastLogon") or "").strip()
        items.append(
            {
                "account": (row.get("SamAccountName") or "").strip(),
                "display_name": (row.get("DisplayName") or "").strip(),
                "enabled": (row.get("Enabled") or "").strip().lower() == "true",
                "department": (row.get("Department") or "").strip(),
                "last_logon": (row.get("LastLogonDate") or "").strip() or None,
                "days_since_last_logon": int(days) if days.isdigit() else None,
                "privileged_groups": [
                    g.strip() for g in (row.get("PrivilegedGroups") or "").split(";") if g.strip()
                ],
                "risk_type": (row.get("RiskType") or "").strip(),
                "risk_detail": (row.get("RiskDetail") or "").strip(),
                "severity": (row.get("SeveritySuggestion") or "").strip(),
                "review_suggestion": (row.get("ReviewSuggestion") or "").strip(),
            }
        )

    level = (severity or "all").strip().capitalize()
    if level != "All":
        items = [i for i in items if i["severity"] == level]

    return {
        "total_privileged_risks": len(items),
        "high_severity_count": sum(1 for i in items if i["severity"] == "High"),
        "accounts": items[:limit],
    }
