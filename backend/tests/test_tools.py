"""工具层单元测试：不启动服务，直接调用工具函数。"""

from backend.tools.account_audit import audit_accounts
from backend.tools.linux_log_analyzer import analyze_linux_log
from backend.tools.privileged_audit import audit_privileged
from backend.tools.security_log import analyze_security_logs


def test_account_audit_summary():
    data = audit_accounts()
    assert data["total_accounts"] >= 5
    assert data["enabled_accounts"] + data["disabled_accounts"] == data["total_accounts"]
    # 模拟数据中存在 90 天以上未登录与从未登录的账号
    assert data["inactive_count"] >= 1
    assert any(a["never_logged_on"] for a in data["inactive_accounts"])


def test_account_audit_filter_disabled():
    data = audit_accounts(status="disabled")
    assert data["inactive_accounts"], "应存在被禁用且长期未登录的账号"
    for a in data["inactive_accounts"]:
        assert a["enabled"] is False


def test_account_audit_threshold():
    # 超大阈值下，普通长期未登录账号不再命中，但"从未登录"账号仍是风险项
    data = audit_accounts(inactive_days=3650)
    assert data["inactive_count"] >= 1
    for a in data["inactive_accounts"]:
        assert a["never_logged_on"] is True


def test_privileged_audit():
    data = audit_privileged()
    assert data["total_privileged_risks"] >= 3
    assert data["high_severity_count"] >= 1
    for a in data["accounts"]:
        assert a["risk_type"]
        assert a["review_suggestion"]


def test_privileged_audit_filter_high():
    high = audit_privileged(severity="High")
    assert high["accounts"], "应存在 High 风险账号"
    for a in high["accounts"]:
        assert a["severity"] == "High"


def test_security_log_summary():
    data = analyze_security_logs()
    assert data["total_events"] >= 15
    assert data["event_summary"].get("4625", 0) >= 5
    assert any(ip.startswith("203.0.113.") for ip in data["failed_logins_by_ip"])
    assert data["suspicious_sources"], "应存在失败 >= 3 次的可疑来源"


def test_security_log_filter():
    data = analyze_security_logs(event_id="4625")
    assert data["events"], "4625 应有登录失败事件"
    for e in data["events"]:
        assert e["event_id"] == "4625"


def test_linux_log_analyze():
    data = analyze_linux_log()
    assert data["ssh_failed_total"] >= 5
    assert data["ssh_success_total"] >= 2
    assert data["sudo_total"] >= 2
    assert any(s["failed_count"] >= 3 for s in data["suspicious_sources"])
