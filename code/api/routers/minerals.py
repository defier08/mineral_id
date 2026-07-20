"""矿物图鉴路由 — /api/minerals/*"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from api.schemas import MineralListResponse, MineralOut
from api.services.minerals_service import get_mineral, list_minerals, list_options

router = APIRouter(prefix="/api/minerals", tags=["minerals"])


@router.get("", response_model=MineralListResponse)
async def get_minerals(
    crystal_system: Optional[str] = Query(None),   # 按晶系筛选
    mineral_class: Optional[str] = Query(None),    # 按矿物大类筛选
    q: Optional[str] = Query(None),                # 名称关键词搜索
    limit: int = Query(50, ge=1, le=200),          # 每页数量（1-200）
    offset: int = Query(0, ge=0),                  # 分页偏移
) -> MineralListResponse:
    """查询矿物图鉴列表"""
    return await list_minerals(
        crystal_system=crystal_system,
        mineral_class=mineral_class,
        q=q,
        limit=limit,
        offset=offset,
    )


@router.get("/options")
async def get_options() -> dict:
    """获取筛选项（晶系/矿物大类）"""
    return await list_options()


@router.get("/{name_en}", response_model=MineralOut)
async def get_mineral_by_name(name_en: str) -> MineralOut:
    """按英文名查询矿物详情"""
    m = await get_mineral(name_en)   # 矿物记录
    if not m:
        raise HTTPException(status_code=404, detail=f"未找到矿物: {name_en}")
    return m
