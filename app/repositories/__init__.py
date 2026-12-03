from app.repositories.audit_repo import AuditRepository
from app.repositories.base import BaseRepository
from app.repositories.curriculum_repo import CurriculumRepository
from app.repositories.department_repo import DepartmentRepository
from app.repositories.discipline_repo import DisciplineRepository
from app.repositories.grade_repo import GradeRecordRepository
from app.repositories.group_repo import GroupRepository
from app.repositories.specialty_repo import SpecialtyRepository
from app.repositories.student_repo import StudentRepository
from app.repositories.teacher_repo import TeacherRepository
from app.repositories.user_repo import UserRepository

__all__ = [
    "AuditRepository",
    "BaseRepository",
    "CurriculumRepository",
    "DepartmentRepository",
    "DisciplineRepository",
    "GradeRecordRepository",
    "GroupRepository",
    "SpecialtyRepository",
    "StudentRepository",
    "TeacherRepository",
    "UserRepository",
]
