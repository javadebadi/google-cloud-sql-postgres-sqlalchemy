"""Faster parsing of PostgreSQL dates and timestamps read through pg8000.

pg8000 turns every ``date``, ``timestamp`` and ``timestamptz`` value it reads
into a Python object with ``datetime.strptime``, which is slow: around 4 us a
value, against 0.1 us for ``datetime.fromisoformat`` (written in C). On a
query returning thousands of rows with a couple of timestamp columns each,
that parsing can be the largest part of the time Python spends on the result.

The parsers here try ``fromisoformat`` first and hand anything it doesn't
accept - ``infinity``, BC dates, years past 9999, a non-ISO ``DateStyle``, a
time zone offset that isn't a whole number of hours - to pg8000's own
converter, so every value comes back exactly as pg8000 would return it, only
sooner.

They need Python 3.11 or later, whose ``fromisoformat`` reads PostgreSQL's
ISO output (offsets like ``+00``, any number of fractional digits); on 3.10
:func:`register_fast_datetime_parsing` leaves the connection unchanged.
"""

import sys
from collections.abc import Callable
from datetime import date, datetime

from pg8000 import converters
from sqlalchemy import Engine, event

# PostgreSQL type OIDs, as pg8000 names them.
DATE_OID = converters.DATE
TIMESTAMP_OID = converters.TIMESTAMP
TIMESTAMPTZ_OID = converters.TIMESTAMPTZ

SUPPORTED = sys.version_info >= (3, 11)

#: What a converter returns: pg8000 gives back text for a value Python's
#: types can't hold (infinity, BC, past year 9999).
Converted = date | datetime | str
Converter = Callable[[str], Converted]


def _with_fallback(parse: Converter, fallback: Converter) -> Converter:
    def convert(data: str) -> Converted:
        try:
            return parse(data)
        except ValueError:
            return fallback(data)

    return convert


def _date_from_iso(data: str) -> date:
    # date.fromisoformat also takes the basic form "20261130", which
    # PostgreSQL never sends for a date; insisting on the dashes keeps a
    # value it might send in another DateStyle on pg8000's own path.
    if len(data) != 10:
        raise ValueError(data)
    return date.fromisoformat(data)


def _timestamptz_from_iso(data: str) -> datetime:
    # Only a whole-hour offset ("+00", "-08"): that is the one pg8000 parses
    # itself, into a datetime.timezone. Others ("+05:30", "+00:53:28") it
    # hands to dateutil or returns as text, and fromisoformat would give a
    # different tzinfo class (or a datetime instead of the text), so they
    # take pg8000's path - the result must match pg8000's exactly.
    if len(data) < 3 or data[-3] not in "+-":
        raise ValueError(data)
    return datetime.fromisoformat(data)


#: The fast parser for each type, by OID.
FAST_DATETIME_ADAPTERS: dict[int, Converter] = {
    DATE_OID: _with_fallback(_date_from_iso, converters.date_in),
    TIMESTAMP_OID: _with_fallback(datetime.fromisoformat, converters.timestamp_in),
    TIMESTAMPTZ_OID: _with_fallback(
        _timestamptz_from_iso,
        converters.timestamptz_in,
    ),
}


def register_fast_datetime_parsing(connection: object) -> None:
    """Make one pg8000 connection parse dates and timestamps the fast way.

    Does nothing on Python 3.10, or for a connection that isn't pg8000's.

    Args:
        connection: A pg8000 DB-API connection
    """
    register = getattr(connection, "register_in_adapter", None)
    if not SUPPORTED or register is None:
        return
    for oid, adapter in FAST_DATETIME_ADAPTERS.items():
        register(oid, adapter)


def enable_fast_datetime_parsing(engine: Engine) -> Engine:
    """Register the fast parsers on every connection ``engine`` opens.

    The engine functions in this package call this by default (see their
    ``fast_datetime_parsing`` argument); call it yourself for an engine you
    built another way.

    Args:
        engine: A SQLAlchemy engine using the pg8000 driver

    Returns:
        The same engine
    """

    def on_connect(dbapi_connection: object, _connection_record: object) -> None:
        register_fast_datetime_parsing(dbapi_connection)

    event.listen(engine, "connect", on_connect)
    return engine
