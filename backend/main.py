"""IT Ops Copilot — FastAPI 只读工具层入口。

架构：Dify Agent → HTTP（X-API-Token 鉴权）→ 本模块 → CSV 适配层 → IT-Audit-Toolkit 模拟数据。
第一版只提供只读查询；不提供任何修改系统配置的能力（安全边界见 docs/01 规划文档）。
"""

from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.config import TOOL_API_TOKEN, BASE_DIR
from backend.schemas import (
    AccountAuditData,
    LinuxLogData,
    LinuxLogRequest,
    PrivilegedAuditData,
    SecurityEventData,
)
from backend.services.report_service import REPORTS_DIR, generate_report
from backend.tools.account_audit import audit_accounts
from backend.tools.linux_log_analyzer import analyze_linux_log
from backend.tools.privileged_audit import audit_privileged
from backend.tools.security_log import analyze_security_logs

app = FastAPI(
    title="IT Ops Copilot Tool API",
    description="企业 IT 智能运维助手——只读工具接口（供 Dify Agent 调用）",
    version="0.2.0",
)

# 报告静态访问：http://localhost:8000/reports/html/report_xxx.html
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/reports", StaticFiles(directory=str(REPORTS_DIR)), name="reports")


class ReportRequest(BaseModel):
    """POST /api/report/generate 请求体。"""

    inactive_days: int = Field(default=90, ge=1, le=3650, description="长期未登录阈值（天）")


def envelope(tool_name: str, data, message: str = "查询成功") -> dict:
    """统一响应格式（说明书 6.1）。"""
    return {
        "success": True,
        "tool_name": tool_name,
        "data": data,
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def require_token(x_api_token: str = Header(default="", alias="X-API-Token")) -> None:
    """简单令牌鉴权：调用方需携带与 .env 中 TOOL_API_TOKEN 一致的请求头。"""
    if not TOOL_API_TOKEN:
        raise HTTPException(status_code=503, detail="服务端未配置 TOOL_API_TOKEN，拒绝服务")
    if x_api_token != TOOL_API_TOKEN:
        raise HTTPException(status_code=401, detail="X-API-Token 缺失或不正确")


@app.get("/health")
def health():
    """健康检查（无需鉴权，供 Dify 连通性测试）。"""
    return {"status": "ok", "service": "it-ops-copilot-tool-api", "version": "0.2.0"}


@app.get("/api/audit/accounts", dependencies=[Depends(require_token)], response_model=dict)
def api_audit_accounts(
    status: str = Query("all", pattern="^(all|enabled|disabled)$", description="账号状态过滤"),
    inactive_days: int = Query(90, ge=1, le=3650, description="长期未登录阈值（天）"),
    limit: int = Query(50, ge=1, le=200, description="返回列表上限"),
):
    """账号审计：统计总量/启用/禁用，筛选长期未登录账号。"""
    data = audit_accounts(status=status, inactive_days=inactive_days, limit=limit)
    return envelope("account_audit", AccountAuditData(**data).model_dump())


@app.get("/api/audit/privileged", dependencies=[Depends(require_token)], response_model=dict)
def api_audit_privileged(
    severity: str = Query("all", pattern="^(all|High|Medium|Low)$", description="风险等级过滤"),
    limit: int = Query(50, ge=1, le=200, description="返回列表上限"),
):
    """高权限账号风险查询。"""
    data = audit_privileged(severity=severity, limit=limit)
    return envelope("privileged_account_audit", PrivilegedAuditData(**data).model_dump())


@app.get("/api/audit/security-logs", dependencies=[Depends(require_token)], response_model=dict)
def api_audit_security_logs(
    event_id: str = Query(
        "all", pattern="^(all|4624|4625|4720|4722|4725|4726)$", description="事件 ID 过滤"
    ),
    target_user: str = Query("", max_length=64, description="按目标账号过滤"),
    limit: int = Query(100, ge=1, le=500, description="返回事件明细上限"),
    window_minutes: int = Query(5, ge=1, le=1440, description="滑动时间窗口（分钟）"),
    failure_threshold: int = Query(5, ge=1, le=100, description="窗口内失败次数阈值"),
):
    """Windows 安全日志分析（时间窗口检测：短时连续失败才标记可疑）。"""
    data = analyze_security_logs(
        event_id=event_id,
        target_user=target_user,
        limit=limit,
        window_minutes=window_minutes,
        failure_threshold=failure_threshold,
    )
    return envelope("security_log_audit", SecurityEventData(**data).model_dump())


@app.post("/api/analyze/linux-log", dependencies=[Depends(require_token)], response_model=dict)
def api_analyze_linux_log(req: LinuxLogRequest):
    """Linux 认证日志分析；content 为空时分析内置示例日志。

    时间窗口检测：短时间窗口内连续失败达到阈值标记可疑；
    仅失败之后出现的成功登录判定为暴力破解成功（risk=high）。
    """
    data = analyze_linux_log(
        req.content,
        log_year=req.log_year,
        window_minutes=req.window_minutes,
        failure_threshold=req.failure_threshold,
    )
    return envelope("linux_log_analyze", LinuxLogData(**data).model_dump())


@app.post("/api/report/generate", dependencies=[Depends(require_token)], response_model=dict)
def api_generate_report(req: ReportRequest):
    """生成综合运维巡检报告（聚合账号/高权限/安全日志/Linux 日志）。

    报告落盘到 reports/ 目录；响应中的 files.html 为相对路径，
    完整访问地址 = http://localhost:8000 + files.html。
    """
    data = generate_report(inactive_days=req.inactive_days)
    return envelope("report_generator", data)
