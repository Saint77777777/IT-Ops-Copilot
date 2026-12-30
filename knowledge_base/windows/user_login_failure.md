# Windows 账号登录失败排查（密码错误/账户锁定/信任关系）

## 一、适用环境

- Windows 10 / 11、Windows Server 2016 及以上
- 域环境（AD DS）或本地账户
- 适用场景：办公电脑、运维工作站、 member server

## 二、常见现象

1. 提示"密码错误"，但用户确认密码正确
2. 提示"账户已被锁定"
3. 提示"登录失败：该账户已被禁用"
4. 登录后立即注销（循环登录）
5. 提示"信任关系失败"（域机器账户失效）
6. 只能登录本地账户，域账户无法登录

## 三、可能原因

| 类别 | 具体原因 |
|---|---|
| 密码 | 密码过期、输错多次触发锁定、Caps Lock / 输入法问题 |
| 账户状态 | 账户被禁用、被锁定、被删除、离职未回收 |
| 域信任 | 计算机账户密码失效（长期未连域）、机器时间偏差超过 5 分钟 |
| 配置文件 | 用户配置文件损坏导致循环登录 |
| 策略 | 登录 hours 限制、允许本地登录权限被收回 |

## 四、排查步骤

1. **确认锁定状态**（域环境在 DC 上或用 RSAT）：
   ```powershell
   Get-ADUser 用户名 -Properties LockedOut, Enabled, PasswordExpired
   ```
2. **解锁账户**（确认无爆破风险后）：
   ```powershell
   Unlock-ADAccount 用户名
   ```
3. **检查账户启用状态与密码过期**：
   ```powershell
   Get-ADUser 用户名 -Properties Enabled, PasswordLastSet, PasswordExpired
   ```
4. **检查机器信任关系**：
   ```powershell
   Test-ComputerSecureChannel -Verbose
   ```
   返回 False 时执行 `Reset-ComputerSecrets` 或重新加域。
5. **检查时间同步**（Kerberos 要求时间偏差 ≤ 5 分钟）：
   ```powershell
   w32tm /query /status
   ```
6. **循环登录**：用另一个本地管理员账户登录，检查
   `C:\Users\<用户名>` 配置文件，必要时重建配置文件。

## 五、处理方法

> 账户解锁与密码重置须核验身份后操作，遵循 ITSM 密码重置流程。

```powershell
# 解锁
Unlock-ADAccount -Identity 用户名

# 重置密码（强制登录后修改）
Set-ADAccountPassword -Identity 用户名 -Reset -NewPassword (ConvertTo-SecureString -AsPlainText "临时密码" -Force)
Set-ADUser -Identity 用户名 -ChangePasswordAtLogon $true

# 修复机器信任（本地管理员执行）
Reset-ComputerSecrets
```

- 账户被禁用：确认是误操作还是离职流程，误操作则 `Enable-ADAccount`
- 信任关系失败且修复无效：退域重加域（最后手段，需提前告知用户）

## 六、验证方法

1. 用户使用新凭证可正常登录
2. `Get-ADUser 用户名 -Properties LockedOut` 显示 False
3. `klist` 可看到正常票据

## 七、安全注意事项

- 解锁/重置前必须核验用户身份（工牌 + 工单），防止社会工程攻击
- 连续锁定要警惕暴力破解，先查来源 IP 再解锁
- 临时密码必须要求首次登录修改
- 不要在邮件/聊天中明文发送密码

## 八、参考资料

- Microsoft Docs: Unlock-ADAccount
- Microsoft Docs: Test-ComputerSecureChannel
- 内部知识库：密码重置流程（password-reset-process）
