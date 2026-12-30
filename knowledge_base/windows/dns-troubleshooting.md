# Windows DNS 解析失败排查

## 一、适用环境

- Windows 10 / 11、Windows Server 2016+
- 适用场景：办公网/VPN 环境下网页打不开、内部系统域名无法访问、加域失败

## 二、常见现象

1. 浏览器提示"无法找到服务器"或 DNS_PROBE_FINISHED_NXDOMAIN
2. ping IP 通，ping 域名不通
3. 内部系统（如 OA、GitLab）打不开，外网正常
4. VPN 连接后部分域名解析异常
5. 加域时报"无法解析域控制器"

## 三、可能原因

| 类别 | 具体原因 |
|---|---|
| 客户端配置 | DNS 服务器地址错误、被改成不可用的公共 DNS |
| 缓存 | 本地 DNS 缓存了过期/错误记录 |
| hosts | hosts 文件中有错误条目 |
| 网络 | VPN 未分流、内网 DNS 不可达、网关问题 |
| 服务 | DNS Client 服务异常 |
| 记录侧 | 域名记录本身未配置或已过期 |

## 四、排查步骤

1. **确认是解析问题还是连通性问题**：
   ```powershell
   ping 8.8.8.8          # IP 通 → 网络层正常，问题在解析
   ping www.example.com  # 域名不通 → 解析问题
   ```
2. **查看当前 DNS 配置**：
   ```powershell
   ipconfig /all
   Get-NetIPConfiguration
   ```
   重点看"DNS 服务器"是否是预期的内网 DNS。
3. **手动测试解析**：
   ```powershell
   nslookup 内部域名
   nslookup 内部域名 内网DNS服务器IP
   Resolve-DnsName 内部域名
   ```
   - 指定内网 DNS 能解析、默认不解析 → 客户端 DNS 配置问题
   - 指定内网 DNS 也不能解析 → DNS 服务端或记录问题
4. **检查 hosts 文件**：`C:\Windows\System32\drivers\etc\hosts` 是否有异常条目
5. **检查 DNS Client 服务**：`Get-Service Dnscache`

## 五、处理方法

> 以下为示例命令。企业内网修改 DNS 配置前请先确认标准配置值。

```powershell
# 清除 DNS 缓存（最常用的第一步）
ipconfig /flushdns

# 重置网络适配器（按实际名称）
# Get-NetAdapter
# Set-DnsClientServerAddress -InterfaceAlias "以太网" -ServerAddresses 10.0.0.1,10.0.0.2

# 重置 Winsock（需管理员，重启后生效）
netsh winsock reset
```

- VPN 分流导致：确认 VPN 客户端的"仅隧道内流量走 VPN"或全局模式设置
- hosts 异常：备份后删除错误条目
- DNS Client 服务异常：`Restart-Service Dnscache`（需管理员）

## 六、验证方法

1. `nslookup 目标域名` 返回正确 IP
2. 浏览器可正常访问目标系统
3. `Resolve-DnsName 目标域名` 结果与预期一致

## 七、安全注意事项

- 不要长期把客户端 DNS 指向不可信的公共 DNS（内网域名会解析失败，也可能被劫持）
- 修改 hosts 与 DNS 配置属于网络配置变更，先记录原值便于回滚
- 来源不明的"加速 DNS"工具不要使用
- 排查时注意 DNS 劫持风险：解析结果与预期不符时，对比多个 DNS 服务器的返回

## 八、参考资料

- Microsoft Learn：Windows 中的 DNS 客户端解析
- `nslookup` / `Resolve-DnsName` 命令帮助
