"""Health endpoints. They reveal status only, never error details."""
import logging

from flask import Blueprint, jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.common.database import get_db

logger = logging.getLogger(__name__)
bp = Blueprint("health", __name__, url_prefix="/api/health")


@bp.get("")
def liveness():
    """Is the process up? Does not touch the database."""
    return jsonify(status="ok")


@bp.get("/db")
def readiness():
    """Can we reach MySQL?"""
    try:
        get_db().execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Database health check failed")
        return jsonify(status="unavailable"), 503
    return jsonify(status="ok")