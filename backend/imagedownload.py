import mimetypes

import mysql_queries
from account import get_user_auth
from activity_access import (
    get_activity,
    get_photo_activity,
    mark_private_response,
    require_activity_access,
    require_photo_access,
)
from config import config
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from jose import JWTError, jwt
from media_storage import (
    MediaStorage,
    get_media_storage,
    thumbnail_key,
)
from stats import (
    download_rate_limiter,
    get_client_key,
    get_download_limit_mbps,
    record_activity_traffic,
)

router = APIRouter()


def find_original_file(photo_id: str):
    clean_id = photo_id.split(".")[0]
    key, extension = get_media_storage().find_original(clean_id)
    return clean_id, key, extension


def media_response(
    storage: MediaStorage,
    key: str,
    activity: dict,
    *,
    download: bool = False,
):
    size = storage.size(key)
    record_activity_traffic(activity["name"], size)
    if storage.remote:
        response = RedirectResponse(
            storage.public_url(
                key,
                private=activity["visibility"] != "public",
                download=download,
            ),
            status_code=307,
        )
        mark_private_response(response)
        return response

    headers = {"Cache-Control": "private, no-store", "Vary": "Cookie"}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{key.rsplit("/", 1)[-1]}"'
    return FileResponse(storage.local_path(key), headers=headers)


@router.get("/getImagesBackend")
async def get_images_backend(request: Request):
    selected_activity = request.query_params.get("selectedActivity")
    access_token = request.cookies.get("access_token") or request.cookies.get("jwt")
    if access_token is None:
        raise HTTPException(status_code=400, detail="未登录")
    try:
        payload = jwt.decode(access_token, config["auth_secret"], algorithms=["HS256"])
        username: str = payload.get("sub")
        auth = await get_user_auth(username)
        if auth not in ("contributer", "admin"):
            raise HTTPException(status_code=400, detail="权限不足")

        result = mysql_queries.query(
            mysql_queries.connection,
            "SELECT * FROM photos WHERE activity_name = %s",
            (selected_activity,),
        )
        images = []
        storage = get_media_storage()
        for photo in result or []:
            photo_id = str(photo[0])
            key, _ = storage.find_original(photo_id)
            if key:
                images.append(
                    {
                        "id": photo_id,
                        "url": f"/thumbnail/{photo_id}",
                        "upload_time": photo[2].strftime("%Y-%m-%d %H:%M:%S"),
                        "uploader": photo[3],
                        "state": photo[4],
                        "reviewer": photo[6],
                    }
                )
        return {"success": True, "images": images}
    except JWTError:
        raise HTTPException(status_code=400, detail="未登录")


@router.get("/getImagesFrontend/{selectedActivity}")
async def get_images_frontend(
    request: Request,
    response: Response,
    selectedActivity: str,
):
    require_activity_access(request, get_activity(selectedActivity), allow_staff=False)
    mark_private_response(response)
    result = mysql_queries.query(
        mysql_queries.connection,
        "SELECT * FROM photos WHERE activity_name = %s AND state = 'approved'",
        (selectedActivity,),
    )
    images = []
    storage = get_media_storage()
    for photo in result or []:
        photo_id = str(photo[0])
        key, _ = storage.find_original(photo_id)
        if key:
            images.append(
                {
                    "id": photo_id,
                    "url": f"/thumbnail/{photo_id}",
                    "upload_time": photo[2].strftime("%Y-%m-%d %H:%M:%S"),
                    "uploader": photo[3],
                    "state": photo[4],
                    "reviewer": photo[6],
                }
            )
    return {"success": bool(images), "images": images}


@router.get("/image/{photo_id}")
async def get_image(request: Request, photo_id: str):
    activity = require_photo_access(request, get_photo_activity(photo_id))
    _, key, _ = find_original_file(photo_id)
    if key:
        storage = get_media_storage()
        return media_response(storage, key, activity)
    raise HTTPException(status_code=404, detail="图片不存在")


@router.get("/imagedownload/{photo_id}")
async def download_image(request: Request, photo_id: str):
    activity = require_photo_access(request, get_photo_activity(photo_id))
    clean_id, key, extension = find_original_file(photo_id)
    if not key:
        raise HTTPException(status_code=404, detail="图片不存在")

    storage = get_media_storage()
    if storage.remote:
        return media_response(storage, key, activity, download=True)

    file_path = storage.local_path(key)
    activity_name = activity["name"]
    client_key = get_client_key(request)
    limit_mbps = get_download_limit_mbps()
    bytes_per_second = limit_mbps * 1_000_000 / 8
    chunk_size = 256 * 1024

    async def stream_file():
        bytes_sent = 0
        try:
            with file_path.open("rb") as source:
                while chunk := source.read(chunk_size):
                    await download_rate_limiter.wait_for_slot(
                        client_key, len(chunk), bytes_per_second
                    )
                    bytes_sent += len(chunk)
                    yield chunk
        finally:
            record_activity_traffic(activity_name, bytes_sent)

    return StreamingResponse(
        stream_file(),
        media_type=mimetypes.guess_type(file_path)[0] or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{clean_id}{extension}"',
            "Content-Length": str(file_path.stat().st_size),
            "X-Download-Limit-Mbps": str(limit_mbps),
            "Cache-Control": "private, no-store",
            "Vary": "Cookie",
        },
    )


@router.get("/thumbnail/{photo_id}")
async def get_thumbnail(request: Request, photo_id: str):
    clean_id = photo_id.split(".")[0]
    activity = require_photo_access(request, get_photo_activity(clean_id))
    storage = get_media_storage()
    key = thumbnail_key(clean_id)
    if storage.exists(key):
        return media_response(storage, key, activity)
    raise HTTPException(status_code=404, detail="缩略图不存在")


@router.get("/getCoverImage")
async def get_cover_image(request: Request):
    selected_activity = request.query_params.get("selectedActivity")
    activity = require_activity_access(request, get_activity(selected_activity))
    storage = get_media_storage()
    key = storage.find_cover(selected_activity)
    if key:
        return media_response(storage, key, activity)
    raise HTTPException(status_code=404, detail="图片不存在")


@router.get("/getImagesize")
async def get_imagesize(request: Request):
    image_id = request.query_params.get("imageId")
    require_photo_access(request, get_photo_activity(image_id))
    _, key, _ = find_original_file(image_id)
    if key:
        return {"size": get_media_storage().size(key) / 1024}
    raise HTTPException(status_code=404, detail="图片不存在")
