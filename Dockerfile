# IT Ops Copilot — FastAPI 只读工具层镜像
# 构建: docker build -t itops-tool-api .
# 运行: docker run -p 8000:8000 -e TOOL_API_TOKEN=xxx itops-tool-api

FROM python:3.12-slim

WORKDIR /app

# 先装依赖（利用层缓存）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 拷贝应用与模拟数据
COPY backend ./backend
COPY data ./data

# 非 root 用户运行
RUN useradd -r -u 1000 appuser && chown -R appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
