# systemd 服务启动失败排查（Ubuntu/Linux）

> 关键词：systemd 服务启动失败、服务启动失败、unit not found、start request repeated too quickly

## 一、适用环境

- Ubuntu 20.04+ / Debian 11+ / 其他 systemd 发行版
- 适用场景：服务启动失败、开机自启配置、自定义服务、服务状态检查

## 二、常见现象

1. `systemctl start xxx` 报 `Failed to start xxx.service`
2. 服务状态显示 `active (exited)` 但功能不正常
3. 服务重启后没有自启
4. 修改了服务文件但配置不生效
5. `systemctl status` 显示 `failed (Result: exit-code)`

## 三、可能原因

- 服务程序本身报错退出（看日志定位）
- Unit 文件语法错误或路径不对
- 修改 unit 文件后未执行 `daemon-reload`
- 依赖服务未启动
- 资源限制（内存、文件句柄）触发 OOM / limit
- 开机自启用错参数（`enable` vs `enable --now`）

## 四、排查步骤

1. **查看状态与最近日志**：
   ```bash
   systemctl status 服务名
   journalctl -u 服务名 -n 50 --no-pager
   ```
2. **确认是否自启**：
   ```bash
   systemctl is-enabled 服务名
   systemctl is-active 服务名
   ```
3. **列出所有失败的服务**：
   ```bash
   systemctl list-units --failed
   ```
4. **检查 unit 文件内容与实际加载的是否一致**：
   ```bash
   systemctl cat 服务名        # 显示实际加载的 unit 文件路径与内容
   systemd-analyze verify 服务名  # 语法检查
   ```
5. **检查依赖**：
   ```bash
   systemctl list-dependencies 服务名
   ```

## 五、处理方法

> 以下为示例命令。修改/停用系统服务前请确认影响面，生产环境走变更流程。

```bash
# 常用操作
sudo systemctl start 服务名
sudo systemctl stop 服务名
sudo systemctl restart 服务名
sudo systemctl reload 服务名        # 重载配置（若服务支持）

# 开机自启
sudo systemctl enable 服务名
sudo systemctl enable --now 服务名  # 启动并设为自启
sudo systemctl disable 服务名

# 修改 unit 文件后必须重载
sudo systemctl daemon-reload
sudo systemctl restart 服务名

# 服务启动失败后的定位顺序
systemctl status 服务名
journalctl -u 服务名 -n 100 --no-pager
```

自定义服务最小模板（示例：`/etc/systemd/system/myapp.service`）：

```ini
[Unit]
Description=My Test App
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/myapp
ExecStart=/usr/bin/python3 /opt/myapp/main.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

## 六、验证方法

1. `systemctl is-active 服务名` 返回 active
2. `systemctl is-enabled 服务名` 返回 enabled
3. `journalctl -u 服务名 -n 10` 无新增报错
4. 服务端口在监听：`ss -tlnp | grep 端口`

## 七、安全注意事项

- 不要禁用不认识的系统服务（可能导致系统功能异常）
- 修改 unit 文件前先备份：`sudo cp xxx.service xxx.service.bak`
- 以非 root 用户运行自研服务（unit 中指定 `User=`）
- 生产环境重启服务属于变更操作，需确认业务低峰与回滚方案
- 不要把敏感信息明文写在 unit 文件里（可用 `EnvironmentFile` 配合 600 权限文件）

## 八、参考资料

- `man systemctl`、`man systemd.unit`、`man systemd.service`
- systemd 官方文档：https://www.freedesktop.org/wiki/Software/systemd/
