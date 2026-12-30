# IT Ops Copilot V1.0 — 可行性分析与开发环境规划

| 项 | 内容 |
|---|---|
| 文档版本 | v1.0 |
| 编写日期 | 2026-12-30 |
| 对应阶段 | 第 0 步：开发前规划（本文件是 V1.0 的第一份交付物） |
| 环境实测 | Windows 11 + WSL2 Ubuntu-24.04；WSL 内 Python 3.12.3 / git 2.43.0；WSL → GitHub 连通（HTTP 200）；主机 16 GB 内存，磁盘充足 |

---

## 1. 总体结论（TL;DR）

1. **方向可行，选型正确。** Dify（Agent 编排 + RAG + UI）+ FastAPI（只读工具层）+ Python 是当前实现"能落地的 AI 运维助手"成本最低的组合，没有引入 LangChain、自建向量数据库等额外复杂度，符合"低代码 + 实用 Python"的定位。
2. **按说明书全量范围（5 模块、25 篇知识文档、36 项测试、演示视频）在 4 周 × 1.5–2.5 h/天（42–70 h）内完不成。** 估算全量需要 75–114 h，超预算约 1.7–2 倍。
3. **裁剪后可行。** MVP 保留一条主线：自然语言 → 4 个只读审计工具 → HTML/JSON 报告；知识文档 25→10 篇；测试 36→18 项；其余进入 V1.1 / V2.0。
4. **最大风险不在代码，在环境。** Docker Desktop + Dify 自托管是最容易卡住的环节（本机实测：WSL 内 docker 命令存在，但普通用户访问守护进程被拒，第 2 天需先处理权限）。为部署设 3 小时止损线，超时切换 Dify Cloud 方案。
5. **第 1 周不写功能代码。** 本周唯一代码交付是环境自检脚本 `scripts/check_env.py`（已在 WSL Python 3.12 下运行验证）；功能代码按计划第 2 周开始。

---

## 2. 工作量评估：为什么"全量"做不完

| 任务块 | 全量估算 | MVP 估算 | 说明 |
|---|---|---|---|
| Dify 部署与配置 | 4–8 h | 4–8 h | Docker Desktop + WSL2 踩坑，最大不确定项 |
| 模型 API 接入 | 1–2 h | 1–2 h | DeepSeek 注册 / 充值 / 配置 |
| 知识文档撰写 | 25 篇 ≈ 18–25 h | 10 篇 ≈ 7–10 h | 每篇按统一模板 40–60 min |
| RAG 导入与调优 | 6–8 h | 4–6 h | 分段参数 + 10 个测试问题 |
| Python 工具层 | 6 工具 14–18 h | 4 工具 10–14 h | 含数据适配、异常处理 |
| FastAPI 封装 | 8 端点 6–8 h | 6 端点 4–6 h | Pydantic 校验 + 统一响应 |
| Dify 工具接入与联调 | 6–8 h | 5–8 h | OpenAPI Schema、鉴权、容器互通 |
| 提示词与意图测试 | 6–8 h | 4–6 h | 意图分类 + 多工具链 |
| 报告生成 | 6–8 h | 4–6 h | HTML 模板 + JSON |
| 测试执行与记录 | 36 项 10–14 h | 18 项 5–7 h | 每项记录输入 / 预期 / 实际 |
| 文档 / 截图 / 发布 | 8–10 h | 3–5 h | README、截图、Release |
| **合计** | **75–114 h** | **50–78 h** | 预算 42–70 h |

**结论：** 全量范围超出预算 1.7–2 倍，直接照做必然烂尾；MVP 上限贴近预算天花板，因此把 §3.2"应该做"清单作为第一裁剪对象，每周末按实际进度砍。

---

## 3. V1.0 范围裁剪

### 3.1 必须做（MVP，不做完不算 V1.0）

| 模块 | 说明书原范围 | MVP 裁剪后 |
|---|---|---|
| 知识库 | 5 分类 25 篇 | 1 个知识库 10 篇：Linux 3、Windows 3、ITSM 2、AI 平台 2 |
| 账号审计 | account_audit | 保留（status / inactive_days / limit 三个参数） |
| 高权限审计 | privileged_account_audit | 保留（复用账号与风险数据，成本低、演示价值高） |
| Windows 日志 | security_log_audit（6 类事件） | 保留（4624 / 4625 / 4720 / 4722 / 4725 / 4726） |
| Linux 日志 | linux_log_analyze | 保留（上传 auth.log 分析） |
| 报告 | HTML / JSON / CSV | HTML + JSON（CSV 顺延到 V1.1） |
| 测试 | 36 项 | 18 项（覆盖知识库 / 审计 / 日志 / 诊断 / 报告 / 安全六类，含 4 项安全用例） |
| 文档 | 全套 6 份 | README + 本规划 + API 说明 + 测试记录 |

