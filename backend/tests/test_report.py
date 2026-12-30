"""报告生成服务测试。"""

from backend.config import BASE_DIR
from backend.services.report_service import generate_report


def test_generate_report():
    data = generate_report(inactive_days=90)
    assert data["summary"]["total_accounts"] >= 5
    assert data["summary"]["inactive_accounts"] >= 1
    assert data["summary"]["high_risk_privileged"] >= 1
    assert data["files"]["html"].startswith("/reports/html/report_")
    assert data["files"]["json"].startswith("/reports/json/report_")
    # 落盘文件存在
    assert (BASE_DIR / data["files"]["html"].lstrip("/")).exists()
    assert (BASE_DIR / data["files"]["json"].lstrip("/")).exists()


def test_report_html_contains_sections():
    data = generate_report(inactive_days=90)
    html = (BASE_DIR / data["files"]["html"].lstrip("/")).read_text(encoding="utf-8")
    for section in ("账号审计", "高权限账号风险", "Windows 安全日志", "处理建议", "免责声明"):
        assert section in html
