"""请求/响应参数模型（Pydantic v2）。"""

from pydantic import BaseModel, Field


class LinuxLogRequest(BaseModel):
    """POST /api/analyze/linux-log 请求体；content 为空时分析内置示例日志。"""

    content: str | None = Field(
        default=None,
        max_length=2_000_000,
        description="auth.log 文本内容；留空则分析内置示例日志",
    )
    log_year: int | None = Field(
        default=None,
        ge=2000,
        le=2100,
        description="syslog 时间参考年份（日志无年份时使用；默认当前年份，跨年自动回退）",
    )
    window_minutes: int = Field(default=5, ge=1, le=1440, description="滑动时间窗口（分钟）")
    failure_threshold: int = Field(default=5, ge=1, le=100, description="窗口内失败次数阈值")


class AccountItem(BaseModel):
    account: str
    display_name: str
    enabled: bool
    department: str
    owner: str | None = None
    last_logon: str | None = None
    days_inactive: int | None = None
    never_logged_on: bool = False


class AccountAuditData(BaseModel):
    total_accounts: int
    enabled_accounts: int
    disabled_accounts: int
    inactive_threshold_days: int
    inactive_count: int
    inactive_accounts: list[AccountItem]


class PrivilegedItem(BaseModel):
    account: str
    display_name: str
    enabled: bool
    department: str
    last_logon: str | None = None
    days_since_last_logon: int | None = None
    privileged_groups: list[str] = Field(default_factory=list)
    risk_type: str
    risk_detail: str
    severity: str
    review_suggestion: str


class PrivilegedAuditData(BaseModel):
    total_privileged_risks: int
    high_severity_count: int
    accounts: list[PrivilegedItem]


class SourceAnalysisItem(BaseModel):
    """单来源 IP 的登录失败时间窗口分析结果。"""

    ip: str
    failure_count: int
    window_minutes: int
    peak_window_failures: int
    first_failure: str | None = None
    last_failure: str | None = None
    suspicious: bool
    risk_level: str
    success_after_failure: bool
    users_targeted: list[str] = Field(default_factory=list)


class SecurityEventData(BaseModel):
    total_events: int
    event_summary: dict[str, int]
    failed_logins_by_user: dict[str, int]
    failed_logins_by_ip: dict[str, int]
    analysis_params: dict[str, int]
    unparsed: dict[str, int]
    source_analysis: list[SourceAnalysisItem]
    suspicious_sources: list[SourceAnalysisItem]
    events: list[dict]


class MetricItem(BaseModel):
    label: str
    value: float | None = None
    unit: str = ""


class MonitoringData(BaseModel):
    data_source: str
    metrics: dict[str, MetricItem]
    history_hours: int = 0
    history: dict | None = None


class AlertLiveMetric(BaseModel):
    name: str | None = None
    value: float | None = None
    unit: str | None = None
    threshold: int | None = None
    status: str


class AlertSuggestedSop(BaseModel):
    doc: str | None = None
    keywords: str | None = None


class AlertItem(BaseModel):
    id: str
    starts_at: str | None = None
    ends_at: str | None = None
    status: str
    labels: dict
    summary: str
    description: str
    live_metric: AlertLiveMetric | None = None
    suggested_sop: AlertSuggestedSop | None = None
    data_note: str


class AlertAnalysisData(BaseModel):
    data_source: str
    summary: dict[str, int]
    alerts: list[AlertItem]


class LinuxSourceAnalysisItem(BaseModel):
    """单来源 IP 的 Linux 登录失败时间窗口分析结果。"""

    ip: str
    failed_attempts: int
    successful_attempts: int
    window_minutes: int
    peak_window_failures: int
    first_failure: str | None = None
    last_failure: str | None = None
    suspicious: bool
    risk_level: str
    success_after_failure: bool
    users_targeted: list[str] = Field(default_factory=list)


class LinuxLogData(BaseModel):
    ssh_success_total: int
    ssh_failed_total: int
    sudo_total: int
    failed_by_user: dict[str, int]
    failed_by_ip: dict[str, int]
    success_by_user: dict[str, int]
    analysis_params: dict[str, int]
    unparsed: dict[str, int]
    source_analysis: list[LinuxSourceAnalysisItem]
    suspicious_sources: list[LinuxSourceAnalysisItem]
    sudo_commands: list[dict]
    events: list[dict]
