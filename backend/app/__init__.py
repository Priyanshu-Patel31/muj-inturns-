"""Application factory."""
from typing import Any

from flask import Flask
from flask_cors import CORS

from app.common.database import init_db
from app.common.errors import register_error_handlers
from app.common.health import bp as health_bp
from app.common.logs import configure_logging
from app.common.request_hooks import register_request_hooks
from app.config import get_config, validate_config


def create_app(config_name: str | None = None, **overrides: Any) -> Flask:
    """Build a configured Flask app. `overrides` replace config values (used by tests)."""
    config_class = get_config(config_name)
    app = Flask(__name__, static_folder=None)  # API only: no /static route
    app.config.from_object(config_class)
    app.config.update(overrides)
    validate_config(app.config)

    configure_logging(app)
    init_db(app)
    CORS(
        app,
        resources={r"/api/.*": {"origins": app.config["CORS_ORIGINS"]}},
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        supports_credentials=False,  # JWT travels in a header, not a cookie
        max_age=600,
    )
    register_request_hooks(app)
    register_error_handlers(app)
    app.register_blueprint(health_bp)
    return app