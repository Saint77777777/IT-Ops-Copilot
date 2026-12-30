# IT Ops Copilot — 企业 IT 智能运维助手

> 基于 Agent 的企业 IT 智能运维助手 · Dify + FastAPI + RAG · 个人作品集项目
>
> ![version](https://img.shields.io/badge/version-1.0.0-blue) ![python](https://img.shields.io/badge/python-3.11%2B-green) ![license](https://img.shields.io/badge/license-MIT-lightgrey) ![tests](https://img.shields.io/badge/tests-18%20passed-success)

## 一、项目简介

IT Ops Copilot 是一个面向企业 IT 运维场景的智能助手（AI Agent 应用）：

- 用自然语言查询账号、权限与审计风险（只读）；
- 检索 IT 运维知识库（RAG），给出有出处的排查步骤；
- 分析 Windows 安全事件 / Linux 认证日志，识别登录失败等异常；
- 一键生成结构化运维报告（HTML / JSON）。

技术路线：**Dify（Agent 编排 + RAG + Web UI）+ Python FastAPI（只读工具层）**，
低代码与实用 Python 混合开发。第一版只做只读查询与模拟数据，不接触企业生产环境。

## 二、当前进度：V1.0 已发布 ✅

- [x] 第 0 步：可行性分析与开发规划 → [docs/01-feasibility-and-week1-plan.md](docs/01-feasibility-and-week1-plan.md)
- [x] 第 0 步：开发环境自检脚本 → [scripts/check_env.py](scripts/check_env.py)
- [x] 第 1 周：环境 + Dify 部署 + 模型配置 + Agent 应用 + 知识库 RAG（命中测试 8/10）→ [docs/week1-report.md](docs/week1-report.md) · [docs/rag-test-record.md](docs/rag-test-record.md)
- [x] 第 2 周：FastAPI 只读工具层（4 个工具 + Token 鉴权，15 项测试通过）→ [docs/week2-report.md](docs/week2-report.md)
- [x] 第 3 周：Agent 工具调用联调（双问题端到端验证）→ [docs/week3-report.md](docs/week3-report.md)
- [x] 第 4 周：报告生成 + V1.0 Release → [docs/week4-report.md](docs/week4-report.md) · [CHANGELOG.md](CHANGELOG.md)

### 演示（本机部署后可用）

| 演示问题 | Agent 行为 |
|---|---|
| 哪些账号长期未登录？ | 调用账号审计工具，汇总未登录清单与风险 |
| 高权限账号有什么风险？ | 调用高权限审计，输出风险详情与复核建议 |
| 最近登录失败多吗？有没有可疑来源？ | 调用安全日志分析，识别暴力破解模式 |
| Ubuntu SSH 连不上怎么办？ | 检索知识库，引用文档给出排查步骤 |
| 生成综合运维巡检报告 | 调用报告工具，返回可点击的 HTML 报告链接 |

> 待补：演示截图 / GIF（`screenshots/` 目录已预留，需浏览器人工操作录制）。

## 三、本机 Dify 环境

| 项 | 值 |
|---|---|
| 版本 | Dify 1.21.1（Docker Compose 自托管，WSL2 Ubuntu-24.04） |
| 访问地址 | http://localhost （Windows 浏览器直接访问） |
| 安装位置 | WSL `~/tools/dify/docker` |
| 管理员账号 | 见本地文件 `C:\Users\xuhua\.it-ops-copilot\dify-admin.txt`（不在仓库中） |
| 常用命令 | `wsl` 进入后 `cd ~/tools/dify/docker && docker compose ps` |
| 对话模型 | DeepSeek `deepseek-flash`（Key 在 Dify 后台） |
| Embedding | `bge-m3`（Ollama 本地部署，172.17.0.1:11434；数据不出本机） |

> WSL 虚拟机在无活跃会话时会空闲关机（容器随之停止）。已通过启动项
> `wsl-keepalive.vbs`（启动文件夹）保持一个常驻会话；删除该文件即可取消。

## 四、架构

```text
用户
 └─> Dify Agent（意图识别 / 任务规划 / RAG 检索）
       │
       ├──> 知识库（IT SOP 文档，向量检索）
       └─> FastAPI 工具层（只读白名单）
             ├─ /api/audit/accounts        账号审计
             ├─ /api/audit/privileged      高权限账号风险
             ├─ /api/audit/security-logs   Windows 安全事件
             ├─ /api/analyze/linux-log     Linux 认证日志分析
             └─ /api/report/generate       报告生成
                   │
                   └─> IT-Audit-Toolkit 模拟数据（CSV / 日志）
```

## 五、快速开始（第 0 步）

```bash
git clone https://github.com/Saint77777777/IT-Ops-Copilot.git
cd IT-Ops-Copilot

# 环境自检：纯标准库，无需安装任何依赖（Windows / WSL2 两侧均可运行）
python scripts/check_env.py
python scripts/check_env.py --json   # JSON 输出，便于存档
```

环境准备与第 1 周任务详见 [docs/01-feasibility-and-week1-plan.md](docs/01-feasibility-and-week1-plan.md)。

## 六、目录结构

```text
IT-Ops-Copilot/
├── backend/          # FastAPI 工具层（第 2 周实现）
│   ├── tools/        #   审计 / 日志分析工具
│   ├── services/     #   业务服务
│   └── tests/        #   单元测试
├── data/             # 模拟审计数据（复用 IT-Audit-Toolkit 输出）
├── knowledge_base/   # RAG 知识文档（windows / linux / network / it_service / ai_platform）
├── reports/          # 生成的运维报告（html / json / csv）
├── docs/             # 项目文档与测试记录
├── scripts/          # 辅助脚本（环境自检等）
├── dify/             # Dify 工作流导出（DSL）
└── screenshots/      # 演示截图
```

## 七、安全声明

- 本项目为**个人学习与作品集项目**，所有测试使用模拟数据、个人虚拟机或明确授权的测试环境，**不涉及企业生产环境**；
- 工具层**只读**：不提供删除 / 禁用账号、修改 AD 组、修改 sudoers、执行任意 Shell 等能力；
- API Key 只保存在本地 `.env`（已 gitignore）或 Dify 后台，不写入代码与文档；
- 上传的日志仅作为数据分析，不作为指令执行（Prompt Injection 防护见设计文档）。

## 八、相关项目

- [IT-Audit-Toolkit](https://github.com/Saint77777777/IT-Audit-Toolkit) — 本项目复用的账号 / 权限审计模拟数据与审计口径来源。

## License

[MIT](LICENSE)
