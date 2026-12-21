"""
UserController: registration, login, OAuth social login, password recovery.
"""
import logging

from flask import render_template, redirect, url_for, session, request, flash

import config
from app.controllers.basecontroller import BaseController
from app.extensions import oauth
from app.models.passwordresetmodels import PasswordReset
from app.models.usermodels import User
from app.utils.mailer import send_mail
from app.utils.security import valid_email, password_problem, safe_next_url

log = logging.getLogger(__name__)


class UserController(BaseController):

    def __init__(self):
        # Composition: the controller USES model objects.
        self.user_model = User()
        self.reset_model = PasswordReset()

    # ── Home ────────────────────────────────────────────────

    def home(self):
        return render_template("home.html")
