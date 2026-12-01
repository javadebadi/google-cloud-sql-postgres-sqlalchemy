"""Google Cloud SQL PostgreSQL SQLAlchemy connector.

This package provides utilities for creating SQLAlchemy engines that work with
PostgreSQL databases, both locally and on Google Cloud SQL.
"""

from .cloud_sql_proxy import (
    cloud_sql_proxy_running,
    get_cloud_sql_proxy_path,
    is_valid_cloud_sql_instance_name,
)
from .create_engine import (
    create_database_engine,
    create_postgres_engine,
    create_postgres_engine_in_cloud_sql,
    create_sqlalchemy_url,
)
from .fast_datetime import (
    enable_fast_datetime_parsing,
    register_fast_datetime_parsing,
)

__version__ = "1.1.0"

__all__ = [
    "cloud_sql_proxy_running",
    "create_database_engine",
    "create_postgres_engine",
    "create_postgres_engine_in_cloud_sql",
    "create_sqlalchemy_url",
    "enable_fast_datetime_parsing",
    "get_cloud_sql_proxy_path",
    "is_valid_cloud_sql_instance_name",
    "register_fast_datetime_parsing",
]
