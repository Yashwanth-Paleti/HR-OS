"""Unified Employee & Access Graph ORM schema (SQLAlchemy 2.0)."""

import enum
import uuid
from datetime import date, datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class UserRole(str, enum.Enum):
    RECRUITER = "RECRUITER"
    HIRING_MANAGER = "HIRING_MANAGER"
    HR_ADMIN = "HR_ADMIN"
    IT_ADMIN = "IT_ADMIN"
    EMPLOYEE = "EMPLOYEE"


class JobStatus(str, enum.Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"


class CandidateStage(str, enum.Enum):
    APPLIED = "APPLIED"
    SCREENED = "SCREENED"
    INTERVIEWING = "INTERVIEWING"
    OFFERED = "OFFERED"
    HIRED = "HIRED"
    REJECTED = "REJECTED"


class LifecycleStage(str, enum.Enum):
    PREBOARDING = "PREBOARDING"
    ACTIVE = "ACTIVE"
    OFFBOARDING = "OFFBOARDING"
    EXITED = "EXITED"


class TaskOwnerTeam(str, enum.Enum):
    HR = "HR"
    IT = "IT"
    MANAGER = "MANAGER"


class TaskStatus(str, enum.Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class AssetItemType(str, enum.Enum):
    HARDWARE = "HARDWARE"
    SAAS_LICENSE = "SAAS_LICENSE"
    CLOUD_IAM = "CLOUD_IAM"
    REPO_ACCESS = "REPO_ACCESS"


class PrivilegeLevel(str, enum.Enum):
    STANDARD = "STANDARD"
    ADMIN = "ADMIN"


class AssetStatus(str, enum.Enum):
    REQUESTED = "REQUESTED"
    PROVISIONED = "PROVISIONED"
    REVOKED = "REVOKED"


class PolicyCategory(str, enum.Enum):
    LEAVE = "LEAVE"
    PAYROLL = "PAYROLL"
    IT_SECURITY = "IT_SECURITY"
    EXPENSES = "EXPENSES"


class User(Base):
    """Platform user across recruiting, HR/IT operations, and employee personas."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(
        String(32), nullable=False, default=UserRole.EMPLOYEE.value
    )
    department: Mapped[str] = mapped_column(String(100), nullable=False)


class Job(Base):
    """Open or closed job requisition with 384-dim JD embedding."""

    __tablename__ = "jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=False)
    seniority: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    jd_embedding: Mapped[list[float] | None] = mapped_column(
        Vector(384), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=JobStatus.OPEN.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    candidates: Mapped[list["Candidate"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class Candidate(Base):
    """Job applicant tracked across shortlisting and interviews."""

    __tablename__ = "candidates"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    resume_text: Mapped[str] = mapped_column(Text, nullable=False)
    parsed_skills: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    resume_embedding: Mapped[list[float] | None] = mapped_column(
        Vector(384), nullable=True
    )
    match_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    match_explanation: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    stage: Mapped[str] = mapped_column(
        String(32), nullable=False, default=CandidateStage.APPLIED.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    job: Mapped["Job"] = relationship(back_populates="candidates")
    scorecards: Mapped[list["InterviewScorecard"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )
    employee: Mapped["Employee | None"] = relationship(
        back_populates="candidate", uselist=False
    )


class InterviewScorecard(Base):
    """Structured interview rubric evaluation submitted by a panelist."""

    __tablename__ = "interview_scorecards"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False,
    )
    interviewer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    round_name: Mapped[str] = mapped_column(String(100), nullable=False)
    technical_score: Mapped[int] = mapped_column(Integer, nullable=False)
    communication_score: Mapped[int] = mapped_column(Integer, nullable=False)
    culture_score: Mapped[int] = mapped_column(Integer, nullable=False)
    feedback_text: Mapped[str] = mapped_column(Text, nullable=False)
    ai_flag: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    candidate: Mapped["Candidate"] = relationship(back_populates="scorecards")


class Employee(Base):
    """Central Employee node linking preboarding, active tenure, and offboarding."""

    __tablename__ = "employees"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("candidates.id", ondelete="SET NULL"),
        nullable=True,
    )
    employee_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=False)
    role_title: Mapped[str] = mapped_column(String(150), nullable=False)
    seniority: Mapped[str] = mapped_column(String(64), nullable=False)
    is_remote: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    exit_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    lifecycle_stage: Mapped[str] = mapped_column(
        String(32), nullable=False, default=LifecycleStage.PREBOARDING.value
    )
    day1_risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    day1_shap_reasons: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    exit_risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    exit_risk_reasons: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )

    candidate: Mapped["Candidate | None"] = relationship(back_populates="employee")
    onboarding_tasks: Mapped[list["OnboardingTask"]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )
    assets_and_access: Mapped[list["AssetAndAccess"]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )


class OnboardingTask(Base):
    """Cross-team onboarding action item tied to an employee's Day-1 readiness."""

    __tablename__ = "onboarding_tasks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE"),
        nullable=False,
    )
    owner_team: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=TaskStatus.PENDING.value
    )
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    sla_breached: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    employee: Mapped["Employee"] = relationship(back_populates="onboarding_tasks")


class AssetAndAccess(Base):
    """Hardware, SaaS, cloud IAM, and repo permissions provisioned or revoked."""

    __tablename__ = "assets_and_access"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE"),
        nullable=False,
    )
    item_type: Mapped[str] = mapped_column(String(32), nullable=False)
    item_name: Mapped[str] = mapped_column(String(200), nullable=False)
    privilege_level: Mapped[str] = mapped_column(
        String(32), nullable=False, default=PrivilegeLevel.STANDARD.value
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=AssetStatus.REQUESTED.value
    )

    employee: Mapped["Employee"] = relationship(back_populates="assets_and_access")


class PolicyDocumentChunk(Base):
    """Chunked HR/IT policy knowledge base indexed for BM25 + pgvector RAG."""

    __tablename__ = "policy_document_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    doc_title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(384), nullable=True)
