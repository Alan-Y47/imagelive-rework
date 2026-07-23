import mysql_queries
from activity_access import VISIBILITIES, new_share_token
from fastapi import APIRouter, HTTPException, Depends, Cookie , Request
from account import get_user_auth
from jose import JWTError, jwt
import os
from config import config
from media_storage import cover_key, get_media_storage, original_key, thumbnail_key
#传文件
from fastapi import File, UploadFile

router = APIRouter()    

@router.get("/getActivities")
async def getActivities(request: Request):
    # 确认请求用户有contributer或者admin的权限
    access_token = request.cookies.get("access_token") or request.cookies.get("jwt")
    if access_token is None:
        raise HTTPException(status_code=400, detail="未登录")
    try:
        payload = jwt.decode(access_token, config["auth_secret"], algorithms=["HS256"])
        username: str = payload.get("sub")
        auth = await get_user_auth(username)
        if auth is not None:
            if auth == "contributer" or auth == "admin":
                query = "SELECT name, label, date, location, views, shares, visibility FROM activities ORDER BY date DESC, id DESC"
                result = mysql_queries.query(mysql_queries.connection, query)
                # 移除错误检查，直接返回结果（如果没有数据则返回空列表）
                return {"activities": result if result else []}
            raise HTTPException(status_code=400, detail="权限不足")
        raise HTTPException(status_code=400, detail="用户不存在")
    except JWTError:
        raise HTTPException(status_code=400, detail="未登录")


@router.post("/updateActivity")
async def update_activity(request: Request):
    # 确认请求用户有contributer或者admin的权限
    access_token = request.cookies.get("access_token") or request.cookies.get("jwt")
    if access_token is None:
        raise HTTPException(status_code=400, detail="未登录")
    try:
        # 验证权限
        payload = jwt.decode(access_token, config["auth_secret"], algorithms=["HS256"])
        username: str = payload.get("sub")
        auth = await get_user_auth(username)
        if auth is not None:
            if auth == "contributer" or auth == "admin":
                data = await request.json()
                field = data.get('field')
                value = data.get('value')
                activity_id = data.get('id')

                allowed_fields = {
                    "label": "label",
                    "date": "date",
                    "location": "location",
                    "views": "views",
                    "shares": "shares",
                    "visibility": "visibility",
                }
                column = allowed_fields.get(field)
                if column is None:
                    raise HTTPException(status_code=400, detail="不支持修改此字段")
                if field == "visibility" and value not in VISIBILITIES:
                    raise HTTPException(status_code=400, detail="无效的活动可见性")
                if field in ("views", "shares"):
                    try:
                        value = int(value)
                    except (TypeError, ValueError):
                        raise HTTPException(status_code=400, detail="浏览量和分享数必须是整数")
                    if value < 0:
                        raise HTTPException(status_code=400, detail="浏览量和分享数不能小于 0")

                # 添加 updated_at 字段的更新
                query = f"UPDATE activities SET {column} = %s, updated_at = CURRENT_TIMESTAMP WHERE name = %s"
                try:
                    result = mysql_queries.query(mysql_queries.connection, query, (value, activity_id))
                    if result:
                        if field == "visibility" and value == "private":
                            rows = mysql_queries.query(
                                mysql_queries.connection,
                                "SELECT id FROM activities WHERE name = %s LIMIT 1",
                                (activity_id,),
                            )
                            if rows:
                                mysql_queries.query(
                                    mysql_queries.connection,
                                    "DELETE FROM activity_access_grants WHERE activity_id = %s",
                                    (rows[0][0],),
                                )
                                mysql_queries.query(
                                    mysql_queries.connection,
                                    "UPDATE activities SET share_token = %s WHERE id = %s",
                                    (new_share_token(), rows[0][0]),
                                )
                        return {"success": True}
                    raise HTTPException(status_code=400, detail="更新失败")
                except Exception as e:
                    raise HTTPException(status_code=400, detail=str(e))
            raise HTTPException(status_code=400, detail="权限不足")
        raise HTTPException(status_code=400, detail="用户不存在")
    except JWTError:
        raise HTTPException(status_code=400, detail="未登录")
    


from fastapi import Form, File, UploadFile
import json

