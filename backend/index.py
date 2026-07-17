from fastapi import APIRouter, HTTPException, Request, Response

import mysql_queries
from activity_access import (
    accessible_activity_ids,
    activity_share_url,
    get_activity,
    get_photo_activity,
    grant_activity_from_share,
    mark_private_response,
    require_activity_access,
    require_photo_access,
)
from stats import record_activity_view


router = APIRouter()


@router.get("/frontgetactivities")
async def frontgetactivities(request: Request, response: Response):
    """Return public activities plus unlisted activities granted to this browser."""
    granted_ids = accessible_activity_ids(request)
    params: tuple = ()
    grant_clause = ""
    if granted_ids:
        placeholders = ", ".join(["%s"] * len(granted_ids))
        grant_clause = f" OR (visibility = 'unlisted' AND id IN ({placeholders}))"
        params = tuple(granted_ids)
    result = mysql_queries.query(
        mysql_queries.connection,
        f"""
        SELECT name, label, date, views, likes, shares, location, visibility
        FROM activities
        WHERE visibility = 'public' {grant_clause}
        ORDER BY date DESC, id DESC
        """,
        params,
    )
    mark_private_response(response)
    return result or []


@router.get("/frontgetactivity/{name}")
async def frontgetactivity(request: Request, response: Response, name: str, share: str | None = None):
    """Open an activity; a valid unlisted share token persists browser access."""
    activity = get_activity(name)
    if activity is None:
        raise HTTPException(status_code=404, detail="活动不存在或暂时不可访问")

    granted = bool(share) and grant_activity_from_share(request, response, activity, share)
    if not granted:
        require_activity_access(request, activity, allow_staff=False)

    result = mysql_queries.query(
        mysql_queries.connection,
        """
        SELECT name, label, date, views, likes, shares, location, visibility
        FROM activities WHERE id = %s
        """,
        (activity["id"],),
    )
    mark_private_response(response)
    return result


@router.get("/likeactivity")
async def likeactivity(request: Request, name: str):
    if request.headers.get("isYouABrowser", "").lower() != "yes":
        raise HTTPException(status_code=403, detail="小爬虫还想刷赞？我设的第一关都没过")
    require_activity_access(request, get_activity(name), allow_staff=False)
    result = mysql_queries.query(
        mysql_queries.connection,
        "UPDATE activities SET likes = likes + 1 WHERE name = %s",
        (name,),
    )
    if not result:
        raise HTTPException(status_code=500, detail="数据库错误")
    return {"success": True}


@router.get("/likeimage")
async def likeimage(request: Request, id: int):
    if request.headers.get("isYouABrowser", "").lower() != "yes":
        raise HTTPException(status_code=403, detail="小爬虫还想刷赞？我设的第一关都没过")
    require_photo_access(request, get_photo_activity(id))
    result = mysql_queries.query(
        mysql_queries.connection,
        "UPDATE photos SET likes = likes + 1 WHERE id = %s",
        (id,),
    )
    if not result:
        raise HTTPException(status_code=500, detail="数据库错误")
    return {"success": True}


@router.get("/seeActivity")
async def see_activity(request: Request, name: str):
    require_activity_access(request, get_activity(name), allow_staff=False)
    result = mysql_queries.query(
        mysql_queries.connection,
        "UPDATE activities SET views = views + 1 WHERE name = %s",
        (name,),
    )
    if not result:
        raise HTTPException(status_code=500, detail="数据库错误")
    record_activity_view(name)
    return {"success": True}


@router.get("/shareActivity")
@router.post("/shareActivity")
async def share_activity(request: Request, name: str):
    activity = require_activity_access(request, get_activity(name))
    if activity["visibility"] == "private":
        raise HTTPException(status_code=403, detail="私密活动不能生成访客分享链接")
    result = mysql_queries.query(
        mysql_queries.connection,
        "UPDATE activities SET shares = shares + 1 WHERE id = %s",
        (activity["id"],),
    )
    if not result:
        raise HTTPException(status_code=500, detail="数据库错误")
    return {"success": True, "share_url": activity_share_url(activity)}
