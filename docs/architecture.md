# 系统架构

## 一、架构图

```mermaid
flowchart LR
    U[用户/运维人员] -->|自然语言| W[Dify Web UI]
    W --> A[Dify Agent<br/>deepseek-flash + FunctionCall]
    A -->|意图识别/任务规划| A
    A -->|RAG 检索| KB[(知识库<br/>19 篇 IT SOP<br/>bge-m3 向量)]
    A -->|HTTP + X-API-Token| F[FastAPI 工具层<br/>8 个只读接口]
    F -->|CSV 适配层| D[(IT-Audit-Toolkit<br/>模拟数据 CSV/日志)]
    F -->|PromQL 查询| P[(Prometheus<br/>+ Node Exporter)]
    F -->|报告落盘| R[reports/ HTML/JSON]
    O[Ollama bge-m3<br/>172.17.0.1:11434] -.->|Embedding| KB
    G[Grafana 看板] -.->|数据源| P
    NE[Node Exporter] -.->|采集| H[WSL 主机指标]
```

## 二、组件说明

| 组件 | 技术选型 | 职责 |
|---|---|---|
| Agent 编排 | Dify 1.21（自托管 Docker） | 意图识别、工具选择、多轮对话、知识库检索编排 |
| 对话模型 | DeepSeek `deepseek-flash`（API） | 理解用户问题、生成回答、选择工具 |
| Embedding | Ollama `bge-m3`（本地） | 知识库向量化，数据不出本机 |
| 工具层 | FastAPI + Pydantic v2 | 只读查询接口、参数校验、鉴权、审计日志、报告生成 |
| 数据层 | 标准库 csv（无 pandas） | 读取 IT-Audit-Toolkit 模拟数据 |
| 常驻服务 | systemd（`itops-api`） | FastAPI 开机自启、崩溃自动重启 |

## 三、请求链路（示例：账号审计）

```text
1. 用户: "哪些账号 90 天没登录？"
2. Dify Agent: 识别为账号审计意图 → 选择 audit_accounts 工具
3. Agent → GET http://172.17.0.1:8000/api/audit/accounts?inactive_days=90
   （请求头 X-API-Token，经 SSRF 代理容器转发）
4. FastAPI: Token 鉴权 → Pydantic 参数校验 → CSV 适配层读取模拟数据
   → 时间窗口/风险分析 → 审计日志记录 → 统一 JSON 响应
5. Agent: 汇总关键数字与风险点 → 自然语言回答（标注数据来源）
```

## 四、设计决策

| 决策 | 理由 |
|---|---|
| Dify 而非 LangChain 自研 | 低代码编排、自带 RAG/工具/WebUI，运维岗位更易维护 |
| FastAPI 工具层而非 Dify 内置代码节点 | 工具可独立测试、独立部署、可被其他系统复用 |
| 只读白名单 | AI 应用运维的安全底线：Agent 不碰写操作 |
| CSV 适配层（无数据库） | 第一版聚焦演示与验证，数据源后续可替换为真实 API |
| 标准库 csv 而非 pandas | 依赖最小化，降低部署复杂度 |

## 五、网络拓扑（WSL2 本机）

```text
Windows 浏览器 → localhost:80 (Dify nginx)
Dify 容器网络 (172.20.x.x) → 172.17.0.1:8000 (FastAPI, WSL 宿主)
Dify 容器网络 → 172.17.0.1:11434 (Ollama)
FastAPI → 本地文件 (data/, reports/, logs/)
```

> 详细部署步骤见 [installation.md](installation.md)。
