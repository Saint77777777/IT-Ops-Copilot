"""报告生成服务测试（V1.1 增强版）。"""

import re

from backend.config import BASE_DIR
from backend.services.report_service import generate_report

FILE_ID_RE = r"report_\d{8}_\d{6}_[0-9a-f]{8}"


def test_generate_report():
    data = generate_report(inactive_days=90)
    assert data["summary"]["total_accounts"] >= 5
    assert data["summary"]["inactive_accounts"] >= 1
    assert data["summary"]["high_risk_privileged"] >= 1
    # 文件名含时间戳 + UUID 片段（防覆盖）
    assert re.fullmatch(FILE_ID_RE, data["report_id"])
    assert data["files"]["html"] == f"/reports/html/{data['report_id']}.html"
    assert (BASE_DIR / data["files"]["html"].lstrip("/")).exists()
    assert (BASE_DIR / data["files"]["json"].lstrip("/")).exists()


def test_report_html_contains_sections():
    data = generate_report(inactive_days=90)
    html = (BASE_DIR / data["files"]["html"].lstrip("/")).read_text(encoding="utf-8")
    for section in (
        "账号审计", "高权限账号风险", "Windows 安全日志", "处理建议", "免责声明",
        data["report_id"], "数据时间范围",
    ):
        assert section in html


def test_filename_uniqueness():
    # 同一秒内生成两份报告，文件名不得冲突
    a = generate_report(inactive_days=90)
    b = generate_report(inactive_days=90)
    assert a["report_id"] != b["report_id"]
    assert a["files"]["html"] != b["files"]["html"]


def test_retention_cleanup(tmp_path):
    # max_keep=3：生成 5 份后应只保留 3 份（通过独立目录参数验证清理逻辑）
    from backend.services.report_service import _cleanup_old

    for i in range(5):
        (tmp_path / f"report_{i:04d}.html").write_text("x", encoding="utf-8")
    removed = _cleanup_old(tmp_path, 3)
    assert removed == 2
    assert len(list(tmp_path.glob("*"))) == 3
