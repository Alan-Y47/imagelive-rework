import asyncio
from datetime import datetime, timedelta, timezone
from time import monotonic

from fastapi import APIRouter, HTTPException, Request
from jose import JWTError, jwt

import mysql_queries
from account import get_user_auth
from config import config


router = APIRouter()

GRANULARITIES = {
    "1m": 60,
    "5m": 300,
    "30m": 1800,
    "1h": 3600,
    "6h": 21600,
    "1d": 86400,
}

# Keep each chart readable and responsive: never stretch hundreds of empty buckets.
MAX_VISIBLE_BUCKETS = 240


def ensure_stats_schema():
    existing = mysql_queries.query(mysql_queries.connection, """
        SELECT TABLE_NAME FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('app_settings', 'activity_stats')
    """)
    existing_names = {row[0] for row in (existing or [])}
    if 'app_settings' not in existing_names:
        mysql_queries.query(mysql_queries.connection, """
        CREATE TABLE app_settings (
            setting_key VARCHAR(100) NOT NULL,
            setting_value VARCHAR(255) NOT NULL,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                ON UPDATE CURRENT_TIMESTAMP,
            PRIMARY KEY (setting_key)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
    mysql_queries.query(mysql_queries.connection, """
        INSERT INTO app_settings (setting_key, setting_value)
        VALUES ('download_limit_mbps', '50')
        ON DUPLICATE KEY UPDATE setting_key = setting_key
    """)
    if 'activity_stats' not in existing_names:
        mysql_queries.query(mysql_queries.connection, """
        CREATE TABLE activity_stats (
            activity_name VARCHAR(255) COLLATE utf8mb4_unicode_ci NOT NULL,
            bucket_time DATETIME NOT NULL,
            viewers BIGINT UNSIGNED NOT NULL DEFAULT 0,
            traffic_bytes BIGINT UNSIGNED NOT NULL DEFAULT 0,
            PRIMARY KEY (activity_name, bucket_time),
            CONSTRAINT activity_stats_activity_fk
                FOREIGN KEY (activity_name) REFERENCES activities(name)
                ON DELETE CASCADE ON UPDATE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)


async def require_admin(request: Request):
    access_token = request.cookies.get("access_token") or request.cookies.get("jwt")
    if not access_token:
        raise HTTPException(status_code=401, detail="未登录")
    try:
        payload = jwt.decode(access_token, config["auth_secret"], algorithms=["HS256"])
        username = payload.get("sub")
        if not username or await get_user_auth(username) != "admin":
            raise HTTPException(status_code=403, detail="权限不足")
        return username
    except JWTError:
        raise HTTPException(status_code=401, detail="登录已失效")


def record_activity_view(activity_name: str):
    mysql_queries.query(mysql_queries.connection, """
        INSERT INTO activity_stats (activity_name, bucket_time, viewers, traffic_bytes)
        VALUES (%s, DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-%d %H:%i:00'), 1, 0)
        ON DUPLICATE KEY UPDATE viewers = viewers + 1
    """, (activity_name,))


def record_activity_traffic(activity_name: str, byte_count: int):
    if not activity_name or byte_count <= 0:
        return
    mysql_queries.query(mysql_queries.connection, """
        INSERT INTO activity_stats (activity_name, bucket_time, viewers, traffic_bytes)
        VALUES (%s, DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-%d %H:%i:00'), 0, %s)
        ON DUPLICATE KEY UPDATE traffic_bytes = traffic_bytes + %s
    """, (activity_name, int(byte_count), int(byte_count)))


def get_photo_activity(photo_id: str):
    result = mysql_queries.query(
        mysql_queries.connection,
        "SELECT activity_name FROM photos WHERE id = %s",
        (photo_id,),
    )
    return result[0][0] if result else None


def get_download_limit_mbps() -> float:
    result = mysql_queries.query(
        mysql_queries.connection,
        "SELECT setting_value FROM app_settings WHERE setting_key = 'download_limit_mbps'",
    )
    try:
        return max(1.0, float(result[0][0])) if result else 50.0
    except (TypeError, ValueError):
        return 50.0


def get_client_key(request: Request) -> str:
    access_token = request.cookies.get("access_token") or request.cookies.get("jwt")
    if access_token:
        try:
            username = jwt.decode(access_token, config["auth_secret"], algorithms=["HS256"]).get("sub")
            if username:
                return f"user:{username}"
        except JWTError:
            pass
    host = request.client.host if request.client else "unknown"
    return f"ip:{host}"


class AggregateRateLimiter:
    def __init__(self):
        self._next_available = {}
        self._lock = asyncio.Lock()

    async def wait_for_slot(self, client_key: str, byte_count: int, bytes_per_second: float):
        async with self._lock:
            now = monotonic()
            scheduled = max(now, self._next_available.get(client_key, now))
            self._next_available[client_key] = scheduled + (byte_count / bytes_per_second)
            if len(self._next_available) > 4096:
                cutoff = now - 60
                self._next_available = {
                    key: value for key, value in self._next_available.items() if value >= cutoff
                }
        delay = scheduled - now
        if delay > 0:
            await asyncio.sleep(delay)


download_rate_limiter = AggregateRateLimiter()


@router.get("/admin/settings/download-limit")
async def read_download_limit(request: Request):
    await require_admin(request)
    return {"limit_mbps": get_download_limit_mbps()}


@router.put("/admin/settings/download-limit")
async def update_download_limit(request: Request):
    await require_admin(request)
    data = await request.json()
    try:
        limit_mbps = float(data.get("limit_mbps"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="限速值必须是数字")
    if not 1 <= limit_mbps <= 10000:
        raise HTTPException(status_code=400, detail="限速值必须在 1 到 10000 Mbps 之间")
    mysql_queries.query(mysql_queries.connection, """
        INSERT INTO app_settings (setting_key, setting_value)
        VALUES ('download_limit_mbps', %s)
        ON DUPLICATE KEY UPDATE setting_value = %s
    """, (str(limit_mbps), str(limit_mbps)))
    return {"success": True, "limit_mbps": limit_mbps}


@router.get("/admin/activity-stats")
async def activity_stats(request: Request, activity_name: str, granularity: str = "5m"):
    await require_admin(request)
    if granularity not in GRANULARITIES:
        raise HTTPException(status_code=400, detail="不支持的时间粒度")
    seconds = GRANULARITIES[granularity]
    now = datetime.now(timezone.utc)
    bounds = mysql_queries.query(mysql_queries.connection, """
        SELECT MIN(bucket_time), MAX(bucket_time)
        FROM activity_stats
        WHERE activity_name = %s
    """, (activity_name,))
    earliest = bounds[0][0] if bounds and bounds[0] else None
    max_window_start = now - timedelta(seconds=seconds * MAX_VISIBLE_BUCKETS)
    if earliest:
        earliest = earliest.replace(tzinfo=timezone.utc)
        start = max(earliest, max_window_start)
    else:
        # Empty series still gets a compact, useful recent window rather than years of zeros.
        start = now - timedelta(seconds=seconds * min(24, MAX_VISIBLE_BUCKETS))
    result = mysql_queries.query(mysql_queries.connection, """
        SELECT FLOOR(UNIX_TIMESTAMP(bucket_time) / %s) * %s AS bucket_epoch,
               SUM(viewers), SUM(traffic_bytes)
        FROM activity_stats
        WHERE activity_name = %s AND bucket_time >= %s
        GROUP BY bucket_epoch
        ORDER BY bucket_epoch
    """, (seconds, seconds, activity_name, start.replace(tzinfo=None)))

    values = {
        int(row[0]): {"viewers": int(row[1] or 0), "traffic_bytes": int(row[2] or 0)}
        for row in (result or [])
    }
    start_epoch = (int(start.timestamp()) // seconds) * seconds
    end_epoch = (int(now.timestamp()) // seconds) * seconds
    points = []
    for epoch in range(start_epoch, end_epoch + 1, seconds):
        value = values.get(epoch, {"viewers": 0, "traffic_bytes": 0})
        points.append({
            "time": datetime.fromtimestamp(epoch, timezone.utc).isoformat().replace("+00:00", "Z"),
            **value,
        })
    return {"activity_name": activity_name, "granularity": granularity, "points": points}
