"""引擎/会话工厂。本机用 SQLite，生产按 migrations/0001_report_record.sql 上 PG16。"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .models import Base, install_sqlite_guards

__all__ = ["make_engine", "make_session_factory", "init_db", "create_sqlite"]


def make_engine(url: str, *, echo: bool = False) -> Engine:
    kwargs: dict = {"echo": echo, "future": True}
    if url.startswith("sqlite") and ":memory:" in url or url in ("sqlite+pysqlite://",):
        # 内存库：所有会话共享同一条连接，否则每个连接看到不同的库
        kwargs["connect_args"] = {"check_same_thread": False}
        kwargs["poolclass"] = StaticPool
    engine = create_engine(url, **kwargs)

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _rec):  # 外键开关，SQLite 默认关闭
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    return engine


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


def init_db(engine: Engine) -> None:
    """建表 + 建部分唯一索引 + 装 reported_at 触发器。"""
    Base.metadata.create_all(engine)
    if engine.dialect.name == "sqlite":
        install_sqlite_guards(engine)


def create_sqlite(path: str | Path) -> Engine:
    """文件型 SQLite（相对/绝对路径均可）。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    engine = make_engine(f"sqlite+pysqlite:///{p}")
    init_db(engine)
    return engine
