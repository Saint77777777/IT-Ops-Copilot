#!/usr/bin/env bash
# API 集成冒烟测试：启动 uvicorn → 逐接口验证 → 自动停止服务
# 用法: bash scripts/test_api.sh   （需先在项目根目录配置 .env 的 TOOL_API_TOKEN）
set -e
cd "$(dirname "$0")/.."
if [ ! -f .env ]; then
  echo "错误: 项目根目录缺少 .env（至少包含 TOOL_API_TOKEN=...）"
  exit 1
fi
TOKEN=$(grep -oP '(?<=^TOOL_API_TOKEN=).*' .env | tr -d '\r')
if [ -z "$TOKEN" ]; then
  echo "错误: .env 中 TOOL_API_TOKEN 为空"
  exit 1
fi

.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8010 > /tmp/uvicorn_smoke.log 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null || true' EXIT
sleep 4

pass=0
fail=0
check() {
  local name="$1" expected="$2" actual="$3"
  if echo "$actual" | grep -q "$expected"; then
    echo "PASS: $name"
    pass=$((pass+1))
  else
    echo "FAIL: $name"
    echo "  期望包含: $expected"
    echo "  实际: $(echo "$actual" | head -c 200)"
    fail=$((fail+1))
  fi
}

R=$(curl -s http://127.0.0.1:8010/health)
check "健康检查" '"status":"ok"' "$R"

CODE=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8010/api/audit/accounts)
check "无 Token 返回 401" "401" "$CODE"

R=$(curl -s -H "X-API-Token: $TOKEN" "http://127.0.0.1:8010/api/audit/accounts?inactive_days=90")
check "账号审计（90 天阈值）" '"total_accounts"' "$R"

R=$(curl -s -H "X-API-Token: $TOKEN" "http://127.0.0.1:8010/api/audit/privileged?severity=High")
check "高权限审计（High 过滤）" '"high_severity_count"' "$R"

R=$(curl -s -H "X-API-Token: $TOKEN" "http://127.0.0.1:8010/api/audit/security-logs?event_id=4625")
check "安全日志（4625 过滤）" '"event_summary"' "$R"

R=$(curl -s -X POST -H "X-API-Token: $TOKEN" -H 'Content-Type: application/json' -d '{}' \
  "http://127.0.0.1:8010/api/analyze/linux-log")
check "Linux 日志分析（内置示例）" '"ssh_failed_total"' "$R"

CODE=$(curl -s -o /dev/null -w '%{http_code}' -H "X-API-Token: $TOKEN" \
  "http://127.0.0.1:8010/api/audit/accounts?inactive_days=abc")
check "非法参数返回 422" "422" "$CODE"

echo "==== 冒烟结果: $pass 通过, $fail 失败 ===="
[ "$fail" -eq 0 ]