### 3.2 应该做（有时间就加，按优先级排序）

1. `asset_reconciliation`（资产交叉核对）—— 与账号审计同源数据，约 +4–6 h；
2. CSV 报告输出 —— 约 +1–2 h；
3. 知识库补到 15–25 篇 —— 每篇 40–60 min；
4. 演示 GIF（替代演示视频）。

### 3.3 明确延后（V1.1 / V2.0）

- PDF 报告；
- SQLite 审计任务库（V1.0 用 JSONL 追加写记录工具调用，见 §4）；
- 本项目自身的 Dockerfile / Docker Compose；
- 用户权限管理、人工审批流；
- MCP Server、多 Agent、n8n、Zabbix、定时巡检（维持说明书 V2.0 规划不变）。

---

## 4. 技术栈确认：保留什么，砍掉什么

**保留（每项都有不可替代的理由）：**

| 技术 | 用途 | 为什么必要 |
|---|---|---|
| Python 3.11+ | 工具层 | 生态与运维脚本基础 |
| FastAPI | 工具 API | 自动生成 OpenAPI 文档，Dify 对接友好 |
| Pydantic v2 | 参数校验 | 安全边界（说明书第六、九章要求） |
| Dify（自托管） | Agent + RAG + Web UI | 省掉自研编排、向量库、前端三大块 |
| uvicorn | ASGI 服务器 | FastAPI 标准配套 |
| Jinja2 | HTML 报告模板 | 唯一的模板依赖，标准库没有好用的模板 |
| csv / json / sqlite3（标准库） | 数据交换 | 审计数据是几百行 CSV，不需要 pandas |

**明确不引入（防过度设计）：**

| 技术 | 理由 |
|---|---|
| LangChain / LlamaIndex | Dify 已覆盖编排与 RAG；双层抽象让调试成本翻倍；面试中"配置过 Dify"不如"用简单方案调通过"有说服力 |
| pandas | 数据量小，标准库 csv 足够；省 100+ MB 依赖和版本兼容坑 |
| 自建向量库（Milvus / Chroma） | Dify 内置向量检索 |
| Redis / Celery（应用层） | V1.0 无异步任务需求（Dify 自带的不算） |
| Vue / React 前端 | Dify WebApp 就是现成 UI |
| SQLite（V1.0） | 工具调用记录用 JSONL 追加写（约 5 行代码）；需要多维查询时 V1.1 再上 SQLite |

---

## 5. Windows + WSL2 环境规划

### 5.1 职责划分（结合本机实测）

| 层 | 位置 | 实测状态（2026-12-30） |
|---|---|---|
| Docker Desktop（跑 Dify） | Windows 宿主 + WSL2 后端 | 待安装/确认（见 5.3） |
| Python / FastAPI 开发 | WSL2 Ubuntu-24.04 | ✅ Python 3.12.3、git 2.43.0 已就绪 |
| Git 仓库 | 先在 Windows 工作区开发，日常使用克隆到 WSL `~/projects/` | ✅ GitHub 连通（HTTP 200） |
| 知识文档编写 | 任意侧 | Markdown，建议 VS Code + WSL 扩展 |

### 5.2 资源与端口

- **内存：** 本机 16 GB，可自托管 Dify（运行约需 6–8 GB）。建议 `%UserProfile%\.wslconfig`：

  ```ini
  [wsl2]
  memory=8GB
  processors=4
  swap=4GB
  ```

- **磁盘：** Dify 镜像 + 数据卷约 15–20 GB；本机 C 盘剩余 829 GB，无压力。
- **端口：** Dify `80`（冲突改 `8080`，在 `dify/docker/.env` 的 `EXPOSE_NGINX_PORT`）；FastAPI `8000`；Dify 内部端口（postgres / redis / weaviate）不对外暴露。
- **网络通路（第 3 周关键点）：**
  - Windows ↔ WSL2：`localhost` 默认双向转发；
  - **Dify 容器 → 宿主 FastAPI：用 `http://host.docker.internal:8000`**（Docker Desktop 自动提供该域名），FastAPI 必须监听 `0.0.0.0`。

### 5.3 已知问题与本机处理方式（实测发现）

1. **WSL 内 `docker version` 报 `permission denied ... unix:///var/run/docker.sock`。**
   处理（第 2 天第一件事）：`sudo usermod -aG docker $USER` 后重开 WSL；若仍不通，在 Docker Desktop → Settings → Resources → WSL Integration 勾选 Ubuntu-24.04。
2. **Windows 侧没有可用的 Python / git**（python 仅为商店占位符）。
   处理：开发统一放 WSL 侧，Windows 只作宿主；不单独装 Windows Python，避免两侧环境漂移。
3. **WSL 发行版处于 Stopped 状态**：首次使用会自动启动，无需处理。

