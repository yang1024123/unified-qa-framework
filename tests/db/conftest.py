"""数据库层公共 fixture：连接 / 游标（function 级，yield 后自动回收）。

只服务 tests/db/ 下的数据库用例；连接参数统一从 common.config（.env）读取，
不在代码里硬编码。查询遵循 preview-before-execute 约定，本层只做只读统计与报表导出。
"""
from __future__ import annotations

import pymysql
import pytest

from common.config import Config


@pytest.fixture(scope="function")
def db_connection():
    conn = pymysql.connect(
        host=Config.NX_DB_HOST,
        port=int(Config.NX_DB_PORT),
        user=Config.NX_DB_USER,
        password=Config.NX_DB_PASSWORD,
        db=Config.NX_DB_NAME,
        charset=Config.NX_DB_CHARSET,
        cursorclass=pymysql.cursors.DictCursor,
    )
    yield conn
    conn.close()


@pytest.fixture(scope="function")
def db_cursor(db_connection):
    cursor = db_connection.cursor()
    yield cursor
    cursor.close()
