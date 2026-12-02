import unittest
import pytest

from unittest.mock import patch, MagicMock, call

from pymysql.cursors import Cursor
from singer import CatalogEntry

from tap_mysql.connection import MySQLConnection, fetch_server_id, fetch_server_uuid

import tap_mysql.connection


class TestConnection(unittest.TestCase):

    def test_connection_initializes_without_connecting(self) -> None:
        """Construct an ordinary connection without opening a socket."""
        config = {'user': 'unused', 'password': 'unused', 'host': 'unused', 'port': 3306}
        with patch('pymysql.connections.Connection.__init__', return_value=None) as init:
            connection = MySQLConnection(config)
        self.assertTrue(init.call_args.kwargs['defer_connect'])
        self.assertIsNone(init.call_args.kwargs['ssl'])
        self.assertEqual(connection.session_sqls, tap_mysql.connection.DEFAULT_SESSION_SQLS)

    def test_internal_hostname_rejected_before_writing_certificates(self) -> None:
        """Fail closed when a TLS hostname override cannot be honored."""
        config = {'user': 'unused', 'password': 'unused', 'host': 'unused', 'port': 3306,
                  'ssl_ca': 'unused', 'ssl_cert': 'unused', 'ssl_key': 'unused',
                  'internal_hostname': 'different-host'}
        with patch('builtins.open') as open_mock, pytest.raises(ValueError, match='internal_hostname'):
            MySQLConnection(config)
        open_mock.assert_not_called()

    @patch('tap_mysql.connection.connect_with_backoff')
    def test_fetch_server_id(self, connect_with_backoff):

        mysql_con = MagicMock(spec_set=MySQLConnection).return_value
        cur_mock = MagicMock(spec_set=Cursor).return_value
        cur_mock.__enter__.return_value.fetchone.return_value = [111]

        mysql_con.__enter__.return_value.cursor.return_value = cur_mock

        connect_with_backoff.return_value = mysql_con

        result = fetch_server_id(mysql_con)

        self.assertEqual(111, result)

        connect_with_backoff.assert_called_with(mysql_con)

        cur_mock.__enter__.return_value.execute.assert_has_calls(
            [
                call('SELECT @@server_id'),
            ]
        )

    @patch('tap_mysql.connection.connect_with_backoff')
    def test_fetch_server_uuid(self, connect_with_backoff):

        mysql_con = MagicMock(spec_set=MySQLConnection).return_value
        cur_mock = MagicMock(spec_set=Cursor).return_value
        cur_mock.__enter__.return_value.fetchone.return_value = ['dkfhdsf0-ejr-dfbsf-dnfnsbdmfbdf']

        mysql_con.__enter__.return_value.cursor.return_value = cur_mock

        connect_with_backoff.return_value = mysql_con

        result = fetch_server_uuid(mysql_con)

        self.assertEqual('dkfhdsf0-ejr-dfbsf-dnfnsbdmfbdf', result)

        connect_with_backoff.assert_called_with(mysql_con)

        cur_mock.__enter__.return_value.execute.assert_has_calls(
            [
                call('SELECT @@server_uuid'),
            ]
        )
