"""Application factory."""
from typing import Any

from flask import Flask
from flask_cors import CORS

from app import models as _models  # noqa: F401  (registers every table AND mapper)
from app.auth.routes import bp as auth_bp
from app.companies.routes import bp as companies_bp
from app.roles.routes import company_bp as company_roles_bp
from app.roles.routes import student_bp as roles_bp
from app.skills.routes import bp as skills_bp
from app.students.routes import bp as students_bp
from app.common.database import init_db
from app.common.errors import register_error_handlers
from app.common.health import bp as health_bp
from app.common.logs import configure_logging
from app.common.rate_limit import init_rate_limit
from app.common.request_hooks import register_request_hooks
from app.config import get_config, validate_config
from app.courses.routes import bp as courses_bp
from app.students.skill_routes import bp as student_skills_bp
from app.matching.engine import MatchConfig
from app.matching.routes import bp as matching_bp  
from app.learning.routes import bp as learning_bp    
from app.resumes.routes import bp as resumes_bp
from app.resumes.analysis_routes import bp as resume_analysis_bp
from app.applications.routes import company_bp as company_applications_bp
from app.applications.routes import student_bp as student_applications_bp

def create_app(config_name: str | None = None, **overrides: Any) -> Flask:
    """Build a configured Flask app. `overrides` replace config values (used by tests)."""
    config_class = get_config(config_name)
    app = Flask(__name__, static_folder=None)  # API only: no /static route
    app.config.from_object(config_class)
    app.config.update(overrides)
    validate_config(app.config)
    try:
        app.extensions["match_config"] = MatchConfig.from_mapping(app.config)
    except (ValueError, TypeError) as exc:
        raise RuntimeError(f"Invalid matching configuration: {exc}") from None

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
    init_rate_limit(app)  # sign-in / registration limits; trusted-proxy handling
    register_error_handlers(app)
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(students_bp)
    app.register_blueprint(companies_bp)
    app.register_blueprint(company_roles_bp)
    app.register_blueprint(roles_bp)
    app.register_blueprint(skills_bp)
    app.register_blueprint(courses_bp)
    app.register_blueprint(student_skills_bp)
    app.register_blueprint(matching_bp)
    app.register_blueprint(learning_bp)
    app.register_blueprint(resumes_bp)
    app.register_blueprint(resume_analysis_bp)
    app.register_blueprint(student_applications_bp)
    app.register_blueprint(company_applications_bp)
    return app
