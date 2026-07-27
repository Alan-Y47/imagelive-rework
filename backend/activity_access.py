"""Activity visibility, share-link grants, and public access checks."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from urllib.parse import quote, urlencode

from fastapi import HTTPException, Request, Response
from jose import JWTError, jwt

import mysql_queries
from config import config


VISIBILITIES = {"public", "unlisted", "private"}
VISITOR_COOKIE = "activity_visitor"
VISITOR_MAX_AGE = 365 * 24 * 60 * 60


def ensure_activity_access_schema() -> None:
    """Apply the additive production migration without rebuilding existing data."""
    columns = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT COLUMN_NAME
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'activities'
          AND COLUMN_NAME IN ('visibility', 'share_token')
        """,
    )
    column_names = {row[0] for row in (columns or [])}
    if "visibility" not in column_names:
        mysql_queries.query(
            mysql_queries.connection,
            """
            ALTER TABLE activities
            ADD COLUMN visibility ENUM('public', 'unlisted', 'private')
                NOT NULL DEFAULT 'unlisted' AFTER location
            """,
        )
    if "share_token" not in column_names:
        mysql_queries.query(
            mysql_queries.connection,
            """
            ALTER TABLE activities
            ADD COLUMN share_token VARCHAR(64)
                CHARACTER SET ascii COLLATE ascii_bin NULL AFTER visibility
            """,
        )

    indexes = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT INDEX_NAME
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'activities'
          AND INDEX_NAME = 'uq_activities_share_token'
        """,
    )
    if not indexes:
        mysql_queries.query(
            mysql_queries.connection,
            "ALTER TABLE activities ADD UNIQUE KEY uq_activities_share_token (share_token)",
        )

    missing_tokens = mysql_queries.query(
        mysql_queries.connection,
        "SELECT id FROM activities WHERE share_token IS NULL OR share_token = ''",
    )
    for (activity_id,) in missing_tokens or []:
        mysql_queries.query(
            mysql_queries.connection,
            "UPDATE activities SET share_token = %s WHERE id = %s",
            (secrets.token_urlsafe(32), activity_id),
        )

    grant_table = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT TABLE_NAME FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'activity_access_grants'
        """,
    )
    if not grant_table:
        mysql_queries.query(
            mysql_queries.connection,
            """
            CREATE TABLE activity_access_grants (
                visitor_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
                activity_id INT NOT NULL,
                granted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                last_seen TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                    ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (visitor_hash, activity_id),
                KEY idx_activity_access_activity (activity_id),
                CONSTRAINT activity_access_activity_fk
                    FOREIGN KEY (activity_id) REFERENCES activities(id)
                    ON DELETE CASCADE ON UPDATE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """,
        )


def new_share_token() -> str:
    return secrets.token_urlsafe(32)


def get_activity(name: str) -> dict | None:
    rows = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT id, name, visibility, share_token, cover_token, cover_extension
        FROM activities
        WHERE name = %s
        LIMIT 1
        """,
        (name,),
    )
    if not rows:
        return None
    (
        activity_id,
        activity_name,
        visibility,
        share_token,
        cover_token,
        cover_extension,
    ) = rows[0]
    return {
        "id": int(activity_id),
        "name": activity_name,
        "visibility": visibility,
        "share_token": share_token,
        "cover_token": cover_token,
        "cover_extension": cover_extension,
    }


def get_photo_activity(photo_id: str | int) -> dict | None:
    rows = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT activities.id, activities.name, activities.visibility, activities.share_token,
               photos.state, photos.media_token, photos.media_extension
        FROM photos
        JOIN activities ON activities.name = photos.activity_name
        WHERE photos.id = %s
        LIMIT 1
        """,
        (str(photo_id).split(".")[0],),
    )
    if not rows:
        return None
    (
        activity_id,
        name,
        visibility,
        share_token,
        photo_state,
        media_token,
        media_extension,
    ) = rows[0]
    return {
        "id": int(activity_id),
        "name": name,
        "visibility": visibility,
        "share_token": share_token,
        "photo_state": photo_state,
        "media_token": media_token,
        "media_extension": media_extension,
    }


