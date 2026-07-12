from fastapi import FastAPI
import mysql_queries
import login
import account
import activity
import imageupload
import imagedownload
import imagemanage
import index
import facescan
import stats
from config import config


app = FastAPI()

app.include_router(login.router)
app.include_router(account.router)
app.include_router(activity.router)
app.include_router(imageupload.router)
app.include_router(imagedownload.router)
app.include_router(imagemanage.router)
app.include_router(index.router)
app.include_router(facescan.router)
app.include_router(stats.router)

# 根据部署配置允许前端和本地开发来源
from fastapi.middleware.cors import CORSMiddleware

allowed_origins = list(dict.fromkeys(filter(None, [
    config["frontlocation"],
    config["location"],
    config["frontlocation2"],
    config["frontlocation3"],
    "http://localhost:47839",
    "https://localhost:47839",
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
stats.ensure_stats_schema()


@app.get("/")
def read_root():
    return {"Hello": "World"}
