# ImageLive

ImageLive 是一个面向活动现场的开源图片直播平台，包含公开活动页面、图片上传与审核、账号管理和人脸检索功能。

项目采用 React + Next.js 前端、Python + FastAPI 后端和 MySQL 数据库，使用 GPL-3.0 协议发布。

## 服务入口

- 前端默认端口：`443`（标准 HTTPS）
- 后端默认端口：`444`
- 管理入口：`/admin`
- 后端 API 文档：`/docs`

## 配置

前端配置通过环境变量提供，示例见 `frontend/.env.example`。生产环境至少应设置：

```bash
NEXT_PUBLIC_BACKEND_URL=https://image.alany47.com:444
```

后端配置通过环境变量提供，示例见 `backend/.env.example`。生产环境至少应设置 MySQL 密码、Cookie 域名和前后端来源：

```bash
MYSQL_PASSWORD=change-me
MYSQL_HOST=db.alany47.com
COOKIE_DOMAIN=image.alany47.com
COOKIE_SECURE=true
AUTH_SECRET=replace-with-a-long-random-secret
BACKEND_ORIGIN=https://image.alany47.com:444
FRONTEND_ORIGIN=https://image.alany47.com
```

## 活动可见性

- `public`（公开）：显示在所有访客首页，任何人都可访问。
- `unlisted`（不公开）：新活动的默认值。访客需通过后台生成的分享链接首次进入；授权会保存在该浏览器中，之后活动也会显示在其首页。
- `private`（私密）：访客无法访问，已有的不公开访问授权也会立即失效；后台仍可管理活动与图片。

后端启动时会幂等补充可见性、分享凭证及浏览器授权表，不会重建或清空已有活动数据。生产环境应配置固定且保密的 `AUTH_SECRET`，修改该值会使已有管理员登录失效。

## 本地开发

```bash
cd frontend
npm install
npm run dev
```

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 444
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
