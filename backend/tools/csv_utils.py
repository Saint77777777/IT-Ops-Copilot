"""CSV 读取与字段解析的公共工具（标准库实现，不引入 pandas）。"""

import csv
from datetime import datetime
from pathlib import Path


def read_csv(path: Path) -> list[dict[str, str]]:
    """读取 UTF-8（兼容 BOM）CSV 文件，返回字典列表。"""
    if not path.exists():
        raise FileNotFoundError(f"数据文件不存在: {path}")
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def parse_date(value: str | None) -> datetime | None:
    """解析 CSV 中的日期字段；空值或非法值返回 None。"""
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None
