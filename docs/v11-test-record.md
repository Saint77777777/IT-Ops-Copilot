# V1.1 测试记录 — 日志分析时间逻辑修复

| 项 | 内容 |
|---|---|
| 日期 | 2026-12-30 |
| 任务 | V1.1 第一、二阶段：Windows 时间窗口 + Linux 时间排序 |
| 结论 | 41 项自动化测试 + 7 项冒烟 + Dify 端到端回归，全部通过 |

## 一、测试执行

```bash
.venv/bin/python -m pytest backend/tests/ -q   # 41 passed
bash scripts/test_api.sh                        # 7/7 PASS
```

## 二、Linux 时间排序专项测试（test_linux_time_order.py，12 项）

| # | 测试场景 | 输入 | 预期 | 实际 | 结果 |
|---|---|---|---|---|---|
| 1 | 同 IP 先失败后成功 | 4 次失败 + 5 分钟后成功 | success_after_failure=true, risk=high | 与预期一致 | PASS |
| 2 | 同 IP 先成功后失败 | 1 次成功 + 4 次失败 | success_after_failure=false | 与预期一致 | PASS |
| 3 | 不同 IP 不混合 | 两 IP 交错失败/成功 | 各自独立判定 | 与预期一致 | PASS |
| 4 | IPv6 来源 | 2001:db8::5 五次失败 | 正常分组并标记可疑 | 与预期一致 | PASS |
| 5 | 时间格式异常 | xx:yy:zz + 2月30日 | invalid_time_lines=2，计数保留但不参与时序 | 与预期一致 | PASS |
| 6 | 空日志 | 空文本 | 全零，不崩溃 | 与预期一致 | PASS |
| 7 | sudo 日志 | 2 条 sudo 记录 | sudo_total=2，命令正确提取 | 与预期一致 | PASS |
| 8 | 不可解析行 | 垃圾行 + kernel 行 | unparseable_lines=2 | 与预期一致 | PASS |
| 9 | 跨年回退 | log_year=2027 + Dec 日志 | 自动回退到 2026 | 与预期一致 | PASS |
| 10 | ISO 格式 | 2026-12-28T03:00:00 | 正确解析并判定时序 | 与预期一致 | PASS |
| 11 | 窗口参数 | threshold=10 / 3 | 严格不命中 / 宽松命中 | 与预期一致 | PASS |
| 12 | 样本回归 | sample_linux_auth.log | .5 命中 medium；.9 失败后成功 high | 与预期一致 | PASS |

## 三、Windows 时间窗口专项测试（test_security_window.py，12 项）

| # | 测试场景 | 输入 | 预期 | 实际 | 结果 |
|---|---|---|---|---|---|
| 1 | 5 分钟内失败 5 次 | 同 IP 10:00:00–10:03:00 五次失败 | suspicious=true, peak=5, risk=medium | 与预期一致 | PASS |
| 2 | 24 小时分散失败 3 次 | 三天各一次失败 | suspicious=false, risk=low, suspicious_sources=[] | 与预期一致 | PASS |
| 3 | 失败后成功登录 | 5 次失败 + 8 分钟后成功 | success_after_failure=true, risk=high | 与预期一致 | PASS |
| 3b | 成功发生在失败之前 | 1 次成功 + 5 次失败 | success_after_failure=false, risk=medium | 与预期一致 | PASS |
| 4 | 不同 IP 不混合 | 两个 IP 各 3 次失败 | 均不 suspicious，peak 各自统计 | 与预期一致 | PASS |
| 5 | 无来源 IP | ip 为 "-" 与空 | missing_source_ip=2，不进入窗口分析 | 与预期一致 | PASS |
| 6 | 时间字段缺失 | 空时间 + 非法时间 | invalid_time=2，有效时间正常统计 | 与预期一致 | PASS |
| 7 | IPv6 来源 | 2001:db8::5 五次失败 | 正常分组并标记可疑 | 与预期一致 | PASS |
| 8 | 空日志 | 空行列表 | total_events=0，不崩溃 | 与预期一致 | PASS |
| 9 | 滑窗边界 | 恰好 60 秒 | 窗口内/外判定正确 | 与预期一致 | PASS |
| 10 | 样本回归 | sample_events.csv | 爆破段命中 high（含失败后成功） | 与预期一致 | PASS |

## 四、真实 API 验证（systemd 服务重启后）

```
GET /api/audit/security-logs                      # 默认 5min/5次
→ 203.0.113.5: failures=8 peak=5 suspicious=True risk=high success_after=True
→ 203.0.113.9: failures=1 peak=1 suspicious=False risk=none

GET /api/audit/security-logs?failure_threshold=10 # 阈值上调
→ suspicious: []（不误报）

GET /api/audit/security-logs?window_minutes=60&failure_threshold=3
→ suspicious: [('203.0.113.5', 5, 'high')]

GET /api/audit/security-logs?event_id=4625        # 过滤回归
→ 仅返回 4625 事件

POST /api/analyze/linux-log {}                    # 内置示例日志
→ 203.0.113.9: fails=4 ok=1 risk=high   success_after=True（时间排序修复生效）
→ 203.0.113.5: fails=9 peak=7 risk=medium suspicious=True（无成功登录）
→ 198.51.100.7: fails=2 risk=none
→ unparsed: {unparseable_lines: 2, invalid_time_lines: 0}

POST /api/analyze/linux-log {"failure_threshold": 10}
→ suspicious: []

POST /api/analyze/linux-log {"log_year": 2025}
→ log_year=2025，first_failure=2025-12-28（显式历史年份不回退）
```

## 五、修复的真实问题

| # | 原问题 | 修复后行为 |
|---|---|---|
| 1 | Windows：累计失败 ≥3 即可疑，无时间概念（4 天内 8 次也告警） | 仅短窗口连续失败达阈值才告警；分散失败只记 low |
| 2 | Windows/Linux：不区分失败与成功的先后 | 按时间排序后，成功在失败之后才置 success_after_failure（risk=high） |
| 3 | 无来源 IP / 无效时间 / 不可解析行混入统计 | unparsed 单独分类计数，不参与窗口分析 |
| 4 | IPv6 未验证（原正则 `[\d.]+` 不匹配 IPv6） | IP 模式改为 `[0-9A-Fa-f:.]+`，专项测试覆盖 |
| 5 | Linux：syslog 无年份，未解析时间 | log_year 参数 + 跨年自动回退；支持 ISO 格式 |
| 6 | Linux：无法解析的日志无独立统计 | unparseable_lines / invalid_time_lines 分类计数 |

## 六、备注

- 样本数据 `data/sample_events.csv` 爆破段时间加密（14:01:11–14:04:05，5 次 / 3 分钟），
  并新增 14:08:00 的成功登录事件，使默认参数可演示完整风险判定；
- `sample_linux_auth.log` 中 203.0.113.9 的剧情（4 次失败后成功登录）现在会被
  正确判定为 high（此前无时序判断，只看同 IP 是否出现过成功）；
- 两个分析器的风险分级语义已统一：high=失败后成功 > medium=窗口命中 > low=累计≥3 > none；
- Dify 工具 Schema 已同步（window_minutes / failure_threshold / log_year 参数与判定说明）。
