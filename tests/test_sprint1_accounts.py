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


def test_profile_customization(make_user):
    client, _ = make_user("Carol")
    r = client.post("/profile/update", data={
        "name": "Carol C", "email": "carol.new@example.com", "country": "Nepal", "bio": "Hi!",
        "avatar_emoji": "🦊", "avatar_color": "#34c38f"})
    assert r.status_code == 302
    row = User().find_by("email", "carol.new@example.com")
    assert (row["name"], row["country"], row["bio"], row["avatar_emoji"], row["avatar_color"]) == \
           ("Carol C", "Nepal", "Hi!", "🦊", "#34c38f")
    assert "Carol C".encode() in client.get("/profile").data

    bad = client.post("/profile/update", data={
        "name": "X", "email": "carol.new@example.com", "avatar_emoji": "💀", "avatar_color": "#34c38f"})
    assert b"pick an avatar" in bad.data                         # only allowed avatars


def test_profile_cannot_take_another_users_email(make_user):
    _, email_a = make_user("Dan")
    client_b, _ = make_user("Eve")
    r = client_b.post("/profile/update", data={
        "name": "Eve", "email": email_a, "avatar_emoji": "🌍", "avatar_color": "#4f8cff"})
    assert b"already used" in r.data


def test_change_password_requires_current(make_user, make_client):
    client, email = make_user("Frank")
    base = {"name": "Frank", "email": email, "avatar_emoji": "🌍", "avatar_color": "#4f8cff"}
    r = client.post("/profile/update", data={**base, "current_password": "nope",
                                              "new_password": "newpass99", "confirm_password": "newpass99"})
    assert b"Current password is incorrect" in r.data
    client.post("/profile/update", data={**base, "current_password": "secret123",
                                          "new_password": "newpass99", "confirm_password": "newpass99"})
    assert make_client().post("/login", data={"email": email, "password": "newpass99"}).status_code == 302


def test_password_recovery_flow(make_user, make_client, capfd):
    _, email = make_user("Grace")
    anon = make_client()

    # unknown email gets the very same answer (no account enumeration)
    unknown = anon.post("/forgot-password", data={"email": "nobody@example.com"}, follow_redirects=True)
    known = anon.post("/forgot-password", data={"email": email}, follow_redirects=True)
    assert b"reset link is on its way" in unknown.data and b"reset link is on its way" in known.data

    link = re.search(r"/reset-password/([\w-]+)", capfd.readouterr().out).group(1)
    assert anon.get(f"/reset-password/{link}").status_code == 200

    weak = anon.post(f"/reset-password/{link}", data={"password": "short", "confirm": "short"})
    assert b"at least 8" in weak.data
    anon.post(f"/reset-password/{link}", data={"password": "brandnew1", "confirm": "brandnew1"})

    assert anon.post("/login", data={"email": email, "password": "brandnew1"}).status_code == 302
    reuse = anon.get(f"/reset-password/{link}", follow_redirects=True)   # one-time use
    assert b"invalid or has expired" in reuse.data
    assert anon.get("/reset-password/not-a-real-token").status_code == 302


def test_expired_reset_token_rejected(make_user, make_client, capfd):
    _, email = make_user("Heidi")
    c = make_client()
    c.post("/forgot-password", data={"email": email})
    token = re.search(r"/reset-password/([\w-]+)", capfd.readouterr().out).group(1)
    db = Database()
    db.execute("UPDATE password_resets SET expires_at = 1")
    db.close()
    assert c.get(f"/reset-password/{token}").status_code == 302


def test_account_deletion(make_user, make_client):
    client, email = make_user("Ivan")
    wrong = client.post("/profile/delete", data={"password": "wrong-pass"}, follow_redirects=True)
    assert b"was not deleted" in wrong.data
    assert User().find_by("email", email) is not None

    client.post("/profile/delete", data={"password": "secret123"})
    assert User().find_by("email", email) is None
    assert client.get("/dashboard").status_code == 302            # session cleared
    assert make_client().post("/login", data={"email": email, "password": "secret123"}).status_code == 200


def test_oauth_unconfigured_is_graceful(make_client):
    r = make_client().get("/auth/google", follow_redirects=True)
    assert b"not configured" in r.data


def test_oauth_account_creation_and_linking(make_user, make_client):
    """The post-provider logic (find / link / create) without calling Google."""
    from app import create_app  # noqa: F401  (app already built by fixture)
    from app.controllers.usercontroller import UserController
    model = User()

    # new social user gets an account with no password
    u = User(name="Social", email="social@example.com")
    u.oauth_provider, u.oauth_id = "google", "g-123"
    u.save()
    row = model.find_by_oauth("google", "g-123")
    assert row["email"] == "social@example.com"
    assert not User.from_db(row).has_password()
    assert not User.from_db(row).check_password("")

    # an existing email-password account can be linked to a provider
    _, email = make_user("Linker")
    existing = model.find_by("email", email)
    model.link_oauth(existing["id"], "github", "gh-9")
    assert model.find_by_oauth("github", "gh-9")["id"] == existing["id"]
    assert UserController._read_identity("nope", None, {}) is None
# 123