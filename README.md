# IT Ops Copilot — 企业 IT 智能运维助手

> 基于 Agent 的企业 IT 智能运维助手 · Dify + FastAPI + RAG · 个人作品集项目
>
> ![version](https://img.shields.io/badge/version-2.0.0-blue) ![python](https://img.shields.io/badge/python-3.11%2B-green) ![license](https://img.shields.io/badge/license-MIT-lightgrey) ![tests](https://img.shields.io/badge/tests-54%20passed-success) ![rag](https://img.shields.io/badge/RAG-20%2F20%20PASS-success)

## 一、项目简介

IT Ops Copilot 是一个面向企业 IT 运维场景的智能助手（AI Agent 应用）：

- 用自然语言查询账号、权限与审计风险（只读）；
- 检索 IT 运维知识库（RAG），给出有出处的排查步骤，支持多轮故障排查；
- 分析 Windows 安全事件 / Linux 认证日志，基于**滑动时间窗口**识别暴力破解；
- 一键生成结构化运维巡检报告（HTML / JSON）。

技术路线：**Dify（Agent 编排 + RAG + Web UI）+ Python FastAPI（只读工具层）**。
所有数据为模拟数据，不接触企业生产环境——定位是「AI 应用运维」方向的工程化演示项目。

## 二、项目功能

| 功能 | 说明 |
|---|---|
| 账号审计 | 统计/筛选长期未登录账号（阈值可调），识别"从未登录"服务账号 |
| 高权限风险 | 高权限组中的风险账号（普通用户进特权组、管理员长期未登录等） |
| Windows 日志分析 | 4624/4625/4720 等事件统计 + 时间窗口暴力破解检测 + 失败后成功识别 |
| Linux 日志分析 | SSH 成功/失败、sudo 使用、可疑来源；支持 syslog/ISO 格式、IPv6、跨年 |
| 知识库 RAG | 19 篇 IT SOP（Windows/Linux/网络/ITSM/AI 平台），命中测试 20/20 |
| 运维报告 | 聚合四类审计数据，HTML 报告浏览器直接查看 |
| 调用审计 | 每次工具调用记录时间/耗时/状态，可追溯（参数不落盘） |
| **服务器监控** | Prometheus + Node Exporter + Grafana 采集本机指标（CPU/内存/磁盘/负载/网络） |
| **告警分析** | 模拟告警记录关联实时指标，自动检索对应 SOP 给出排查建议 |

## 三、演示

**演示视频**（99 秒，1080p，完整走一遍账号审计 / 风险查询 / 多轮排障 / 报告生成 / CI）：

- [▶ 下载演示视频（高清原版 165MB）](https://github.com/Saint77777777/IT-Ops-Copilot/releases/download/v1.3.0/demo-video-full.mp4)
- [▶ 下载压缩版（4.8MB）](https://raw.githubusercontent.com/Saint77777777/IT-Ops-Copilot/main/screenshots/demo-video.mp4)

> GitHub 的 README 不支持内联播放仓库内视频，点击上方链接下载后播放；
> 也可在仓库 `screenshots/demo-video.mp4` 文件页在线观看。

**Agent 对话审计**（自然语言 → 调用工具 → 数据汇总）：

![Agent 对话审计](screenshots/dify-chat.png)

**综合巡检报告**（工具生成，浏览器直接查看）：

![巡检报告](screenshots/report-html.png)

**Swagger 接口文档**：

![Swagger](screenshots/swagger-ui.png)

**Grafana 监控看板**（V2.0）：

![Grafana 总览](screenshots/grafana/dashboard-full.png)

CPU / 内存 / 磁盘面板：

<p>
<img src="screenshots/grafana/panel-cpu.png" width="32%">
<img src="screenshots/grafana/panel-memory.png" width="32%">
<img src="screenshots/grafana/panel-disk.png" width="32%">
</p>

更多：[网络流量](screenshots/grafana/panel-network.png) · [主机在线状态](screenshots/grafana/panel-status.png)
· 看板地址：http://localhost:3000/d/itops-node/（admin/admin）

| 演示问题 | Agent 行为 |
|---|---|
| 哪些账号长期未登录？ | 调用账号审计工具，汇总未登录清单与风险 |
| 高权限账号有什么风险？ | 调用高权限审计，输出风险详情与复核建议 |
| 最近登录失败多吗？有没有可疑来源？ | 调用安全日志分析，识别暴力破解模式 |
| Ubuntu SSH 连不上怎么办？ | 检索知识库给出排查步骤，支持多轮缩小范围 |
| 生成综合运维巡检报告 | 调用报告工具，返回可点击的 HTML 报告链接 |

## 四、系统架构

```mermaid
flowchart LR
    U[用户/运维人员] -->|自然语言| W[Dify Web UI]
    W --> A[Dify Agent<br/>deepseek-flash + FunctionCall]
    A -->|RAG 检索| KB[(知识库<br/>19 篇 IT SOP<br/>bge-m3 向量)]
    A -->|HTTP + X-API-Token| F[FastAPI 工具层<br/>8 个只读接口]
    F -->|CSV 适配层| D[(IT-Audit-Toolkit<br/>模拟数据)]
    F -->|PromQL 查询| P[(Prometheus<br/>+ Node Exporter)]
    F -->|报告落盘| R[reports/ HTML/JSON]
    O[Ollama bge-m3] -.->|Embedding| KB
    G[Grafana 看板] -.->|数据源| P
```

详见 [docs/architecture.md](docs/architecture.md)。

## 五、技术栈

| 层 | 技术 |
|---|---|
| Agent 编排 | Dify 1.21（自托管 Docker Compose） |
| 对话模型 | DeepSeek `deepseek-flash` |
| Embedding | Ollama `bge-m3`（本地，数据不出机） |
| 工具层 | Python 3.12 + FastAPI + Pydantic v2 + Jinja2 |
| 数据层 | 标准库 csv（无 pandas，最小依赖） |
| 测试 | pytest（47 项）+ TestClient + 冒烟脚本 |
| 部署 | WSL2 systemd / Docker（Dockerfile 已附） |

## 六、Agent 工具说明

| 工具 | 接口 | 作用 |
|---|---|---|
| audit_accounts | GET /api/audit/accounts | 账号统计与长期未登录筛选 |
| audit_privileged | GET /api/audit/privileged | 高权限账号风险清单 |
| audit_security_logs | GET /api/audit/security-logs | Windows 事件统计 + 时间窗口检测 |
| analyze_linux_log | POST /api/analyze/linux-log | Linux 认证日志分析 |
| generate_report | POST /api/report/generate | 综合巡检报告生成 |
| audit_log_query | GET /api/audit/logs | 工具调用记录追溯 |
| monitoring_tool | GET /api/monitoring/metrics | 主机实时监控指标（CPU/内存/磁盘/负载/网络） |
| alert_analysis_tool | GET /api/monitoring/alerts | 模拟告警 + 实时指标关联 + 建议 SOP |

统一响应格式、X-API-Token 鉴权、Pydantic 参数校验、失败时结构化错误
（Agent 被要求如实报告失败，不得解释为"无风险"）。
接口明细见 [docs/api_reference.md](docs/api_reference.md)。

## 七、RAG 知识库说明

19 篇 SOP 按五类组织（`knowledge_base/`）：

- **windows/**：打印机、账号登录失败、服务启动、DNS
- **linux/**：SSH 连接、sudo 权限、磁盘空间、systemd、journalctl
- **network/**：VPN、DHCP、网络不通
- **it_service/**：设备申请、密码重置、离职回收、设备归还
- **ai_platform/**：API 错误码（401/429）、超时与配额

检索质量：Top1 命中 20/20，无答案场景正确拒绝 3/3
（详见 [docs/rag-test-record-v11.md](docs/rag-test-record-v11.md)）。

## 八、环境要求

- Windows 11 + WSL2 Ubuntu 24.04（或原生 Linux）
- Python 3.11+（本地开发）/ Docker 24+（容器部署）
- Dify 1.21+ 自托管、Ollama（RAG 需要）

## 九、部署方法

```bash
git clone https://github.com/Saint77777777/IT-Ops-Copilot.git
cd IT-Ops-Copilot
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env   # 设置 TOOL_API_TOKEN=$(openssl rand -hex 24)
.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Docker 部署、systemd 常驻、接入 Dify 的完整步骤见
[docs/installation.md](docs/installation.md)。

## 十、使用方法

对话示例、多轮排障、报告查看等见 [docs/user_guide.md](docs/user_guide.md)。

## 十一、API 接口

完整接口文档见 [docs/api_reference.md](docs/api_reference.md)，
或服务运行时打开 Swagger：`http://localhost:8000/docs`。

## 十二、自动化测试

```bash
.venv/bin/python -m pytest backend/tests/ -q    # 47 passed
bash scripts/test_api.sh                         # 7/7 冒烟
python3 scripts/run_rag_tests.py                 # RAG 20 题跑分
```

GitHub Actions 在每次 push/PR 时自动运行单元测试
（`.github/workflows/tests.yml`）。

测试策略与覆盖范围见 [docs/test_plan.md](docs/test_plan.md)。

## 十三、安全设计

- 工具层**只读白名单**：无任何删除/禁用/修改能力
- X-API-Token 鉴权 + Pydantic 参数校验（非法参数 422）
- API 响应禁用缓存（`Cache-Control: no-store`，防中间代理返回过期数据）
- 审计日志参数只记键名，敏感值不落盘
- 全部模拟数据，不涉及生产环境

安全边界与已知限制详见 [docs/security_design.md](docs/security_design.md)。

## 十四、项目限制（诚实声明）

1. 单 Token 鉴权、报告静态目录无鉴权——本地 Demo 可接受，多用户环境需加固
   （见 security_design.md「已知限制」）；
2. 全部为模拟数据——分析结果不能作为真实处置依据；
3. AI 生成内容存在幻觉可能——关键操作必须人工复核。

## 十五、更新记录

见 [CHANGELOG.md](CHANGELOG.md)。

- V1.0（2026-12-30）：基础功能集成（Dify + 4 工具 + RAG + 报告）
- V1.1（2026-12-30）：核心逻辑修复（时间窗口检测、时间排序、RAG 优化、报告增强）
- V1.3（2026-12-30）：Agent 可靠性（失败处理、审计日志、多轮排障、无答案机制）
- V2.0（2026-12-31）：AIOps（Prometheus/Grafana 监控、监控查询、告警分析）

## 十六、相关项目

- [IT-Audit-Toolkit](https://github.com/Saint77777777/IT-Audit-Toolkit) —
  本项目复用的账号/权限审计模拟数据与审计口径来源。

## License

[MIT](LICENSE)
