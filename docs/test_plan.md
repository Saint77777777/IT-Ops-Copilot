# 测试计划与覆盖

## 一、测试分层

| 层级 | 工具 | 覆盖 | 运行方式 |
|---|---|---|---|
| 单元测试 | pytest | 工具函数纯逻辑（时间窗口/排序/报告） | `pytest backend/tests/` |
| API 集成 | FastAPI TestClient | 鉴权/参数校验/响应结构 | `pytest backend/tests/` |
| 真实服务冒烟 | bash + curl | 部署后的端到端接口验证 | `bash scripts/test_api.sh` |
| Agent 端到端 | Dify Chat API | 工具调用/多轮排障/失败处理 | 见 docs/week3、week4 记录 |
| RAG 检索 | Dify hit-testing | 20 题 Top1 命中 + 3 题无答案拒绝 | `python3 scripts/run_rag_tests.py` |

## 二、自动化测试清单（47 项）

### 工具层（test_tools.py + test_security_window.py + test_linux_time_order.py）

**账号审计**
- 汇总统计正确（总数 = 启用 + 禁用）
- 状态过滤（disabled）
- 阈值边界（超大阈值下仅"从未登录"仍为风险项）

**高权限审计**
- 风险清单完整性（risk_type/review_suggestion 非空）
- 等级过滤（High）

**Windows 安全日志**
- 时间窗口命中（5 分钟内 5 次 → suspicious）
- 分散失败不告警（24 小时 3 次 → low）
- 失败后成功 → high；成功在失败前 → 不误判
- 未命中窗口但失败后成功 → high（语义统一）
- 不同 IP 隔离 / 无来源 IP / 时间缺失 / IPv6 / 空日志 / 滑窗边界

**Linux 日志**
- 先失败后成功 → 识别；先成功后失败 → 不识别
- 不同 IP 隔离 / IPv6 / 时间格式异常 / 空日志 / sudo 提取
- 不可解析行统计 / 跨年回退 / ISO 格式 / 窗口参数

**报告生成**
- 汇总正确 / 文件落盘 / 章节完整（含报告 ID 与数据范围）
- 文件名唯一（UUID 防覆盖）/ 保留策略清理

**审计日志**
- 写入与读取 / 错误记录 / 参数仅记键名 / 空日志

### API 集成（test_api.py）

- 健康检查 / 无 Token 401 / 错误 Token 401
- 四个查询接口正常响应与字段校验
- 报告生成 + 静态访问
- 审计日志接口
- 非法参数 422

## 三、RAG 检索测试（20 + 3）

- 20 个知识库问题 Top1 命中：**20/20 PASS**（详见 rag-test-record-v11.md）
- 3 个无答案问题正确拒绝：**3/3 CORRECT_REJECTION**

## 四、Agent 端到端测试

| 场景 | 验证点 | 结果 |
|---|---|---|
| 账号审计问答 | 调用正确工具、数据正确、来源标注 | 通过 |
| 安全日志问答 | 识别暴力破解模式、风险分级 | 通过 |
| 报告生成 | 调用工具、返回可点击链接 | 通过 |
| 多轮排障（3 轮） | 逐步缩小范围、引用 SOP | 通过 |
| 工具失败处理 | 如实报告失败、不误判为无风险 | 通过（修复 Squid 缓存问题后） |
| 无答案拒绝 | 不编造、指向正确渠道 | 通过 |

## 五、未覆盖（诚实声明）

- Dify 自身的并发/高可用（单机 Demo，不在范围）
- 浏览器端 UI 自动化测试（手动验证）
- 压力测试（个人演示场景无并发需求）
- 真实 AD/生产日志接入后的集成测试（V2.0+ 数据源替换时补充）

## 六、运行方式

```bash
# 全部自动化测试（无需 Dify/Ollama）
.venv/bin/python -m pytest backend/tests/ -q

# 真实服务冒烟（需服务运行中 + .env 配置）
bash scripts/test_api.sh

# RAG 检索跑分（需 Dify 控制台登录态）
python3 scripts/run_rag_tests.py
```
