"""矿物图鉴路由 — /api/minerals/*  +  /api/mineral-image/*"""

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from api.schemas import MineralListResponse, MineralOut
from api.services.minerals_service import get_mineral, list_minerals, list_options, resolve_image_path_async

router = APIRouter(prefix="/api/minerals", tags=["minerals"])
image_router = APIRouter(prefix="/api/mineral-image", tags=["images"])


@router.get("", response_model=MineralListResponse)
async def get_minerals(
    crystal_system: Optional[str] = Query(None),        # 按晶系筛选
    mineral_class: Optional[str] = Query(None),         # 按矿物大类筛选
    q: Optional[str] = Query(None),                     # 名称关键词搜索
    limit: int = Query(50, ge=1, le=200),               # 每页数量（1-200）
    offset: int = Query(0, ge=0),                       # 分页偏移
    min_image_count: Optional[int] = Query(None, ge=0), # 最低图片数量（>=此值才返回）
) -> MineralListResponse:
    """查询矿物图鉴列表，可按图片数量过滤"""
    return await list_minerals(
        crystal_system=crystal_system,
        mineral_class=mineral_class,
        q=q,
        limit=limit,
        offset=offset,
        min_image_count=min_image_count,
    )


@router.get("/options")
async def get_options() -> dict:
    """获取筛选项（晶系/矿物大类）"""
    return await list_options()


@router.get("/{name_en}", response_model=MineralOut)
async def get_mineral_by_name(name_en: str) -> MineralOut:
    """按英文名查询矿物详情"""
    m = await get_mineral(name_en)
    if not m:
        raise HTTPException(status_code=404, detail=f"未找到矿物: {name_en}")
    return m


@image_router.get("/{name_en}/{index:int}")
async def serve_mineral_image(name_en: str, index: int = 0):
    """按矿物英文名和索引（0~2）返回示例图文件"""
    filepath = await resolve_image_path_async(name_en, index)
    if not filepath or not filepath.exists():
        raise HTTPException(status_code=404, detail=f"图片不存在: {name_en}/{index}")
    return FileResponse(filepath, media_type="image/jpeg")
