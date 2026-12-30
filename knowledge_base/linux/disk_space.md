# Linux 磁盘空间不足排查

## 一、适用环境

- Ubuntu 20.04 / 22.04 / 24.04 及其他主流发行版
- 通用文件系统（ext4 / xfs）
- 适用场景：服务器、虚拟机、开发测试机

## 二、常见现象

1. `No space left on device` 写入失败
2. 服务异常：数据库、sshd、日志服务莫名崩溃
3. `df -i` inode 用尽（文件数过多，即使空间够）
4. 日志文件巨大撑满 /var
5. 删除大文件后空间未释放（进程仍占用）

## 三、可能原因

| 类别 | 具体原因 |
|---|---|
| 日志 | /var/log 日志轮转失效、journal 无上限增长 |
| 临时文件 | /tmp 堆积、应用临时文件未清理 |
| 应用 | 核心转储（core dump）、上传文件、备份堆积 |
| 删除未释放 | 文件被删除但进程仍持有句柄 |
| inode | 大量小文件耗尽 inode |

## 四、排查步骤

1. **确认整体使用率**：
   ```bash
   df -h
   df -i          # 检查 inode
   ```
2. **定位大目录**：
   ```bash
   sudo du -h --max-depth=2 / 2>/dev/null | sort -rh | head -20
   ```
3. **重点检查日志**：
   ```bash
   sudo du -sh /var/log/*
   sudo journalctl --disk-usage
   ```
4. **检查已删除但未释放的文件**：
   ```bash
   sudo lsof +L1 | head -20
   ```
5. **找大文件**：
   ```bash
   sudo find / -xdev -type f -size +500M 2>/dev/null
   ```

## 五、处理方法

> 清理生产机日志前先确认无需保留；重要日志先归档再清理。

```bash
# journal 日志限制到 200M（长期方案：/etc/systemd/journald.conf 配置 SystemMaxUse）
sudo journalctl --vacuum-size=200M

# 清理旧日志（保留最近 7 天）
sudo find /var/log -type f -name "*.gz" -mtime +7 -delete

# 已删除未释放：重启对应进程（或 truncate 而非 rm）
sudo truncate -s 0 /var/log/大文件.log

# core dump 限制（长期方案）
echo "kernel.core_pattern=|/bin/false" | sudo tee /etc/sysctl.d/60-core.conf
```

- inode 耗尽：找出小文件密集目录清理（常见于 session/缓存文件）
- 长期方案：配置日志轮转（logrotate）、监控磁盘告警

## 六、验证方法

1. `df -h` 使用率回落到安全水位（< 80%）
2. 写入测试：`touch /tmp/test` 成功
3. 服务恢复正常

## 七、安全注意事项

- 清理前确认文件归属与用途，避免误删审计日志
- 生产环境用 `truncate` 替代 `rm` 处理被占用日志
- 磁盘使用率超过 80% 应触发告警（见监控告警文档）
- 清理操作记录到运维日志

## 八、参考资料

- `man logrotate`
- `man journalctl`
- systemd 文档：journald.conf
