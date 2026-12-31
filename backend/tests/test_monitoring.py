"""监控与告警工具测试（V2.0）——mock Prometheus 查询，不依赖真实监控栈。"""

import json

from backend.tools import alert_analysis, monitoring

METRIC_VALUES = {
    "cpu": "42.5",
    "memory": "55.0",
    "disk": "12.3",
    "load": "1.5",
    "network_receive": "120.0",
    "network_transmit": "80.0",
    "up": "1",
}

# PromQL 特征串 → 指标名
MARKERS = [
    ("node_cpu_seconds_total", "cpu"),
    ("node_memory_MemAvailable", "memory"),
    ("node_filesystem_avail_bytes", "disk"),
    ("node_load1", "load"),
    ("node_network_receive_bytes", "network_receive"),
    ("node_network_transmit_bytes", "network_transmit"),
    ('up{job="node-exporter"}', "up"),
]


def fake_query(promql, prometheus_url=monitoring.PROMETHEUS_URL):
    for marker, key in MARKERS:
        if marker in promql:
            return [{"metric": {"instance": "test-host"}, "value": [0, METRIC_VALUES[key]]}]
    return []


def test_get_metrics_all(monkeypatch):
    monkeypatch.setattr(monitoring, "query_prometheus", fake_query)
    data = monitoring.get_metrics()
    assert data["metrics"]["cpu"]["value"] == 42.5
    assert data["metrics"]["memory"]["value"] == 55.0
    assert data["metrics"]["disk"]["value"] == 12.3
    assert data["metrics"]["up"]["value"] == 1.0
    assert data["metrics"]["cpu"]["unit"] == "%"
    assert "Prometheus" in data["data_source"]


def test_get_metrics_single(monkeypatch):
    monkeypatch.setattr(monitoring, "query_prometheus", fake_query)
    data = monitoring.get_metrics(metrics="cpu")
    assert set(data["metrics"].keys()) == {"cpu"}


def test_get_metrics_invalid():
    try:
        monitoring.get_metrics(metrics="not_a_metric")
        raised = False
    except ValueError as e:
        raised = True
        assert "not_a_metric" in str(e)
    assert raised


def test_get_metrics_with_history(monkeypatch):
    monkeypatch.setattr(monitoring, "query_prometheus", fake_query)
    monkeypatch.setattr(
        monitoring,
        "query_range_prometheus",
        lambda *a, **k: [{"metric": {"instance": "test-host"}, "values": [[0, "10"], [600, "20"]]}],
    )
    data = monitoring.get_metrics(metrics="cpu", hours=3)
    assert data["history_hours"] == 3
    assert len(data["history"]["cpu"]["points"]) == 2


def test_analyze_alerts(monkeypatch):
    monkeypatch.setattr(alert_analysis, "query_prometheus", fake_query)
    data = alert_analysis.analyze_alerts()
    assert data["summary"]["total"] == 3
    assert data["summary"]["firing"] == 2
    assert data["summary"]["resolved"] == 1
    by_id = {a["id"]: a for a in data["alerts"]}
    # 磁盘告警：实时 12.3% < 85 → 已恢复
    disk = by_id["alert-001"]
    assert disk["live_metric"]["value"] == 12.3
    assert "已恢复" in disk["live_metric"]["status"]
    assert disk["suggested_sop"]["doc"] == "linux/disk_space.md"
    # CPU 告警：42.5 < 80 → 已恢复，建议 SOP 为 cpu_load 文档
    cpu = by_id["alert-002"]
    assert cpu["suggested_sop"]["doc"] == "linux/cpu_load.md"
    # 数据来源标注为模拟
    assert "模拟" in data["data_source"]
    for a in data["alerts"]:
        assert "模拟" in a["data_note"]


def test_analyze_alerts_high_value(monkeypatch):
    """实时值高于阈值 → 仍高于阈值。"""
    high = dict(METRIC_VALUES, disk="91.2", cpu="95.0", memory="93.0")

    def high_query(promql, prometheus_url=alert_analysis.PROMETHEUS_URL):
        for marker, key in MARKERS:
            if marker in promql:
                return [{"metric": {"instance": "test-host"}, "value": [0, high[key]]}]
        return []

    monkeypatch.setattr(alert_analysis, "query_prometheus", high_query)
    data = alert_analysis.analyze_alerts()
    by_id = {a["id"]: a for a in data["alerts"]}
    assert "高于阈值" in by_id["alert-001"]["live_metric"]["status"]


def test_sample_alerts_file_valid():
    """模拟告警数据文件存在且结构完整。"""
    from backend.tools.alert_analysis import ALERTS_FILE

    data = json.loads(ALERTS_FILE.read_text(encoding="utf-8"))
    assert "thresholds" in data and "alerts" in data
    for alert in data["alerts"]:
        assert alert["id"] and alert["labels"]["alertname"]
        assert alert["status"] in ("firing", "resolved")
