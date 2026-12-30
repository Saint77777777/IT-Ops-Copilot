# 更新日志

本项目的所有重要变更记录。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

## [1.1.0] - 2026-12-30

V1.1 第一、二阶段：日志分析时间逻辑修复（Windows 时间窗口 + Linux 时间排序）。

### 修改

- `backend/tools/linux_log_analyzer.py` 重写（时间排序版）：
  - **时序判定**：按时间排序后，只有失败之后出现的成功登录才判定为
    success_after_failure（此前只看同 IP 是否出现过成功，无时序）；
  - 时间解析：支持 syslog（无年份，log_year 参数 + 跨年自动回退一年）与 ISO 格式；
  - IP 正则支持 IPv6（原 `[\d.]+` 不匹配 IPv6）；
  - 滑动时间窗口检测（与 Windows 一致，默认 5 分钟 / 5 次）；
  - unparseable_lines（非事件行）与 invalid_time_lines（事件行但时间无效）分类计数；
  - source_analysis 逐 IP 输出 failed_attempts / successful_attempts / peak_window_failures /
    first_failure / last_failure / risk_level / success_after_failure / users_targeted。
- `backend/tools/security_log.py`：风险分级语义与 Linux 统一
  （high=失败后成功 > medium=窗口命中 > low=累计≥3 > none）；
- `backend/main.py` / `backend/schemas.py`：linux-log 接口新增
  log_year / window_minutes / failure_threshold 参数与响应模型；
- `dify/it-ops-tools-openapi.json`：同步新参数与判定说明，已更新 Dify 工具。

### 修改（第一阶段，前次提交）

- `backend/tools/security_log.py`：滑动时间窗口检测替代累计计数判定，
  新增 analysis_params / unparsed / source_analysis / suspicious_sources 字段；
- `data/sample_events.csv`：爆破段时间加密到 3 分钟内，新增失败后成功事件。

### 新增

- `backend/tests/test_security_window.py`：12 项 Windows 时间窗口专项测试；
- `backend/tests/test_linux_time_order.py`：12 项 Linux 时间排序专项测试。

### 测试

- 41 项自动化测试全部通过（原 18 + 新增 23）；
- 7 项真实服务冒烟通过；Dify 端到端回归通过；
- 详见 docs/v11-test-record.md。

## [1.0.0] - 2026-12-30

V1.0 首个正式版本：完整的「Dify Agent + FastAPI 只读工具层 + RAG 知识库」演示项目。

### 新增

- **Dify Agent 应用**（agent-chat + FunctionCall）：
  - 深度集成 DeepSeek `deepseek-flash` 对话模型；
  - 知识库 RAG：10 篇运维 SOP 文档（Linux/Windows/ITSM/AI 平台），
    bge-m3 向量索引，命中测试 8/10；
  - 5 个自定义工具接入（X-API-Token 鉴权）。
- **FastAPI 只读工具层**（`backend/`）：
  - `GET /api/audit/accounts` 账号审计（状态/未登录阈值/上限过滤）；
  - `GET /api/audit/privileged` 高权限账号风险查询；
  - `GET /api/audit/security-logs` Windows 安全事件统计（4624/4625/4720/4722/4725/4726）；
  - `POST /api/analyze/linux-log` Linux 认证日志分析（SSH/sudo/可疑来源）；
  - `POST /api/report/generate` 综合巡检报告生成（HTML + JSON 落盘）；
  - `GET /health` 健康检查；统一响应格式；X-API-Token 鉴权；Pydantic 参数校验。
- **报告生成**：聚合 4 类审计数据，Jinja2 渲染 HTML 报告（含风险等级、
  处理建议、免责声明），支持静态访问与下载。
- **测试**：18 项自动化测试（工具层单元 + API 集成）+ 7 项真实服务冒烟 +
  双问题端到端验证。
- **基础设施**：WSL2 systemd 常驻服务（`itops-api`）、SSRF 白名单配置、
  OpenAPI Schema（`dify/it-ops-tools-openapi.json`）。

### 安全

- 全部工具为只读查询，不提供任何修改系统能力；
- API Token 走环境变量（.env，已 gitignore），不写入代码；
- 仅使用模拟数据，不涉及生产环境。

### 已知限制

- Embedding 使用本地 Ollama bge-m3（SiliconFlow 账户余额不足，切换脚本已保留）；
- 演示视频/截图待补（见 README）。

## [0.x] - 2026-12-30

### 新增

- 第 0 步：可行性分析与开发规划（docs/01）、环境自检脚本；
- 第 1 周：Dify 1.21.1 自托管、知识库 RAG（10 篇文档）；
- 第 2 周：FastAPI 工具层与测试；
- 第 3 周：工具接入 Dify，端到端验证。
