import sqlite3
import tempfile
import unittest
from pathlib import Path

from acp_mcp.store import Store


class StoreConnectionTests(unittest.TestCase):
    def test_connections_close_after_success_and_exception(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory))
            with store.connection() as db:
                self.assertEqual(db.execute('SELECT 1').fetchone()[0], 1)
            with self.assertRaises(sqlite3.ProgrammingError):
                db.execute('SELECT 1')

            with self.assertRaisesRegex(RuntimeError, 'sentinel'):
                with store.connection() as failed:
                    self.assertEqual(failed.execute('SELECT 1').fetchone()[0], 1)
                    raise RuntimeError('sentinel')
            with self.assertRaises(sqlite3.ProgrammingError):
                failed.execute('SELECT 1')

            with store.connection() as reopened:
                self.assertEqual(reopened.execute('SELECT 1').fetchone()[0], 1)


if __name__ == '__main__':
    unittest.main()
