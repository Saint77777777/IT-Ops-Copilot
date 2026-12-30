# 模型 API 常见 HTTP 状态码排查

## 一、适用环境

- 调用大模型 API 的应用（OpenAI 兼容接口：/v1/chat/completions 等）
- 适用场景：401 / 403 / 404 / 429 / 5xx 报错定位

## 二、常见现象

1. `401 Unauthorized`：Authentication / invalid_api_key
2. `403 Permission denied`：有 key 但被拒绝
3. `404 Not Found`：模型名或路径错误
4. `429 Too Many Requests` / `rate limit`
5. `500 / 502 / 503`：服务端错误，时好时坏

## 三、原因速查表

| 状态码 | 含义 | 常见原因 |
|---|---|---|
| 401 | 未认证 | API Key 错误/过期/未传（缺 `Authorization: Bearer sk-...`）、Key 多了空格或换行 |
| 403 | 已认证但无权限 | Key 无该模型权限、账号被封禁、地区限制、余额为负 |
| 404 | 资源不存在 | 模型名拼写错误、API 路径版本不对（v1/v2）、base_url 配错 |
| 429 | 请求过限 | 触发 RPM/TPM 限流、配额用尽、并发过高 |
| 500/502/503 | 服务端问题 | 模型服务过载/发布中/网络网关错误 |

## 四、排查步骤

1. **核对请求要素**（按顺序）：
   - base_url 是否正确（如 `https://api.deepseek.com`，注意是否要 `/v1`）
   - 模型名是否正确（大小写、连字符，对照官方模型列表）
   - Key 是否完整复制（前后无空格、未过期、未删除）
   - 请求头格式：`Authorization: Bearer <key>`（Bearer 后有空格）
2. **用最小请求复现**（排除业务代码干扰）：
   ```bash
   curl -s https://api.deepseek.com/chat/completions \
     -H "Content-Type: application/json" \
     -H "Authorization: Bearer $DEEPSEEK_API_KEY" \
     -d '{"model":"deepseek-chat","messages":[{"role":"user","content":"hi"}]}'
   ```
3. **按状态码分支处理**：
   - 401 → 换一个新 Key 在 curl 里试，定位是 Key 问题还是代码问题
   - 403 → 查账号控制台：权限、封禁状态、地区限制
   - 404 → 打印实际请求 URL，对照官方文档核对路径与模型名
   - 429 → 看 429 响应体里的限流类型（RPM/TPM/配额），降低频率或等待重试
   - 5xx → 直接重试（指数退避）；持续 5xx 查服务状态页
4. **看响应体**：大多数服务会在 JSON error.message 里给出具体原因，优先读它

## 五、处理方法

- **401**：重新生成 Key，安全注入（环境变量/密钥管理），不要硬编码
- **403**：按控制台提示开通权限或更换可用区域
- **404**：修正模型名/路径；在代码里把模型名做成配置项
- **429**：实现重试（指数退避 + 抖动）、请求排队限速、升级配额
- **5xx**：重试 + 熔断；给用户友好提示而不是暴露堆栈

## 六、验证方法

1. curl 最小请求返回 200 且有正常响应体
2. 应用日志中该错误不再出现
3. 429 场景：压测工具验证重试逻辑生效（最终成功率回升）

## 七、安全注意事项

- **永远不要**把 API Key 写进代码、日志、截图、错误信息
- 排查时 Key 用环境变量（`$DEEPSEEK_API_KEY`），终端历史里不要出现明文
- curl 输出若包含 Key（如回显请求头）记得脱敏再分享
- 403/429 也可能是账号被盗用的信号（异常调用量），及时改密并轮换 Key

## 八、参考资料

- DeepSeek API 文档：https://api-docs.deepseek.com/
- OpenAI 兼容接口错误码说明（各平台官方文档）
- HTTP 状态码标准（RFC 9110）
