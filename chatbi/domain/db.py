# -*- coding: utf-8 -*-
"""MySQL 连接配置与 SQLAlchemy 引擎。"""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import quote_plus

from sqlalchemy import create_engine

_DEFAULT_MYSQL_HOST = "127.0.0.1"
_DEFAULT_MYSQL_PORT = "3306"
_DEFAULT_MYSQL_USER = "root"
_DEFAULT_MYSQL_PASSWORD = "Mm123456."
_DEFAULT_MYSQL_DB = "tushare_stock_project"


def mysql_pymysql_config() -> dict[str, Any]:
    """供 pymysql 直连使用的连接参数字典。"""
    return {
        "host": (os.getenv("MYSQL_HOST") or _DEFAULT_MYSQL_HOST).strip() or _DEFAULT_MYSQL_HOST,
        "port": int(os.getenv("MYSQL_PORT", str(_DEFAULT_MYSQL_PORT))),
        "user": (os.getenv("MYSQL_USER") or _DEFAULT_MYSQL_USER).strip() or _DEFAULT_MYSQL_USER,
        "password": os.getenv("MYSQL_PASSWORD", _DEFAULT_MYSQL_PASSWORD),
        "database": (os.getenv("MYSQL_DB") or _DEFAULT_MYSQL_DB).strip() or _DEFAULT_MYSQL_DB,
    }


def build_mysql_engine():
    cfg = mysql_pymysql_config()
    connection_url = (
        f"mysql+pymysql://{quote_plus(cfg['user'])}:{quote_plus(cfg['password'])}"
        f"@{cfg['host']}:{cfg['port']}/{quote_plus(cfg['database'], safe='')}?charset=utf8mb4"
    )
    return create_engine(
        connection_url,
        connect_args={"connect_timeout": 10},
        pool_size=10,
        max_overflow=20,
    )
