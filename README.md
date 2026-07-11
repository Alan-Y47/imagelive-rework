# ImageLive

ImageLive 是一个面向活动现场的开源图片直播平台，包含公开活动页面、图片上传与审核、账号管理和人脸检索功能。

项目采用 React + Next.js 前端、Python + FastAPI 后端和 MySQL 数据库，使用 GPL-3.0 协议发布。

## 服务入口

- 前端默认端口：`47839`
- 后端默认端口：`47840`
- 管理入口：`/admin`
- 后端 API 文档：`/docs`

## 配置

前端配置通过环境变量提供，示例见 `frontend/.env.example`。生产环境至少应设置：

```bash
NEXT_PUBLIC_BACKEND_URL=https://image.alany47.com:47840
```

后端配置通过环境变量提供，示例见 `backend/.env.example`。生产环境至少应设置 MySQL 密码、Cookie 域名和前后端来源：

```bash
MYSQL_PASSWORD=change-me
COOKIE_DOMAIN=image.alany47.com
BACKEND_ORIGIN=https://image.alany47.com:47840
FRONTEND_ORIGIN=https://image.alany47.com:47839
```

## 本地开发

```bash
cd frontend
npm install
npm run dev
```

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 47840
```

首次运行前，请创建 MySQL 数据库并导入 `backend/mysql.sql`。

## 生产运行

前端可由 `frontend/server.js` 提供 HTTP 或 HTTPS 服务。后端可运行：

```bash
cd backend
./run.sh
```

若由服务自身终止 TLS，请设置 `TLS_CERT_FILE` 和 `TLS_KEY_FILE`；使用反向代理时可省略。

源码仓库：<https://github.com/Alan-Y47/imagelive-rework>
