import logging
import smtplib
from email.message import EmailMessage

import config

log = logging.getLogger(__name__)


def send_mail(to_address, subject, body):
    """Send a plain-text e-mail. Without MAIL_SERVER the message is logged instead."""
    if not config.MAIL_SERVER:
        log.warning("MAIL_SERVER not set - e-mail to %s not sent.\n%s\n%s",
                    to_address, subject, body)
        print(f"\n--- e-mail to {to_address} ---\n{subject}\n{body}\n---------------\n")
        return False

    message = EmailMessage()
    message["From"] = config.MAIL_FROM
    message["To"] = to_address
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(config.MAIL_SERVER, config.MAIL_PORT, timeout=10) as server:
            server.starttls()
            if config.MAIL_USERNAME:
                server.login(config.MAIL_USERNAME, config.MAIL_PASSWORD)
            server.send_message(message)
        return True
    except Exception:
        log.exception("Could not send e-mail to %s", to_address)
        return False
