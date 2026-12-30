# API 接口参考

Base URL：`http://localhost:8000`（本机）/ `http://172.17.0.1:8000`（Dify 容器视角）

## 鉴权

除 `/health` 与 `/reports/*`（静态报告）外，所有接口要求请求头：

```text
X-API-Token: <与 .env 中 TOOL_API_TOKEN 一致>
```

## 统一响应格式

```json
{
  "success": true,
  "tool_name": "account_audit",
  "data": { "...": "..." },
  "message": "查询成功",
  "request_id": "a1b2c3d4e5f6",
  "timestamp": "2026-12-30T08:00:00+00:00"
}
```

失败时：HTTP 4xx/5xx + `{"detail": "..."}`（FastAPI 标准错误结构）。

## 接口清单

### GET /health

健康检查（无鉴权）。响应：`{"status": "ok", "service": "...", "version": "0.3.0"}`

### GET /api/audit/accounts

账号审计：统计总量/启用/禁用，筛选长期未登录账号（含从未登录）。

| 参数 | 类型 | 默认 | 说明 |
|---|---|---|---|
| status | string | all | all / enabled / disabled |
| inactive_days | int | 90 | 未登录阈值（1–3650） |
| limit | int | 50 | 返回列表上限（1–200） |

响应 data 字段：`total_accounts`、`enabled_accounts`、`disabled_accounts`、
`inactive_threshold_days`、`inactive_count`、`inactive_accounts[]`
（account/display_name/enabled/department/owner/last_logon/days_inactive/never_logged_on）。

### GET /api/audit/privileged

高权限账号风险查询（复用 IT-Audit-Toolkit 风险分析结论）。

| 参数 | 类型 | 默认 | 说明 |
|---|---|---|---|
| severity | string | all | all / High / Medium / Low |
| limit | int | 50 | 返回上限 |

响应 data：`total_privileged_risks`、`high_severity_count`、`accounts[]`
（含 privileged_groups/risk_type/risk_detail/severity/review_suggestion）。

### GET /api/audit/security-logs

Windows 安全日志分析：**滑动时间窗口**检测暴力破解。

| 参数 | 类型 | 默认 | 说明 |
|---|---|---|---|
| event_id | string | all | all / 4624 / 4625 / 4720 / 4722 / 4725 / 4726 |
| target_user | string | "" | 按目标账号精确过滤 |
| limit | int | 100 | 事件明细上限（1–500） |
| window_minutes | int | 5 | 滑动窗口长度（分钟） |
| failure_threshold | int | 5 | 窗口内失败次数阈值 |

响应 data：`total_events`、`event_summary`、`failed_logins_by_user`、
`failed_logins_by_ip`、`analysis_params`、`unparsed`、
`source_analysis[]`（逐 IP：failure_count/peak_window_failures/first_failure/
last_failure/suspicious/risk_level/success_after_failure/users_targeted）、
`suspicious_sources[]`（仅可疑项）、`events[]`。

风险分级：`high`=失败后成功登录；`medium`=窗口命中；`low`=累计失败≥3 未命中窗口；`none`。

### POST /api/analyze/linux-log

Linux 认证日志分析（SSH 成功/失败、sudo、可疑来源）。支持 syslog 与 ISO 时间格式。

请求体（全部可选）：

```json
{
  "content": "auth.log 文本；留空则分析内置示例",
  "log_year": 2026,
  "window_minutes": 5,
  "failure_threshold": 5
}
```

响应 data：`ssh_success_total`、`ssh_failed_total`、`sudo_total`、
`failed_by_user`、`failed_by_ip`、`success_by_user`、`analysis_params`、
`unparsed`（unparseable_lines/invalid_time_lines）、`source_analysis[]`、
`suspicious_sources[]`、`sudo_commands[]`、`events[]`。

### POST /api/report/generate

生成综合运维巡检报告（HTML + JSON 落盘，文件名含 UUID 防覆盖，保留最近 50 份）。

请求体：`{"inactive_days": 90}`（可选）。

响应 data：`report_id`、`generated_at`、`summary{...}`、
`files.html` / `files.json`（相对路径；完整地址 = http://localhost:8000 + 路径）。

### GET /api/audit/logs

查看最近的工具调用审计记录（时间/工具/状态/耗时/错误/数据条数；参数仅记键名）。

| 参数 | 类型 | 默认 | 说明 |
|---|---|---|---|
| limit | int | 20 | 返回条数（1–100） |

## 错误码

| HTTP | 场景 |
|---|---|
| 401 | X-API-Token 缺失或不正确 |
| 422 | 参数校验失败（Pydantic） |
| 500 | 工具执行失败（响应含请求 ID，可查审计日志） |
| 503 | 服务端未配置 TOOL_API_TOKEN |

## Swagger

服务运行时访问 `http://localhost:8000/docs`（交互式文档与在线测试）。
