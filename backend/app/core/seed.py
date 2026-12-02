"""Idempotent demo dataset seeder for the unified Employee & Access Graph."""

import hashlib
import math
import uuid
from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import (
    AssetAndAccess,
    AssetItemType,
    AssetStatus,
    Candidate,
    CandidateStage,
    Employee,
    InterviewScorecard,
    Job,
    JobStatus,
    LifecycleStage,
    OnboardingTask,
    PolicyCategory,
    PolicyDocumentChunk,
    PrivilegeLevel,
    TaskOwnerTeam,
    TaskStatus,
    User,
    UserRole,
)


def _deterministic_uuid(key: str) -> uuid.UUID:
    """Return a stable UUIDv5 so seeding can be safely re-run idempotently."""
    return uuid.uuid5(uuid.NAMESPACE_DNS, f"talentflow.os/{key}")


def _stub_unit_vector(text_seed: str, dim: int = 384) -> list[float]:
    """Generate a deterministic unit-normalized 384-dim placeholder vector.

    Module 1 and Module 4 overwrite these placeholders with real local
    sentence-transformers/all-MiniLM-L6-v2 embeddings during runtime inference.
    """
    digest = hashlib.sha256(text_seed.encode("utf-8")).digest()
    raw = [((digest[i % len(digest)] + i) % 97) / 97.0 - 0.5 for i in range(dim)]
    norm = math.sqrt(sum(v * v for v in raw)) or 1.0
    return [round(v / norm, 6) for v in raw]


async def _upsert_if_missing(db: AsyncSession, model_cls: type[Any], obj: Any) -> bool:
    """Insert record only if its primary key is not already present."""
    existing = await db.get(model_cls, obj.id)
    if existing is None:
        db.add(obj)
        return True
    return False


