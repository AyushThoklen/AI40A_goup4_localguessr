import hashlib
import secrets
import time

import config
from app.models.basemodels import BaseModel
from app.models.database import Database


class PasswordReset(BaseModel):
    """One-time password recovery tokens. Only a hash of the token is stored."""

    @property
    def table(self):
        return "password_resets"

    @staticmethod
    def _hash(token):
        return hashlib.sha256(token.encode()).hexdigest()

    def create(self, user_id):
        """Make a new token for a user and return the raw token (for the e-mail)."""
        token = secrets.token_urlsafe(32)
        db = Database()
        # Older unused links stop working as soon as a new one is requested.
        db.execute("UPDATE password_resets SET used = 1 WHERE user_id = %s", (user_id,))
        db.insert(
            "INSERT INTO password_resets (user_id, token_hash, expires_at) "
            "VALUES (%s, %s, %s)",
            (user_id, self._hash(token),
             int(time.time()) + config.PASSWORD_RESET_MINUTES * 60),
        )
        db.close()
        return token

    def find_valid(self, token):
        """Return the reset row if the token exists, is unused and not expired."""
        db = Database()
        row = db.fetch_one(
            "SELECT * FROM password_resets "
            "WHERE token_hash = %s AND used = 0 AND expires_at > %s",
            (self._hash(token), int(time.time())),
        )
        db.close()
        return row

    def mark_used(self, reset_id):
        db = Database()
        db.execute("UPDATE password_resets SET used = 1 WHERE id = %s", (reset_id,))
        db.close()
# feat(auth):
# add password
# reset token
# model
# 123