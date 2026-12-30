#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""IT Ops Copilot — 开发环境自检脚本（V1.0 / 第 0 步）

用途：
    在开始第 1 周开发前，一键检查当前机器是否满足项目最低环境要求。
    建议在 Windows 与 WSL2 两侧各运行一次，结果可存档到 docs/。

特点：
    * 只使用 Python 标准库，无需预先安装任何第三方包；
    * 任何单项失败都不会中断脚本，最后统一汇总并给出建议；
    * ``--json`` 输出 JSON 结果，便于存档与后续自动化。

运行：
    python scripts/check_env.py
    python scripts/check_env.py --json

退出码：
    0 = 无致命问题（WARN 不影响）；
    1 = 存在致命问题（FAIL），需先修复再继续。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# 检查项配置（与 requirements.txt、第 1 周计划保持一致）
# ---------------------------------------------------------------------------

MIN_PYTHON = (3, 11)        # 说明书 4.1：Python 3.11 或兼容版本
MIN_MEMORY_GB = 8.0         # 自托管 Dify 的实际下限
MIN_DISK_FREE_GB = 25.0     # Dify 镜像 + 数据卷约 20 GB

# 这些包从第 2 周起才用得到；第 1 周缺失只提醒，不阻塞
REQUIRED_PACKAGES = [
    ("fastapi", "第 2 周安装即可"),
    ("pydantic", "第 2 周安装即可"),
    ("uvicorn", "第 2 周安装即可"),
    ("httpx", "第 2 周安装即可"),
    ("jinja2", "第 4 周安装即可"),
    ("multipart", "第 3 周安装即可（pip 包名 python-multipart）"),
]

OPTIONAL_COMMANDS = [
    ("git", "提交与推送代码（必需）"),
    ("docker", "第 2 天部署 Dify 前安装即可"),
]

NETWORK_PROBES = [
    ("github", "https://github.com"),
    ("pypi", "https://pypi.org/simple/"),
]

PASS, WARN, FAIL, SKIP = "PASS", "WARN", "FAIL", "SKIP"


@dataclass
class CheckResult:
    """单项检查结果。"""

    name: str
    status: str
    detail: str = ""


# ---------------------------------------------------------------------------
# 基础信息读取
# ---------------------------------------------------------------------------

def is_wsl() -> bool:
    """判断当前 Python 是否运行在 WSL 内。"""
    proc_version = Path("/proc/version")
    if not proc_version.exists():
        return False
    try:
        return "microsoft" in proc_version.read_text(
            encoding="utf-8", errors="ignore"
        ).lower()
    except OSError:
        return False


def read_total_memory_gb() -> float | None:
    """读取物理内存总量（GB）。Windows 用 ctypes，Linux 读 /proc/meminfo。"""
    if platform.system() == "Windows":
        try:
            import ctypes

            class MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MemoryStatusEx()
            stat.dwLength = ctypes.sizeof(MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return stat.ullTotalPhys / 1024 ** 3
        except Exception:
            return None
    elif platform.system() == "Linux":
        try:
            for line in Path("/proc/meminfo").read_text(
                encoding="utf-8", errors="ignore"
            ).splitlines():
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) / 1024 / 1024  # kB -> GB
        except (OSError, ValueError, IndexError):
            return None
    return None


# ---------------------------------------------------------------------------
# 各检查项
# ---------------------------------------------------------------------------

def check_python() -> CheckResult:
    current = sys.version_info[:2]
    if current >= MIN_PYTHON:
        return CheckResult(
            "python",
            PASS,
            f"Python {platform.python_version()}（要求 >= "
            f"{MIN_PYTHON[0]}.{MIN_PYTHON[1]}）",
        )
    return CheckResult(
        "python",
        FAIL,
        f"Python {platform.python_version()} 低于最低要求 "
        f"{MIN_PYTHON[0]}.{MIN_PYTHON[1]}，请先升级",
    )


def check_os() -> CheckResult:
    return CheckResult(
        "os", PASS, f"{platform.system()} {platform.release()} ({platform.machine()})"
    )


def check_wsl() -> CheckResult:
    if is_wsl():
        return CheckResult("wsl", PASS, "当前运行在 WSL 内")
    if platform.system() == "Windows":
        wsl_exe = shutil.which("wsl.exe")
        if not wsl_exe:
            return CheckResult(
                "wsl", WARN, "未检测到 wsl.exe；第 1 天需安装 WSL2（wsl --install -d Ubuntu-24.04）"
            )
        try:
            proc = subprocess.run([wsl_exe, "-l", "-v"], capture_output=True, timeout=15)
            raw = proc.stdout or b""
            if b"\x00" in raw:  # wsl.exe 在 Windows 上输出 UTF-16LE
                text = raw.decode("utf-16-le", errors="ignore")
            else:
                text = raw.decode("utf-8", errors="ignore")
            distros: list[str] = []
            for line in text.splitlines():
                parts = [p for p in line.split() if p != "*"]
                if len(parts) >= 3 and parts[0] != "NAME":
                    distros.append(parts[0])
            if distros:
                return CheckResult("wsl", PASS, f"已安装发行版：{', '.join(distros)}")
            return CheckResult(
                "wsl", WARN, "wsl.exe 可用但未安装发行版；运行 wsl --install -d Ubuntu-24.04"
            )
        except Exception:
            return CheckResult("wsl", WARN, "wsl.exe 存在，但无法读取发行版列表（可能尚未完成安装）")
    return CheckResult("wsl", SKIP, "非 Windows/WSL 平台，跳过")


