#!/usr/bin/env bash
# IT Ops Copilot — 新电脑完整部署脚本
# 在全新的 WSL2 Ubuntu 24.04（或原生 Linux）上从零搭建整套系统：
#   Dify + Ollama(bge-m3) + FastAPI 工具层 + Agent 配置
#
# 用法（交互式，会逐项询问）:
#   bash scripts/setup_all.sh
#
# 或非交互式（环境变量）:
#   ADMIN_EMAIL=you@example.com ADMIN_PASSWORD='密码' \
#   DEEPSEEK_KEY=sk-xxx TOOL_TOKEN=$(openssl rand -hex 24) \
#   bash scripts/setup_all.sh
#
# 安全提示: 本脚本使用模拟数据，不涉及生产环境。

set -e
REPO="${REPO:-$HOME/projects/IT-Ops-Copilot}"
DIFY_DIR="${DIFY_DIR:-$HOME/tools/dify/docker}"
OLLAMA_URL="${OLLAMA_URL:-http://172.17.0.1:11434}"

step() { echo; echo "==== $1 ===="; }

# ---- 参数 ----
step "0/6 收集参数"
if [ -z "$ADMIN_EMAIL" ]; then read -p "Dify 管理员邮箱: " ADMIN_EMAIL; fi
if [ -z "$ADMIN_PASSWORD" ]; then read -sp "Dify 管理员密码: " ADMIN_PASSWORD; echo; fi
if [ -z "$DEEPSEEK_KEY" ]; then read -p "DeepSeek API Key (sk-...): " DEEPSEEK_KEY; fi
if [ -z "$TOOL_TOKEN" ]; then TOOL_TOKEN=$(openssl rand -hex 24); echo "工具 Token 已生成: $TOOL_TOKEN"; fi

# ---- 前置检查 ----
step "1/6 前置检查"
for cmd in docker git curl python3; do
  command -v $cmd >/dev/null || { echo "缺少 $cmd，请先安装"; exit 1; }
done
docker ps >/dev/null 2>&1 || { echo "docker 未运行或无权限"; exit 1; }
echo "前置检查通过"

# ---- Dify ----
step "2/6 安装 Dify"
if [ -d "$DIFY_DIR" ]; then
  echo "Dify 目录已存在，跳过克隆"
else
  mkdir -p "$(dirname "$DIFY_DIR")"
  git clone --depth 1 https://github.com/langgenius/dify.git "$(dirname "$DIFY_DIR")/dify"
fi
cd "$DIFY_DIR"
[ -f .env ] || cp .env.example .env
# 放行 docker0 网段：Dify 插件容器需经 SSRF 代理访问宿主机上的 FastAPI(8000)/Ollama(11434)
grep -q '^SSRF_PROXY_ALLOW_PRIVATE_IPS=' .env || echo 'SSRF_PROXY_ALLOW_PRIVATE_IPS=172.17.0.0/16' >> .env
docker compose up -d
echo "等待 Dify 启动（首次约 2-3 分钟）..."
for i in $(seq 1 40); do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://localhost/console/api/setup || true)
  [ "$code" = "200" ] && break
  sleep 8
done
echo "Dify 就绪 (HTTP $code)"

# ---- Ollama ----
step "3/6 安装 Ollama + bge-m3"
if ! command -v ollama >/dev/null; then
  curl -fsSL https://ollama.com/install.sh | sh
fi
systemctl is-active ollama >/dev/null 2>&1 || sudo systemctl start ollama
ollama list | grep -q bge-m3 || ollama pull bge-m3
echo "Ollama 就绪"

# ---- FastAPI 工具层 ----
step "4/6 部署 FastAPI 工具层"
if [ -d "$REPO" ]; then
  cd "$REPO" && git pull 2>&1 | tail -1
else
  mkdir -p "$(dirname "$REPO")"
  git clone https://github.com/Saint77777777/IT-Ops-Copilot.git "$REPO"
  cd "$REPO"
fi
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
if [ ! -f .env ]; then
  printf 'APP_HOST=0.0.0.0\nAPP_PORT=8000\nTOOL_API_TOKEN=%s\n' "$TOOL_TOKEN" > .env
fi
sudo tee /etc/systemd/system/itops-api.service >/dev/null <<EOF
[Unit]
Description=IT Ops Copilot Tool API (FastAPI)
After=network.target

[Service]
User=$(whoami)
WorkingDirectory=$REPO
EnvironmentFile=$REPO/.env
ExecStart=$REPO/.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now itops-api
sleep 3
curl -s http://localhost:8000/health && echo
.venv/bin/python -m pytest backend/tests/ -q 2>&1 | tail -1

# ---- Dify 配置 ----
step "5/6 初始化 Dify（模型/知识库/工具/Agent）"
python3 scripts/setup_dify.py \
  --base-url http://localhost \
  --admin-email "$ADMIN_EMAIL" \
  --admin-password "$ADMIN_PASSWORD" \
  --deepseek-key "$DEEPSEEK_KEY" \
  --ollama-url "$OLLAMA_URL" \
  --tool-token "$TOOL_TOKEN" 2>&1 | tail -20

# ---- 验证 ----
step "6/6 验证"
echo "服务: $(systemctl is-active itops-api)"
echo "Dify: $(curl -s -o /dev/null -w '%{http_code}' http://localhost/console/api/setup)"
echo
echo "==== 部署完成 ===="
echo "Dify 对话: http://localhost（登录后打开应用 IT Ops Copilot）"
echo "Swagger:   http://localhost:8000/docs"
echo "工具 Token: $TOOL_TOKEN（已写入 $REPO/.env，请妥善保管）"
