import os

import mysql_queries
from account import get_user_auth
from config import config
from fastapi import APIRouter, HTTPException, Request
from jose import JWTError, jwt
from pydantic import BaseModel, Field
from config import config

router = APIRouter()


class ImageApproval(BaseModel):
    id: int
    approved: bool


class BatchImageApproval(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    approved: bool


class ImageDeletion(BaseModel):
    id: int


async def reviewer_from_request(request: Request) -> str:
    token = request.cookies.get("access_token") or request.cookies.get("jwt")
    if not token:
        raise HTTPException(status_code=401, detail="未登录")
    try:
        username = jwt.decode(token, config["auth_secret"], algorithms=["HS256"]).get("sub")
    except JWTError:
        raise HTTPException(status_code=401, detail="无效凭证")
    if not username or await get_user_auth(username) not in {"contributer", "admin"}:
        raise HTTPException(status_code=403, detail="权限不足")
    return username


def update_review_state(ids: list[int], approved: bool, reviewer: str) -> int:
    unique_ids = list(dict.fromkeys(ids))
    placeholders = ", ".join(["%s"] * len(unique_ids))
    state = "approved" if approved else "rejected"
    mysql_queries.query(
        mysql_queries.connection,
        f"UPDATE photos SET state = %s, reviewer = %s WHERE id IN ({placeholders})",
        (state, reviewer, *unique_ids),
    )
    return len(unique_ids)


@router.post("/approveImage")
async def approve_image(request: Request, image_data: ImageApproval):
    reviewer = await reviewer_from_request(request)
    update_review_state([image_data.id], image_data.approved, reviewer)
    return {"success": True, "updated": 1, "reviewer": reviewer}


@router.post("/approveImages")
async def approve_images(request: Request, image_data: BatchImageApproval):
    reviewer = await reviewer_from_request(request)
    updated = update_review_state(image_data.ids, image_data.approved, reviewer)
    return {"success": True, "updated": updated, "reviewer": reviewer}


@router.post("/deleteImage")
async def delete_image(request: Request, image_data: ImageDeletion):
    await reviewer_from_request(request)
    deleted = mysql_queries.query(mysql_queries.connection, "DELETE FROM photos WHERE id = %s", (image_data.id,))
    if not deleted:
        raise HTTPException(status_code=404, detail="图片不存在")
    for path in (
        os.path.join(config["imagefolder"], f"{image_data.id}.jpg"),
        os.path.join(config["imagefolder"], f"{image_data.id}.png"),
        os.path.join(config["thumbnailfolder"], f"{image_data.id}.webp"),
    ):
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError:
            pass
    return {"success": True}
