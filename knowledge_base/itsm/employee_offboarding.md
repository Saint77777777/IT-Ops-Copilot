# 离职员工账号回收流程

## 一、适用环境

- Active Directory 域环境
- 关联系统：邮箱、VPN、内部业务系统、云服务
- 适用场景：员工离职、转岗、合同终止

## 二、流程要点

| 时间点 | 动作 |
|---|---|
| 离职前 1 天 | HR 提供离职清单，IT 确认账号与资产清单 |
| 离职当天 | 禁用 AD 账号、重置密码、移出特权组、回收 VPN/邮箱访问 |
| 离职后 24 小时 | 核对会话失效、设备回收、权限全部回收 |
| 离职后 7 天 | 复查：无残留活动会话、无未回收权限 |

## 三、操作步骤

1. **禁用 AD 账号**（保留账号对象，不删除——审计与交接需要）：
   ```powershell
   Disable-ADAccount -Identity 离职账号
   ```
2. **重置密码**（防止已保存的凭证继续可用）：
   ```powershell
   Set-ADAccountPassword -Identity 离职账号 -Reset
   ```
3. **移出高权限组**（重点：Administrators / Domain Admins / sudo 组）：
   ```powershell
   Get-ADPrincipalGroupMembership 离职账号 |
     Where-Object {$_.Name -notin @("Domain Users")} |
     ForEach-Object { Remove-ADGroupMember $_ -Members 离职账号 -Confirm:$false }
   ```
4. **断开活动会话**：
   ```powershell
   Get-SmbSession | Where-Object UserName -like "*离职账号*" | Close-SmbSession
   ```
   邮箱/云服务：撤销 Refresh Token、终止活动会话
5. **回收 VPN / 远程访问权限**
6. **记录到运维日志**：操作人、时间、账号、资产清单

## 四、检查清单

- [ ] AD 账号已禁用
- [ ] 密码已重置（旧密码失效）
- [ ] 已移出所有特权组
- [ ] VPN 账号已禁用
- [ ] 邮箱已禁用或转交（离职交接场景）
- [ ] 云服务会话已撤销
- [ ] 内部业务系统账号已禁用
- [ ] 电脑/显示器/门禁卡已回收（见设备归还流程）
- [ ] 操作记录已归档

## 五、验证方法

1. `Get-ADUser 离职账号 -Properties Enabled` 显示 False
2. 用旧密码尝试登录失败
3. 特权组查询中无该账号

## 六、安全注意事项

- 禁用而非删除：保留审计线索，避免邮件/文件所有权丢失
- 高权限账号（管理员/运维）离职：当天必须完成，并检查是否
  有共享密码、API Key、跳板机账号需要同步更换
- 警惕离职前的异常行为（批量导出、删除）——必要时保留日志取证
- HR 离职清单与 IT 操作记录双向核对

## 七、参考资料

- Microsoft Docs: Disable-ADAccount
- 内部：入职/离职 IT 流程（HR-IT 联动）
- 关联文档：设备归还流程
