"""IT Ops Copilot — FastAPI 只读工具层入口。

架构：Dify Agent → HTTP（X-API-Token 鉴权）→ 本模块 → CSV 适配层 → IT-Audit-Toolkit 模拟数据。
只读查询 + 报告生成；不提供任何修改系统配置的能力（安全边界见 docs/security_design.md）。
V1.3：统一异常处理 + 工具调用审计日志 + 请求 ID 追踪。
"""

import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.config import TOOL_API_TOKEN, PROMETHEUS_URL
from backend.schemas import (
    AccountAuditData,
    AlertAnalysisData,
    LinuxLogData,
    LinuxLogRequest,
    MonitoringData,
    PrivilegedAuditData,
    SecurityEventData,
)
from backend.services.audit_log import log_call, read_recent
from backend.services.report_service import REPORTS_DIR, generate_report
from backend.tools.account_audit import audit_accounts
from backend.tools.alert_analysis import analyze_alerts
from backend.tools.linux_log_analyzer import analyze_linux_log
from backend.tools.monitoring import get_metrics
from backend.tools.privileged_audit import audit_privileged
from backend.tools.security_log import analyze_security_logs

app = FastAPI(
    title="IT Ops Copilot Tool API",
    description="企业 IT 智能运维助手——只读工具接口（供 Dify Agent 调用）",
    version="0.3.0",
)

# 报告静态访问：http://localhost:8000/reports/html/report_xxx.html
# 注意：静态目录无鉴权，仅限本地演示环境使用（见 docs/security_design.md）
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/reports", StaticFiles(directory=str(REPORTS_DIR)), name="reports")


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    """为每个请求生成请求 ID 并记录开始时间（用于审计与耗时统计）。"""
    request.state.request_id = uuid.uuid4().hex[:12]
    request.state.start_time = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    # 实时数据接口禁止缓存：防止中间代理（如 SSRF 代理 Squid）返回过期数据，
    # 导致"服务已停止但 Agent 仍拿到旧数据"的误判
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"
    return response


class ReportRequest(BaseModel):
    """POST /api/report/generate 请求体。"""

    inactive_days: int = Field(default=90, ge=1, le=3650, description="长期未登录阈值（天）")


