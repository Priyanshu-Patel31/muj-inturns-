"""Import every model so Base.metadata knows all tables (Alembic relies on this)."""
from app.auth.models import User  # noqa: F401
from app.companies.models import Company  # noqa: F401
from app.roles.models import Role, RoleSkill  # noqa: F401
from app.skills.models import Course, CourseMapping, Skill  # noqa: F401
from app.students.models import Certification, Project, Student, StudentCourse, student_skills  # 
from app.matching.models import MatchResult  # noqa: F401noqa: F401
from app.resumes.models import Resume  # noqa: F401
from app.applications.models import Application  # noqa: F401