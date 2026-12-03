"""Initial normalized 3NF tables

Revision ID: 0001
Revises:
Create Date: 2026-12-03
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "departments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("short_name", sa.String(length=50), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "specialties",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["department_id"], ["departments.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_specialties_department_id", "specialties", ["department_id"])

    op.create_table(
        "groups",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("specialty_id", sa.Integer(), nullable=False),
        sa.Column("admission_year", sa.SmallInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "admission_year >= 1990 AND admission_year <= 2100",
            name="ck_groups_admission_year",
        ),
        sa.ForeignKeyConstraint(
            ["specialty_id"], ["specialties.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_groups_specialty_id", "groups", ["specialty_id"])

    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("record_book_number", sa.String(length=50), nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("middle_name", sa.String(length=100), nullable=True),
        sa.Column("group_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "active",
                "academic_leave",
                "expelled",
                "graduated",
                name="student_status",
                native_enum=False,
                length=20,
            ),
            server_default="active",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["group_id"], ["groups.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("record_book_number"),
    )
    op.create_index("ix_students_group_id", "students", ["group_id"])
    op.create_index(
        "ix_students_record_book_number",
        "students",
        ["record_book_number"],
        unique=True,
    )
    op.create_index(
        "ix_students_fio", "students", ["last_name", "first_name", "middle_name"]
    )

    op.create_table(
        "teachers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("middle_name", sa.String(length=100), nullable=True),
        sa.Column("position", sa.String(length=150), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_teachers_fio", "teachers", ["last_name", "first_name", "middle_name"]
    )

    op.create_table(
        "disciplines",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=50), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "curriculum_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("specialty_id", sa.Integer(), nullable=False),
        sa.Column("discipline_id", sa.Integer(), nullable=False),
        sa.Column("semester", sa.SmallInteger(), nullable=False),
        sa.Column(
            "exam_type",
            sa.Enum(
                "exam",
                "credit",
                "diff_credit",
                name="exam_type",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("hours", sa.SmallInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "semester >= 1 AND semester <= 12", name="ck_curriculum_semester"
        ),
        sa.CheckConstraint("hours > 0", name="ck_curriculum_hours"),
        sa.ForeignKeyConstraint(
            ["discipline_id"], ["disciplines.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["specialty_id"], ["specialties.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "specialty_id",
            "discipline_id",
            "semester",
            name="uq_curriculum_spec_disc_sem",
        ),
    )
    op.create_index(
        "ix_curriculum_items_discipline_id", "curriculum_items", ["discipline_id"]
    )
    op.create_index("ix_curriculum_items_semester", "curriculum_items", ["semester"])
    op.create_index(
        "ix_curriculum_items_specialty_id", "curriculum_items", ["specialty_id"]
    )

    op.create_table(
        "grade_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("curriculum_item_id", sa.Integer(), nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=False),
        sa.Column(
            "grade",
            sa.Enum(
                "5",
                "4",
                "3",
                "2",
                "passed",
                "failed",
                "absent",
                name="grade_value",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("exam_date", sa.Date(), nullable=False),
        sa.Column("attempt", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("attempt >= 1", name="ck_grade_records_attempt"),
        sa.ForeignKeyConstraint(
            ["curriculum_item_id"], ["curriculum_items.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["teacher_id"], ["teachers.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "student_id",
            "curriculum_item_id",
            "attempt",
            name="uq_grade_student_item_attempt",
        ),
    )
    op.create_index(
        "ix_grade_records_curriculum_item_id",
        "grade_records",
        ["curriculum_item_id"],
    )
    op.create_index("ix_grade_records_exam_date", "grade_records", ["exam_date"])
    op.create_index("ix_grade_records_student_id", "grade_records", ["student_id"])
    op.create_index("ix_grade_records_teacher_id", "grade_records", ["teacher_id"])

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("middle_name", sa.String(length=100), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "role",
            sa.Enum(
                "admin",
                "staff",
                "viewer",
                name="user_role",
                native_enum=False,
                length=20,
            ),
            server_default="staff",
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "action_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=True),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_action_logs_action", "action_logs", ["action"])
    op.create_index("ix_action_logs_created_at", "action_logs", ["created_at"])
    op.create_index("ix_action_logs_entity_type", "action_logs", ["entity_type"])
    op.create_index("ix_action_logs_user_id", "action_logs", ["user_id"])
    op.create_index("ix_action_logs_username", "action_logs", ["username"])


def downgrade() -> None:
    op.drop_table("action_logs")
    op.drop_table("users")
    op.drop_table("grade_records")
    op.drop_table("curriculum_items")
    op.drop_table("disciplines")
    op.drop_table("teachers")
    op.drop_table("students")
    op.drop_table("groups")
    op.drop_table("specialties")
    op.drop_table("departments")