async def seed_demo_data(db: AsyncSession) -> dict[str, Any]:
    """Populate realistic demo records across all 8 unified schema tables."""
    today = date.today()
    inserted_counts: dict[str, int] = {
        "users": 0,
        "jobs": 0,
        "candidates": 0,
        "scorecards": 0,
        "employees": 0,
        "onboarding_tasks": 0,
        "assets_and_access": 0,
        "policy_chunks": 0,
    }

    # 1. Users (personas)
    users = [
        User(
            id=_deterministic_uuid("user-recruiter"),
            name="Maya Lin",
            email="maya.lin@talentflow.io",
            role=UserRole.RECRUITER.value,
            department="Talent Acquisition",
        ),
        User(
            id=_deterministic_uuid("user-hr-admin"),
            name="Elena Rostova",
            email="elena.rostova@talentflow.io",
            role=UserRole.HR_ADMIN.value,
            department="People Operations",
        ),
        User(
            id=_deterministic_uuid("user-it-admin"),
            name="Marcus Vance",
            email="marcus.vance@talentflow.io",
            role=UserRole.IT_ADMIN.value,
            department="IT & Security",
        ),
        User(
            id=_deterministic_uuid("user-hiring-mgr"),
            name="Devon Brooks",
            email="devon.brooks@talentflow.io",
            role=UserRole.HIRING_MANAGER.value,
            department="Platform Engineering",
        ),
    ]
    for user in users:
        if await _upsert_if_missing(db, User, user):
            inserted_counts["users"] += 1

    # 2. Open Jobs (2)
    job_backend_id = _deterministic_uuid("job-senior-backend")
    job_designer_id = _deterministic_uuid("job-product-designer")
    jobs = [
        Job(
            id=job_backend_id,
            title="Senior Backend Engineer",
            department="Platform Engineering",
            seniority="Senior",
            description=(
                "Build resilient async Python microservices with FastAPI, PostgreSQL, "
                "pgvector, Redis, and Kubernetes for AI-driven enterprise workflows."
            ),
            required_skills=[
                "Python",
                "FastAPI",
                "PostgreSQL",
                "pgvector",
                "Redis",
                "Docker",
                "Kubernetes",
            ],
            jd_embedding=_stub_unit_vector("Senior Backend Engineer Python FastAPI"),
            status=JobStatus.OPEN.value,
        ),
        Job(
            id=job_designer_id,
            title="Product Designer",
            department="Design Systems",
            seniority="Mid-Senior",
            description=(
                "Design enterprise SaaS workflows in Figma, lead user research, "
                "build accessible React/Tailwind component specs, and partner with PMs."
            ),
            required_skills=[
                "Figma",
                "Design Systems",
                "User Research",
                "Prototyping",
                "Accessibility",
                "Tailwind CSS",
            ],
            jd_embedding=_stub_unit_vector("Product Designer Figma Design Systems"),
            status=JobStatus.OPEN.value,
        ),
    ]
    for job in jobs:
        if await _upsert_if_missing(db, Job, job):
            inserted_counts["jobs"] += 1

    # 3. Candidates (4 across APPLIED, INTERVIEWING, OFFERED)
    cand_1_id = _deterministic_uuid("cand-priya-sharma")
    cand_2_id = _deterministic_uuid("cand-liam-oconnor")
    cand_3_id = _deterministic_uuid("cand-sofia-alvarez")
    cand_4_id = _deterministic_uuid("cand-noah-kim")

    candidates = [
        Candidate(
            id=cand_1_id,
            job_id=job_backend_id,
            name="Priya Sharma",
            email="priya.sharma@example.com",
            resume_text=(
                "Staff-track backend engineer with 7 years in Python, FastAPI, "
                "async SQLAlchemy, PostgreSQL, pgvector semantic search, Redis, and Docker."
            ),
            parsed_skills=[
                "Python",
                "FastAPI",
                "PostgreSQL",
                "pgvector",
                "Redis",
                "Docker",
            ],
            resume_embedding=_stub_unit_vector("Priya Sharma Python FastAPI pgvector"),
            match_score=0.91,
            match_explanation={
                "matched_skills": [
                    "Python",
                    "FastAPI",
                    "PostgreSQL",
                    "pgvector",
                    "Redis",
                    "Docker",
                ],
                "missing_skills": ["Kubernetes"],
                "rationale": (
                    "Strong semantic alignment with async FastAPI and pgvector stack; "
                    "only production Kubernetes orchestration is missing."
                ),
            },
            stage=CandidateStage.OFFERED.value,
        ),
        Candidate(
            id=cand_2_id,
            job_id=job_backend_id,
            name="Liam O'Connor",
            email="liam.oconnor@example.com",
            resume_text=(
                "Backend engineer experienced in Python, Django, PostgreSQL, Docker, "
                "and Kubernetes deployments on AWS EKS."
            ),
            parsed_skills=["Python", "Django", "PostgreSQL", "Docker", "Kubernetes"],
            resume_embedding=_stub_unit_vector("Liam OConnor Python Django Kubernetes"),
            match_score=0.78,
            match_explanation={
                "matched_skills": ["Python", "PostgreSQL", "Docker", "Kubernetes"],
                "missing_skills": ["FastAPI", "pgvector", "Redis"],
                "rationale": (
                    "Solid Python and Kubernetes foundation; lacks direct FastAPI and "
                    "pgvector vector-search experience."
                ),
            },
            stage=CandidateStage.INTERVIEWING.value,
        ),
        Candidate(
            id=cand_3_id,
            job_id=job_designer_id,
            name="Sofia Alvarez",
            email="sofia.alvarez@example.com",
            resume_text=(
                "Senior product designer specializing in B2B SaaS design systems, "
                "Figma tokens, WCAG accessibility, and rapid interactive prototyping."
            ),
            parsed_skills=[
                "Figma",
                "Design Systems",
                "Accessibility",
                "Prototyping",
                "User Research",
            ],
            resume_embedding=_stub_unit_vector("Sofia Alvarez Figma Design Systems"),
            match_score=0.88,
            match_explanation={
                "matched_skills": [
                    "Figma",
                    "Design Systems",
                    "Accessibility",
                    "Prototyping",
                    "User Research",
                ],
                "missing_skills": ["Tailwind CSS"],
                "rationale": (
                    "Covers 5/6 core design competencies with deep enterprise design "
                    "system leadership."
                ),
            },
            stage=CandidateStage.INTERVIEWING.value,
        ),
        Candidate(
            id=cand_4_id,
            job_id=job_designer_id,
            name="Noah Kim",
            email="noah.kim@example.com",
            resume_text=(
                "UI/UX designer focused on consumer mobile apps, Figma prototyping, "
                "and brand illustration."
            ),
            parsed_skills=["Figma", "Prototyping", "Visual Design"],
            resume_embedding=_stub_unit_vector("Noah Kim Figma mobile prototyping"),
            match_score=0.62,
            match_explanation={
                "matched_skills": ["Figma", "Prototyping"],
                "missing_skills": [
                    "Design Systems",
                    "User Research",
                    "Accessibility",
                    "Tailwind CSS",
                ],
                "rationale": (
                    "Strong visual craft in Figma, but limited enterprise B2B design "
                    "system and accessibility exposure."
                ),
            },
            stage=CandidateStage.APPLIED.value,
        ),
    ]
    for candidate in candidates:
        if await _upsert_if_missing(db, Candidate, candidate):
            inserted_counts["candidates"] += 1

    # Interview scorecards for interviewing/offered candidates
    scorecards = [
        InterviewScorecard(
            id=_deterministic_uuid("sc-priya-sysdesign"),
            candidate_id=cand_1_id,
            interviewer_name="Devon Brooks",
            round_name="System Design",
            technical_score=5,
            communication_score=5,
            culture_score=4,
            feedback_text=(
                "Designed an async vector indexing pipeline cleanly with clear "
                "latency budgets and failure recovery."
            ),
            ai_flag=None,
        ),
        InterviewScorecard(
            id=_deterministic_uuid("sc-liam-coding"),
            candidate_id=cand_2_id,
            interviewer_name="Devon Brooks",
            round_name="Async Architecture",
            technical_score=4,
            communication_score=4,
            culture_score=4,
            feedback_text=(
                "Strong SQL fundamentals; needed minor prompting around asyncpg "
                "connection pooling."
            ),
            ai_flag="CALIBRATION_CHECK",
        ),
    ]
    for sc in scorecards:
        if await _upsert_if_missing(db, InterviewScorecard, sc):
            inserted_counts["scorecards"] += 1

    # 4. Employees (3: PREBOARDING high risk, ACTIVE, OFFBOARDING w/ admin)
    emp_pre_id = _deterministic_uuid("emp-preboarding-arjun")
    emp_act_id = _deterministic_uuid("emp-active-claire")
    emp_off_id = _deterministic_uuid("emp-offboarding-jordan")

    employees = [
        Employee(
            id=emp_pre_id,
            candidate_id=None,
            employee_code="TF-1042",
            name="Arjun Mehta",
            email="arjun.mehta@talentflow.io",
            department="Platform Engineering",
            role_title="Senior Backend Engineer",
            seniority="Senior",
            is_remote=True,
            start_date=today + timedelta(days=3),
            exit_date=None,
            lifecycle_stage=LifecycleStage.PREBOARDING.value,
            day1_risk_score=0.84,
            day1_shap_reasons={
                "risk_tier": "HIGH",
                "top_factors": [
                    {
                        "feature": "pending_remote_laptop_shipment",
                        "impact": 0.42,
                        "detail": "Remote hardware MacBook Pro is still in REQUESTED state 3 days before start.",
                    },
                    {
                        "feature": "is_remote_shipping_lead_time",
                        "impact": 0.24,
                        "detail": "Remote onboarding requires carrier transit buffer.",
                    },
                    {
                        "feature": "overdue_it_sla_tasks",
                        "impact": 0.18,
                        "detail": "Okta SSO & VPN provisioning task is past SLA.",
                    },
                ],
            },
            exit_risk_score=0.0,
            exit_risk_reasons={},
        ),
        Employee(
            id=emp_act_id,
            candidate_id=None,
            employee_code="TF-0891",
            name="Claire Bennett",
            email="claire.bennett@talentflow.io",
            department="Platform Engineering",
            role_title="Staff Software Engineer",
            seniority="Staff",
            is_remote=False,
            start_date=today - timedelta(days=240),
            exit_date=None,
            lifecycle_stage=LifecycleStage.ACTIVE.value,
            day1_risk_score=0.08,
            day1_shap_reasons={
                "risk_tier": "LOW",
                "top_factors": [
                    {
                        "feature": "all_assets_provisioned",
                        "impact": -0.35,
                        "detail": "Hardware, AWS IAM, and GitHub access active.",
                    }
                ],
            },
            exit_risk_score=0.12,
            exit_risk_reasons={},
        ),
        Employee(
            id=emp_off_id,
            candidate_id=None,
            employee_code="TF-0615",
            name="Jordan Mercer",
            email="jordan.mercer@talentflow.io",
            department="Cloud Infrastructure",
            role_title="Principal DevOps Engineer",
            seniority="Principal",
            is_remote=True,
            start_date=today - timedelta(days=610),
            exit_date=today + timedelta(days=5),
            lifecycle_stage=LifecycleStage.OFFBOARDING.value,
            day1_risk_score=0.05,
            day1_shap_reasons={},
            exit_risk_score=0.89,
            exit_risk_reasons={
                "risk_tier": "CRITICAL",
                "reasons": [
                    "Holds unrevoked ADMIN privileges on AWS Production IAM.",
                    "Holds ADMIN repository permissions on talentflow-core.",
                    "Remote company laptop return has not yet been confirmed.",
                ],
            },
        ),
    ]
    for emp in employees:
        if await _upsert_if_missing(db, Employee, emp):
            inserted_counts["employees"] += 1

    # 5. Onboarding Tasks (6)
    tasks = [
        OnboardingTask(
            id=_deterministic_uuid("task-1"),
            employee_id=emp_pre_id,
            owner_team=TaskOwnerTeam.IT.value,
            title="Ship remote MacBook Pro M3 & YubiKey",
            status=TaskStatus.PENDING.value,
            due_date=today - timedelta(days=1),
            sla_breached=True,
        ),
        OnboardingTask(
            id=_deterministic_uuid("task-2"),
            employee_id=emp_pre_id,
            owner_team=TaskOwnerTeam.IT.value,
            title="Provision Okta SSO, Slack, and WireGuard VPN",
            status=TaskStatus.IN_PROGRESS.value,
            due_date=today,
            sla_breached=True,
        ),
        OnboardingTask(
            id=_deterministic_uuid("task-3"),
            employee_id=emp_pre_id,
            owner_team=TaskOwnerTeam.HR.value,
            title="Verify I-9 and direct deposit tax forms",
            status=TaskStatus.COMPLETED.value,
            due_date=today - timedelta(days=2),
            sla_breached=False,
        ),
        OnboardingTask(
            id=_deterministic_uuid("task-4"),
            employee_id=emp_pre_id,
            owner_team=TaskOwnerTeam.MANAGER.value,
            title="Assign onboarding buddy and 30-60-90 day plan",
            status=TaskStatus.PENDING.value,
            due_date=today + timedelta(days=2),
            sla_breached=False,
        ),
        OnboardingTask(
            id=_deterministic_uuid("task-5"),
            employee_id=emp_act_id,
            owner_team=TaskOwnerTeam.HR.value,
            title="Complete annual security awareness training",
            status=TaskStatus.COMPLETED.value,
            due_date=today - timedelta(days=200),
            sla_breached=False,
        ),
        OnboardingTask(
            id=_deterministic_uuid("task-6"),
            employee_id=emp_act_id,
            owner_team=TaskOwnerTeam.MANAGER.value,
            title="90-day engineering architecture check-in",
            status=TaskStatus.COMPLETED.value,
            due_date=today - timedelta(days=150),
            sla_breached=False,
        ),
    ]
    for task in tasks:
        if await _upsert_if_missing(db, OnboardingTask, task):
            inserted_counts["onboarding_tasks"] += 1

    # 6. AssetAndAccess (6)
    assets = [
        AssetAndAccess(
            id=_deterministic_uuid("asset-1"),
            employee_id=emp_pre_id,
            item_type=AssetItemType.HARDWARE.value,
            item_name='MacBook Pro 16" M3 Max',
            privilege_level=PrivilegeLevel.STANDARD.value,
            status=AssetStatus.REQUESTED.value,
        ),
        AssetAndAccess(
            id=_deterministic_uuid("asset-2"),
            employee_id=emp_act_id,
            item_type=AssetItemType.HARDWARE.value,
            item_name='MacBook Pro 14" M3 Pro',
            privilege_level=PrivilegeLevel.STANDARD.value,
            status=AssetStatus.PROVISIONED.value,
        ),
        AssetAndAccess(
            id=_deterministic_uuid("asset-3"),
            employee_id=emp_act_id,
            item_type=AssetItemType.CLOUD_IAM.value,
            item_name="AWS Staging IAM Role",
            privilege_level=PrivilegeLevel.STANDARD.value,
            status=AssetStatus.PROVISIONED.value,
        ),
        AssetAndAccess(
            id=_deterministic_uuid("asset-4"),
            employee_id=emp_act_id,
            item_type=AssetItemType.REPO_ACCESS.value,
            item_name="github.com/talentflow/core-api",
            privilege_level=PrivilegeLevel.STANDARD.value,
            status=AssetStatus.PROVISIONED.value,
        ),
        AssetAndAccess(
            id=_deterministic_uuid("asset-5"),
            employee_id=emp_off_id,
            item_type=AssetItemType.CLOUD_IAM.value,
            item_name="AWS Production Root & Billing IAM",
            privilege_level=PrivilegeLevel.ADMIN.value,
            status=AssetStatus.PROVISIONED.value,
        ),
        AssetAndAccess(
            id=_deterministic_uuid("asset-6"),
            employee_id=emp_off_id,
            item_type=AssetItemType.REPO_ACCESS.value,
            item_name="github.com/talentflow/infra-terraform",
            privilege_level=PrivilegeLevel.ADMIN.value,
            status=AssetStatus.PROVISIONED.value,
        ),
    ]
    for asset in assets:
        if await _upsert_if_missing(db, AssetAndAccess, asset):
            inserted_counts["assets_and_access"] += 1

    # 7. PolicyDocumentChunk (5)
    policy_chunks = [
        PolicyDocumentChunk(
            id=_deterministic_uuid("policy-leave-pto"),
            doc_title="Global Time Off & Leave Handbook",
            category=PolicyCategory.LEAVE.value,
            chunk_text=(
                "Full-time employees receive 22 days of paid annual leave per calendar "
                "year plus 10 regional public holidays. Leave requests exceeding 5 "
                "consecutive business days require manager approval at least 14 days prior."
            ),
            embedding=_stub_unit_vector("paid annual leave 22 days manager approval"),
        ),
        PolicyDocumentChunk(
            id=_deterministic_uuid("policy-leave-parental"),
            doc_title="Parental & Family Care Policy",
            category=PolicyCategory.LEAVE.value,
            chunk_text=(
                "TalentFlow provides 16 weeks of 100% paid parental leave for primary "
                "and secondary caregivers within the first 12 months of birth or adoption."
            ),
            embedding=_stub_unit_vector("parental leave 16 weeks 100% paid"),
        ),
        PolicyDocumentChunk(
            id=_deterministic_uuid("policy-expenses-wfh"),
            doc_title="Remote Work & Home Office Stipend Policy",
            category=PolicyCategory.EXPENSES.value,
            chunk_text=(
                "Remote and hybrid employees are eligible for a one-time $1,200 WFH "
                "ergonomic setup reimbursement (desk, chair, monitor) within 90 days of "
                "start date, plus a $75/month internet stipend."
            ),
            embedding=_stub_unit_vector("WFH 1200 home office reimbursement internet"),
        ),
        PolicyDocumentChunk(
            id=_deterministic_uuid("policy-it-offboarding"),
            doc_title="Zero-Leakage Access & Offboarding Standard",
            category=PolicyCategory.IT_SECURITY.value,
            chunk_text=(
                "All ADMIN cloud IAM roles, SSH keys, and GitHub organization tokens "
                "must be revoked by IT Security within 1 hour of an employee's exit "
                "timestamp. Company laptops must be shipped via prepaid insured courier "
                "within 5 business days."
            ),
            embedding=_stub_unit_vector("ADMIN IAM revoke 1 hour offboarding laptop"),
        ),
        PolicyDocumentChunk(
            id=_deterministic_uuid("policy-payroll-cycle"),
            doc_title="Payroll & Direct Deposit Schedule",
            category=PolicyCategory.PAYROLL.value,
            chunk_text=(
                "Salaried employees are paid semi-monthly on the 15th and last business "
                "day of each month. Expense reimbursements approved before the 10th are "
                "included in the mid-month payroll run."
            ),
            embedding=_stub_unit_vector("payroll semi-monthly 15th last business day"),
        ),
    ]
    for chunk in policy_chunks:
        if await _upsert_if_missing(db, PolicyDocumentChunk, chunk):
            inserted_counts["policy_chunks"] += 1

    await db.commit()

    totals = {
        "jobs": await db.scalar(select(func.count(Job.id))) or 0,
        "candidates": await db.scalar(select(func.count(Candidate.id))) or 0,
        "employees": await db.scalar(select(func.count(Employee.id))) or 0,
        "onboarding_tasks": await db.scalar(select(func.count(OnboardingTask.id))) or 0,
        "assets_and_access": await db.scalar(select(func.count(AssetAndAccess.id))) or 0,
        "policy_chunks": await db.scalar(select(func.count(PolicyDocumentChunk.id))) or 0,
    }
    return {
        "status": "seeded",
        "newly_inserted": inserted_counts,
        "totals": totals,
    }
