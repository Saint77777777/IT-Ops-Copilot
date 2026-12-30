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
| 5 | 管理员登录 API 返回 "Invalid encrypted data" | 新版 Dify 登录接口对密码做加密处理，纯 curl 明文请求不兼容（网页端正常） | 账号已创建成功（setup 返回 success）；用浏览器登录即可，待网页端验证 |

## 三、待用户完成（阻塞 Day 3 / Day 6）

1. **DeepSeek API Key**（对话模型）：注册 https://platform.deepseek.com 并充值，
   在 Dify → 设置 → 模型供应商中配置；
2. **Embedding 模型 Key**（知识库向量化必需，DeepSeek 不提供 embedding）：
   推荐注册 SiliconFlow（https://siliconflow.cn），使用免费的 `BAAI/bge-m3`；
3. 用浏览器打开 http://localhost 登录 Dify（账号见
   `C:\Users\xuhua\.it-ops-copilot\dify-admin.txt`），**首次登录后修改密码**。

## 四、下一步（第 1 周剩余）

- Day 3：配置 DeepSeek + embedding 模型，创建「IT Ops Copilot」应用，对话冒烟测试；
- Day 6：导入 10 篇文档到 Dify 知识库，10 个测试问题验证命中率 ≥ 8/10，
  记录到 `docs/rag-test-record.md`；
- Day 7：周总结更新本报告。

## 五、证据

- 环境自检输出：docs/env-check-week1.txt
- 容器状态与验证命令：`~/.it-ops-copilot/dify_check.sh`
- 提交记录：c38d080（第 0 步）→ 7fe5be2（环境自检）→ 5ce325b（知识文档）
