import mysql_queries
from fastapi import APIRouter, HTTPException, Depends, Cookie , Request, Response
from account import get_user_auth
from jose import JWTError, jwt
from config import config
import os
import mimetypes
from fastapi.responses import FileResponse, StreamingResponse
from stats import (
    download_rate_limiter,
    get_client_key,
    get_download_limit_mbps,
    record_activity_traffic,
)
from activity_access import get_activity, get_photo_activity, mark_private_response, require_activity_access, require_photo_access

router = APIRouter()


def find_original_file(photo_id: str):
    photo_id = photo_id.split('.')[0]
    for extension in ('.jpg', '.png'):
        path = os.path.join(config['imagefolder'], f"{photo_id}{extension}")
        if os.path.exists(path):
            return photo_id, path, extension
    return photo_id, None, None

@router.get("/getImagesBackend")
async def get_images_backend(request: Request):
    #这个是给后台单独写的，因为后台需要获取所有的图片，观众端只需要获取通过审核的图片
    # 提取请求体当中的SelectedActivity
    selected_activity = request.query_params.get("selectedActivity")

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
            print(auth)
            if auth == "contributer" or auth == "admin":
                # 查询数据库
                query = "SELECT * FROM photos WHERE activity_name = %s"
                result = mysql_queries.query(mysql_queries.connection, query, (selected_activity,))
                
                #从config['imagefolder']查询id.png或者是id.jpg的文件，并且将一系列文件返回给前端，不区分审核状态
                # 首先返回路径，之后再写一个接口，根据路径返回图片
                if result:
                    images = []
                    for photo in result:
                        photo_id = str(photo[0])
                        # 检查文件是否存在
                        jpg_path = os.path.join(config['imagefolder'], f"{photo_id}.jpg")
                        png_path = os.path.join(config['imagefolder'], f"{photo_id}.png")
                        
                        file_url = None
                        if os.path.exists(jpg_path):
                            file_url = f"/thumbnail/{photo_id}"
                        elif os.path.exists(png_path):
                            file_url = f"/thumbnail/{photo_id}"
                        
                        if file_url:
                            images.append({
                                'id': photo_id,
                                'url': file_url,
                                'upload_time': photo[2].strftime("%Y-%m-%d %H:%M:%S"),
                                'uploader': photo[3],
                                'state': photo[4],
                                'likes': photo[5],
                                'reviewer': photo[6],

                            })
                    
                    return {"success": True, "images": images}
            else:
                raise HTTPException(status_code=400, detail="权限不足")
        else:
            raise HTTPException(status_code=400, detail="用户不存在")
    except JWTError:
        raise HTTPException(status_code=400, detail="未登录")
    

@router.get("/getImagesFrontend/{selectedActivity}")
async def get_images_frontend(request: Request, response: Response, selectedActivity: str):

    require_activity_access(request, get_activity(selectedActivity), allow_staff=False)
    mark_private_response(response)

    # 查询数据库
    query = "SELECT * FROM photos WHERE activity_name = %s AND state = 'approved'"
    result = mysql_queries.query(mysql_queries.connection, query, (selectedActivity,))
    
    #从config['imagefolder']查询id.png或者是id.jpg的文件，并且将一系列文件返回给前端，只返回审核通过的图片
    # 首先返回路径，之后再写一个接口，根据路径返回图片
    if result:
        images = []
        for photo in result:
            photo_id = str(photo[0])
            # 检查文件是否存在
            jpg_path = os.path.join(config['imagefolder'], f"{photo_id}.jpg")
            png_path = os.path.join(config['imagefolder'], f"{photo_id}.png")
            
            file_url = None
            if os.path.exists(jpg_path):
                file_url = f"/thumbnail/{photo_id}"
            elif os.path.exists(png_path):
                file_url = f"/thumbnail/{photo_id}"
            
            if file_url:
                images.append({
                    'id': photo_id,
                    'url': file_url,
                    'upload_time': photo[2].strftime("%Y-%m-%d %H:%M:%S"),
                    'uploader': photo[3],
                    'state': photo[4],
                    'likes': photo[5],
                    'reviewer': photo[6],

                })
            
        return {"success": True, "images": images}
    else:
        return {"success": False, "images": []}
    
                    
            
