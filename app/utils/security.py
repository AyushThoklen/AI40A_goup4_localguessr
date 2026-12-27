import re

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def valid_email(email):
    return bool(EMAIL_PATTERN.match(email)) and len(email) <= 100


def password_problem(password):
    """Return a message if the password is too weak, otherwise None."""
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if password.isdigit() or password.isalpha():
        return "Password must mix letters with numbers or symbols."
    return None


def safe_next_url(url):
    """Only allow redirects to paths on this site."""
    if url and url.startswith("/") and not url.startswith("//") and "\\" not in url:
        return url
    return None

#modified for security.
# 123