import io
import os
import secrets

import mysql_queries
from account import get_user_auth
from config import config
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from jose import JWTError, jwt
from login import hash_password
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener
from activity_access import get_activity, require_activity_access
from media_records import new_media_token
from media_storage import get_media_storage, original_key, thumbnail_key

router = APIRouter()
register_heif_opener()
HEIF_EXTENSIONS = {".heic", ".heif", ".hif"}
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"} | HEIF_EXTENSIONS


async def upload_identity(request: Request) -> tuple[str, str | None]:
    """Return the logged-in uploader, or the safe anonymous guest identity."""
    token = request.cookies.get("access_token") or request.cookies.get("jwt")
    if token:
        try:
            username = jwt.decode(token, config["auth_secret"], algorithms=["HS256"]).get("sub")
            if username and await get_user_auth(username):
                return username, await get_user_auth(username)
        except JWTError:
            pass

    # photos.uploader has a foreign key to users. This account is never listed
    # in administration and has a random bcrypt password, so it cannot log in.
    mysql_queries.query(
        mysql_queries.connection,
        "INSERT INTO users (name, password, auth) VALUES ('guest', %s, 'user') "
        "ON DUPLICATE KEY UPDATE name = name",
        (hash_password(secrets.token_urlsafe(32)),),
    )
    return "guest", None


def storage_extension_for(extension: str) -> str:
    return ".jpg" if extension == ".jpeg" or extension in HEIF_EXTENSIONS else extension


def save_photo(media_token: str, image: Image.Image, original: bytes, extension: str) -> None:
    storage_extension = storage_extension_for(extension)
    thumbnail = image.copy()
    ratio = 1024 / max(thumbnail.size)
    if ratio < 1:
        thumbnail = thumbnail.resize(tuple(int(size * ratio) for size in thumbnail.size), Image.Resampling.LANCZOS)
    if thumbnail.mode not in ("RGB", "RGBA"):
        thumbnail = thumbnail.convert("RGB")
    encoded_thumbnail = io.BytesIO()
    thumbnail.save(encoded_thumbnail, "WEBP", quality=85)

    storage = get_media_storage()
    image_key = original_key(media_token, storage_extension)
    storage.put(
        image_key,
        original,
        "image/jpeg" if storage_extension == ".jpg" else "image/png",
    )
    try:
        storage.put(
            thumbnail_key(media_token),
            encoded_thumbnail.getvalue(),
            "image/webp",
        )
    except Exception:
        storage.delete(image_key)
        raise


@router.post("/uploadImages")
async def upload_images(request: Request, files: list[UploadFile] = File(...), activity_name: str = Form(...)):
    require_activity_access(request, get_activity(activity_name))

    username, auth = await upload_identity(request)
    state = "approved" if auth == "admin" else "justupload"
    uploaded_files: list[int] = []
    failed_files: list[str] = []

    for file in files:
        filename = file.filename or "未命名文件"
        extension = os.path.splitext(filename)[1].lower()
        if extension not in ALLOWED_EXTENSIONS:
            failed_files.append(filename)
            continue
        try:
            contents = await file.read()
            image = ImageOps.exif_transpose(Image.open(io.BytesIO(contents)))
            image.load()
            original = contents
            if extension in HEIF_EXTENSIONS:
                converted = io.BytesIO()
                image.convert("RGB").save(converted, "JPEG", quality=95)
                original = converted.getvalue()

            media_token = new_media_token()
            storage_extension = storage_extension_for(extension)
            inserted = mysql_queries.query(
                mysql_queries.connection,
                """
                INSERT INTO photos (
                    activity_name, uploader, state, media_token, media_extension
                ) VALUES (%s, %s, %s, %s, %s)
                """,
                (activity_name, username, state, media_token, storage_extension),
            )
            if not inserted:
                failed_files.append(filename)
                continue
            photo_id = mysql_queries.query(mysql_queries.connection, "SELECT LAST_INSERT_ID()")[0][0]
            try:
                save_photo(media_token, image, original, extension)
            except Exception:
                mysql_queries.query(mysql_queries.connection, "DELETE FROM photos WHERE id = %s", (photo_id,))
                raise
            uploaded_files.append(photo_id)
        except Exception:
            failed_files.append(filename)

    if not uploaded_files:
        raise HTTPException(status_code=400, detail="没有可上传的有效图片，请使用 JPG、PNG、HEIC、HEIF 或 HIF 格式")
    message = "上传成功，照片已直接公开" if state == "approved" else "上传成功，请等待管理员审核"
    return {
        "success": True,
        "uploaded_files": uploaded_files,
        "failed_files": failed_files,
        "requires_review": state != "approved",
        "message": message,
    }
