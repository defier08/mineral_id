"""MongoDB 连接 — 同步与异步两套客户端的进程内单例。

引擎层与命令行 demo 用同步客户端，FastAPI 路由用 Motor 异步客户端；
两者共用同一份连接配置，避免地址散落在业务代码里。
"""

from pymongo import MongoClient
from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URI = "mongodb://localhost:27017"
DB_NAME = "mineral_id"

# 同步客户端：首次调用 get_client() 时才真正建立连接
_client: MongoClient | None = None


def get_client() -> MongoClient:
    """取得同步 MongoClient 单例。

    返回:
        pymongo MongoClient，进程内复用；不负责关闭连接。
    """
    global _client
    if _client is None:
        _client = MongoClient(MONGO_URI)
    return _client


def get_db():
    """取得同步数据库对象。

    返回:
        `mineral_id` 对应的 pymongo Database。
    """
    return get_client()[DB_NAME]


def get_collection(name: str = "minerals"):
    """取得同步集合句柄。

    参数:
        name: 集合名，默认 `minerals`；规则引擎只读这一个集合。
    返回:
        pymongo Collection，查询由调用方发起。
    """
    return get_db()[name]


# 异步客户端：FastAPI 的 async 路由必须走 Motor，否则会阻塞事件循环
_async_client: AsyncIOMotorClient | None = None


def get_async_client() -> AsyncIOMotorClient:
    """取得 Motor 异步客户端单例。

    返回:
        AsyncIOMotorClient，供所有 async 服务复用。
    """
    global _async_client
    if _async_client is None:
        _async_client = AsyncIOMotorClient(MONGO_URI)
    return _async_client


def get_async_db():
    """取得异步数据库对象。

    返回:
        `mineral_id` 对应的 motor Database。
    """
    return get_async_client()[DB_NAME]


def get_async_collection(name: str = "minerals"):
    """取得异步集合句柄。

    参数:
        name: 集合名，默认 `minerals`；图鉴服务还会用 `mineral_images`。
    返回:
        motor Collection，支持 await 的 find / aggregate / distinct。
    """
    return get_async_db()[name]
