"""Linux 认证日志（auth.log）分析工具：SSH 成功/失败、sudo 使用、可疑来源。

支持传入日志文本（POST /api/analyze/linux-log），
不传则分析内置示例 data/sample_linux_auth.log。
"""

import re
from collections import Counter
from pathlib import Path

from backend.config import DATA_DIR

_FAILED_RE = re.compile(
    r"^\w+\s+\d+\s+[\d:]+\s+\S+\s+sshd\[\d+\]:\s+"
    r"Failed password for (?:invalid user )?(?P<user>\S+) from (?P<ip>[\d.]+) port \d+"
)
_ACCEPTED_RE = re.compile(
    r"^\w+\s+\d+\s+[\d:]+\s+\S+\s+sshd\[\d+\]:\s+"
    r"Accepted (?:password|publickey) for (?P<user>\S+) from (?P<ip>[\d.]+) port \d+"
)
_SUDO_RE = re.compile(
    r"^\w+\s+\d+\s+[\d:]+\s+\S+\s+sudo:\s+(?P<user>\S+)\s+:.*COMMAND=(?P<command>.+)"
)


def analyze_linux_log(content: str | None = None) -> dict:
    """分析 auth.log 文本；content 为空时读取内置示例日志。"""
    if content is None:
        path = DATA_DIR / "sample_linux_auth.log"
        content = Path(path).read_text(encoding="utf-8", errors="ignore")

    failed_by_user: Counter[str] = Counter()
    failed_by_ip: Counter[str] = Counter()
    success_by_user: Counter[str] = Counter()
    sudo_commands: list[dict] = []
    events: list[dict] = []

    for line in content.splitlines():
        line = line.rstrip()
        if not line:
            continue
        m = _FAILED_RE.match(line)
        if m:
            user, ip = m.group("user"), m.group("ip")
            failed_by_user[user] += 1
            failed_by_ip[ip] += 1
            events.append({"type": "ssh_failed", "user": user, "ip": ip})
            continue
        m = _ACCEPTED_RE.match(line)
        if m:
            user, ip = m.group("user"), m.group("ip")
            success_by_user[user] += 1
            events.append({"type": "ssh_success", "user": user, "ip": ip})
            continue
        m = _SUDO_RE.match(line)
        if m:
            entry = {"user": m.group("user"), "command": m.group("command").strip()}
            sudo_commands.append(entry)
            events.append({"type": "sudo", **entry})

    # 可疑来源：同一 IP 失败 >= 3 次，且其后出现成功登录（暴力破解成功特征）
    suspicious: list[dict] = []
    for ip, n in failed_by_ip.most_common():
        if n >= 3:
            success_after = any(
                e["type"] == "ssh_success" and e["ip"] == ip for e in events
            )
            suspicious.append({"ip": ip, "failed_count": n, "success_after_failures": success_after})

    return {
        "ssh_success_total": sum(success_by_user.values()),
        "ssh_failed_total": sum(failed_by_user.values()),
        "sudo_total": len(sudo_commands),
        "failed_by_user": dict(failed_by_user.most_common(10)),
        "failed_by_ip": dict(failed_by_ip.most_common(10)),
        "success_by_user": dict(success_by_user.most_common(10)),
        "sudo_commands": sudo_commands[:20],
        "suspicious_sources": suspicious,
        "events": events[:100],
    }
