"""运维报告生成服务（V1.1 增强）：聚合审计数据，渲染 HTML/JSON 报告并落盘。

文件名含时间戳 + UUID 片段，防止同一秒内生成的报告相互覆盖；
保留策略：每类文件最多保留 max_keep 份，超出时自动清理最旧的。
"""

import json
import uuid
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
DEFAULT_MAX_KEEP = 50

DISCLAIMER = (
    "本报告基于 IT-Audit-Toolkit 模拟数据生成，不涉及任何生产环境；"
    "报告中的账号、日志与风险均为演示用途，不能作为实际账号处置依据。"
)


def _cleanup_old(directory: Path, max_keep: int) -> int:
    """保留最新的 max_keep 个文件，删除更旧的；返回删除数量。"""
    files = sorted(directory.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    removed = 0
    for old in files[max_keep:]:
        try:
            old.unlink()
            removed += 1
        except OSError:
            continue
    return removed


def generate_report(inactive_days: int = 90, max_keep: int = DEFAULT_MAX_KEEP) -> dict:
    """聚合 4 个审计工具的数据，生成综合巡检报告（HTML + JSON）。"""
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report_id = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"

    accounts = audit_accounts(inactive_days=inactive_days, limit=200)
    privileged = audit_privileged(severity="all", limit=200)
    security = analyze_security_logs(limit=500)
    linux = analyze_linux_log()

    # 数据时间范围（基于安全事件明细；为空时明确标注）
    event_times = sorted(e["time"] for e in security.get("events", []) if e.get("time"))
    data_range = (
        f"{event_times[0]} 至 {event_times[-1]}" if event_times else "无事件数据"
    )

    report = {
        "report_id": report_id,
        "report_title": "IT Ops Copilot 综合运维巡检报告",
        "generated_at": generated_at,
        "data_source": "IT-Audit-Toolkit 模拟数据（非生产环境）",
        "check_scope": f"账号审计（{inactive_days} 天未登录阈值）、高权限账号风险、Windows 安全事件、Linux 认证日志",
        "data_time_range": data_range,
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

    html_dir = REPORTS_DIR / "html"
    json_dir = REPORTS_DIR / "json"
    html_path = html_dir / f"{report_id}.html"
    json_path = json_dir / f"{report_id}.json"
    html_dir.mkdir(parents=True, exist_ok=True)
    json_dir.mkdir(parents=True, exist_ok=True)
    html_path.write_text(html, encoding="utf-8")
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # 保留策略：超出上限时清理最旧的报告
    _cleanup_old(html_dir, max_keep)
    _cleanup_old(json_dir, max_keep)

    return {
        "report_id": report_id,
        "generated_at": generated_at,
        "summary": {
            "total_accounts": accounts["total_accounts"],
            "inactive_accounts": accounts["inactive_count"],
            "high_risk_privileged": privileged["high_severity_count"],
            "security_events": security["total_events"],
            "suspicious_sources": len(security["suspicious_sources"]),
        },
        "files": {
            "html": f"/reports/html/{report_id}.html",
            "json": f"/reports/json/{report_id}.json",
        },
    }
