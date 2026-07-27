import os

from fastapi import FastAPI
import mysql_queries
import login
import account
import activity
import imageupload
import imagedownload
import imagemanage
import index
import stats
import activity_access
import media_records
from config import config


app = FastAPI(root_path=os.getenv("ROOT_PATH", "").rstrip("/"))

app.include_router(login.router)
app.include_router(account.router)
app.include_router(activity.router)
app.include_router(imageupload.router)
app.include_router(imagedownload.router)
app.include_router(imagemanage.router)
app.include_router(index.router)
app.include_router(stats.router)

# 根据部署配置允许前端和本地开发来源
from fastapi.middleware.cors import CORSMiddleware

allowed_origins = list(dict.fromkeys(filter(None, [
    config["frontlocation"],
    config["location"],
    config["frontlocation2"],
    config["frontlocation3"],
    "http://localhost:443",
    "https://localhost",
])))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=[
        "Content-Type",
        "Accept",
        "Authorization",
        "Origin",
        "X-Requested-With",
        "Cookie",
        "isYouABrowser",
        "Access-Control-Allow-Origin",
        "Set-Cookie",
        "Cache-Control",
        "Pragma",
    ],
    max_age=3600,
)


sql_connection = mysql_queries.connect()
if len(config["auth_secret"]) < 32:
    raise RuntimeError("AUTH_SECRET must be set to a stable secret of at least 32 characters")


def ensure_schema_once():
    lock = mysql_queries.query(
        mysql_queries.connection,
        "SELECT GET_LOCK('imagelive_schema_migration', 60)",
    )
    if not lock or lock[0][0] != 1:
        raise RuntimeError("Could not acquire the ImageLive schema migration lock")
    try:
        activity_access.ensure_activity_access_schema()
        stats.ensure_stats_schema()
        media_records.ensure_media_schema()
    finally:
        mysql_queries.query(
            mysql_queries.connection,
            "SELECT RELEASE_LOCK('imagelive_schema_migration')",
        )


ensure_schema_once()


@app.get("/")
def read_root():
    return {"Hello": "World"}
