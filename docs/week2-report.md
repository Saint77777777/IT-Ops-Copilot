# 第 2 周执行报告 — FastAPI 只读工具层

| 项 | 内容 |
|---|---|
| 日期 | 2026-12-30 |
| 阶段 | 第 2 周（提前完成） |
| 结论 | 4 个只读工具 + Token 鉴权 + 统一响应全部完成，15 项自动化测试通过 |

## 一、完成项

1. **模拟数据**：复用 IT-Audit-Toolkit 的 9 个 CSV（`data/`），
   新增 `data/sample_linux_auth.log`（含暴力破解成功 + 读取 /etc/shadow 的事件剧情）；
2. **4 个只读工具**（`backend/tools/`，只消费 CSV，不复制审计脚本）：
   - `account_audit`：账号统计 + 长期未登录筛选（支持阈值/状态/上限参数）；
   - `privileged_account_audit`：高权限风险查询（复用其风险结论字段）；
   - `security_log_audit`：Windows 事件统计 + 4625 失败来源聚合 + 可疑 IP 识别；
   - `linux_log_analyze`：auth.log 解析（SSH 成功/失败/sudo/可疑来源）；
3. **FastAPI 服务**（`backend/main.py`）：统一响应格式（说明书 6.1）、
   X-API-Token 鉴权（.env 配置）、Pydantic 参数校验（非法参数 422）；
4. **测试**：`backend/tests/` 15 项（工具层 8 + API 集成 7）全部通过；
   `scripts/test_api.sh` 真实服务冒烟 7/7 通过。

## 二、接口清单（Swagger: /docs）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | /health | 健康检查（无鉴权，Dify 连通性测试用） |
| GET | /api/audit/accounts?status=&inactive_days=&limit= | 账号审计 |
| GET | /api/audit/privileged?severity=&limit= | 高权限账号风险 |
| GET | /api/audit/security-logs?event_id=&target_user=&limit= | Windows 安全日志 |
| POST | /api/analyze/linux-log {"content": ...} | Linux 认证日志分析（空则用示例） |

鉴权：除 /health 外全部要求请求头 `X-API-Token` 与 `.env` 中 `TOOL_API_TOKEN` 一致。

## 三、实测响应示例（节选）

`GET /api/audit/accounts?inactive_days=90` →

```json
{
  "success": true, "tool_name": "account_audit",
  "data": {
    "total_accounts": 8, "enabled_accounts": 7, "disabled_accounts": 1,
    "inactive_threshold_days": 90, "inactive_count": 7,
    "inactive_accounts": [
      {"account": "wangwu", "enabled": false, "days_inactive": 304, ...},
      {"account": "admin01", "enabled": true, "days_inactive": 212, ...}
    ]
  }
}
```

`GET /api/audit/privileged?severity=High` → 2 个 High 风险：
财务账号 lisi 在 Administrators 组；域管理员 admin01 208 天未登录。

## 四、问题与解决

| # | 问题 | 解决 |
|---|---|---|
| 1 | 阈值测试预期写错（"从未登录"账号不受阈值影响） | 修正测试断言，行为符合设计 |

## 五、运行方式

```bash
cd ~/projects/IT-Ops-Copilot
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env   # 填入随机 TOOL_API_TOKEN
.venv/bin/python -m pytest backend/tests/ -q      # 单元 + 集成测试
bash scripts/test_api.sh                           # 真实服务冒烟
.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

> 第 3 周 Dify 容器调用本服务时，base_url 使用 `http://172.17.0.1:8000`
> （docker 网桥直达 WSL 宿主，与 Ollama 同一通路）。

## 六、下一步（第 3 周）

- Dify 创建 4 个自定义工具（OpenAPI Schema 对接 /api/*）；
- 配置 TOOL_API_TOKEN 到 Dify 工具鉴权；
- 端到端测试：自然语言 → Agent 选工具 → 返回审计数据。
