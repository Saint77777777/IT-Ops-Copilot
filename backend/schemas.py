"""请求/响应参数模型（Pydantic v2）。"""

from pydantic import BaseModel, Field


class LinuxLogRequest(BaseModel):
    """POST /api/analyze/linux-log 请求体；content 为空时分析内置示例日志。"""

    content: str | None = Field(
        default=None,
        max_length=2_000_000,
        description="auth.log 文本内容；留空则分析内置示例日志",
    )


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


class SecurityEventData(BaseModel):
    total_events: int
    event_summary: dict[str, int]
    failed_logins_by_user: dict[str, int]
    failed_logins_by_ip: dict[str, int]
    suspicious_sources: list[dict]
    events: list[dict]


class LinuxLogData(BaseModel):
    ssh_success_total: int
    ssh_failed_total: int
    sudo_total: int
    failed_by_user: dict[str, int]
    failed_by_ip: dict[str, int]
    success_by_user: dict[str, int]
    sudo_commands: list[dict]
    suspicious_sources: list[dict]
    events: list[dict]
