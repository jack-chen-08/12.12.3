import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture()
def engine():
    """每个用例一个全新的内存 SQLite（StaticPool 保证同一条连接）。"""
    from app.db import init_db, make_engine

    eng = make_engine("sqlite+pysqlite://")
    init_db(eng)
    try:
        yield eng
    finally:
        eng.dispose()


@pytest.fixture()
def session(engine):
    from app.db import make_session_factory

    factory = make_session_factory(engine)
    s = factory()
    try:
        yield s
    finally:
        s.close()