def check_memory() -> CheckResult:
    total = read_total_memory_gb()
    if total is None:
        return CheckResult("memory", SKIP, "无法读取内存大小")
    if total >= 15:
        return CheckResult("memory", PASS, f"总内存 {total:.1f} GB，可自托管 Dify + FastAPI")
    if total >= MIN_MEMORY_GB:
        return CheckResult(
            "memory",
            WARN,
            f"总内存 {total:.1f} GB：可自托管 Dify，运行时请关闭大型程序（见规划文档 §5）",
        )
    return CheckResult(
        "memory",
        FAIL,
        f"总内存 {total:.1f} GB，低于自托管 Dify 下限（8 GB）；建议改用 Dify Cloud",
    )


def check_disk() -> CheckResult:
    try:
        free = shutil.disk_usage(Path.home()).free / 1024 ** 3
    except Exception as exc:
        return CheckResult("disk", SKIP, f"无法读取磁盘信息：{exc}")
    if free >= MIN_DISK_FREE_GB:
        return CheckResult("disk", PASS, f"用户目录剩余 {free:.0f} GB（Dify 约需 20 GB）")
    if free >= 10:
        return CheckResult("disk", WARN, f"用户目录剩余 {free:.0f} GB，偏紧")
    return CheckResult("disk", FAIL, f"用户目录剩余 {free:.0f} GB，不足以部署 Dify")


def check_packages() -> list[CheckResult]:
    results = []
    for package, hint in REQUIRED_PACKAGES:
        if importlib.util.find_spec(package) is not None:
            results.append(CheckResult(f"pkg:{package}", PASS, "已安装"))
        else:
            results.append(CheckResult(f"pkg:{package}", WARN, f"未安装（{hint}）"))
    return results


def check_commands() -> list[CheckResult]:
    results = []
    for cmd, purpose in OPTIONAL_COMMANDS:
        exe = shutil.which(cmd)
        if not exe:
            results.append(CheckResult(f"cmd:{cmd}", WARN, f"未安装（{purpose}）"))
            continue
        try:
            proc = subprocess.run(
                [exe, "--version"], capture_output=True, text=True, timeout=10
            )
            first = (proc.stdout or proc.stderr or "").strip().splitlines()
            version = first[0] if first else "已安装"
        except Exception:
            version = "已安装（版本号获取失败）"
        results.append(CheckResult(f"cmd:{cmd}", PASS, version))
    return results


def check_network() -> list[CheckResult]:
    import urllib.request

    results = []
    for name, url in NETWORK_PROBES:
        try:
            request = urllib.request.Request(
                url, method="HEAD", headers={"User-Agent": "it-ops-copilot-env-check/1.0"}
            )
            with urllib.request.urlopen(request, timeout=8) as response:
                results.append(CheckResult(f"net:{name}", PASS, f"HTTP {response.status}"))
        except Exception as exc:
            results.append(
                CheckResult(
                    f"net:{name}",
                    WARN,
                    f"不可达（{exc.__class__.__name__}）；不影响本地开发，仅影响克隆与拉取镜像",
                )
            )
    return results


def run_checks() -> list[CheckResult]:
    results = [check_python(), check_os(), check_wsl(), check_memory(), check_disk()]
    results.extend(check_packages())
    results.extend(check_commands())
    results.extend(check_network())
    return results


# ---------------------------------------------------------------------------
# 输出
# ---------------------------------------------------------------------------

def print_report(results: list[CheckResult]) -> None:
    icon = {PASS: "[PASS]", WARN: "[WARN]", FAIL: "[FAIL]", SKIP: "[SKIP]"}
    line = "=" * 78
    print(line)
    print("IT Ops Copilot — 开发环境自检报告")
    print(f"生成时间：{datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')}")
    print(line)
    for item in results:
        print(f"{icon[item.status]:<7} {item.name:<18} {item.detail}")
    print(line)

    fails = [r for r in results if r.status == FAIL]
    warns = [r for r in results if r.status == WARN]

    if fails:
        print(f"结论：存在 {len(fails)} 个致命问题（FAIL），请先修复再开始第 1 周任务：")
        for item in fails:
            print(f"  - {item.name}: {item.detail}")
    else:
        print(f"结论：可以开始第 1 周任务（{len(warns)} 项提醒见上）。")

    hints = []
    if any(r.name == "wsl" and r.status == WARN for r in results):
        hints.append("安装 WSL2 + Ubuntu-24.04（第 1 天任务）")
    if any(r.name == "cmd:git" and r.status == WARN for r in results):
        hints.append("安装 git（Windows 侧或 WSL 侧均可，建议放 WSL）")
    if any(r.name == "cmd:docker" and r.status == WARN for r in results):
        hints.append("安装 Docker Desktop 并启用 WSL2 集成（第 2 天任务）")
    if any(r.name.startswith("pkg:") and r.status == WARN for r in results):
        hints.append("第 2 周再执行 pip install -r requirements.txt（现在无需安装）")
    if hints:
        print("建议动作：")
        for hint in hints:
            print(f"  - {hint}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="IT Ops Copilot 开发环境自检脚本")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出结果")
    args = parser.parse_args(argv)

    try:  # Windows 控制台中文输出保护
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    results = run_checks()

    if args.json:
        payload = {
            "tool": "it-ops-copilot-env-check",
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "results": [asdict(item) for item in results],
            "fatal_count": sum(1 for item in results if item.status == FAIL),
            "warning_count": sum(1 for item in results if item.status == WARN),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print_report(results)

    return 1 if any(item.status == FAIL for item in results) else 0


if __name__ == "__main__":
    sys.exit(main())
