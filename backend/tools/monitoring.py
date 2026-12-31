"""监控数据查询工具（V2.0）：从 Prometheus 读取主机实时指标。

只读查询：CPU / 内存 / 磁盘 / 负载 / 网络流量 / 主机在线状态，
支持可选的历史时间范围（query_range）。

监控栈本身由 monitoring/docker-compose.yml 提供（Prometheus + Node Exporter + Grafana）。
"""

import json
import urllib.parse
import urllib.request
from typing import Any

from backend.config import BASE_DIR

# Prometheus 地址：默认本机（monitoring/docker-compose.yml 已映射 9090 端口）
PROMETHEUS_URL = "http://localhost:9090"

# 指标名称 → PromQL（即时查询）
METRIC_QUERIES: dict[str, str] = {
    "cpu": '100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)',
    "memory": "(1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes) * 100",
    "disk": '(1 - node_filesystem_avail_bytes{mountpoint="/",fstype!~"tmpfs|overlay"} / node_filesystem_size_bytes{mountpoint="/",fstype!~"tmpfs|overlay"}) * 100',
    "load": "node_load1",
    "network_receive": 'rate(node_network_receive_bytes_total{device="eth0"}[5m]) / 1024',
    "network_transmit": 'rate(node_network_transmit_bytes_total{device="eth0"}[5m]) / 1024',
    "up": 'up{job="node-exporter"}',
}

METRIC_LABELS = {
    "cpu": "CPU 使用率 (%)",
    "memory": "内存使用率 (%)",
    "disk": "根分区磁盘使用率 (%)",
    "load": "系统负载 (load1)",
    "network_receive": "网络接收 (KB/s)",
    "network_transmit": "网络发送 (KB/s)",
    "up": "主机在线状态 (1=在线)",
}


def query_prometheus(promql: str, prometheus_url: str = PROMETHEUS_URL) -> list[dict[str, Any]]:
    """执行 PromQL 即时查询，返回结果向量（可能为空列表）。"""
    url = prometheus_url + "/api/v1/query?" + urllib.parse.urlencode({"query": promql})
    req = urllib.request.Request(url, headers={"User-Agent": "itops-copilot/2.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        d = json.loads(resp.read().decode())
    if d.get("status") != "success":
        raise RuntimeError(f"Prometheus 查询失败: {d.get('error')}")
    return d.get("data", {}).get("result", [])


def query_range_prometheus(promql: str, start: datetime, end: datetime, step: str = "5m",
                           prometheus_url: str = PROMETHEUS_URL) -> list[dict[str, Any]]:
    """执行 PromQL 范围查询（start/end 为 datetime，转 unix 时间戳），返回时间序列。"""
    url = prometheus_url + "/api/v1/query_range?" + urllib.parse.urlencode(
        {"query": promql, "start": int(start.timestamp()), "end": int(end.timestamp()), "step": step}
    )
    req = urllib.request.Request(url, headers={"User-Agent": "itops-copilot/2.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        d = json.loads(resp.read().decode())
    if d.get("status") != "success":
        raise RuntimeError(f"Prometheus 范围查询失败: {d.get('error')}")
    return d.get("data", {}).get("result", [])


def _first_value(result: list[dict[str, Any]]) -> float | None:
    """取结果向量第一个时间点的值。"""
    if not result:
        return None
    try:
        return float(result[0]["value"][1])
    except (KeyError, ValueError, IndexError):
        return None


def get_metrics(metrics: str = "all", hours: int = 0, prometheus_url: str = PROMETHEUS_URL) -> dict:
    """查询监控指标。

    Args:
        metrics: 指标名（cpu/memory/disk/load/network/up）或 all
        hours: 历史范围（小时）；0 表示只查当前值
        prometheus_url: Prometheus 地址（测试可注入）
    """
    names = list(METRIC_QUERIES) if metrics == "all" else [m.strip() for m in metrics.split(",") if m.strip()]
    unknown = [m for m in names if m not in METRIC_QUERIES]
    if unknown:
        raise ValueError(f"未知指标: {unknown}（可选: {list(METRIC_QUERIES)}）")

    current: dict[str, Any] = {}
    for name in names:
        result = query_prometheus(METRIC_QUERIES[name], prometheus_url)
        value = _first_value(result)
        current[name] = {
            "label": METRIC_LABELS[name],
            "value": round(value, 2) if value is not None else None,
            "unit": "%" if name in ("cpu", "memory", "disk") else ("KB/s" if name.startswith("network") else ""),
        }

    history = None
    if hours > 0:
        from datetime import datetime, timedelta

        end = datetime.now()
        start = end - timedelta(hours=hours)
        history = {}
        for name in names:
            series = query_range_prometheus(
                METRIC_QUERIES[name],
                start,
                end,
                step="10m",
                prometheus_url=prometheus_url,
            )
            # 压缩为 (时间, 值) 列表，控制返回体积
            points = []
            for s in series:
                metric_label = s.get("metric", {})
                for ts, v in s.get("values", [])[-72:]:  # 最多 72 个点
                    points.append({"time": ts, "value": round(float(v), 2), "instance": metric_label.get("instance", "")})
            history[name] = {"label": METRIC_LABELS[name], "points": points}

    return {
        "data_source": "Prometheus + Node Exporter（本机 WSL 实时指标）",
        "metrics": current,
        "history_hours": hours,
        "history": history,
    }
