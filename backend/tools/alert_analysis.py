"""告警分析工具（V2.0）：读取模拟告警记录，关联实时监控指标。

告警记录来自 data/sample_alerts.json（结构对齐 Alertmanager，全部为模拟数据）。
对每条告警：
  1. 按告警名称映射到对应的实时监控指标（Prometheus 查询）；
  2. 比较实时值与告警阈值，给出当前状态（仍高于阈值 / 已恢复）；
  3. 给出建议排查的 SOP 文档与关键词（由 Agent 检索知识库完成最终分析）。
"""

import json
from pathlib import Path

from backend.config import DATA_DIR, PROMETHEUS_URL
from backend.tools.monitoring import METRIC_QUERIES, query_prometheus

ALERTS_FILE = DATA_DIR / "sample_alerts.json"

# 告警名称 → 实时指标 / 阈值 / 建议 SOP
ALERT_METRIC_MAP = {
    "HostDiskUsageHigh": {
        "metric": "disk",
        "query": METRIC_QUERIES["disk"],
        "threshold": 85,
        "unit": "%",
        "sop_doc": "linux/disk_space.md",
        "sop_keywords": "磁盘空间不足",
    },
    "HostCpuLoadHigh": {
        "metric": "cpu",
        "query": METRIC_QUERIES["cpu"],
        "threshold": 80,
        "unit": "%",
        "sop_doc": "linux/cpu_load.md",
        "sop_keywords": "CPU 负载过高",
    },
    "HostMemoryUsageHigh": {
        "metric": "memory",
        "query": METRIC_QUERIES["memory"],
        "threshold": 90,
        "unit": "%",
        "sop_doc": None,
        "sop_keywords": "内存使用率过高",
    },
}


def _load_alerts() -> dict:
    if not ALERTS_FILE.exists():
        raise FileNotFoundError(f"告警数据文件不存在: {ALERTS_FILE}")
    return json.loads(ALERTS_FILE.read_text(encoding="utf-8"))


def analyze_alerts(prometheus_url: str = PROMETHEUS_URL) -> dict:
    """读取模拟告警并关联实时指标。

    Returns:
        alerts: 每条告警 + 实时指标值 + 当前状态 + 建议 SOP
        summary: 统计（firing/resolved 数量）
    """
    data = _load_alerts()
    alerts_out = []
    firing = resolved = 0

    for alert in data.get("alerts", []):
        alertname = (alert.get("labels") or {}).get("alertname", "")
        mapping = ALERT_METRIC_MAP.get(alertname)
        live_value = None
        live_status = "未知（无对应指标）"
        if mapping:
            try:
                result = query_prometheus(mapping["query"], prometheus_url)
                if result:
                    live_value = float(result[0]["value"][1])
                    if live_value >= mapping["threshold"]:
                        live_status = "仍高于阈值"
                    else:
                        live_status = "已恢复（低于阈值）"
                else:
                    live_status = "无指标数据"
            except Exception as exc:  # noqa: BLE001 — 指标查询失败不阻断告警返回
                live_status = f"指标查询失败: {type(exc).__name__}"

        if alert.get("status") == "firing":
            firing += 1
        else:
            resolved += 1

        alerts_out.append(
            {
                "id": alert.get("id"),
                "starts_at": alert.get("starts_at"),
                "ends_at": alert.get("ends_at"),
                "status": alert.get("status"),
                "labels": alert.get("labels", {}),
                "summary": (alert.get("annotations") or {}).get("summary", ""),
                "description": (alert.get("annotations") or {}).get("description", ""),
                "live_metric": {
                    "name": mapping["metric"] if mapping else None,
                    "value": round(live_value, 2) if live_value is not None else None,
                    "unit": mapping["unit"] if mapping else None,
                    "threshold": mapping["threshold"] if mapping else None,
                    "status": live_status,
                }
                if mapping
                else None,
                "suggested_sop": {
                    "doc": mapping["sop_doc"] if mapping else None,
                    "keywords": mapping["sop_keywords"] if mapping else None,
                }
                if mapping
                else None,
                "data_note": "告警记录为模拟数据（非真实告警）",
            }
        )

    # 触发中的排前面
    alerts_out.sort(key=lambda a: (a["status"] != "firing", a["id"]))

    return {
        "data_source": "模拟告警记录（data/sample_alerts.json，非真实告警）+ Prometheus 实时指标",
        "summary": {"total": len(alerts_out), "firing": firing, "resolved": resolved},
        "alerts": alerts_out,
    }
