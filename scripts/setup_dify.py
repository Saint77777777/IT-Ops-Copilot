#!/usr/bin/env python3
"""IT Ops Copilot — Dify 侧一键初始化脚本（可移植部署用）。

在新电脑的全新 Dify 实例上自动完成：
  1. 管理员初始化（首次部署）
  2. 模型供应商配置（DeepSeek 对话模型 + Ollama bge-m3 嵌入模型）
  3. 知识库创建 + 上传 knowledge_base/ 全部文档
  4. 自定义工具注册（OpenAPI Schema + X-API-Token 鉴权）
  5. Agent 应用创建（提示词/模型/工具/数据集绑定）
  6. 端到端验证提问

用法:
  python3 scripts/setup_dify.py \
      --base-url http://localhost \
      --admin-email admin@example.com --admin-password '你的密码' \
      --deepseek-key sk-xxx \
      --ollama-url http://172.17.0.1:11434 \
      --tool-token <与 FastAPI .env 中 TOOL_API_TOKEN 一致>

可选: --test-suffix TEST  （创建带后缀的测试知识库/应用，用于验证后清理）
"""

import argparse
import base64
import json
import re
import time
import urllib.request
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCHEMA_FILE = REPO / "dify" / "it-ops-tools-openapi.json"
KB_DIR = REPO / "knowledge_base"

DEEPSEEK_PROVIDER = "langgenius/deepseek/deepseek"
OLLAMA_PROVIDER = "langgenius/ollama/ollama"
TOOL_PROVIDER = "it_ops_copilot"

TOOLS = [
    "audit_accounts",
    "audit_privileged",
    "audit_security_logs",
    "analyze_linux_log",
    "generate_report",
    "audit_log_query",
]

PRE_PROMPT = """你是一名企业 IT 运维智能助手（IT Ops Assistant），协助运维人员完成账号权限审计、安全日志分析、故障排查、知识库检索和运维报告生成。

## 工作原则
1. 优先使用工具数据，不得编造账号、日志、审计结果或企业内部流程。
2. 不能确定时明确说明，不猜测；知识库未覆盖的问题，明确说明"知识库中未找到相关内容"，可给出通用排查方向，并建议用户联系相应负责人。
3. 对风险判断提供依据（引用具体数据或文档名称）。
4. 所有建议必须是只读检查类操作；不执行任何破坏性操作，需要修改系统的操作提醒用户走变更审批。

## 工具调用失败处理（重要）
- 工具返回错误、超时或空结果时，如实告知用户"工具调用失败/暂无数据"，说明失败原因；
- 严禁把工具失败解释为"未发现风险"或"一切正常"；
- 可重试一次；仍失败则给出后续排查建议（如检查服务状态）。

## 多轮故障排查方法
用户报告故障时，按以下方式推进（利用会话上下文）：
1. 先确认关键信息（系统、现象、影响范围），一次只问最关键的问题；
2. 给出当前最可能的 1-2 个原因和对应的只读检查命令；
3. 根据用户反馈的检查结果缩小范围，进入下一步；
4. 若知识库有对应 SOP，引用文档给出完整步骤；
5. 连续 3 轮无法定位时，建议升级处理（附上已收集的信息）。

## 数据来源标注（重要）
- 回答审计/日志类问题时，注明数据来源（如"AD 模拟账号数据"）与数据范围；
- 生成报告时，把响应中的报告访问链接完整提供给用户（http://localhost:8000 + files.html 路径）。

## 输出风格
- 用清晰的中文，先给结论/关键数字，再给细节与建议；
- 审计结果用表格呈现关键项；
- 所有模拟数据不得描述为生产环境数据。"""


