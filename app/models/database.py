import pymysql
import config


class Database:
    """Handles all MySQL work for the app (raw SQL through PyMySQL)."""

    def __init__(self, use_database=True):
        """Open a database connection when the object is created."""
        params = dict(
            host=config.MYSQL_HOST,
            user=config.MYSQL_USER,
            password=config.MYSQL_PASSWORD,
            cursorclass=pymysql.cursors.DictCursor,
            charset="utf8mb4",
        )
        if use_database:
            params["database"] = config.MYSQL_DATABASE
        self.__connection = pymysql.connect(**params)

    def fetch_one(self, query, params=None):
        """Run a query and return ONE result (or None)."""
        cursor = self.__connection.cursor()
        cursor.execute(query, params)
        result = cursor.fetchone()
        cursor.close()
        return result

    def fetch_all(self, query, params=None):
        """Run a query and return ALL results as a list."""
        cursor = self.__connection.cursor()
        cursor.execute(query, params)
        results = cursor.fetchall()
        cursor.close()
        return results

    def execute(self, query, params=None):
        """Run a query that changes data. Returns the number of rows changed."""
        cursor = self.__connection.cursor()
        cursor.execute(query, params)
        self.__connection.commit()
        changed = cursor.rowcount
        cursor.close()
        return changed

    def insert(self, query, params=None):
        """Run an INSERT and return the new row's id."""
        cursor = self.__connection.cursor()
        cursor.execute(query, params)
        self.__connection.commit()
        new_id = cursor.lastrowid
        cursor.close()
        return new_id

    def close(self):
        """Close the database connection."""
        self.__connection.close()