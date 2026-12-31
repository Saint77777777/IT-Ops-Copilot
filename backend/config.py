"""应用配置：从环境变量（或项目根目录 .env）读取。"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """极简 .env 加载器（避免引入 python-dotenv 依赖；已存在的环境变量优先）。"""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


_load_dotenv(BASE_DIR / ".env")

# 模拟数据目录（默认项目根目录 data/，可用 DATA_DIR 覆盖）
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))

# Dify 调用工具 API 时必须携带的访问令牌（请求头 X-API-Token）
TOOL_API_TOKEN = os.getenv("TOOL_API_TOKEN", "")

# Prometheus 地址（V2.0 监控栈，monitoring/docker-compose.yml 映射 9090 端口）
PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://localhost:9090")
