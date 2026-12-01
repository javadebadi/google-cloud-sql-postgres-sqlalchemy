# Fast Date and Timestamp Parsing

pg8000 parses every `date`, `timestamp` and `timestamptz` value with `datetime.strptime`, about 4 µs a value. This module parses them with `fromisoformat` (written in C, about 0.1 µs) and hands anything it doesn't accept to pg8000's own converter, so the values are exactly what pg8000 returns. On a result with thousands of timestamps the difference is tens of milliseconds of CPU per query.

Every engine function in this package turns it on by default (Python 3.11+); pass `fast_datetime_parsing=False` to keep pg8000's parsing. For an engine built another way, call `enable_fast_datetime_parsing(engine)`.

## Functions

::: google_cloud_sql_postgres_sqlalchemy.fast_datetime.enable_fast_datetime_parsing

::: google_cloud_sql_postgres_sqlalchemy.fast_datetime.register_fast_datetime_parsing
