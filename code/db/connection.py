"""MongoDB 连接模块 — 矿物识别智能体"""

from pymongo import MongoClient
from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URI = "mongodb://localhost:27017"   # MongoDB 连接字符串
DB_NAME = "mineral_id"                    # 数据库名

# 同步客户端（种子数据/脚本用）
_client: MongoClient | None = None        # 同步客户端单例


def get_client() -> MongoClient:
    global _client
    if _client is None:
        _client = MongoClient(MONGO_URI)
    return _client


def get_db():
    return get_client()[DB_NAME]           # 获取数据库对象


def get_collection(name: str = "minerals"):
    return get_db()[name]                  # 获取集合（默认 minerals）


# 异步客户端（FastAPI 用）
_async_client: AsyncIOMotorClient | None = None  # 异步客户端单例


def get_async_client() -> AsyncIOMotorClient:
    global _async_client
    if _async_client is None:
        _async_client = AsyncIOMotorClient(MONGO_URI)
    return _async_client


def get_async_db():
    return get_async_client()[DB_NAME]     # 获取异步数据库对象


def get_async_collection(name: str = "minerals"):
    return get_async_db()[name]            # 获取异步集合
