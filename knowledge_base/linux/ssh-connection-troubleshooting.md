# SSH 无法连接排查（Ubuntu/Linux）

## 一、适用环境

- Ubuntu 20.04 / 22.04 / 24.04 及其他 systemd 发行版
- OpenSSH 服务端（openssh-server）
- 适用场景：本地终端、运维跳板机、测试虚拟机

## 二、常见现象

1. `ssh: connect to host x.x.x.x port 22: Connection refused`
2. `ssh: connect to host x.x.x.x port 22: Connection timed out`
3. `ssh: Permission denied (publickey,password)`
4. `Connection reset by x.x.x.x port 22`
5. 能 ping 通但 SSH 连不上；或时好时坏

## 三、可能原因

| 类别 | 具体原因 |
|---|---|
| 服务端 | openssh-server 未安装、sshd 未启动、开机未自启 |
| 网络/端口 | 目标机不在线、22 端口未监听、中间防火墙拦截 |
| 主机防火墙 | ufw / firewalld / iptables 规则未放行 22 端口 |
| 认证 | 密码错误、公钥未配置、权限过大导致密钥被拒 |
| 配置 | sshd_config 中 Port、ListenAddress、AllowUsers 限制 |
| 资源 | 磁盘写满导致 sshd 异常、PAM 模块故障 |

## 四、排查步骤

按从外到内的顺序逐层确认：

1. **确认网络连通**：`ping 目标IP`（注意：禁 ping 主机不通不代表服务异常）
2. **确认端口可达**：`nc -zv 目标IP 22` 或 `telnet 目标IP 22`
   - refused → 服务没启动或端口没监听
   - timed out → 防火墙拦截或路由不通
3. **在目标机本地确认服务状态**：
   ```bash
   systemctl status ssh        # Ubuntu 服务名通常为 ssh（sshd 为别名）
   ```
4. **确认 22 端口在监听**：
   ```bash
   ss -tlnp | grep :22
   ```
   - 无输出 → sshd 未运行或监听地址受限（看 `ListenAddress`）
5. **检查防火墙**：
   ```bash
   sudo ufw status verbose
   sudo iptables -L -n | head -20
   ```
6. **查看服务日志**：
   ```bash
   journalctl -u ssh --since "10 min ago" --no-pager
   sudo tail -50 /var/log/auth.log
   ```
7. **客户端加详细输出定位认证问题**：
   ```bash
   ssh -vvv user@目标IP
   ```
   重点关注 `Authentications that can continue` 与实际尝试的方式是否匹配。

## 五、处理方法

> 以下命令均为示例，执行前请确认目标环境，生产机操作需走变更审批。

```bash
# 服务未安装
sudo apt update && sudo apt install -y openssh-server

# 服务未启动 / 未自启
sudo systemctl start ssh
sudo systemctl enable ssh

# 防火墙未放行（ufw）
sudo ufw allow 22/tcp
sudo ufw reload

# 磁盘写满导致异常：清理后再重启服务
df -h
sudo journalctl --vacuum-size=200M
sudo systemctl restart ssh
```

认证类问题的对应处理：

- **Permission denied (password)**：确认密码、确认目标机 `PasswordAuthentication yes`
- **Permission denied (publickey)**：确认公钥已写入目标机 `~/.ssh/authorized_keys`，且目录权限为 700、文件为 600
- **改过端口**：客户端用 `ssh -p 端口 user@IP` 连接

## 六、验证方法

1. `ss -tlnp | grep :22` 有监听
2. `nc -zv 目标IP 22` 返回 succeeded
3. `ssh user@目标IP` 可正常登录并得到 shell
4. `journalctl -u ssh -n 20` 中出现 "Accepted" 记录

## 七、安全注意事项

- 禁用 root 直接密码登录：`PermitRootLogin no`（或至少 `prohibit-password`）
- 优先使用密钥登录，关闭密码认证：`PasswordAuthentication no`
- 公网服务器建议：改用非标准端口、配置 fail2ban、限制来源 IP
- 修改 sshd_config 后先 `sudo sshd -t` 语法检查，再 reload，避免把自己锁在外面
- 保持一条已连接的会话作为"救命连接"，验证新配置可登录后再断开

## 八、参考资料

- `man sshd_config`
- Ubuntu Server 文档：OpenSSH Server
- OpenSSH 官方网站：https://www.openssh.com/
