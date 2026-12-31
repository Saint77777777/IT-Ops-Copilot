# 更新日志

本项目的所有重要变更记录。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

## [2.0.0] - 2026-12-31

V2.0：AIOps 能力扩展——监控栈 + 监控查询 + 告警分析。

### 新增

- **监控栈**（`monitoring/`）：Prometheus v3.1 + Node Exporter + Grafana 11（docker compose，
  含数据源/看板自动装配）。Node Exporter 采集本机 WSL 指标（CPU/内存/磁盘/负载/网络/在线状态），
  Grafana 提供「IT Ops - 主机监控」看板（默认 admin/admin）；
- **monitoring_tool**（GET /api/monitoring/metrics?metrics=&hours=）：
  查询实时指标（CPU/内存/磁盘/负载/网络/在线），hours>0 附带历史序列（10 分钟粒度）；
- **alert_analysis_tool**（GET /api/monitoring/alerts）：
  读取模拟告警记录（data/sample_alerts.json，Alertmanager 格式，非真实告警），
  逐条关联 Prometheus 实时指标并判断状态（仍高于阈值/已恢复），
  给出建议排查的 SOP 文档与关键词；
- **知识库新增** linux/cpu_load.md（CPU 负载过高排查，19 篇）；
- **Agent 提示词升级**：监控指标/告警分析流程（先说明模拟数据 → 报告对比 → 检索 SOP → 综合结论）。

### 修改

- `dify/it-ops-tools-openapi.json`：新增 2 个监控接口，已同步 Dify（共 8 个工具）；
- Agent 应用：8 工具挂载，建议问题加入监控与告警场景。

### 测试

- 自动化测试 **54 项**全部通过（V1.3 的 47 + 新增 7 项监控/告警测试，mock Prometheus）；
- Agent 端到端：「帮我分析服务器磁盘告警」→ 调用 alert_analysis_tool + monitoring_tool +
  知识库检索，输出告警-实时对比表格与结论（标注模拟数据）。

### 安全

- 监控查询全部只读；告警记录为模拟数据并明确标注；
- Grafana 默认凭证仅限本机演示（生产必须修改）。

## [1.3.0] - 2026-12-30

V1.1—V1.3 一次性完成：核心逻辑修复 + 工程化 + Agent 可靠性升级。

### V1.1 核心逻辑修复

- **Windows 安全日志时间窗口检测**（`backend/tools/security_log.py` 重写）：
  滑动窗口（默认 5 分钟/5 次）替代累计计数；风险四级
  （high=失败后成功 > medium=窗口命中 > low=累计≥3 > none）；
  新增 analysis_params / unparsed / source_analysis / suspicious_sources 字段；
- **Linux 日志时间排序**（`backend/tools/linux_log_analyzer.py` 重写）：
  按时间排序后判定失败后成功（此前无时序）；支持 syslog（无年份 + 跨年回退）
  与 ISO 格式；IPv6；不可解析行/无效时间行分类统计；
- **RAG 优化**：知识库 10 → 18 篇（补齐 8 个主题 SOP，旧文档导出到仓库）；
  标题与关键词优化；20 题测试集 Top1 命中 20/20，无答案拒绝 3/3
  （详见 docs/rag-test-record-v11.md）；
- **报告增强**：文件名含 UUID 防覆盖、保留策略（最近 50 份）、
  报告编号/数据时间范围入报告、空数据提示、异常处理。

### V1.2 工程化

- GitHub Actions 测试工作流（.github/workflows/tests.yml）；
- Dockerfile + .dockerignore（镜像已构建验证：health/鉴权/数据全部正常）；
- 项目文档 6 件：architecture / installation / user_guide / api_reference /
  security_design / test_plan；
- README 按标准 16 节结构重构，附 3 张项目截图（playwright 自动截图）。

### V1.3 Agent 可靠性

- **统一异常处理**：工具失败 → 结构化 500 + 请求 ID（Agent 明确提示
  "工具失败不代表无风险"）；
- **工具调用审计日志**（backend/services/audit_log.py）：时间/请求 ID/工具/
  状态/耗时/错误/数据条数；参数仅记键名；新增 GET /api/audit/logs 查询接口；
- **Agent 提示词升级**：多轮故障排查方法、工具失败处理原则、
  数据来源标注、无答案拒绝机制；
- **修复关键缺陷**：SSRF 代理（Squid）缓存 GET 响应导致"服务停摆但 Agent
  仍返回旧数据"——API 响应加 Cache-Control: no-store，清空代理缓存后
  端到端验证失败场景正确处理。

### 测试

- 自动化测试 47 项全部通过（V1.0 的 18 + 新增 29）；
- 真实服务冒烟 7/7；Agent 端到端 6 场景全部通过。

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
