# 使用指南

## 一、启动服务

```bash
# WSL 中（已配置 systemd 常驻则自动运行）
systemctl is-active itops-api || sudo systemctl start itops-api
curl http://localhost:8000/health
```

打开 Dify（http://localhost）→ 应用「IT Ops Copilot」→ 开始对话。

## 二、典型对话场景

### 1. 账号审计

```text
你: 哪些账号超过 90 天没有登录？
AI: （调用 audit_accounts）→ 汇总 8 账号中 7 个未登录，
    指出 admin01（域管理员）212 天未登录为最高风险…
```

追问示例：`只看禁用的账号`、`阈值改成 180 天`、`导出报告`

### 2. 高权限风险

```text
你: 高权限账号有什么风险？
AI: （调用 audit_privileged）→ 财务账号在 Administrators 组、
    域管理员长期未登录…附复核建议
```

### 3. 安全日志分析

```text
你: 最近登录失败多吗？有没有可疑来源？
AI: （调用 audit_security_logs）→ 识别 203.0.113.5 对 zhangsan 的
    暴力破解（5 分钟内 5 次失败），失败后成功登录标为 high…
```

### 4. Linux 日志分析

```text
你: 分析一下 Linux 登录日志
AI: （调用 analyze_linux_log）→ SSH 成功/失败统计、
    203.0.113.9 失败后成功登录（高危）…
```

### 5. 知识库检索（RAG）

```text
你: Ubuntu SSH 连不上怎么办？
AI: 检索知识库 SOP，给出排查步骤（引用文档）
你: 网络是通的，22 端口也通
AI: 范围缩小到认证层…（多轮推进）
```

### 6. 报告生成

```text
你: 生成综合运维巡检报告
AI: （调用 generate_report）→ 返回关键指标 + 报告链接
    http://localhost:8000/reports/html/report_xxx.html
```

浏览器打开链接即可查看 HTML 报告（含风险等级、处理建议、免责声明）。

### 7. 调用记录追溯

```text
你: 最近调用过哪些工具？
AI: （调用 audit_log_query）→ 列出最近的调用与耗时
```

## 三、无答案场景

知识库未覆盖的问题（如"年假几天"），助手会明确说明
"知识库中未找到相关内容"，并建议正确渠道，**不会编造企业流程**。

## 四、工具调用失败时

助手会如实报告失败（如"工具调用失败，HTTP 503"），
并明确说明**这不代表没有风险**——不会把失败解释为"一切正常"。

## 五、常用运维命令

```bash
# 服务状态
systemctl is-active itops-api

# 查看调用审计日志
tail -5 ~/projects/IT-Ops-Copilot/logs/tool_calls.jsonl

# 查看生成的报告
ls -lt ~/projects/IT-Ops-Copilot/reports/html/ | head -5

# Swagger 在线调试
# 浏览器打开 http://localhost:8000/docs
```
