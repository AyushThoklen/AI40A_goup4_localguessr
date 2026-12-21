import re

from app.models.database import Database
from app.models.usermodels import User


def test_register_validation(make_client):
    c = make_client()
    r = c.post("/register", data={"name": "A", "email": "bad", "password": "secret123", "confirm": "secret123"})
    assert b"valid email" in r.data
    r = c.post("/register", data={"name": "A", "email": "a@b.co", "password": "short", "confirm": "short"})
    assert b"at least 8" in r.data
    r = c.post("/register", data={"name": "A", "email": "a@b.co", "password": "secret123", "confirm": "different1"})
    assert b"do not match" in r.data


def test_register_login_logout_and_duplicate_email(make_user, make_client):
    client, email = make_user("Alice")
    assert client.get("/dashboard").status_code == 200          # registered => logged in

    dup = make_client().post("/register", data={
        "name": "Other", "email": email.upper(), "password": "secret123", "confirm": "secret123"})
    assert b"already registered" in dup.data                    # case-insensitive

    client.get("/logout")
    assert client.get("/dashboard").status_code == 302          # protected again

    other = make_client()
    assert b"Invalid email or password" in other.post(
        "/login", data={"email": email, "password": "wrong"}).data
    ok = other.post("/login", data={"email": email, "password": "secret123"})
    assert ok.status_code == 302 and ok.headers["Location"].endswith("/dashboard")


def test_login_next_param_blocks_open_redirect(make_user, make_client):
    _, email = make_user("Redir")
    c = make_client()
    r = c.post("/login", data={"email": email, "password": "secret123", "next": "//evil.com"})
    assert r.headers["Location"].endswith("/dashboard")
    c.get("/logout")
    r = c.post("/login", data={"email": email, "password": "secret123", "next": "/play"})
    assert r.headers["Location"].endswith("/play")


def test_passwords_are_hashed(make_user):
    _, email = make_user("Hashy")
    row = User().find_by("email", email)
    assert row["password"] != "secret123" and row["password"].startswith(("scrypt:", "pbkdf2:"))

