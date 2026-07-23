# ImageLive

ImageLive 是一个面向活动现场的开源图片直播平台，包含公开活动页面、图片上传与审核、账号管理和人脸检索功能。

项目采用 React + Next.js 前端、Python + FastAPI 后端和 MySQL 数据库，使用 GPL-3.0 协议发布。

## 服务入口

- 网站入口：`https://image.alany47.com`（标准 HTTPS 443）
- 管理入口：`/admin`
- 后端 API：同源 `/api`
- 后端 API 文档：`/api/docs`
- 图片入口：`https://media.alany47.com`（标准 HTTPS 443）

## 配置

前端配置通过环境变量提供，示例见 `frontend/.env.example`。生产环境至少应设置：

```bash
NEXT_PUBLIC_BACKEND_URL=/api
```

后端配置通过环境变量提供，示例见 `backend/.env.example`。生产环境至少应设置 MySQL、Cookie、媒体存储和签名参数：

```bash
MYSQL_PASSWORD=change-me
MYSQL_HOST=db.alany47.com
COOKIE_DOMAIN=image.alany47.com
COOKIE_SECURE=true
AUTH_SECRET=replace-with-a-long-random-secret
BACKEND_ORIGIN=https://image.alany47.com/api
FRONTEND_ORIGIN=https://image.alany47.com
MEDIA_STORAGE_ORIGIN=http://127.0.0.1:445/internal-media
MEDIA_STORAGE_USER=imagelive-storage
MEDIA_STORAGE_PASSWORD=replace-with-a-long-random-password
MEDIA_PUBLIC_ORIGIN=https://image.alany47.com/media
MEDIA_URL_SECRET=replace-with-a-long-random-secret
```

## 媒体存储与 CDN

生产部署把原图、缩略图和活动封面写入独立媒体服务器。浏览器不会直接获得存储接口权限：每次读取都先访问 `/api` 完成活动可见性、分享授权和图片审核状态检查，再由后端签发带过期时间的 `media.alany47.com:443` URL。公开活动使用较长有效期，不公开、私密及待审核内容使用短有效期。

`MEDIA_STORAGE_ORIGIN` 是仅允许应用服务器访问的 WebDAV 写入入口；示例中的 `127.0.0.1:445` 由随仓库提供的 Nginx 配置转发到 `https://db.alany47.com:443`，并验证远端证书。`MEDIA_PUBLIC_ORIGIN` 是只读媒体入口：EdgeOne 从 `image.alany47.com:443` 回源，新服务器再通过 HTTPS 443 读取旧服务器上的签名媒体，因此图片仍只占用旧服务器的 1TB 数据盘。生产环境由 Nginx 在 `image.alany47.com:443` 统一反向代理前端、`/api/` 与 `/media/`，Node 与 FastAPI 仅监听回环地址。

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

推荐由 Nginx 统一终止 TLS；前端监听 `127.0.0.1:3000`，后端监听 `127.0.0.1:444`。这样浏览器和 CDN 都只需访问标准 443 端口。

源码仓库：<https://github.com/Alan-Y47/imagelive-rework>
