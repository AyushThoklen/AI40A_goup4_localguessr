from werkzeug.security import generate_password_hash, check_password_hash
from app.models.basemodels import BaseModel
from app.models.database import Database


class User(BaseModel):
    """A single player. Inherits find_by_id, find_all, etc."""

    @property
    def table(self):
        return "users"

    def __init__(self, name=None, email=None, password=None, role="user"):
        self.name = name
        self.email = email
        self.__password = None  # Private attribute!
        self.role = role
        self.oauth_provider = None
        self.oauth_id = None

        if password:
            self.set_password(password)

    # ── Password handling ───────────────────────────────────

    def set_password(self, plain_password):
        """Hash and store the password. The only way to set it."""
        self.__password = generate_password_hash(plain_password)

    def check_password(self, plain_password):
        """Check if the given password matches the stored hash."""
        if self.__password is None:
            return False
        return check_password_hash(self.__password, plain_password)

    def has_password(self):
        """OAuth-only accounts have no password until they set one."""
        return self.__password is not None

    # ── Create / update / delete ────────────────────────────

    def save(self):
        """Insert this user into the database. Returns the new id."""
        db = Database()
        new_id = db.insert(
            "INSERT INTO users (name, email, password, role, oauth_provider, oauth_id) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (self.name, self.email, self.__password, self.role,
             self.oauth_provider, self.oauth_id),
        )
        db.close()
        return new_id

    def update_profile(self, user_id, bio="", country="", avatar_emoji="🌍",
                       avatar_color="#4f8cff", update_password=False):
        """Update the editable profile fields (never the role)."""
        db = Database()
        if update_password:
            db.execute(
                "UPDATE users SET name=%s, email=%s, bio=%s, country=%s, "
                "avatar_emoji=%s, avatar_color=%s, password=%s WHERE id=%s",
                (self.name, self.email, bio, country, avatar_emoji,
                 avatar_color, self.__password, user_id),
            )
        else:
            db.execute(
                "UPDATE users SET name=%s, email=%s, bio=%s, country=%s, "
                "avatar_emoji=%s, avatar_color=%s WHERE id=%s",
                (self.name, self.email, bio, country, avatar_emoji,
                 avatar_color, user_id),
            )
        db.close()

    def update_password(self, user_id):
        """Save only the password (used by password recovery)."""
        db = Database()
        db.execute("UPDATE users SET password=%s WHERE id=%s",
                   (self.__password, user_id))
        db.close()

    def link_oauth(self, user_id, provider, oauth_id):
        """Attach a social login to an existing account."""
        db = Database()
        db.execute(
            "UPDATE users SET oauth_provider=%s, oauth_id=%s WHERE id=%s",
            (provider, oauth_id, user_id),
        )
        db.close()

    def email_exists(self, exclude_id=None):
        """Check if this email is already used. exclude_id skips one user."""
        db = Database()
        if exclude_id:
            result = db.fetch_one(
                "SELECT id FROM users WHERE email = %s AND id != %s",
                (self.email, exclude_id),
            )
        else:
            result = db.fetch_one(
                "SELECT id FROM users WHERE email = %s", (self.email,)
            )
        db.close()
        return result is not None

    def find_by_oauth(self, provider, oauth_id):
        """Find the account linked to a social login."""
        db = Database()
        result = db.fetch_one(
            "SELECT * FROM users WHERE oauth_provider = %s AND oauth_id = %s",
            (provider, oauth_id),
        )
        db.close()
        return result

    @classmethod
    def from_db(cls, data):
        """Build a User object from a database row (dictionary)."""
        if data is None:
            return None
        user = cls()
        user.name = data["name"]
        user.email = data["email"]
        user.__password = data["password"]
        user.role = data["role"]
        user.oauth_provider = data["oauth_provider"]
        user.oauth_id = data["oauth_id"]
        return user

    def __str__(self):
        return f"User(name={self.name}, email={self.email}, role={self.role})"

    def __repr__(self):
        return f"<User email={self.email}>"

    def find_all(self, order_by="id"):
        """List users without exposing password hashes."""
        db = Database()
        results = db.fetch_all(
            f"SELECT id, name, email, role FROM {self.table} ORDER BY {order_by}"
        )
        db.close()
        return results
# # #mofified feat(auth):
# # add User model
# # with hashed
# # passwords
# feat(auth):
# add user save
# and update
# methods