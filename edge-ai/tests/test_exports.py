"""Kiểm tra đóng kết nối đọc: giữ tham chiếu mạnh để lộ lỗi cả trên Linux."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from export_charts import read_records


class ExportConnectionTests(unittest.TestCase):
    def check_read(self, payload, expected_error=None, create_table=True):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'du lieu #1.sqlite3'
            with closing(sqlite3.connect(path)) as database:
                if create_table:
                    database.execute('CREATE TABLE records(id INTEGER PRIMARY KEY,kind TEXT,payload TEXT)')
                    database.execute('INSERT INTO records(kind,payload) VALUES(?,?)', ('output', payload))
                    database.commit()
            real_connect = sqlite3.connect
            opened = []

            def tracked_connect(*args, **kwargs):
                connection = real_connect(*args, **kwargs)
                opened.append(connection)
                return connection

            try:
                with patch('export_charts.sqlite3.connect', side_effect=tracked_connect):
                    if expected_error is None:
                        self.assertEqual(read_records(path), [{'v': None}])
                    else:
                        with self.assertRaises(expected_error):
                            read_records(path)
                self.assertEqual(len(opened), 1)
                for connection in opened:
                    with self.assertRaises(sqlite3.ProgrammingError):
                        connection.execute('SELECT 1')
                # Thao tác này cũng phát hiện handle chưa đóng trên Windows.
                path.unlink()
            finally:
                for connection in opened:
                    connection.close()

    def test_read_closes_database_and_quotes_path(self):
        self.check_read('{"v": null}')

    def test_read_closes_on_invalid_json(self):
        self.check_read('{invalid', json.JSONDecodeError)

    def test_read_closes_on_query_error(self):
        self.check_read('', sqlite3.OperationalError, create_table=False)


if __name__ == '__main__':
    unittest.main()
