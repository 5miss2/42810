from flask import Blueprint

danger = Blueprint('danger', __name__)

from . import views