def envelope(tool_name: str, data, message: str = "查询成功", request_id: str = "") -> dict:
    """统一响应格式（说明书 6.1）。"""
    return {
        "success": True,
        "tool_name": tool_name,
        "data": data,
        "message": message,
        "request_id": request_id,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def _count_items(data: Any) -> int | None:
    """估算返回数据条数：优先取主列表字段，否则取键数。"""
    if isinstance(data, dict):
        for key in ("inactive_accounts", "accounts", "events", "source_analysis", "suspicious_sources"):
            if key in data and isinstance(data[key], list):
                return len(data[key])
        return len(data)
    if isinstance(data, list):
        return len(data)
    return None


def run_tool(
    request: Request,
    tool_name: str,
    params: dict,
    model_cls: type[BaseModel] | None,
    fn: Callable[..., dict],
    *args: Any,
    **kwargs: Any,
) -> dict:
    """统一的工具执行入口：计时、审计日志、异常处理、统一响应。

    工具执行失败时记录错误并返回结构化 500（Agent 不应把工具失败解释为无风险）。
    """
    request_id = getattr(request.state, "request_id", uuid.uuid4().hex[:12])
    start = time.perf_counter()
    try:
        raw = fn(*args, **kwargs)
        data = model_cls(**raw).model_dump() if model_cls else raw
        duration_ms = round((time.perf_counter() - start) * 1000, 1)
        log_call(tool_name, request_id, "success", duration_ms,
                 result_count=_count_items(data), params=params)
        return envelope(tool_name, data, request_id=request_id)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 — 统一转为结构化错误
        duration_ms = round((time.perf_counter() - start) * 1000, 1)
        log_call(tool_name, request_id, "error", duration_ms,
                 error=type(exc).__name__, params=params)
        raise HTTPException(
            status_code=500,
            detail=f"{tool_name} 执行失败：{type(exc).__name__}（请求ID {request_id}）",
        ) from exc


def require_token(x_api_token: str = Header(default="", alias="X-API-Token")) -> None:
    """简单令牌鉴权：调用方需携带与 .env 中 TOOL_API_TOKEN 一致的请求头。"""
    if not TOOL_API_TOKEN:
        raise HTTPException(status_code=503, detail="服务端未配置 TOOL_API_TOKEN，拒绝服务")
    if x_api_token != TOOL_API_TOKEN:
        raise HTTPException(status_code=401, detail="X-API-Token 缺失或不正确")


@app.get("/health")
def health():
    """健康检查（无需鉴权，供 Dify 连通性测试）。"""
    return {"status": "ok", "service": "it-ops-copilot-tool-api", "version": "0.3.0"}


@app.get("/api/audit/accounts", dependencies=[Depends(require_token)], response_model=dict)
def api_audit_accounts(
    request: Request,
    status: str = Query("all", pattern="^(all|enabled|disabled)$", description="账号状态过滤"),
    inactive_days: int = Query(90, ge=1, le=3650, description="长期未登录阈值（天）"),
    limit: int = Query(50, ge=1, le=200, description="返回列表上限"),
):
    """账号审计：统计总量/启用/禁用，筛选长期未登录账号。"""
    return run_tool(
        request, "account_audit",
        {"status": status, "inactive_days": inactive_days, "limit": limit},
        AccountAuditData, audit_accounts,
        status=status, inactive_days=inactive_days, limit=limit,
    )


@app.get("/api/audit/privileged", dependencies=[Depends(require_token)], response_model=dict)
def api_audit_privileged(
    request: Request,
    severity: str = Query("all", pattern="^(all|High|Medium|Low)$", description="风险等级过滤"),
    limit: int = Query(50, ge=1, le=200, description="返回列表上限"),
):
    """高权限账号风险查询。"""
    return run_tool(
        request, "privileged_account_audit",
        {"severity": severity, "limit": limit},
        PrivilegedAuditData, audit_privileged,
        severity=severity, limit=limit,
    )


@app.get("/api/audit/security-logs", dependencies=[Depends(require_token)], response_model=dict)
def api_audit_security_logs(
    request: Request,
    event_id: str = Query(
        "all", pattern="^(all|4624|4625|4720|4722|4725|4726)$", description="事件 ID 过滤"
    ),
    target_user: str = Query("", max_length=64, description="按目标账号过滤"),
    limit: int = Query(100, ge=1, le=500, description="返回事件明细上限"),
    window_minutes: int = Query(5, ge=1, le=1440, description="滑动时间窗口（分钟）"),
    failure_threshold: int = Query(5, ge=1, le=100, description="窗口内失败次数阈值"),
):
    """Windows 安全日志分析（时间窗口检测：短时连续失败才标记可疑）。"""
    return run_tool(
        request, "security_log_audit",
        {"event_id": event_id, "target_user": target_user, "limit": limit,
         "window_minutes": window_minutes, "failure_threshold": failure_threshold},
        SecurityEventData, analyze_security_logs,
        event_id=event_id, target_user=target_user, limit=limit,
        window_minutes=window_minutes, failure_threshold=failure_threshold,
    )


@app.post("/api/analyze/linux-log", dependencies=[Depends(require_token)], response_model=dict)
def api_analyze_linux_log(request: Request, req: LinuxLogRequest):
    """Linux 认证日志分析；content 为空时分析内置示例日志。

    时间窗口检测：短时间窗口内连续失败达到阈值标记可疑；
    仅失败之后出现的成功登录判定为暴力破解成功（risk=high）。
    """
    return run_tool(
        request, "linux_log_analyze",
        {"log_year": req.log_year, "window_minutes": req.window_minutes,
         "failure_threshold": req.failure_threshold, "content_provided": req.content is not None},
        LinuxLogData, analyze_linux_log,
        req.content, log_year=req.log_year,
        window_minutes=req.window_minutes, failure_threshold=req.failure_threshold,
    )


@app.post("/api/report/generate", dependencies=[Depends(require_token)], response_model=dict)
def api_generate_report(request: Request, req: ReportRequest):
    """生成综合运维巡检报告（聚合账号/高权限/安全日志/Linux 日志）。

    报告落盘到 reports/ 目录；响应中的 files.html 为相对路径，
    完整访问地址 = http://localhost:8000 + files.html。
    """
    return run_tool(
        request, "report_generator",
        {"inactive_days": req.inactive_days},
        None, generate_report, inactive_days=req.inactive_days,
    )


@app.get("/api/audit/logs", dependencies=[Depends(require_token)], response_model=dict)
def api_audit_logs(
    request: Request,
    limit: int = Query(20, ge=1, le=100, description="返回最近调用记录条数"),
):
    """查看最近的工具调用审计记录（用于追溯与排障）。"""
    return run_tool(
        request, "audit_log_query",
        {"limit": limit},
        None, read_recent, limit=limit,
    )


@app.get("/api/monitoring/metrics", dependencies=[Depends(require_token)], response_model=dict)
def api_monitoring_metrics(
    request: Request,
    metrics: str = Query("all", max_length=120, description="指标: cpu/memory/disk/load/network/up 或 all"),
    hours: int = Query(0, ge=0, le=72, description="历史范围（小时），0=仅当前值"),
):
    """查询主机实时监控指标（Prometheus + Node Exporter）。

    metrics=all 返回 CPU/内存/磁盘/负载/网络/在线状态；
    hours>0 时附带历史时间序列（每 10 分钟一个点）。
    """
    return run_tool(
        request, "monitoring_tool",
        {"metrics": metrics, "hours": hours},
        MonitoringData, get_metrics, metrics=metrics, hours=hours,
        prometheus_url=PROMETHEUS_URL,
    )


@app.get("/api/monitoring/alerts", dependencies=[Depends(require_token)], response_model=dict)
def api_monitoring_alerts(request: Request):
    """告警分析：读取模拟告警记录，关联实时指标，给出当前状态与建议 SOP。

    告警记录为模拟数据（data/sample_alerts.json，非真实告警）；
    live_metric 为 Prometheus 实时查询结果；suggested_sop 供 Agent 检索知识库。
    """
    return run_tool(
        request, "alert_analysis_tool",
        {},
        AlertAnalysisData, analyze_alerts, prometheus_url=PROMETHEUS_URL,
    )
