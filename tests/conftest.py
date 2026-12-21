import os
import sys
import tempfile

import pymysql
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config                                   # noqa: E402
from sqlite_shim import make_connect            # noqa: E402


@pytest.fixture(scope="session")
def app():
    db_file = os.path.join(tempfile.mkdtemp(), "test.db")
    original = pymysql.connect
    pymysql.connect = make_connect(db_file)

    # Fast game for tests
    config.GAME_START_DELAY = 0.2
    config.ROUND_RESULT_DELAY = 0.3
    config.MIN_TIME_LIMIT = 1
    config.GUESS_GRACE_SECONDS = 0.2

    from app import create_app
    flask_app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False})
    yield flask_app
    pymysql.connect = original


@pytest.fixture()
def make_client(app):
    """Factory: each call gives an independent browser (own cookies)."""
    def _make():
        return app.test_client()
    return _make


_counter = {"n": 0}


@pytest.fixture()
def make_user(make_client):
    """Factory: registers a fresh user and returns (client, email)."""
    def _make(name="Player"):
        _counter["n"] += 1
        email = f"{name.lower()}{_counter['n']}@example.com"
        client = make_client()
        response = client.post("/register", data={
            "name": name, "email": email, "password": "secret123", "confirm": "secret123"})
        assert response.status_code == 302, response.data
        return client, email
    return _make
