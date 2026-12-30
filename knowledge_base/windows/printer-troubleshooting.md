# Windows 打印机故障排查

## 一、适用环境

- Windows 10 / 11
- 适用场景：网络打印机、共享打印机、本地 USB 打印机无法打印

## 二、常见现象

1. 发送打印任务后无反应，任务停留在队列中
2. 打印机显示"脱机"或"错误"状态
3. 提示"驱动程序不可用"
4. 共享打印机提示"无法连接（0x0000011b 等错误码）"
5. 能打印测试页但业务系统打印格式错乱

## 三、可能原因

| 类别 | 具体原因 |
|---|---|
| 队列 | 打印任务卡住、队列堵塞 |
| 服务 | Print Spooler 服务停止 |
| 连接 | 打印机 IP 不可达、USB 线/接口故障 |
| 驱动 | 驱动损坏、版本不匹配、架构不符（x64/x86） |
| 共享 | 共享权限/凭据问题、Windows 更新引起的 RPC 兼容问题 |

## 四、排查步骤

1. **查看打印队列**：
   ```powershell
   Get-Printer
   Get-PrintJob -PrinterName "打印机名"
   ```
   有卡住的任务 → 先取消全部任务再试。
2. **检查 Print Spooler 服务**：
   ```powershell
   Get-Service Spooler
   ```
3. **测试网络打印机连通性**：`ping 打印机IP`（网络打印机看说明书确认 IP）
4. **打印测试页**：设置 → 蓝牙和其他设备 → 打印机和扫描仪 → 打印机属性 → 打印测试页
5. **查看驱动**：打印机属性 → 高级 → 驱动程序，确认型号与系统架构匹配

## 五、处理方法

> 以下为示例命令。清理队列会影响所有人的任务，共享打印机先告知同事。

```powershell
# 取消指定打印机的全部任务
Get-PrintJob -PrinterName "打印机名" | Remove-PrintJob

# 重启打印服务（需管理员）
Restart-Service Spooler

# 队列反复卡死时：停服务 → 清理队列文件 → 起服务
# Stop-Service Spooler
# Remove-Item "$env:SystemRoot\System32\spool\PRINTERS\*" -Force
# Start-Service Spooler
```

- 驱动问题：从打印机厂商官网下载对应系统版本的驱动重装
- 共享打印机连接报错：确认凭据、检查是否为 Windows 更新引起（对应更新卸载/补丁安装）
- 网络打印机：确认 IP 未变（DHCP 变更会导致"脱机"，建议打印机配静态 IP）

## 六、验证方法

1. 打印测试页成功
2. `Get-PrintJob` 队列无积压
3. 业务系统实际打印一份文档正常

## 七、安全注意事项

- 清空队列会取消他人的打印任务，操作前确认
- 打印队列中的文档内容属于敏感信息，清理时注意
- 不要安装来源不明的驱动（仅用厂商官网或系统自带）
- 重启 Spooler 服务会短暂影响全楼/全部门打印，选非高峰时段

## 八、参考资料

- Microsoft Learn：Print Spooler 服务管理
- `Get-Printer` / `Get-PrintJob` 命令帮助
