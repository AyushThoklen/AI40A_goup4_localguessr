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

    # ── Schema ──────────────────────────────────────────────

    @staticmethod
    def create_database():
        """Create the MySQL database itself if it does not exist yet."""
        db = Database(use_database=False)
        db.execute(
            f"CREATE DATABASE IF NOT EXISTS `{config.MYSQL_DATABASE}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        db.close()

    TABLES = [
        # Sprint 1 ─ accounts
        """
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(100) NOT NULL UNIQUE,
            password VARCHAR(255) NULL,
            role VARCHAR(20) NOT NULL DEFAULT 'user',
            bio VARCHAR(200) NOT NULL DEFAULT '',
            country VARCHAR(60) NOT NULL DEFAULT '',
            avatar_emoji VARCHAR(16) NOT NULL DEFAULT '🌍',
            avatar_color VARCHAR(7) NOT NULL DEFAULT '#4f8cff',
            oauth_provider VARCHAR(20) NULL,
            oauth_id VARCHAR(100) NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (oauth_provider, oauth_id)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS password_resets (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            token_hash CHAR(64) NOT NULL UNIQUE,
            expires_at BIGINT NOT NULL,
            used TINYINT(1) NOT NULL DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """,
        # Sprint 2/3 ─ game content
        """
        CREATE TABLE IF NOT EXISTS locations (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            country VARCHAR(60) NOT NULL,
            lat DOUBLE NOT NULL,
            lng DOUBLE NOT NULL,
            UNIQUE (name, country)
        )
        """,
        # Sprint 2 ─ lobbies, matches
        """
        CREATE TABLE IF NOT EXISTS games (
            id INT AUTO_INCREMENT PRIMARY KEY,
            code VARCHAR(8) NOT NULL UNIQUE,
            host_id INT NULL,
            mode VARCHAR(10) NOT NULL DEFAULT 'private',
            status VARCHAR(12) NOT NULL DEFAULT 'waiting',
            rounds_total INT NOT NULL DEFAULT 5,
            time_limit INT NOT NULL DEFAULT 60,
            max_players INT NOT NULL DEFAULT 6,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            started_at BIGINT NULL,
            ended_at BIGINT NULL,
            FOREIGN KEY (host_id) REFERENCES users(id) ON DELETE SET NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS game_players (
            id INT AUTO_INCREMENT PRIMARY KEY,
            game_id INT NOT NULL,
            user_id INT NOT NULL,
            is_ready TINYINT(1) NOT NULL DEFAULT 0,
            total_score INT NOT NULL DEFAULT 0,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (game_id, user_id),
            FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """,
        # The location is copied into the round, so history survives edits
        # or deletion of the locations table.
        """
        CREATE TABLE IF NOT EXISTS game_rounds (
            id INT AUTO_INCREMENT PRIMARY KEY,
            game_id INT NOT NULL,
            round_number INT NOT NULL,
            loc_name VARCHAR(100) NOT NULL,
            loc_country VARCHAR(60) NOT NULL,
            loc_lat DOUBLE NOT NULL,
            loc_lng DOUBLE NOT NULL,
            started_at DOUBLE NULL,
            ended TINYINT(1) NOT NULL DEFAULT 0,
            pano_id VARCHAR(100) NULL,
            use_streetview TINYINT(1) NOT NULL DEFAULT 0,
            UNIQUE (game_id, round_number),
            FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE
        )
        """,
        # How many Street View panoramas we have loaded per month (free-tier guard).
        """
        CREATE TABLE IF NOT EXISTS streetview_usage (
            month CHAR(7) NOT NULL PRIMARY KEY,
            loads INT NOT NULL DEFAULT 0
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS guesses (
            id INT AUTO_INCREMENT PRIMARY KEY,
            game_id INT NOT NULL,
            round_id INT NOT NULL,
            user_id INT NOT NULL,
            lat DOUBLE NULL,
            lng DOUBLE NULL,
            distance_km DOUBLE NULL,
            score INT NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (round_id, user_id),
            FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE,
            FOREIGN KEY (round_id) REFERENCES game_rounds(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """,
        # Sprint 3 ─ lobby chat
        """
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            game_id INT NOT NULL,
            user_id INT NOT NULL,
            message VARCHAR(300) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """,
        "CREATE TABLE IF NOT EXISTS friendships (id INT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, friend_id INT NOT NULL, status VARCHAR(10) NOT NULL, UNIQUE (user_id, friend_id), FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE, FOREIGN KEY (friend_id) REFERENCES users(id) ON DELETE CASCADE)",
        "CREATE TABLE IF NOT EXISTS invites (id INT AUTO_INCREMENT PRIMARY KEY, from_id INT NOT NULL, to_id INT NOT NULL, game_id INT NOT NULL, FOREIGN KEY (from_id) REFERENCES users(id) ON DELETE CASCADE, FOREIGN KEY (to_id) REFERENCES users(id) ON DELETE CASCADE, FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE)",
        "CREATE TABLE IF NOT EXISTS reports (id INT AUTO_INCREMENT PRIMARY KEY, reporter_id INT NOT NULL, target_id INT NOT NULL, reason VARCHAR(300) NOT NULL, FOREIGN KEY (reporter_id) REFERENCES users(id) ON DELETE CASCADE, FOREIGN KEY (target_id) REFERENCES users(id) ON DELETE CASCADE)",
        "CREATE TABLE IF NOT EXISTS custom_maps (id INT AUTO_INCREMENT PRIMARY KEY, owner_id INT NOT NULL, name VARCHAR(60) NOT NULL, FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE)",
        "CREATE TABLE IF NOT EXISTS custom_map_locations (id INT AUTO_INCREMENT PRIMARY KEY, map_id INT NOT NULL, name VARCHAR(100) NOT NULL, country VARCHAR(60) NOT NULL, lat DOUBLE NOT NULL, lng DOUBLE NOT NULL, FOREIGN KEY (map_id) REFERENCES custom_maps(id) ON DELETE CASCADE)",
        "CREATE TABLE IF NOT EXISTS game_maps (id INT AUTO_INCREMENT PRIMARY KEY, game_id INT NOT NULL, map_id INT NOT NULL, FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE, FOREIGN KEY (map_id) REFERENCES custom_maps(id) ON DELETE CASCADE)",
        "CREATE TABLE IF NOT EXISTS bans (id INT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL UNIQUE, FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)"
    ]

    @staticmethod
    def create_tables():
        """Create the database, its tables and the starter data."""
        Database.create_database()
        db = Database()
        for ddl in Database.TABLES:
            db.execute(ddl)

        # Databases created before Street View support lack two round columns.
        for column in ("pano_id VARCHAR(100) NULL",
                       "use_streetview TINYINT(1) NOT NULL DEFAULT 0"):
            try:
                db.execute(f"ALTER TABLE game_rounds ADD COLUMN {column}")
            except Exception:
                pass    # column already exists

        # A game that was running when the server stopped cannot continue.

        db.close()

        from app.models.locationmodels import Location
        Location().seed_if_empty()
