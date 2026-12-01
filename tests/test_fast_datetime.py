"""Tests for fast_datetime: the fast parsers must return exactly what pg8000's
own converters return, for every form PostgreSQL sends."""

from collections.abc import Callable
from unittest.mock import Mock

import pytest
import sqlalchemy
from pg8000 import converters
from sqlalchemy import create_engine

from google_cloud_sql_postgres_sqlalchemy import (
    enable_fast_datetime_parsing,
    fast_datetime,
    register_fast_datetime_parsing,
)
from google_cloud_sql_postgres_sqlalchemy.fast_datetime import (
    DATE_OID,
    FAST_DATETIME_ADAPTERS,
    TIMESTAMP_OID,
    TIMESTAMPTZ_OID,
)

TIMESTAMPTZ_VALUES = [
    "2026-11-30 12:34:56.123456+00",
    "2026-11-30 12:34:56+00",
    "2026-11-30 12:34:56.1+00",
    "2026-11-30 12:34:56.000001+00",
    "2026-11-30 12:34:56.5+05:30",
    "2026-11-30 12:34:56-08",
    "1883-11-18 12:00:00+00:53:28",  # historic offsets carry seconds
    "0001-01-01 00:00:00+00",
    "9999-12-31 23:59:59.999999+00",
    "infinity",
    "-infinity",
    "0044-03-15 12:00:00+00 BC",
    "20000-01-01 00:00:00+00",  # past Python's year 9999
]

TIMESTAMP_VALUES = [
    "2026-11-30 12:34:56.123456",
    "2026-11-30 12:34:56",
    "2026-11-30 12:34:56.7",
    "0001-01-01 00:00:00",
    "9999-12-31 23:59:59.999999",
    "infinity",
    "-infinity",
    "0044-03-15 12:00:00 BC",
    "20000-01-01 00:00:00",
]

DATE_VALUES = [
    "2026-11-30",
    "0001-01-01",
    "9999-12-31",
    "infinity",
    "-infinity",
    "0044-03-15 BC",
    "20000-01-01",
    "11/30/2026",  # DateStyle SQL, MDY
]


def _same(fast: object, slow: object) -> None:
    assert fast == slow
    assert type(fast) is type(slow)
    assert getattr(fast, "tzinfo", None) == getattr(slow, "tzinfo", None)


@pytest.mark.parametrize("value", TIMESTAMPTZ_VALUES)
def test_timestamptz_matches_pg8000(value: str) -> None:
    _same(
        FAST_DATETIME_ADAPTERS[TIMESTAMPTZ_OID](value),
        converters.timestamptz_in(value),
    )


@pytest.mark.parametrize("value", TIMESTAMP_VALUES)
def test_timestamp_matches_pg8000(value: str) -> None:
    _same(
        FAST_DATETIME_ADAPTERS[TIMESTAMP_OID](value),
        converters.timestamp_in(value),
    )


@pytest.mark.parametrize("value", DATE_VALUES)
def test_date_matches_pg8000(value: str) -> None:
    _same(FAST_DATETIME_ADAPTERS[DATE_OID](value), converters.date_in(value))


def test_register_sets_an_adapter_per_type() -> None:
    connection = Mock()
    register_fast_datetime_parsing(connection)
    registered = {
        call.args[0]: call.args[1]
        for call in connection.register_in_adapter.call_args_list
    }
    assert registered == FAST_DATETIME_ADAPTERS


def test_register_does_nothing_before_python_3_11(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(fast_datetime, "SUPPORTED", False)
    connection = Mock()
    register_fast_datetime_parsing(connection)
    connection.register_in_adapter.assert_not_called()


def test_register_skips_a_connection_that_is_not_pg8000() -> None:
    register_fast_datetime_parsing(object())  # no register_in_adapter: no error


def test_enable_registers_on_each_new_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Built before event.listen is replaced: create_engine uses it too.
    engine = create_engine("postgresql+pg8000://user:pass@localhost/db")
    listeners: list[tuple[object, str, Callable[..., None]]] = []
    monkeypatch.setattr(
        sqlalchemy.event,
        "listen",
        lambda target, name, fn: listeners.append((target, name, fn)),
    )
    assert enable_fast_datetime_parsing(engine) is engine
    [(target, name, on_connect)] = listeners
    assert (target, name) == (engine, "connect")
    connection = Mock()
    on_connect(connection, Mock())
    assert connection.register_in_adapter.call_count == len(
        FAST_DATETIME_ADAPTERS,
    )
