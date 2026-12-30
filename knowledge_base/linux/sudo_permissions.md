# Linux sudo 权限不足排查

## 一、适用环境

- Ubuntu 20.04 / 22.04 / 24.04 及其他主流发行版
- sudo 1.8+ / 1.9+
- 适用场景：服务器、运维跳板机、开发测试机

## 二、常见现象

1. `user is not in the sudoers file. This incident will be reported.`
2. `Sorry, user xxx is not allowed to execute '/usr/bin/xxx' as root`
3. `xxx is not in the sudoers file` 但用户确认自己在 sudo 组
4. sudo 需要密码但密码一直错误（实际是密码错误）
5. `sudo: unable to open ... Read-only file system`

## 三、可能原因

| 类别 | 具体原因 |
|---|---|
| 组成员 | 用户不在 sudo / wheel 组 |
| sudoers 配置 | /etc/sudoers 或 /etc/sudoers.d/ 中无对应用户/组规则 |
| sudoers.d 覆盖 | /etc/sudoers.d/ 中的规则覆盖了主配置 |
| 命令限制 | sudoers 限制了可执行命令白名单 |
| 密码 | 用户密码错误（sudo 默认要的是自己的密码） |
| 文件系统 | / 处于只读挂载，sudo 写临时文件失败 |

## 四、排查步骤

1. **确认用户当前身份与所在组**：
   ```bash
   id
   groups
   ```
2. **确认 sudo 组**（Ubuntu 是 sudo 组，RHEL/CentOS 是 wheel 组）：
   ```bash
   getent group sudo
   ```
3. **检查 sudoers 授权**：
   ```bash
   sudo -l                    # 查看当前用户被授权的命令
   sudo visudo -c             # 语法检查
   grep -r 用户名 /etc/sudoers /etc/sudoers.d/
   ```
4. **查看 sudo 日志定位拒绝原因**：
   ```bash
   sudo journalctl -u sudo --since "10 min ago" --no-pager
   sudo grep sudo /var/log/auth.log | tail -20
   ```
5. **检查文件系统是否只读**：
   ```bash
   mount | grep ' / '
   ```

## 五、处理方法

> 修改 sudoers 属于高危操作，必须走变更审批；保持已有 root 会话作为"救命连接"。

```bash
# 加入 sudo 组（Ubuntu）
sudo usermod -aG sudo 用户名
# RHEL/CentOS
sudo usermod -aG wheel 用户名

# 或最小授权：仅允许特定命令
echo "用户名 ALL=(ALL) /usr/bin/systemctl restart nginx" | sudo tee /etc/sudoers.d/用户名
sudo chmod 440 /etc/sudoers.d/用户名

# 修改 sudoers 必须用 visudo（语法错误会导致所有人无法提权）
sudo visudo
```

- 密码错误：确认输入的是用户自己的密码（不是 root 密码）
- 只读文件系统：先修复磁盘/挂载（见磁盘空间文档），再处理 sudo

## 六、验证方法

1. `sudo -l` 显示期望的授权命令
2. `sudo <授权命令>` 可正常执行
3. auth.log 中出现 `COMMAND=...` 而非拒绝记录

## 七、安全注意事项

- 遵循最小权限原则：优先用 `/etc/sudoers.d/` 授予特定命令，而不是整组 ALL
- 不要直接编辑 /etc/sudoers，用 `visudo` 或 `/etc/sudoers.d/` + `chmod 440`
- 禁止 `NOPASSWD: ALL` 出现在生产环境
- sudo 日志（auth.log）纳入审计，异常提权及时告警
- 离职/转岗时同步回收 sudo 权限（见离职流程文档）

## 八、参考资料

- `man sudoers`
- `man visudo`
- Ubuntu Server 文档：Sudo
