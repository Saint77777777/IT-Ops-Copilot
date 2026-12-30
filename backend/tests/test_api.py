"""API 集成测试（TestClient，无需启动服务）。"""

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)
HEADERS = {"X-API-Token": "test-token"}


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_accounts_requires_token():
    assert client.get("/api/audit/accounts").status_code == 401
    assert (
        client.get("/api/audit/accounts", headers={"X-API-Token": "wrong"}).status_code == 401
    )


def test_accounts_ok():
    r = client.get("/api/audit/accounts?inactive_days=90", headers=HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["tool_name"] == "account_audit"
    assert body["data"]["total_accounts"] >= 5
    assert body["timestamp"]
    assert body["request_id"]  # V1.3：请求 ID 追踪
    assert r.headers.get("X-Request-ID") == body["request_id"]


def test_privileged_ok():
    r = client.get("/api/audit/privileged?severity=High", headers=HEADERS)
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["total_privileged_risks"] >= 1
    for a in data["accounts"]:
        assert a["severity"] == "High"


def test_security_logs_ok():
    r = client.get("/api/audit/security-logs?event_id=4625", headers=HEADERS)
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["event_summary"].get("4625", 0) >= 5
    assert data["suspicious_sources"]


def test_linux_log_ok():
    r = client.post("/api/analyze/linux-log", json={}, headers=HEADERS)
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["ssh_failed_total"] >= 5
    assert data["suspicious_sources"]


def test_invalid_param_returns_422():
    r = client.get("/api/audit/accounts?inactive_days=abc", headers=HEADERS)
    assert r.status_code == 422
    r = client.get("/api/audit/security-logs?event_id=9999", headers=HEADERS)
    assert r.status_code == 422


def test_generate_report():
    r = client.post("/api/report/generate", json={}, headers=HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["tool_name"] == "report_generator"
    assert body["data"]["summary"]["total_accounts"] >= 5
    html_path = body["data"]["files"]["html"]
    assert html_path.startswith("/reports/html/report_")
    # 报告可经静态路由访问
    r2 = client.get(html_path)
    assert r2.status_code == 200
    assert "综合运维巡检报告" in r2.text


def test_audit_logs_endpoint():
    # 先产生一次调用记录
    client.get("/api/audit/accounts", headers=HEADERS)
    r = client.get("/api/audit/logs?limit=5", headers=HEADERS)
    assert r.status_code == 200
    data = r.json()["data"]
    assert isinstance(data, list) and len(data) >= 1
    entry = data[0]
    for field in ("timestamp", "request_id", "tool", "status", "duration_ms"):
        assert field in entry
    # 参数只记录键名，无值（敏感信息不落盘）
    assert "param_keys" in entry
