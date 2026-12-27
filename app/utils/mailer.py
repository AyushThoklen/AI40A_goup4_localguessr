import smtplib
from email.message import EmailMessage

from config import (
    MAIL_SERVER,
    MAIL_PORT,
    MAIL_USERNAME,
    MAIL_PASSWORD,
    MAIL_FROM,
)


def send_password_reset_email(recipient, reset_url):
    """
    Send a password reset email.

    If SMTP is not configured, print the reset link to the console.
    Returns True when the message is sent or displayed successfully.
    """

    subject = "LocalGuessr - Password Reset"

    body = f"""
Hello,

We received a request to reset your LocalGuessr password.

Use the link below to reset your password:

{reset_url}

If you did not request this, you can safely ignore this email.

This link will expire according to the password reset policy.

Regards,
LocalGuessr Team
"""

    if not MAIL_SERVER:
        print("\n========== PASSWORD RESET EMAIL ==========")
        print(f"To: {recipient}")
        print(f"Subject: {subject}")
        print(body)
        print("==========================================\n")
        return True

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = MAIL_FROM
    message["To"] = recipient
    message.set_content(body)

    try:
        with smtplib.SMTP(MAIL_SERVER, MAIL_PORT) as server:
            server.starttls()
            if MAIL_USERNAME and MAIL_PASSWORD:
                server.login(MAIL_USERNAME, MAIL_PASSWORD)
            server.send_message(message)

        return True

    except (smtplib.SMTPException, OSError) as error:
        print(f"Failed to send password reset email: {error}")
        return False
# feat(auth):
# add mailer
# with console
# fallback
# 123