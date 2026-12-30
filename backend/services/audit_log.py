"""工具调用审计日志（V1.3）：记录每次工具 API 调用的执行情况。

每条记录包含：调用时间、请求 ID、工具名称、执行状态、执行耗时、
错误类型、返回数据条数、参数键名（不记录参数值，避免敏感信息落盘）。
保留策略：单文件超过 1MB 时保留最新 2500 条（简单轮转）。
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from backend.config import BASE_DIR

LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "tool_calls.jsonl"
ROTATE_THRESHOLD = 1_000_000
ROTATE_KEEP = 2500


def log_call(
    tool: str,
    request_id: str,
    status: str,
    duration_ms: float,
    result_count: int | None = None,
    error: str | None = None,
    params: dict | None = None,
) -> None:
    """追加一条调用记录。参数只记录键名，不记录值。"""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "request_id": request_id,
        "tool": tool,
        "status": status,
        "duration_ms": duration_ms,
        "result_count": result_count,
        "error": error,
        "param_keys": sorted(params.keys()) if params else [],
    }
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    _rotate_if_needed()


def _rotate_if_needed() -> None:
    try:
        if LOG_FILE.stat().st_size > ROTATE_THRESHOLD:
            lines = LOG_FILE.read_text(encoding="utf-8").strip().splitlines()
            LOG_FILE.write_text("\n".join(lines[-ROTATE_KEEP:]) + "\n", encoding="utf-8")
    except OSError:
        pass


def read_recent(limit: int = 50) -> list[dict]:
    """读取最近 N 条调用记录（新→旧）。"""
    if not LOG_FILE.exists():
        return []
    lines = LOG_FILE.read_text(encoding="utf-8").strip().splitlines()
    records = []
    for line in reversed(lines[-limit:]):
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records