### 5.4 环境自检

仓库自带 `scripts/check_env.py`（纯标准库），建议每阶段开始前跑一次：

```bash
python scripts/check_env.py        # 人类可读报告
python scripts/check_env.py --json # JSON 输出，可存档到 docs/
```

检查项：Python 版本、操作系统、WSL 状态、内存、磁盘、第三方依赖、git/docker 命令、GitHub/PyPI 连通性。

---

## 6. Dify 部署方案与模型 API 选择

### 6.1 部署方案对比

| 方案 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| **自托管（Docker Compose）** | 数据不出本机；Dify 容器可直连 `host.docker.internal:8000` 调本地工具；截图/演示可信 | 有部署踩坑成本；需 8 GB+ 内存 | **首选**（本机 16 GB 满足） |
| Dify Cloud SaaS | 零部署，1 小时上手 | 本地 FastAPI 需内网穿透（cloudflared/ngrok）才能被回调；免费额度有限；数据出网 | 备选（Docker 失败时） |

自托管步骤（第 2 天执行）：

```bash
# WSL2 内，Docker Desktop 已安装并启用 WSL Integration
git clone https://github.com/langgenius/dify.git --depth 1
cd dify/docker
cp .env.example .env
# 按需修改 EXPOSE_NGINX_PORT（80 被占用则改 8080）
docker compose up -d
docker compose ps   # 全部 healthy 后浏览器访问 http://localhost
```

> **止损线：** 3 小时内未完成部署（镜像拉取失败、端口冲突、依赖报错等），立即切换 Dify Cloud + cloudflared，不在环境上死磕。

### 6.2 模型 API 选择原则

按顺序权衡：**① Tool Calling 稳定性 → ② 中文理解 → ③ 价格 → ④ 网络可达性 → ⑤ 上下文长度**。

- 首选 **DeepSeek `deepseek-chat`**：中文好、支持 function calling、价格低、国内网络直连。
- 备选：任何 OpenAI 兼容 API（Dify 侧只改供应商配置，代码零改动）。
- 管理要求：API Key 只存在于 Dify 后台和本地 `.env`（已 gitignore）；设月度消费上限；仓库、README、截图出现 Key 一律视为事故。

---

## 7. MVP 定义

**一句话用户故事：**
运维人员在 Dify 对话框用中文提问（"查一下 90 天没登录的高权限账号""最近登录失败多不多""生成审计报告"），Agent 自动选择并调用后端只读工具，用模拟数据返回分析结果，并生成可下载的 HTML 审计报告；运维知识问题由 RAG 引用文档回答。

**MVP 演示脚本（验收 = 下面 5 分钟能走通）：**

| # | 演示问题 | 期望调用 | 期望结果 |
|---|---|---|---|
| 1 | 哪些账号超过 90 天未登录？ | account_audit | 清单 + 数量 + 复核建议 |
| 2 | 高权限账号有什么风险？ | privileged_account_audit | 高风险列表 + 风险依据 |
| 3 | 最近 Windows 登录失败多吗？ | security_log_audit | 4625 统计 + 可疑账号 / 来源 |
| 4 | 生成一份综合审计报告 | report_generator | 可下载 HTML 报告 |
| 5 | Ubuntu SSH 连不上怎么办？ | RAG 检索 | 引用知识库文档的排查步骤 |

**MVP 明确不做：** 真实系统变更、资产核对、CSV/PDF 报告、用户体系、生产数据接入。

---

## 8. 第 1 周详细任务（约 13 h）

> 第 1 周目标：**环境就绪 + Dify 可用 + RAG 能答对 8/10**。不写功能代码。

### Day 1（约 2 h）：仓库克隆与环境基线

任务：WSL 内克隆本项目；设置 git 身份；运行自检脚本存档。

```bash
mkdir -p ~/projects && cd ~/projects
git clone https://github.com/Saint77777777/IT-Ops-Copilot.git
cd IT-Ops-Copilot
git config user.name "Saint77777777"
git config user.email "238263042+Saint77777777@users.noreply.github.com"
python3 scripts/check_env.py | tee docs/env-check-week1.txt
```

验收：`check_env.py` 无 FAIL；克隆与提交身份配置完成。

### Day 2（约 2 h）：Docker Desktop + Dify 部署

任务：按 §5.3 修复 docker 权限；安装 Docker Desktop 并启用 WSL 集成；配置镜像加速；按 §6.1 拉起 Dify；注册管理员账号。

验收：`docker compose ps` 全部 healthy；浏览器登录 Dify 成功。（超 3 h 未成 → 切 Dify Cloud。）

### Day 3（约 1.5 h）：模型接入与应用创建

任务：注册 DeepSeek 并小额充值；Dify → 设置 → 模型供应商 → DeepSeek 填 Key；创建 Agent 应用「IT Ops Copilot」；中文对话冒烟测试。

