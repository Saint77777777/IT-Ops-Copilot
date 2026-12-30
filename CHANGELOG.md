# 更新日志

本项目的所有重要变更记录。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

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
