"""Offline regressions for timestamp and bookmark dependency upgrades."""

import datetime
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import pendulum
import pytest
from pymysql.converters import conversions, escape_datetime
from pymysqlreplication.constants import FIELD_TYPE
from singer import CatalogEntry, Schema

from tap_mysql.sync_strategies import binlog, incremental


def catalog() -> CatalogEntry:
    """Return a catalog with a timestamp replication key."""
    return CatalogEntry(
        stream='stream', tap_stream_id='stream', table='table',
        schema=Schema(properties={'updated': Schema(type=['null', 'string'], format='date-time')}),
        metadata=[{'breadcrumb': [], 'metadata': {'replication-key': 'updated', 'database-name': 'db'}}],
    )


@pytest.mark.parametrize(('fold', 'expected'), [
    (0, '2024-10-27T00:30:00+00:00'),
    (1, '2024-10-27T01:30:00+00:00'),
])
def test_binlog_timestamp_zoneinfo_preserves_dst_fold(fold: int, expected: str) -> None:
    """Convert local timestamp rows to UTC, including both DST folds."""
    value = datetime.datetime(2024, 10, 27, 2, 30, fold=fold)
    with patch.object(binlog.tzlocal, 'get_localzone', return_value=ZoneInfo('Europe/Amsterdam')):
        record = binlog.row_to_singer_record(catalog(), 1, {'updated': FIELD_TYPE.TIMESTAMP},
                                             {'updated': value}, None)
    assert record.record['updated'] == expected


def test_delete_timestamp_is_utc() -> None:
    """Emit delete timestamps as timezone-aware UTC without deprecated APIs."""
    event = MagicMock(timestamp=0, rows=[{'values': {'updated': 'value'}}])
    entry = catalog()
    binlog.add_automatic_properties(entry, ['updated'])
    with patch.object(binlog, 'get_db_column_types', return_value={}), \
            patch.object(binlog.singer, 'write_message') as write_message:
        count = binlog.handle_delete_rows_event(
            event, entry, {}, ['updated', binlog.SDC_DELETED_AT], 0, None)
    assert count == 1
    assert write_message.call_args.args[0].record[binlog.SDC_DELETED_AT] == '1970-01-01T00:00:00+00:00'


def test_incremental_timestamp_bookmark_is_parsed_for_query() -> None:
    """Resume a timestamp bookmark using a PyMySQL-compatible Pendulum value."""
    state = {'bookmarks': {'stream': {'replication_key': 'updated',
                                      'replication_key_value': '2024-01-02T03:04:05+00:00', 'version': 7}}}
    with patch.object(incremental, 'connect_with_backoff', return_value=MagicMock()), \
            patch.object(incremental.singer, 'write_message'), \
            patch.object(incremental.common, 'sync_query') as sync_query:
        incremental.sync_table(object(), catalog(), state, ['updated'])
    args = sync_query.call_args.args
    parsed = args[-1]['replication_key_value']
    assert isinstance(parsed, pendulum.DateTime)
    assert parsed.isoformat() == '2024-01-02T03:04:05+00:00'
    assert conversions[type(parsed)] is escape_datetime
    assert 'WHERE `updated` >=' in args[3]
    assert state['bookmarks']['stream']['version'] == 7


def test_invalid_timestamp_bookmark_fails_before_query() -> None:
    """Reject corrupt timestamp state rather than executing an unsafe query."""
    state = {'bookmarks': {'stream': {'replication_key': 'updated',
                                      'replication_key_value': 'not-a-timestamp', 'version': 7}}}
    with patch.object(incremental, 'connect_with_backoff', return_value=MagicMock()), \
            patch.object(incremental.singer, 'write_message'), \
            patch.object(incremental.common, 'sync_query') as sync_query:
        with pytest.raises(pendulum.parsing.exceptions.ParserError):
            incremental.sync_table(object(), catalog(), state, ['updated'])
    sync_query.assert_not_called()


def test_changed_replication_key_discards_old_bookmark() -> None:
    """Do not reuse a bookmark belonging to a different replication key."""
    state = {'bookmarks': {'stream': {'replication_key': 'old',
                                      'replication_key_value': 'not-a-timestamp', 'version': 7}}}
    with patch.object(incremental, 'connect_with_backoff', return_value=MagicMock()), \
            patch.object(incremental.singer, 'write_message'), \
            patch.object(incremental.common, 'sync_query') as sync_query:
        incremental.sync_table(object(), catalog(), state, ['updated'])
    assert state['bookmarks']['stream']['replication_key'] == 'updated'
    assert 'replication_key_value' not in state['bookmarks']['stream']
    assert sync_query.call_args.args[-1] == {}