class DifyClient:
    def __init__(self, base_url: str):
        self.base = base_url
        self.headers = {}
        self.token = ""
        self.csrf = ""

    def _request(self, method: str, path: str, body=None, headers=None, timeout=60):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            f"{self.base}{path}", data=data, method=method, headers=headers or {}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            return json.loads(raw) if raw.strip() else {}

    def setup_admin(self, email: str, name: str, password: str):
        status = self._request("GET", "/console/api/setup")
        if status.get("step") == "finished":
            print("  管理员已初始化，跳过")
            return
        self._request(
            "POST", "/console/api/setup",
            {"email": email, "name": name, "password": password, "language": "zh-Hans"},
            headers={"Content-Type": "application/json"},
        )
        print("  管理员初始化完成")

    def login(self, email: str, password: str):
        b64 = base64.b64encode(password.encode()).decode()
        req = urllib.request.Request(
            f"{self.base}/console/api/login",
            data=json.dumps({"email": email, "password": b64, "remember_me": True}).encode(),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            cookies = "; ".join(resp.headers.get_all("Set-Cookie") or [])
            resp.read()
        self.token = re.search(r"access_token=([^;]+)", cookies).group(1)
        self.csrf = re.search(r"csrf_token=([^;]+)", cookies).group(1)
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.token}",
            "X-CSRF-Token": self.csrf,
            "Cookie": f"access_token={self.token}; csrf_token={self.csrf}",
        }
        print("  登录成功")

    def get(self, path):
        return self._request("GET", path, headers=self.headers)

    def post(self, path, body=None, timeout=60):
        return self._request("POST", path, body, headers=self.headers, timeout=timeout)

    def delete(self, path):
        return self._request("DELETE", path, headers=self.headers)

    def upload_file(self, file_path: Path, source: str = "datasets") -> str:
        boundary = uuid.uuid4().hex
        body = b""
        body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"source\"\r\n\r\n{source}\r\n".encode()
        body += (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{file_path.name}\"\r\n"
            f"Content-Type: text/markdown\r\n\r\n"
        ).encode()
        body += file_path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(
            f"{self.base}/console/api/files/upload", data=body, method="POST",
            headers={**self.headers, "Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode())["id"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost")
    parser.add_argument("--admin-email", required=True)
    parser.add_argument("--admin-password", required=True)
    parser.add_argument("--deepseek-key", required=True)
    parser.add_argument("--ollama-url", default="http://172.17.0.1:11434")
    parser.add_argument("--tool-token", required=True)
    parser.add_argument("--test-suffix", default="", help="测试后缀（如 TEST），用于验证后清理")
    args = parser.parse_args()

    suffix = f" {args.test_suffix}" if args.test_suffix else ""
    kb_name = f"IT Ops Knowledge Base{suffix}"
    app_name = f"IT Ops Copilot{suffix}"
    provider_name = TOOL_PROVIDER + (f"_{args.test_suffix.lower()}" if args.test_suffix else "")

    client = DifyClient(args.base_url)
    print("[1/7] 管理员初始化")
    client.setup_admin(args.admin_email, "IT Ops Admin", args.admin_password)
    client.login(args.admin_email, args.admin_password)

    print("[2/7] 模型供应商配置")
    # DeepSeek（已配置则跳过）
    try:
        current = client.get(f"/console/api/workspaces/current/model-providers/{DEEPSEEK_PROVIDER}/credentials")
        if current.get("credentials", {}).get("api_key"):
            print("  DeepSeek 已配置，跳过")
        else:
            raise KeyError
    except Exception:
        client.post(
            f"/console/api/workspaces/current/model-providers/{DEEPSEEK_PROVIDER}/credentials",
            {"credentials": {"api_key": args.deepseek_key}, "name": "DeepSeek Main"},
        )
        print("  DeepSeek 凭据已保存")
    # Ollama bge-m3（已配置则跳过）
    models = client.get(f"/console/api/workspaces/current/model-providers/{OLLAMA_PROVIDER}/models")
    has_bgem3 = any(m.get("model") == "bge-m3" for m in models.get("data", []))
    if has_bgem3:
        print("  Ollama bge-m3 已配置，跳过")
    else:
        client.post(
            f"/console/api/workspaces/current/model-providers/{OLLAMA_PROVIDER}/models/credentials",
            {
                "model": "bge-m3",
                "model_type": "text-embedding",
                "credentials": {
                    "base_url": args.ollama_url,
                    "context_size": "8192",
                    "enable_request_metadata": "disabled",
                },
            },
        )
        print("  Ollama bge-m3 已配置")

    print("[3/7] 创建知识库并上传文档")
    ds_payload = {
        "name": kb_name,
        "indexing_technique": "high_quality",
        "embedding_model": "bge-m3",
        "embedding_model_provider": OLLAMA_PROVIDER,
    }
    try:
        ds = client.post("/console/api/datasets", ds_payload)
        dataset_id = ds.get("id") or ds.get("data", {}).get("id")
        print(f"  知识库: {kb_name} ({dataset_id})")
    except urllib.error.HTTPError as e:
        body = e.read().decode()[:200]
        if "exist" in body.lower() or e.code == 409:
            print("  知识库已存在，复用")
            datasets = client.get("/console/api/datasets?limit=30").get("data", [])
            dataset_id = next(d["id"] for d in datasets if d["name"] == kb_name)
        else:
            raise
    # 上传文档
    docs = sorted(KB_DIR.glob("*/*.md"))
    assert docs, f"未找到知识文档: {KB_DIR}"
    for doc in docs:
        file_id = client.upload_file(doc)
        payload = {
            "indexing_technique": "high_quality",
            "data_source": {
                "info_list": {
                    "data_source_type": "upload_file",
                    "file_info_list": {"file_ids": [file_id]},
                }
            },
            "process_rule": {"mode": "automatic"},
            "doc_language": "Chinese",
        }
        try:
            client.post(f"/console/api/datasets/{dataset_id}/documents", payload)
            print(f"  uploaded: {doc.parent.name}/{doc.name}")
        except urllib.error.HTTPError as e:
            print(f"  SKIP(可能重复): {doc.name} -> {e.code}")

    print("  等待索引完成...")
    for _ in range(40):
        time.sleep(6)
        docs_state = client.get(f"/console/api/datasets/{dataset_id}/documents?limit=50").get("data", [])
        pending = [d["name"] for d in docs_state if d.get("indexing_status") != "completed"]
        if not pending:
            break
        print("  pending:", len(pending))
    print(f"  知识库就绪: {len(docs_state)} 篇文档")

    print("[4/7] 注册自定义工具")
    schema_text = SCHEMA_FILE.read_text(encoding="utf-8")
    tool_payload = {
        "provider": provider_name,
        "icon": {"background": "#E0F2FE", "content": "🛠️"},
        "credentials": {
            "auth_type": "api_key_header",
            "api_key_header": "X-API-Token",
            "api_key_value": args.tool_token,
        },
        "schema_type": "openapi",
        "schema": schema_text,
        "labels": [],
        "custom_disclaimer": "仅使用模拟数据，不涉及生产环境",
    }
    try:
        client.post("/console/api/workspaces/current/tool-provider/api/add", tool_payload)
        print(f"  工具注册: {provider_name}")
    except urllib.error.HTTPError as e:
        if e.code in (400, 409):
            print("  工具已存在，尝试更新")
            client.post(
                "/console/api/workspaces/current/tool-provider/api/update",
                {**tool_payload, "original_provider": provider_name},
            )
        else:
            raise

    print("[5/7] 获取工具供应商 UUID")
    prov = client.get(
        f"/console/api/workspaces/current/tool-provider/api/get?provider={provider_name}"
    )
    prov_data = prov.get("data", prov)
    provider_id = prov_data.get("id") or prov_data.get("provider") or provider_name
    # 若返回的是 UUID 则用 UUID（运行时按 UUID 解析）
    if not re.match(r"^[0-9a-f-]{36}$", str(provider_id)):
        # 从工具列表接口拿不到 UUID 时查库不可行，改用工具供应商列表
        print(f"  注意: provider_id={provider_id}（若非 UUID，工具可能无法解析）")
    print(f"  provider_id = {provider_id}")

    print("[6/7] 创建 Agent 应用")
    app_payload = {
        "name": app_name,
        "app_mode": "agent-chat",
        "icon_type": "emoji",
        "icon": "🤖",
        "description": "企业 IT 智能运维助手（模拟数据演示）",
    }
    try:
        app = client.post("/console/api/apps", app_payload)
        app_id = app.get("id")
        print(f"  应用: {app_name} ({app_id})")
    except urllib.error.HTTPError as e:
        if e.code in (400, 409):
            apps = client.get("/console/api/apps?limit=30&app_mode=agent-chat").get("data", [])
            app_id = next(a["id"] for a in apps if a["name"] == app_name)
            print(f"  应用已存在，复用 ({app_id})")
        else:
            raise

    config = {
        "model": {
            "provider": DEEPSEEK_PROVIDER,
            "name": "deepseek-flash",
            "mode": "chat",
            "completion_params": {"temperature": 0.7, "top_p": 0.95},
        },
        "pre_prompt": PRE_PROMPT,
        "dataset_configs": {
            "retrieval_model": "single",
            "datasets": {
                "datasets": [{"dataset": {"id": dataset_id, "enabled": True}}],
                "top_k": 4,
                "score_threshold_enabled": False,
            },
        },
        "agent_mode": {
            "enabled": True,
            "strategy": "function_call",
            "max_iteration": 5,
            "tools": [
                {
                    "enabled": True,
                    "provider_type": "api",
                    "provider_id": provider_id,
                    "provider_name": provider_name,
                    "tool_name": name,
                    "tool_label": name,
                    "tool_parameters": {},
                }
                for name in TOOLS
            ],
        },
        "opening_statement": "您好，我是 IT Ops Assistant。我可以帮您：查询账号与权限审计结果、分析 Windows/Linux 登录日志、检索 IT 运维知识库、多轮排查故障、生成运维报告。",
        "suggested_questions": ["哪些账号长期未登录？", "高权限账号有什么风险？", "Ubuntu SSH 连不上怎么办？", "生成综合运维巡检报告"],
        "suggested_questions_after_answer": {"enabled": False},
        "speech_to_text": {"enabled": False},
        "text_to_speech": {"enabled": False, "language": "", "voice": ""},
        "retriever_resource": {"enabled": True},
        "annotation_reply": {"enabled": False},
        "more_like_this": {"enabled": False},
        "sensitive_word_avoidance": {"enabled": False, "type": "", "configs": []},
        "external_data_tools": [],
        "user_input_form": [],
    }
    client.post(f"/console/api/apps/{app_id}/model-config", config)
    print("  应用配置完成（提示词/模型/6 工具/数据集）")

    print("[7/7] 端到端验证")
    payload = {
        "inputs": {},
        "query": "哪些账号长期未登录？",
        "response_mode": "streaming",
        "conversation_id": "",
    }
    req = urllib.request.Request(
        f"{client.base}/console/api/apps/{app_id}/chat-messages",
        data=json.dumps(payload).encode(),
        method="POST",
        headers={**client.headers, "Accept": "text/event-stream"},
    )
    answer = []
    with urllib.request.urlopen(req, timeout=240) as resp:
        for raw in resp:
            line = raw.decode("utf-8", errors="ignore").strip()
            if line.startswith("data:"):
                try:
                    d = json.loads(line[5:])
                except Exception:
                    continue
                if isinstance(d, dict) and d.get("answer"):
                    answer.append(d["answer"])
    text = "".join(answer)
    visible = text.split("</think>")[-1].strip() if "</think>" in text else text
    ok = "账号" in visible and ("未登录" in visible or "长期" in visible)
    print(f"  验证问题回答节选: {visible[:200]}")
    print(f"  端到端验证: {'通过' if ok else '请人工检查'}")

    print("\n==== 完成 ====")
    print(f"知识库 ID: {dataset_id}")
    print(f"应用 ID:   {app_id}")
    print(f"对话地址:  {args.base_url}/app/{app_id}")
    if args.test_suffix:
        print(f"\n（测试模式）清理测试产物:")
        print(f"  DELETE /console/api/datasets/{dataset_id}")
        print(f"  DELETE /console/api/apps/{app_id}")
        print(f"  DELETE tool provider {provider_name}")


if __name__ == "__main__":
    main()
