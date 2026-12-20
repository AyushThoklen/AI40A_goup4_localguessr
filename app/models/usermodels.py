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

  