def visitor_digest(request: Request) -> str | None:
    visitor = request.cookies.get(VISITOR_COOKIE, "")
    if not 20 <= len(visitor) <= 128:
        return None
    return hashlib.sha256(visitor.encode("utf-8")).hexdigest()


def is_staff_request(request: Request) -> bool:
    token = request.cookies.get("access_token") or request.cookies.get("jwt")
    if not token:
        return False
    try:
        username = jwt.decode(token, config["auth_secret"], algorithms=["HS256"]).get("sub")
    except JWTError:
        return False
    if not username:
        return False
    rows = mysql_queries.query(
        mysql_queries.connection,
        "SELECT auth FROM users WHERE name = %s",
        (username,),
    )
    return bool(rows and rows[0][0] in {"contributer", "admin"})


def has_activity_grant(request: Request, activity_id: int) -> bool:
    digest = visitor_digest(request)
    if digest is None:
        return False
    rows = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT 1 FROM activity_access_grants
        WHERE visitor_hash = %s AND activity_id = %s
        """,
        (digest, activity_id),
    )
    return bool(rows)


def can_access_activity(request: Request, activity: dict, allow_staff: bool = True) -> bool:
    visibility = activity["visibility"]
    if visibility == "public":
        return True
    if allow_staff and is_staff_request(request):
        return True
    if visibility == "private":
        return False
    return visibility == "unlisted" and has_activity_grant(request, activity["id"])


def require_activity_access(
    request: Request,
    activity: dict | None,
    *,
    allow_staff: bool = True,
) -> dict:
    # Deliberately use the same response for missing and inaccessible activities.
    if activity is None or not can_access_activity(request, activity, allow_staff=allow_staff):
        raise HTTPException(status_code=404, detail="活动不存在或暂时不可访问")
    return activity


def require_photo_access(request: Request, activity: dict | None) -> dict:
    if activity is None:
        raise HTTPException(status_code=404, detail="图片不存在")
    if activity.get("photo_state") != "approved" and not is_staff_request(request):
        raise HTTPException(status_code=404, detail="图片不存在")
    return require_activity_access(request, activity)


def grant_activity_from_share(
    request: Request,
    response: Response,
    activity: dict,
    share_token: str,
) -> bool:
    """Validate an unlisted share token and persist this browser's grant."""
    if activity["visibility"] != "unlisted" or not activity.get("share_token"):
        return False
    if not hmac.compare_digest(activity["share_token"], share_token or ""):
        return False

    visitor = request.cookies.get(VISITOR_COOKIE)
    if not visitor or not 20 <= len(visitor) <= 128:
        visitor = secrets.token_urlsafe(32)
    digest = hashlib.sha256(visitor.encode("utf-8")).hexdigest()
    mysql_queries.query(
        mysql_queries.connection,
        """
        INSERT INTO activity_access_grants (visitor_hash, activity_id)
        VALUES (%s, %s)
        ON DUPLICATE KEY UPDATE last_seen = CURRENT_TIMESTAMP
        """,
        (digest, activity["id"]),
    )
    response.set_cookie(
        key=VISITOR_COOKIE,
        value=visitor,
        max_age=VISITOR_MAX_AGE,
        httponly=True,
        secure=config["cookie_secure"],
        samesite="none" if config["cookie_secure"] else "lax",
        path="/",
        domain=config["domain"] or None,
    )
    return True


def accessible_activity_ids(request: Request) -> list[int]:
    digest = visitor_digest(request)
    if digest is None:
        return []
    rows = mysql_queries.query(
        mysql_queries.connection,
        "SELECT activity_id FROM activity_access_grants WHERE visitor_hash = %s",
        (digest,),
    )
    return [int(row[0]) for row in (rows or [])]


def activity_share_url(activity: dict) -> str:
    path = f"{config['frontlocation']}/activities/{quote(activity['name'], safe='')}"
    if activity["visibility"] == "unlisted":
        return f"{path}?{urlencode({'share': activity['share_token']})}"
    return path


def mark_private_response(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Vary"] = "Cookie"
