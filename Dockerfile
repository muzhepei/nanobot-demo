# ChatBI 股票助手 — 单仓库容器镜像
#
# 构建（在 chatbi-stock 目录内）:
#   docker build -t chatbi-stock:latest .
#
# 运行:
#   docker run -p 7860:7860 --env-file .env chatbi-stock:latest

FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    GRADIO_SERVER_NAME=0.0.0.0 \
    GRADIO_SERVER_PORT=7860

# 图表中文渲染（Linux 无微软雅黑，用 Noto / 文泉驿）
RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-noto-cjk \
    fonts-wqy-zenhei \
    fontconfig \
    && rm -rf /var/lib/apt/lists/* \
    && fc-cache -f

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip \
    && pip install -r requirements.txt

COPY . .

EXPOSE 7860

CMD ["python", "gradio_app.py"]