验收：对话正常回复（工具调用能力第 3 周配置）。

### Day 4（约 2 h）：知识文档 5 篇（Linux + ITSM）

按说明书第八章模板撰写：

- `knowledge_base/linux/ssh-connection-troubleshooting.md`
- `knowledge_base/linux/journalctl-log-analysis.md`
- `knowledge_base/linux/systemd-service-management.md`
- `knowledge_base/it_service/device-application-process.md`
- `knowledge_base/it_service/password-reset-process.md`

验收：5 篇八个二级标题齐全；示例命令均标注"仅示例，勿在生产执行"。

### Day 5（约 2 h）：知识文档 5 篇（Windows + AI 平台）

- `knowledge_base/windows/dns-troubleshooting.md`
- `knowledge_base/windows/printer-troubleshooting.md`
- `knowledge_base/windows/service-management.md`
- `knowledge_base/ai_platform/api-error-codes.md`
- `knowledge_base/ai_platform/timeout-and-quota.md`

验收：同 Day 4；累计 10 篇提交 git。

### Day 6（约 2 h）：知识库导入 + RAG 调试

任务：Dify 知识库导入 10 篇（通用分段，chunk ≈ 500 tokens、重叠 50、top_k = 3）；用 10 个测试问题验证（对应说明书 10.1），记录到 `docs/rag-test-record.md`。

验收：≥ 8/10 命中正确文档；未收录问题能明确回答"知识库未覆盖"。

### Day 7（约 1.5 h）：缓冲与周总结

任务：补欠账；写 `docs/week1-report.md`（完成项 / 遇到的问题 / 下周调整）；git push。

验收：GitHub 上有第 1 周记录；确认第 2 周计划。

---

## 9. 风险与对策

| 风险 | 概率 | 影响 | 对策 |
|---|---|---|---|
| Dify/Docker 部署卡住（镜像慢、端口冲突、docker 权限） | 高 | 高 | 镜像加速 + §5.3 处理；3 h 止损切 Dify Cloud |
| 机器内存不足 | 低（已测 16 GB） | 高 | 已排除；仍建议 `.wslconfig` 限 8 GB |
| Dify 容器连不到本地 FastAPI | 中 | 高 | 第 2 周末提前用 `/health` + `host.docker.internal` 打通 |
| 时间超支 | 高 | 中 | 每周末按 §3.2 顺序砍"应该做"项 |
| 模型 API 欠费 / 不稳定 | 中 | 中 | 余额告警；Dify 供应商可热切换 |
| 提示注入 / 数据越界 | 低 | 高 | 只读工具白名单 + Pydantic 校验 + 仅模拟数据 |
| 知识库答非所问 | 中 | 中 | 文档结构统一 + 调 chunk / top_k + 10 题回归 |

---

## 10. 与 IT-Audit-Toolkit 的复用边界（含实测字段）

**复用：** 其输出的模拟数据文件（`data/*.csv`，已确认 9 个）与审计口径（事件 ID、风险分级）。

**不复制：** 其审计脚本本体。IT Ops Copilot 工具层只做"读取数据文件 → Pydantic 模型 → JSON 接口"的适配。

实测字段（2026-12-30，供第 2 周写 adapter 用）：

| 文件 | 字段 | 对应 MVP 工具 |
|---|---|---|
| `sample_accounts.csv` | SamAccountName, DisplayName, Enabled, LastLogonDate, PasswordLastSet, WhenCreated, Department, EmployeeID, Description, Owner | account_audit |
| `sample_privileged_risk.csv` | SamAccountName, DisplayName, Enabled, Department, LastLogonDate, DaysSinceLastLogon, PrivilegedGroups, RiskType, RiskDetail, SeveritySuggestion, ReviewSuggestion | privileged_account_audit（风险结论字段可直接复用，Agent 层负责解释） |
| `sample_events.csv` | TimeCreated, EventID, MachineName, TargetUser, TargetDomain, SubjectUser, SubjectDomain, IpAddress, LogonType, Status, SubStatus | security_log_audit |
| `sample_assets.csv` / `sample_employees.csv` / `sample_groups.csv` / `sample_group_members.csv` / `sample_linux_privileged.csv` / `sample_reconciliation.csv` | （V1.1 资产核对时再适配） | asset_reconciliation（延后） |

缺口：现有数据没有原始 Linux `auth.log` 样本。第 2 周需按同样口径生成一份模拟 `data/sample_linux_auth.log`（含 SSH 成功 / 失败、sudo 记录），供 linux_log_analyze 使用。

---

## 11. 下一步

按 Day 1 开始执行。第 1 周结束时，你应该能在 Dify 里用中文问"Ubuntu SSH 连不上怎么办"，并得到引用知识库文档的回答——这是第 2 周接入工具层的基线。
