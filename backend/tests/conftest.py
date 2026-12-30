"""pytest 全局配置：在导入应用前固定测试用 Token。"""

import os

os.environ["TOOL_API_TOKEN"] = "test-token"
