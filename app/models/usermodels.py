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
