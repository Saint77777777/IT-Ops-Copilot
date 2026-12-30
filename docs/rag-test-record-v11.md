# RAG 检索测试记录（V1.1）

| 项 | 内容 |
|---|---|
| 日期 | 2026-12-30 |
| 知识库规模 | 18 篇文档（V1.0 的 10 篇 + V1.1 新增 8 篇） |
| 测试集 | 20 个知识库问题 + 3 个无答案问题（[tests/rag_testset.json](../tests/rag_testset.json)） |
| 跑分脚本 | [scripts/run_rag_tests.py](../scripts/run_rag_tests.py)（hit-testing 接口） |

## 一、结果汇总

| 指标 | V1.0 基线 | V1.1 优化后 |
|---|---|---|
| Top1 命中（PASS） | 8/10（80%） | **20/20（100%）** |
| 部分命中（PARTIAL） | 2/10 | 0 |
| 失败（FAIL） | 0 | 0 |
| 无答案拒绝（CORRECT_REJECTION） | 未测 | **3/3** |

## 二、V1.1 做了什么

1. **知识库补齐**：按计划书的 20 题清单补齐 8 个缺失主题的 SOP
   （Windows 登录失败、sudo 权限、磁盘空间、VPN、DHCP、网络不通、离职回收、设备归还）；
   同时把原有 10 篇文档导出到仓库 `knowledge_base/`（此前只存在于 Dify，仓库无源文件）；
2. **标题与关键词优化**：3 篇检索歧义的文档重写标题并增加关键词行：
   - `service-management.md` → 「Windows 服务无法启动怎么处理（服务启动失败排查）」
     （原「Windows 服务管理」，被登录文档的"无法"句式压制）；
   - `systemd-service-management.md` → 「systemd 服务启动失败排查」；
   - `password-reset-process.md` → 「密码重置流程（忘记密码怎么申请重置）」；
   - `user_login_failure.md` → 「Windows 账号登录失败排查（密码错误/账户锁定/信任关系）」
     （降低与"无法启动"句式的语义碰撞）；
3. **检索方式对比**：semantic_search 与 hybrid_search 结果一致（17/3/0 → 优化后 20/0/0），
   最终保留 semantic_search（更简单）。

## 三、逐题结果（优化后）

全部 20 题 PASS，明细见 [docs/rag-results-semantic_search.json](rag-results-semantic_search.json)。

| # | 问题 | 命中文档 | 结果 |
|---|---|---|---|
| 1 | Windows 打印机打印不了 | printer-troubleshooting.md | PASS |
| 2 | Windows 用户无法登录 | user_login_failure.md | PASS |
| 3 | Windows 服务无法启动 | service-management.md | PASS（优化前 PARTIAL） |
| 4 | Windows DNS 故障 | dns-troubleshooting.md | PASS |
| 5 | Ubuntu SSH 连接失败 | ssh-connection-troubleshooting.md | PASS |
| 6 | Linux sudo 权限不足 | sudo_permissions.md | PASS |
| 7 | Linux 磁盘空间不足 | disk_space.md | PASS |
| 8 | systemd 服务启动失败 | systemd-service-management.md | PASS（优化前 PARTIAL） |
| 9 | VPN 连接失败 | vpn_troubleshooting.md | PASS |
| 10 | DNS 解析失败 | dns-troubleshooting.md | PASS |
| 11 | DHCP 获取不到地址 | dhcp_issues.md | PASS |
| 12 | 网络无法访问 | network_unreachable.md | PASS |
| 13 | 新员工设备申请 | device-application-process.md | PASS |
| 14 | 离职账号回收 | employee_offboarding.md | PASS |
| 15 | IT 设备归还 | device_return.md | PASS |
| 16 | 用户忘记密码重置 | password-reset-process.md | PASS（优化前 PARTIAL） |
| 17 | API 401 | api-error-codes.md | PASS |
| 18 | API 429 | api-error-codes.md | PASS |
| 19 | 模型请求超时 | timeout-and-quota.md | PASS |
| 20 | Token 配额不足 | timeout-and-quota.md | PASS |

## 四、无答案拒绝测试（3/3）

| # | 问题 | 结果 |
|---|---|---|
| 21 | 公司年假几天怎么申请 | CORRECT_REJECTION |
| 22 | 申请调薪流程 | CORRECT_REJECTION |
| 23 | 机房空调温度设置 | CORRECT_REJECTION |

示例回答（#21）要点：明确说明"没有找到与年假相关的内容，无法回答"，
解释检索范围（IT 运维类文档），建议查阅员工手册/联系 HR，未编造公司制度。
完整回答见 [docs/rag-no-answer-results.json](rag-no-answer-results.json)。

## 五、结论与限制

- 20 题 Top1 命中 100%，无答案场景正确拒绝，达到 V1.1 验收标准；
- 判定为 Top1 命中（PASS），不含"回答内容与文档一致"的人工校验维度（Agent 生成质量另行抽样）；
- 测试基于 hit-testing 接口（纯检索），Agent 工具调用与多轮排障测试见 V1.3 记录。
