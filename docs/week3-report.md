# 第 3 周执行报告 — Agent 工具调用联调

| 项 | 内容 |
|---|---|
| 日期 | 2026-12-30 |
| 阶段 | 第 3 周（提前完成） |
| 结论 | 4 个工具全部接入 Dify 并挂载到 Agent，双问题端到端验证通过 |

## 一、完成项

1. **FastAPI 常驻服务**：注册为 WSL systemd 服务 `itops-api`
   （`/etc/systemd/system/itops-api.service`，开机自启、崩溃自动重启），
   Dify 容器经 `http://172.17.0.1:8000` 访问；
2. **Dify 自定义工具**：以 OpenAPI 3.0 Schema 方式创建
   （Schema 文件：[dify/it-ops-tools-openapi.json](../dify/it-ops-tools-openapi.json)），
   鉴权方式 `api_key_header`（请求头 `X-API-Token`），注册 4 个工具：
   `audit_accounts` / `audit_privileged` / `audit_security_logs` / `analyze_linux_log`；
3. **工具挂载到 Agent 应用**（agent_mode.tools，provider_type=api）；
4. **端到端验证（两问）**：
   - 「帮我查一下有哪些账号超过 90 天没有登录」→ 调用 `audit_accounts` →
     正确汇总：8 账号 / 7 未登录 / admin01（域管理员）212 天未登录为最高风险，
     并提示 3 个从未登录的服务账号需核实用途；
   - 「最近 Windows 登录失败的情况严重吗？有没有可疑来源？」→ 调用 `audit_security_logs` →
     识别出 203.0.113.5 对 zhangsan 的暴力破解模式（5 分钟内 5 次失败，0xC000006D）。

## 二、问题与解决

| # | 问题 | 根因 | 解决 |
|---|---|---|---|
| 1 | Agent 说"没有可用的审计工具" | 自定义工具按 **provider UUID** 解析（`ApiToolProvider.id`），配置里误用名称 | 查库取得 UUID `76a98477-4596-4f5a-82e2-48f5e59e5d61` 后挂载成功 |
| 2 | 工具调用被 SSRF 防护拦截 | Dify 插件代理默认禁止访问内网 IP（172.17.0.1） | `dify/docker/.env` 增加 `SSRF_PROXY_ALLOW_PRIVATE_IPS=172.17.0.0/16` 并重启 ssrf_proxy/plugin_daemon |
| 3 | 重启后短暂 502 | api 容器启动迁移需 1–2 分钟 | 等待就绪后重试（与第 1 周同一现象） |

## 三、架构现状（第 3 周末）

```text
用户 → Dify Agent（deepseek-flash + FunctionCall）
         ├── 知识库检索（bge-m3 本地 embedding）
         └── HTTP 工具调用（X-API-Token）
               └→ FastAPI（systemd 常驻, 172.17.0.1:8000）
                    └→ CSV 适配层 → IT-Audit-Toolkit 模拟数据
```

## 四、下一步（第 4 周）

- 运维报告生成工具（report_generator：HTML/JSON）；
- 补充测试与文档；
- V1.0 Release（打 tag、发 Release）。
