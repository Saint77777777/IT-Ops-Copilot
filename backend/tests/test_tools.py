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
    assert data["total_events"] >= 20
    assert data["event_summary"].get("4625", 0) >= 5
    assert any(ip.startswith("203.0.113.") for ip in data["failed_logins_by_ip"])
    # 时间窗口默认 5 分钟 / 5 次：样本中 14:01-14:04 的爆破段应命中
    assert data["suspicious_sources"], "应存在时间窗口命中的可疑来源"
    top = data["suspicious_sources"][0]
    assert top["ip"].startswith("203.0.113.")
    assert top["suspicious"] is True
    assert top["peak_window_failures"] >= 5
    # 样本中同 IP 失败段之后（14:08）出现成功登录 → high
    assert top["success_after_failure"] is True
    assert top["risk_level"] == "high"


def test_security_log_window_params():
    data = analyze_security_logs(window_minutes=5, failure_threshold=5)
    assert data["analysis_params"] == {"window_minutes": 5, "failure_threshold": 5}
    # 阈值提高后不再有可疑来源
    strict = analyze_security_logs(failure_threshold=10)
    assert strict["suspicious_sources"] == []
    # 放宽到 3 次时，09:00-09:02 的 2 次仍不足，但主爆破段依旧命中
    loose = analyze_security_logs(failure_threshold=3)
    assert any(s["ip"] == "203.0.113.5" for s in loose["suspicious_sources"])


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
    # 时间窗口：203.0.113.5 的 9 次失败中 7 次落在 5 分钟窗口内 → 命中（无成功登录，medium）
    src = next(s for s in data["source_analysis"] if s["ip"] == "203.0.113.5")
    assert src["suspicious"] is True
    assert src["success_after_failure"] is False
    assert src["risk_level"] == "medium"
    # 203.0.113.9：4 次失败后出现成功登录（03:25:30）→ high
    src9 = next(s for s in data["source_analysis"] if s["ip"] == "203.0.113.9")
    assert src9["success_after_failure"] is True
    assert src9["risk_level"] == "high"
    # 不可解析行：logrotate 记录 + sshd 启动横幅（非事件行）
    assert data["unparsed"] == {"unparseable_lines": 2, "invalid_time_lines": 0}
