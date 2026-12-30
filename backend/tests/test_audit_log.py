"""工具调用审计日志测试（V1.3）。"""

from backend.services.audit_log import LOG_FILE, log_call, read_recent


def test_log_and_read(tmp_path, monkeypatch):
    import backend.services.audit_log as audit

    # 重定向日志文件到临时目录
    monkeypatch.setattr(audit, "LOG_FILE", tmp_path / "tool_calls.jsonl")
    log_call("account_audit", "req-001", "success", 12.5, result_count=8, params={"status": "all", "limit": 50})
    log_call("linux_log_analyze", "req-002", "error", 3.1, error="FileNotFoundError", params={"content_provided": False})

    records = read_recent(10)
    assert len(records) == 2
    assert records[0]["request_id"] == "req-002"  # 新→旧
    assert records[0]["status"] == "error"
    assert records[0]["error"] == "FileNotFoundError"
    assert records[0]["param_keys"] == ["content_provided"]
    assert records[1]["result_count"] == 8
    assert records[1]["param_keys"] == ["limit", "status"]
    # 参数只记录键名，不记录值
    assert "all" not in str(records) and "50" not in str(records)


def test_log_file_real(tmp_path, monkeypatch):
    import backend.services.audit_log as audit

    monkeypatch.setattr(audit, "LOG_FILE", tmp_path / "tool_calls.jsonl")
    log_call("audit_log_query", "req-003", "success", 1.0, result_count=5)
    assert (tmp_path / "tool_calls.jsonl").exists()


def test_read_recent_empty(tmp_path, monkeypatch):
    import backend.services.audit_log as audit

    monkeypatch.setattr(audit, "LOG_FILE", tmp_path / "nonexistent.jsonl")
    assert read_recent(10) == []
