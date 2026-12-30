# DHCP 地址获取失败排查

## 一、适用环境

- Windows / Linux / macOS 客户端
- 企业局域网（有 DHCP 服务器或 DHCP 中继）
- 适用场景：办公区、会议室、有线/无线接入

## 二、常见现象

1. 网卡显示"未识别的网络"或 169.254.x.x（APIPA 自动私有地址）
2. `ipconfig /renew` 失败
3. 获取到的地址与预期网段不符
4. 时好时坏，部分工位正常部分异常

## 三、可能原因

| 类别 | 具体原因 |
|---|---|
| 物理层 | 网线/端口故障、交换机端口 VLAN 配错 |
| DHCP 服务 | DHCP 服务停止、地址池耗尽 |
| 网络 | DHCP 广播被阻断（跨 VLAN 未配中继）、端口安全限制 |
| 客户端 | DHCP Client 服务未启动、网卡驱动异常 |
| 冲突 | IP 冲突、私接路由器（二级 NAT） |

## 四、排查步骤

1. **确认客户端当前状态**：
   ```powershell
   ipconfig /all          # Windows
   ```
   ```bash
   ip addr; ip route      # Linux
   ```
   - 169.254.x.x → 未从 DHCP 获取到地址
2. **重启 DHCP 客户端服务并重新获取**：
   ```powershell
   ipconfig /release
   ipconfig /renew
   ```
   ```bash
   sudo dhclient -v eth0
   ```
3. **检查同网段其他设备**：是否普遍故障（DHCP 服务端问题）还是单台（客户端/线路问题）
4. **检查物理连接**：换网线、换交换机端口、看端口灯
5. **服务端检查**（DHCP 管理员）：
   - 地址池使用率（是否耗尽）
   - DHCP 服务运行状态
   - 中继配置（跨 VLAN 场景）

## 五、处理方法

```powershell
# Windows：重置网卡（按需）
netsh interface set interface "以太网" disable
netsh interface set interface "以太网" enable
ipconfig /release && ipconfig /renew
```

```bash
# Linux：重启 NetworkManager 或 dhclient
sudo systemctl restart NetworkManager
sudo dhclient -r && sudo dhclient -v
```

- 地址池耗尽：扩大池或缩短租约时间，排查私接设备
- 端口安全触发：联系网络管理员在交换机上恢复端口
- 二级 NAT：收缴私接路由器，规范接入

## 六、验证方法

1. `ipconfig /all` 获取到正确网段的 IP/网关/DNS
2. `ping 网关` 通
3. 可解析并访问内网资源

## 七、安全注意事项

- 私接路由器/交换机须审批，防止 DHCP 私服与环路
- 交换机端口安全（DHCP Snooping）建议开启
- 发现异常 DHCP 服务器及时定位并上报

## 八、参考资料

- Microsoft Docs: ipconfig 命令参考
- RFC 2131（DHCP 协议）
- 内部：网络接入与 IP 地址管理规范
