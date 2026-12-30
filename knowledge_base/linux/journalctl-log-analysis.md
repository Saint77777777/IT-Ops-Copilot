# journalctl 日志分析（systemd 发行版）

## 一、适用环境

- Ubuntu 20.04+ / Debian 11+ / 其他使用 systemd-journald 的发行版
- 适用场景：服务故障排查、登录审计、系统启动问题定位

## 二、常见现象

1. 服务启动失败，但 `systemctl status` 信息太少
2. 需要查看某段时间内的系统日志
3. 重启后日志消失（journal 未持久化）
4. `/var/log` 下找不到对应日志文件
5. journal 占用磁盘空间过大

## 三、可能原因

- 不熟悉 journalctl 的过滤参数，日志量大无从下手
- journald 默认仅 volatile 存储（/run/log/journal），重启即丢
- 日志级别/时间范围没选对
- 磁盘被 journal 占满（默认上限为文件系统 10%）

## 四、排查步骤

1. **看某个服务的日志**（最常用）：
   ```bash
   journalctl -u ssh --no-pager
   journalctl -u nginx -f              # 实时跟踪
   ```
2. **按时间过滤**：
   ```bash
   journalctl --since "2026-12-30 09:00" --until "2026-12-30 10:00"
   journalctl --since "1 hour ago"
   journalctl -b                       # 本次开机以来
   journalctl -b -1                    # 上一次开机
   ```
3. **按级别过滤**：
   ```bash
   journalctl -p err -b                # 本次开机的 err 及以上
   journalctl -p warning..alert -u ssh
   ```
4. **按进程/设备过滤**：
   ```bash
   journalctl _PID=1234
   journalctl -k                       # 内核日志（等价 dmesg）
   ```
5. **搜索关键字**：
   ```bash
   journalctl -u ssh | grep -i "failed\|invalid"
   ```
6. **检查磁盘占用**：
   ```bash
   journalctl --disk-usage
   ```

## 五、处理方法

> 以下为示例命令，生产环境清理日志前先确认保留策略。

```bash
# 开启持久化（重启不丢日志）
sudo mkdir -p /var/log/journal
sudo systemd-tmpfiles --create --prefix /var/log/journal
sudo systemctl restart systemd-journald

# 限制 journal 最大占用（编辑 /etc/systemd/journald.conf）
# SystemMaxUse=500M
# Storage=persistent
sudo systemctl restart systemd-journald

# 立即收缩历史日志
sudo journalctl --vacuum-size=200M
sudo journalctl --vacuum-time=30d
```

## 六、验证方法

1. `journalctl -u 服务名` 能看到目标时间段的日志
2. `journalctl --disk-usage` 显示占用在预期范围内
3. 重启系统后 `journalctl -b -1` 能读到上一次开机的日志（持久化生效）

## 七、安全注意事项

- journal 中可能包含密码、token 等敏感信息（如应用打印了请求体），导出分享前先脱敏
- 不要把 `journalctl` 全量输出直接粘贴到公开渠道
- 清理/vacuum 属于数据删除操作，生产环境需审批并确认保留要求
- 只读查询使用普通用户即可；清理与改配置需要 sudo

## 八、参考资料

- `man journalctl`、`man journald.conf`
- systemd 官方文档：https://www.freedesktop.org/wiki/Software/systemd/
