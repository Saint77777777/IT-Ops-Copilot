# RAG 知识库命中测试记录

| 项 | 内容 |
|---|---|
| 测试日期 | （待填） |
| 知识库 | IT Ops Knowledge Base（Dify，high_quality 向量索引） |
| Embedding | BAAI/bge-m3（SiliconFlow） |
| 分段 | automatic（默认分段） |
| 检索参数 | top_k = 4 |
| 对应验收 | 说明书 10.1 知识库测试（目标 ≥ 8/10 命中） |

## 测试结果

> 由 `~/.it-ops-copilot/rag_test.sh` 生成，第 10 题为故意未收录问题（期望 0 命中）。

（待运行后填入）

## 结论

（待填：命中数、未命中分析、分段参数调整记录）

## 测试问题清单（对应说明书 10.1）

1. Windows 打印机故障（对应 windows/printer-troubleshooting.md）
2. Ubuntu SSH 故障（对应 linux/ssh-connection-troubleshooting.md）
3. DNS 解析失败（对应 windows/dns-troubleshooting.md）
4. VPN 连接失败（**知识库未收录该文档——本条用于测试"知识不足"场景的边界**）
5. AI API 429 错误（对应 ai_platform/api-error-codes.md）
6. journalctl 日志（对应 linux/journalctl-log-analysis.md）
7. IT 设备申请流程（对应 it_service/device-application-process.md）
8. 密码重置流程（对应 it_service/password-reset-process.md）
9. 模型 API 超时（对应 ai_platform/timeout-and-quota.md）
10. Exchange 邮箱服务器宕机（**故意未收录——期望明确回答知识不足**）

> 注：VPN 连接失败未列入 V1.0 的 10 篇文档（属"应该做"扩充项），
> 第 4 题与第 10 题共同验证"知识不足时的正确表现"。