@router.get("/image/{photo_id}")
async def get_image(request: Request, photo_id: str):
    activity = require_photo_access(request, get_photo_activity(photo_id))
    photo_id, file_path, _ = find_original_file(photo_id)
    if file_path:
        record_activity_traffic(activity["name"], os.path.getsize(file_path))
        return FileResponse(file_path, headers={"Cache-Control": "private, no-store", "Vary": "Cookie"})
    raise HTTPException(status_code=404, detail="图片不存在")

@router.get("/imagedownload/{photo_id}")
async def download_image(request: Request, photo_id: str):
    activity = require_photo_access(request, get_photo_activity(photo_id))
    photo_id, file_path, extension = find_original_file(photo_id)
    if not file_path:
        raise HTTPException(status_code=404, detail="图片不存在")

    activity_name = activity["name"]
    client_key = get_client_key(request)
    limit_mbps = get_download_limit_mbps()
    bytes_per_second = limit_mbps * 1_000_000 / 8
    chunk_size = 256 * 1024

    async def stream_file():
        bytes_sent = 0
        try:
            with open(file_path, 'rb') as source:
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
        media_type=mimetypes.guess_type(file_path)[0] or 'application/octet-stream',
        headers={
            "Content-Disposition": f'attachment; filename="{photo_id}{extension}"',
            "Content-Length": str(os.path.getsize(file_path)),
            "X-Download-Limit-Mbps": str(limit_mbps),
            "Cache-Control": "private, no-store",
            "Vary": "Cookie",
        },
    )


@router.get("/thumbnail/{photo_id}")
async def get_thumbnail(request: Request, photo_id: str):
    # 如果photo_id已经包含扩展名，先移除它
    photo_id = photo_id.split('.')[0]
    activity = require_photo_access(request, get_photo_activity(photo_id))

    # 返回缩略图
    thumb_path = os.path.join(config['thumbnailfolder'], f"{photo_id}.webp")
    if os.path.exists(thumb_path):
        record_activity_traffic(activity["name"], os.path.getsize(thumb_path))
        return FileResponse(thumb_path, headers={"Cache-Control": "private, no-store", "Vary": "Cookie"})
    raise HTTPException(status_code=404, detail="缩略图不存在")



@router.get("/getCoverImage")
async def get_cover_image(request: Request):
    # 提取请求体当中的SelectedActivity
    selected_activity = request.query_params.get("selectedActivity")
    require_activity_access(request, get_activity(selected_activity))
    # 直接去'headimagefolder'文件夹下找selectedActivity.png或者selectedActivity.jpg
    # 如果找到就返回，找不到就返回404
    jpg_path = os.path.join(config['headimagefolder'], f"{selected_activity}.jpg")
    png_path = os.path.join(config['headimagefolder'], f"{selected_activity}.png")

    if os.path.exists(jpg_path):
        record_activity_traffic(selected_activity, os.path.getsize(jpg_path))
        return FileResponse(jpg_path, headers={"Cache-Control": "private, no-store", "Vary": "Cookie"})
    elif os.path.exists(png_path):
        record_activity_traffic(selected_activity, os.path.getsize(png_path))
        return FileResponse(png_path, headers={"Cache-Control": "private, no-store", "Vary": "Cookie"})
    raise HTTPException(status_code=404, detail="图片不存在")

@router.get("/getImagesize")
async def get_imagesize(request: Request):
    # 提取请求体当中的imageId
    image_id = request.query_params.get("imageId")
    require_photo_access(request, get_photo_activity(image_id))
    # 直接去'imagefolder'文件夹下找imageId.png或者imageId.jpg
    # 如果找到就返回以kb为单位的大小，找不到就返回404
    jpg_path = os.path.join(config['imagefolder'], f"{image_id}.jpg")
    png_path = os.path.join(config['imagefolder'], f"{image_id}.png")
    if os.path.exists(jpg_path):
        size = os.path.getsize(jpg_path) / 1024
        return {"size": size}
    elif os.path.exists(png_path):
        size = os.path.getsize(png_path) / 1024
        return {"size": size}
    raise HTTPException(status_code=404, detail="图片不存在")
