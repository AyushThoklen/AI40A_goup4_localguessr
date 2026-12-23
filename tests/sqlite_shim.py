"""
A tiny stand-in for pymysql so the test-suite runs without a MySQL server.

The application code is untouched: it still calls pymysql.connect(...) and sends
MySQL-style SQL (%s placeholders, AUTO_INCREMENT). This shim translates those few
differences and runs the statements on a temporary SQLite file.

NOTE: this checks the app's logic, not MySQL itself. Run the app against a real
MySQL server before handing in.
"""
import re
import sqlite3


def _translate(query):
    query = query.replace("%s", "?")
    query = re.sub(r"INT\s+AUTO_INCREMENT\s+PRIMARY\s+KEY",
                   "INTEGER PRIMARY KEY AUTOINCREMENT", query, flags=re.I)
    return query


class _Cursor:
    def __init__(self, connection):
        self._cursor = connection.cursor()
        self.rowcount = 0
        self.lastrowid = None

    def execute(self, query, params=None):
        if query.strip().upper().startswith("CREATE DATABASE"):
            return
        self._cursor.execute(_translate(query), tuple(params) if params else ())
        self.rowcount = self._cursor.rowcount
        self.lastrowid = self._cursor.lastrowid

    def _as_dict(self, row):
        if row is None:
            return None
        return {col[0]: value for col, value in zip(self._cursor.description, row)}

    def fetchone(self):
        return self._as_dict(self._cursor.fetchone())

    def fetchall(self):
        return [self._as_dict(row) for row in self._cursor.fetchall()]

    def close(self):
        self._cursor.close()


class _Connection:
    def __init__(self, path):
        self._connection = sqlite3.connect(path, timeout=15, check_same_thread=False)
        self._connection.execute("PRAGMA foreign_keys = ON")

    def cursor(self):
        return _Cursor(self._connection)

    def commit(self):
        self._connection.commit()

    def close(self):
        self._connection.close()


def make_connect(path):
    def connect(**_kwargs):
        return _Connection(path)
    return connect
#  123
