# 部署指南

三种部署方式按场景选择：**全新电脑一键部署**、本地开发、Docker 单容器、生产参考。

## 〇、全新电脑一键部署（推荐）

在一台全新的 WSL2 Ubuntu 24.04 上从零搭建整套系统（Dify + Ollama + FastAPI + Agent 配置）：

```bash
git clone https://github.com/Saint77777777/IT-Ops-Copilot.git
cd IT-Ops-Copilot
bash scripts/setup_all.sh
```

脚本会交互式询问：Dify 管理员邮箱/密码、DeepSeek API Key，
然后自动完成：Dify 安装启动 → Ollama + bge-m3 → FastAPI 工具层（systemd 常驻）
→ 知识库（18 篇文档）→ 自定义工具注册 → Agent 应用创建 → 端到端验证。

也可以只初始化 Dify 侧（Dify 与 FastAPI 已手动部署时）：

```bash
python3 scripts/setup_dify.py \
    --base-url http://localhost \
    --admin-email you@example.com --admin-password '你的密码' \
    --deepseek-key sk-xxx \
    --ollama-url http://172.17.0.1:11434 \
    --tool-token "$(grep -oP '(?<=^TOOL_API_TOKEN=).*' .env)"
```

> 脚本会打印知识库 ID 与应用 ID，对话地址为 `http://localhost/app/<应用ID>`。

## 一、环境要求

| 项 | 要求 |
|---|---|
| 操作系统 | Windows 11 + WSL2 Ubuntu 24.04（或原生 Linux） |
| Python | 3.11+（本地开发）；Docker 镜像内置 3.12 |
| Docker | 24+（用于 Dify 与工具层容器化部署） |
| Dify | 1.21+（自托管） |
| Ollama | 任意近期版本（仅 RAG 需要） |

## 二、本地开发部署（推荐先跑通）

```bash
# 1. 克隆
git clone https://github.com/Saint77777777/IT-Ops-Copilot.git
cd IT-Ops-Copilot

# 2. Python 虚拟环境
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 3. 配置环境变量
cp .env.example .env
# 编辑 .env，设置 TOOL_API_TOKEN=$(openssl rand -hex 24)

# 4. 运行测试（不需要 Dify/Ollama，使用仓库内模拟数据）
.venv/bin/python -m pytest backend/tests/ -q

# 5. 启动服务
.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
# 验证: curl http://localhost:8000/health
```

### systemd 常驻（生产推荐）

```bash
sudo tee /etc/systemd/system/itops-api.service <<'EOF'
[Unit]
Description=IT Ops Copilot Tool API (FastAPI)
After=network.target

[Service]
User=<你的用户名>
WorkingDirectory=/home/<你的用户名>/projects/IT-Ops-Copilot
EnvironmentFile=/home/<你的用户名>/projects/IT-Ops-Copilot/.env
ExecStart=/home/<你的用户名>/projects/IT-Ops-Copilot/.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now itops-api
systemctl is-active itops-api
```

## 三、Docker 部署

```bash
docker build -t itops-tool-api .
docker run -d --name itops-api \
  -p 8000:8000 \
  -e TOOL_API_TOKEN=$(openssl rand -hex 24) \
  --restart unless-stopped \
  itops-tool-api

# 验证
curl http://localhost:8000/health
```

> 说明：Docker 镜像只包含工具层（FastAPI + 模拟数据）。
> Dify 本体建议用官方 compose 部署（`docker compose up -d`），
> 两者通过 docker 网桥互通：容器内访问 `http://172.17.0.1:8000`。

## 四、接入 Dify（让 Agent 调用工具）

1. Dify 控制台 → 工具 → 自定义 → 导入 API 工具；
2. 上传 `dify/it-ops-tools-openapi.json`（OpenAPI 3.0 Schema）；
3. 鉴权方式选「API Key（Header）」，Header 名 `X-API-Token`，
   值填 `.env` 中的 `TOOL_API_TOKEN`；
4. 在 Agent 应用的编排页勾选全部工具；
5. 测试对话：「哪些账号长期未登录？」

详细排障记录见 [week3-report.md](week3-report.md)。

## 五、监控栈部署（V2.0）

Prometheus + Node Exporter + Grafana（采集本机 WSL 指标，供监控/告警工具使用）：

```bash
cd monitoring
docker compose up -d
```

- Prometheus: http://localhost:9090（采集 node-exporter，数据保留 3 天）
- Node Exporter: http://localhost:9100/metrics（pid=host 挂载宿主 /proc /sys）
- Grafana: http://localhost:3000（admin/admin，自动装配 Prometheus 数据源与「IT Ops - 主机监控」看板）

验证：`curl http://localhost:9090/api/v1/targets` 中 node-exporter 应为 up。

## 六、知识库部署

1. Dify 控制台 → 知识库 → 创建（嵌入模型选 Ollama bge-m3）；
2. 上传 `knowledge_base/` 下全部分类文档；
3. 检索测试：`python3 scripts/run_rag_tests.py`（需在 Dify 控制台登录态下运行）。

## 七、生产部署注意事项（参考）

以下为个人 Demo 与生产环境的差异，生产部署时必须逐项评估：

| 项 | 本地 Demo | 生产要求 |
|---|---|---|
| 报告访问 | /reports 静态目录无鉴权 | 增加鉴权或独立文件服务 |
| API 鉴权 | 单一静态 Token | OAuth/JWT + 密钥轮换 |
| 数据 | 模拟 CSV | 只读账号对接真实 AD/API（最小权限） |
| 网络 | 0.0.0.0（WSL 本机） | 内网隔离 + 反向代理 + TLS |
| 审计 | 本地 JSONL 日志 | 集中日志 + 告警 |
| Dify SSRF 白名单 | 172.17.0.0/16 | 按实际网段最小化配置 |

## 八、验证清单

- [ ] `curl http://localhost:8000/health` 返回 ok
- [ ] `pytest backend/tests/ -q` 全部通过
- [ ] 无 Token 访问 /api/* 返回 401
- [ ] Dify 对话「哪些账号长期未登录？」返回审计数据
- [ ] 「生成综合运维巡检报告」返回可点击的报告链接
