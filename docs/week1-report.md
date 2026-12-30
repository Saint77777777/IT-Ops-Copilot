# 第 1 周执行报告

| 项 | 内容 |
|---|---|
| 日期 | 2026-12-30 |
| 阶段 | 第 1 周（Day 1–2、Day 4–5 提前完成） |
| 结论 | 环境基线 ✅ / Dify 部署 ✅ / 知识文档 ✅ / RAG 导入 ⏸（待模型 Key） |

## 一、完成项

1. **Day 1 环境基线**
   - WSL2 Ubuntu-24.04 内克隆仓库至 `~/projects/IT-Ops-Copilot`，配置提交身份；
   - `scripts/check_env.py` 运行通过（Python 3.12.3，无致命问题），输出存档
     [docs/env-check-week1.txt](env-check-week1.txt)；
   - 修复 docker 权限：`usermod -aG docker xuhua` + 重启 WSL 生效。

2. **Day 2 Dify 自托管部署**
   - 版本：Dify 1.21.1（`~/tools/dify/docker`，Docker Compose）；
   - 15 个容器全部运行：api / worker / web / nginx(80) / postgres / redis /
     weaviate / sandbox / plugin_daemon / agent_backend 等；
   - 修复 `local_sandbox` 崩溃循环：`.env` 中 `DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN`
     为空 → 生成 64 位随机密钥；
   - 已创建管理员账号（凭据在本地 `.it-ops-copilot/dify-admin.txt`，未入库）；
   - 访问地址：http://localhost（Windows 浏览器）。

3. **Day 4–5 知识库文档（10 篇）**
   - linux/：SSH 排查、journalctl、systemd 服务管理；
   - windows/：DNS 排查、打印机故障、服务管理；
   - it_service/：设备申请流程、密码重置流程（模拟 SOP）；
   - ai_platform/：API 状态码、超时与配额；
   - 统一八段式模板（对应说明书第八章），共 871 行。

## 二、问题与解决记录

| # | 问题 | 根因 | 解决 |
|---|---|---|---|
| 1 | WSL 内 `docker` 报 permission denied | 用户不在 docker 组 | `sudo usermod -aG docker xuhua`，重启 WSL |
| 2 | `local_sandbox` 容器反复重启 | `DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN` 为空 | `openssl rand -hex 32` 生成并写入 `.env`，`docker compose up -d` 重建 |
| 3 | 控制台 API 间歇 502 | (a) 首次启动数据库迁移需 1–2 分钟；(b) WSL 空闲关机把容器带走 | (a) 等待就绪；(b) 见问题 4 |
| 4 | **WSL 虚拟机反复尝试关机，容器随之停止** | WSL 在无活跃客户端会话时按空闲超时终止实例（`InitTerminateInstanceInternal`），运行中的容器不能阻止 | 启动常驻会话 `wsl.exe -d Ubuntu-24.04 sleep infinity`；并放置启动项 `wsl-keepalive.vbs`（登录时隐藏运行）保证长期在线 |
| 5 | 管理员登录 API 返回 "Invalid encrypted data" | 新版 Dify 登录接口对密码做 Base64 编码，纯 curl 明文请求不兼容 | 按 base64(密码) 重新请求，返回 200 + access_token cookie，**凭据已验证** |
| 6 | SiliconFlow 凭据保存失败（401 Token is invalid） | 用户提供的 Key 被硅基流动官方 API 判定无效（直连 /v1/user/info 复现） | 待用户重新生成/复制 Key；DeepSeek Key 已验证可用 |

## 三、Day 3 完成项（2026-12-30）

1. **DeepSeek 模型供应商配置成功**（Key 已验证，可用模型：`deepseek-flash` / `deepseek-v4-pro`）；
2. 默认 LLM 设置为 `deepseek-flash`；
3. 安装模型插件：`langgenius/deepseek` 0.0.29、`langgenius/siliconflow` 0.0.66（Dify 1.x 供应商为插件形态，需从 Marketplace 安装）；
4. 创建 Agent 应用「IT Ops Copilot」（app_id `4fedce24-b648-4380-8ba6-b660b23008a5`，agent-chat 模式，FunctionCall 策略）；
5. 写入系统提示词（说明书 7.1 的八条工作原则 + 数据边界要求）；
6. **对话冒烟测试通过**：提问"Ubuntu SSH 连不上怎么办"，模型返回结构化排查思路（网络层→服务层→认证层→日志），并诚实说明知识库检索工具尚未就绪。

## 四、待用户完成（阻塞 Day 6 知识库导入）

1. **重新提供有效的 SiliconFlow Key**：登录 https://cloud.siliconflow.cn → API 密钥 →
   新建/复制（当前这个被官方判定无效）。知识库向量化（embedding）必需，
   DeepSeek 不提供 embedding API；
2. 浏览器登录 http://localhost 修改管理员密码（账号见
   `C:\Users\xuhua\.it-ops-copilot\dify-admin.txt`）。

## 五、下一步（第 1 周剩余）

- Day 6：配置 SiliconFlow embedding（BAAI/bge-m3）→ 导入 10 篇文档到知识库 →
  10 个测试问题验证命中率 ≥ 8/10，记录到 `docs/rag-test-record.md`；
- Day 7：周总结更新本报告。

## 六、证据

- 环境自检输出：docs/env-check-week1.txt
- 容器状态与验证命令：`~/.it-ops-copilot/dify_check.sh`
- 对话冒烟测试：agent-chat 流式接口返回完整排查方案（含模型 reasoning）
- 提交记录：c38d080（第 0 步）→ 7fe5be2（环境自检）→ 5ce325b（知识文档）→ cb888a3（周报）
