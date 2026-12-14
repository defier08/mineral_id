"""矿物图鉴路由 — /api/minerals/*  +  /api/mineral-image/*"""

from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from api.schemas import MineralImagesResponse, MineralListResponse, MineralOut
from api.services.image_service import resolve_image_path_async
from api.services.minerals_service import (
    get_mineral, list_mineral_images, list_minerals, list_options,
)

router = APIRouter(prefix="/api/minerals", tags=["minerals"])
image_router = APIRouter(prefix="/api/mineral-image", tags=["images"])


# 分页查询矿物图鉴列表。
#
# 参数:
#     crystal_system / mineral_class: 精确筛选，为空则不限制。
#     q: 名称关键词，大小写不敏感的正则模糊匹配。
#     limit / offset: 分页参数，limit 由 Query 限制在 1-200。
#     min_image_count: 传入时才统计图片数量并据此过滤，开销较大。
# 返回:
#     MineralListResponse，含满足条件的总数与当前页条目；条目附带示例图 URL。
@router.get("", response_model=MineralListResponse)
async def get_minerals(
    crystal_system: str | None = Query(None),           # 按晶系筛选
    mineral_class: str | None = Query(None),            # 按矿物大类筛选
    q: str | None = Query(None),                        # 名称关键词搜索
    limit: int = Query(50, ge=1, le=200),               # 每页数量（1-200）
    offset: int = Query(0, ge=0),                       # 分页偏移
    min_image_count: int | None = Query(None, ge=0),    # 最低图片数量（>=此值才返回）
) -> MineralListResponse:
    return await list_minerals(
        crystal_system=crystal_system,
        mineral_class=mineral_class,
        q=q,
        limit=limit,
        offset=offset,
        min_image_count=min_image_count,
    )


# 获取图鉴筛选项的全部可选值。
#
# 返回:
#     `{"crystal_systems": [...], "mineral_classes": [...]}`，已去重排序、剔除空值。
@router.get("/options")
async def get_options() -> dict:
    return await list_options()


# 按英文名查询单个矿物的完整资料。
#
# 参数:
#     name_en: 矿物英文名，精确匹配（如 `Quartz`）。
# 返回:
#     MineralOut 详情文档。
# 抛出:
#     HTTPException 404：数据库中没有该英文名。
@router.get("/{name_en}", response_model=MineralOut)
async def get_mineral_by_name(name_en: str) -> MineralOut:
    m = await get_mineral(name_en)
    if not m:
        raise HTTPException(status_code=404, detail=f"未找到矿物: {name_en}")
    return m


# 分页获取某个矿物的全部图片，供详情面板逐批展示。
#
# 参数:
#     name_en: 矿物英文名。
#     limit / offset: 每批数量与起始序号，limit 限制在 1-200。
# 返回:
#     MineralImagesResponse：图片总数、本批 URL 与是否还有下一批。
@router.get("/{name_en}/images", response_model=MineralImagesResponse)
async def get_mineral_images(
    name_en: str,
    limit: int = Query(48, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> MineralImagesResponse:
    return await list_mineral_images(name_en, limit=limit, offset=offset)


# 返回矿物示例图文件。
#
# 参数:
#     name_en: 矿物英文名。
#     index: 该矿物图片列表中的序号，从 0 开始（通常 0-2）。
# 返回:
#     image/jpeg 的 FileResponse。
# 抛出:
#     HTTPException 404：图片记录或磁盘文件不存在。
@image_router.get("/{name_en}/{index:int}")
async def serve_mineral_image(name_en: str, index: int = 0):
    filepath = await resolve_image_path_async(name_en, index)
    if not filepath or not filepath.exists():
        raise HTTPException(status_code=404, detail=f"图片不存在: {name_en}/{index}")
    return FileResponse(filepath, media_type="image/jpeg")
