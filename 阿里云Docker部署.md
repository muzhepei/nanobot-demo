# 在阿里云 ECS 上用 Docker 部署 ChatBI 股票助手

本文说明如何把 **chatbi-stock** 打成镜像并在 ECS 上运行 Gradio 服务。智能体框架 **nanobot** 通过 pip 包 `nanobot-ai` 安装，**无需**再并列 `nanobot-main` 源码目录。

前提：已有可访问的 **MySQL**（库表 `stock_history_prices` 与本地一致；可用 **阿里云 RDS MySQL**）。

---

## 1. 单仓库构建

在 **chatbi-stock** 目录内执行：

```bash
cd chatbi-stock
docker build -t chatbi-stock:latest .
```

或使用 Compose（推荐）：

```bash
cd chatbi-stock
cp .env.example .env    # 填写 DASHSCOPE_API_KEY、MYSQL_* 等
docker compose up -d --build
```

镜像内工作目录为 `/app`，与本地 `python gradio_app.py` 一致。

---

## 2. 阿里云侧准备

1. **ECS**：建议 Ubuntu 22.04 / Alibaba Cloud Linux 3，2 vCPU、4 GB 内存或以上；安装 Docker 与 Docker Compose 插件。
2. **安全组**：入方向放行 **7860**（或 `CHATBI_PUBLISH_PORT`），或反代后的 **80/443**。
3. **RDS MySQL**（推荐）：与 ECS 同 VPC，白名单加入 ECS 私网 IP；`.env` 中填 RDS **内网地址**。
4. **密钥**：`DASHSCOPE_API_KEY`（或 `API_KEY`）；按需 `TUSHARE_TOKEN`、`TAVILY_API_KEY`。

---

## 3. 上传代码到 ECS

将 **chatbi-stock** 整个目录上传到 ECS（示例 `/opt/chatbi-stock`），无需 `nanobot-main`：

```text
/opt/chatbi-stock/
  Dockerfile
  docker-compose.yml
  .env
  agent.py
  ...
```

---

## 4. 使用 Compose 运行（推荐）

```bash
cd /opt/chatbi-stock
cp .env.example .env
# 编辑 .env
docker compose up -d --build
```

浏览器访问：`http://<ECS公网IP>:7860`。

说明：

- `GRADIO_SERVER_NAME` 在 Dockerfile 中默认为 `0.0.0.0`。
- Compose 挂载命名卷到 `sessions` 与 `image_show`。

---

## 5. 不用 Compose、直接 docker run

```bash
docker run -d --name chatbi \
  -p 7860:7860 \
  --env-file /opt/chatbi-stock/.env \
  -v chatbi_sessions:/app/sessions \
  -v chatbi_images:/app/image_show \
  --restart unless-stopped \
  chatbi-stock:latest
```

---

## 6. 生产环境建议

1. **HTTPS**：ECS 前加 ALB 或 Nginx/Caddy 反代到 `127.0.0.1:7860`。
2. **鉴权**：Gradio 默认无登录；公网应加 Basic Auth、VPN 或内网 IP 限制。
3. **资源**：ARIMA / 绘图占 CPU；多用户可考虑限流或扩容。
4. **镜像仓库**：`docker tag` + `docker push` 到 **ACR**，生产 `docker pull` 部署。

---

## 7. 常见问题

| 现象 | 处理 |
|------|------|
| 浏览器连不上 | 安全组放行端口；确认 `GRADIO_SERVER_NAME=0.0.0.0`。 |
| 连不上 MySQL | RDS 白名单含 ECS IP；`MYSQL_HOST` 用内网地址。 |
| 图表中文方框 | 镜像已装 Noto/WenQuanYi。 |
| 启动报 No module named nanobot | 重新构建镜像，确认 `requirements.txt` 含 `nanobot-ai` 且 `pip install` 成功。 |
| 开发时用本地 nanobot 源码 | 设置环境变量 `NANOBOT_ROOT=/path/to/nanobot-main`（可选，生产不必设）。 |

---

## 8. 与本仓库其它文件的关系

- 业务与工具说明：`AGENTS.md`、`项目结构与功能说明.md`
- 环境变量：`.env.example`
- **已废弃**：`docker-compose.stack.example.yml`（旧版双目录 + `nanobot-main` 并列构建）
