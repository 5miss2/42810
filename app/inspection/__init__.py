from flask import Blueprint

inspection = Blueprint('inspection', __name__)

from . import views
