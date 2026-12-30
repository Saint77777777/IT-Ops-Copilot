"""运维报告生成服务：聚合审计数据，渲染 HTML/JSON 报告并落盘。"""

import json
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from backend.config import BASE_DIR
from backend.tools.account_audit import audit_accounts
from backend.tools.linux_log_analyzer import analyze_linux_log
from backend.tools.privileged_audit import audit_privileged
from backend.tools.security_log import analyze_security_logs

REPORTS_DIR = BASE_DIR / "reports"
TEMPLATE_DIR = BASE_DIR / "backend" / "templates"

DISCLAIMER = (
    "本报告基于 IT-Audit-Toolkit 模拟数据生成，不涉及任何生产环境；"
    "报告中的账号、日志与风险均为演示用途，不能作为实际账号处置依据。"
)


def generate_report(inactive_days: int = 90) -> dict:
    """聚合 4 个审计工具的数据，生成综合巡检报告（HTML + JSON）。"""
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    accounts = audit_accounts(inactive_days=inactive_days, limit=200)
    privileged = audit_privileged(severity="all", limit=200)
    security = analyze_security_logs(limit=500)
    linux = analyze_linux_log()

    report = {
        "report_title": "IT Ops Copilot 综合运维巡检报告",
        "generated_at": generated_at,
        "data_source": "IT-Audit-Toolkit 模拟数据（非生产环境）",
        "check_scope": f"账号审计（{inactive_days} 天未登录阈值）、高权限账号风险、Windows 安全事件、Linux 认证日志",
        "accounts": accounts,
        "privileged": privileged,
        "security": security,
        "linux": {
            "ssh_success_total": linux["ssh_success_total"],
            "ssh_failed_total": linux["ssh_failed_total"],
            "sudo_total": linux["sudo_total"],
            "suspicious_sources": linux["suspicious_sources"],
        },
        "disclaimer": DISCLAIMER,
    }

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    html = env.get_template("report.html").render(**report)

    html_path = REPORTS_DIR / "html" / f"report_{ts}.html"
    json_path = REPORTS_DIR / "json" / f"report_{ts}.json"
    html_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(html, encoding="utf-8")
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    return {
        "report_id": f"report_{ts}",
        "generated_at": generated_at,
        "summary": {
            "total_accounts": accounts["total_accounts"],
            "inactive_accounts": accounts["inactive_count"],
            "high_risk_privileged": privileged["high_severity_count"],
            "security_events": security["total_events"],
            "suspicious_sources": len(security["suspicious_sources"]),
        },
        "files": {
            "html": f"/reports/html/report_{ts}.html",
            "json": f"/reports/json/report_{ts}.json",
        },
    }