@router.post("/addActivity")
async def add_activity(
    request: Request,
    cover: UploadFile = File(None),
    name: str = Form(...),
    label: str = Form(...),
    date: str = Form(...),
    location: str = Form(...),
    shares: int = Form(0),
    visibility: str = Form("unlisted"),
):
    # 确认请求用户有contributer或者admin的权限
    access_token = request.cookies.get("access_token") or request.cookies.get("jwt")
    if access_token is None:
        raise HTTPException(status_code=400, detail="未登录")
    try:
        # 验证权限
        payload = jwt.decode(access_token, config["auth_secret"], algorithms=["HS256"])
        username: str = payload.get("sub")
        auth = await get_user_auth(username)
        if auth is not None:
            if auth == "contributer" or auth == "admin":
                if visibility not in VISIBILITIES:
                    raise HTTPException(status_code=400, detail="无效的活动可见性")
                cover_extension = None
                if cover and cover.filename:
                    cover_extension = os.path.splitext(cover.filename)[1].lower()
                    cover_extension = ".jpg" if cover_extension == ".jpeg" else cover_extension
                    if cover_extension not in (".jpg", ".png"):
                        raise HTTPException(status_code=400, detail="封面仅支持 JPG 或 PNG 格式")
                # 向数据库插入活动数据
                query = "INSERT INTO activities (name, label, date, location, shares, visibility, share_token) VALUES (%s, %s, %s, %s, %s, %s, %s)"
                try:
                    result = mysql_queries.query(
                        mysql_queries.connection, 
                        query, 
                        (name, label, date, location, shares, visibility, new_share_token())
                    )
                    
                    if result:
                        # 如果有上传封面图片，保存图片
                        if cover and cover_extension:
                            try:
                                get_media_storage().put(
                                    cover_key(name, cover_extension),
                                    await cover.read(),
                                    "image/jpeg" if cover_extension == ".jpg" else "image/png",
                                )
                            except Exception as e:
                                mysql_queries.query(
                                    mysql_queries.connection,
                                    "DELETE FROM activities WHERE name = %s",
                                    (name,),
                                )
                                raise HTTPException(
                                    status_code=502,
                                    detail=f"封面保存失败: {str(e)}",
                                )
                                
                        return {"success": True}
                    raise HTTPException(status_code=400, detail="添加失败")
                except HTTPException:
                    raise
                except Exception as e:
                    raise HTTPException(status_code=400, detail=str(e))
            raise HTTPException(status_code=400, detail="权限不足")
        raise HTTPException(status_code=400, detail="用户不存在")
    except JWTError:
        raise HTTPException(status_code=400, detail="未登录")


@router.post("/updateActivityCover")
async def update_activity_cover(
    request: Request,
    name: str = Form(...),
    cover: UploadFile = File(...),
):
    """Allow an existing activity to gain or replace its cover image."""
    access_token = request.cookies.get("access_token") or request.cookies.get("jwt")
    if access_token is None:
        raise HTTPException(status_code=400, detail="未登录")
    try:
        username = jwt.decode(access_token, config["auth_secret"], algorithms=["HS256"]).get("sub")
        auth = await get_user_auth(username)
        if auth not in ("contributer", "admin"):
            raise HTTPException(status_code=403, detail="权限不足")

        exists = mysql_queries.query(
            mysql_queries.connection,
            "SELECT name FROM activities WHERE name = %s",
            (name,),
        )
        if not exists:
            raise HTTPException(status_code=404, detail="活动不存在")

        extension = os.path.splitext(cover.filename or "")[1].lower()
        extension = ".jpg" if extension == ".jpeg" else extension
        if extension not in (".jpg", ".png"):
            raise HTTPException(status_code=400, detail="封面仅支持 JPG 或 PNG 格式")

        storage = get_media_storage()
        storage.put(
            cover_key(name, extension),
            await cover.read(),
            "image/jpeg" if extension == ".jpg" else "image/png",
        )
        for old_extension in (".jpg", ".png"):
            if old_extension != extension:
                storage.delete(cover_key(name, old_extension))
        return {"success": True}
    except JWTError:
        raise HTTPException(status_code=401, detail="登录已失效")
                    

@router.post("/deleteActivity")
async def delete_activity(request: Request):
    # 确认请求用户有contributer或者admin的权限
    access_token = request.cookies.get("access_token") or request.cookies.get("jwt")
    if access_token is None:
        raise HTTPException(status_code=400, detail="未登录")
    try:
        # 验证权限
        payload = jwt.decode(access_token, config["auth_secret"], algorithms=["HS256"])
        username: str = payload.get("sub")
        auth = await get_user_auth(username)
        if auth is not None:
            if auth == "contributer" or auth == "admin":
                data = await request.json()
                # 删除数据库中的数据，以name字段为准
                name = data.get('name')
                #删除活动时删除所有此活动的照片
                #照片在config['imagefolder']文件夹下，文件名为id.png或者id.jpg，此处的id是数据库photos表中的id字段
                
                #获得所有此活动的照片的id
                query = "SELECT id FROM photos WHERE activity_name = %s"
                try:
                    result = mysql_queries.query(mysql_queries.connection, query, (name,))
                    if result:  # 如果有照片需要删除
                        for photo in result:
                            photo_id = str(photo[0])
                            storage = get_media_storage()
                            for key in (
                                original_key(photo_id, ".png"),
                                original_key(photo_id, ".jpg"),
                                thumbnail_key(photo_id),
                            ):
                                try:
                                    storage.delete(key)
                                except Exception as e:
                                    print(f"删除文件 {key} 失败: {str(e)}")
                            
                except Exception as e:
                    raise HTTPException(status_code=400, detail=f"删除照片失败: {str(e)}")
                
                # 删除封面图，可能是 jpg 或 png
                storage = get_media_storage()
                for extension in (".png", ".jpg"):
                    try:
                        storage.delete(cover_key(name, extension))
                    except Exception as e:
                        print(f"删除封面失败: {str(e)}")
                
                #删除数据库中的活动
                query = "DELETE FROM activities WHERE name = %s"
                try:
                    result = mysql_queries.query(mysql_queries.connection, query, (name,))
                    if result:
                        return {"success": True}
                    raise HTTPException(status_code=400, detail="删除失败")
                except Exception as e:
                    raise HTTPException(status_code=400, detail=str(e))
            raise HTTPException(status_code=400, detail="权限不足")
        raise HTTPException(status_code=400, detail="用户不存在")
    except JWTError:
        raise HTTPException(status_code=400, detail="未登录")
    
                    
                    
                
                
