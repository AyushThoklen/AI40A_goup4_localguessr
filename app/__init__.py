import datetime

from flask import Flask, render_template, redirect, url_for, flash, request
from flask_wtf.csrf import CSRFError

import config
from app.extensions import socketio, csrf, oauth
from app.models.database import Database


def _register_oauth_providers():