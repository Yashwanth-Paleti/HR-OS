"""Database query and mutation service for Module 2 (Interviews & Offers)."""

from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.models import (
    Candidate,
    CandidateStage,
    Employee,
    InterviewScorecard,
    LifecycleStage,
    OnboardingTask,
    TaskOwnerTeam,
    TaskStatus,
)
from app.modules.m2_interviews.consensus import (
    analyze_panel_consensus,
    check_single_scorecard_flag,
)
from app.modules.m2_interviews.schemas import (
    AcceptOfferRequest,
    AcceptOfferResponse,
    CandidateInterviewBundleResponse,
    ConsensusSummaryResponse,
    ScorecardCreateRequest,
    ScorecardResponse,
)


class InterviewService:
    """Service layer managing InterviewScorecard and Candidate -> Employee transitions."""

    @staticmethod
    def _build_consensus_response(
        candidate_id: UUID, scorecards: list[InterviewScorecard]
    ) -> ConsensusSummaryResponse:
        raw = [
            {
                "interviewer_name": sc.interviewer_name,
                "round_name": sc.round_name,
                "technical_score": sc.technical_score,
                "communication_score": sc.communication_score,
                "culture_score": sc.culture_score,
                "feedback_text": sc.feedback_text,
                "ai_flag": sc.ai_flag,
            }
            for sc in scorecards
        ]
        summary = analyze_panel_consensus(raw)
        return ConsensusSummaryResponse(candidate_id=candidate_id, **summary)

    @staticmethod
    async def list_interview_candidates(
        db: AsyncSession,
    ) -> list[CandidateInterviewBundleResponse]:
        """List candidates in SCREENED/INTERVIEWING/OFFERED/HIRED with scorecards."""
        result = await db.execute(
            select(Candidate)
            .where(
                Candidate.stage.in_(
                    [
                        CandidateStage.SCREENED.value,
                        CandidateStage.INTERVIEWING.value,
                        CandidateStage.OFFERED.value,
                        CandidateStage.HIRED.value,
                    ]
                )
            )
            .options(
                selectinload(Candidate.job),
                selectinload(Candidate.scorecards),
            )
            .order_by(Candidate.match_score.desc(), Candidate.created_at.desc())
        )
        candidates = list(result.scalars().all())
        bundles: list[CandidateInterviewBundleResponse] = []
        for cand in candidates:
            sorted_cards = sorted(cand.scorecards, key=lambda s: s.created_at)
            bundles.append(
                CandidateInterviewBundleResponse(
                    id=cand.id,
                    job_id=cand.job_id,
                    job_title=cand.job.title if cand.job else "Open Role",
                    department=cand.job.department if cand.job else "Engineering",
                    seniority=cand.job.seniority if cand.job else "Mid-Senior",
                    name=cand.name,
                    email=cand.email,
                    match_score=cand.match_score,
                    stage=cand.stage,
                    scorecards=[
                        ScorecardResponse.model_validate(sc) for sc in sorted_cards
                    ],
                    consensus=InterviewService._build_consensus_response(
                        cand.id, sorted_cards
                    ),
                )
            )
        return bundles

    @staticmethod
    async def get_candidate(db: AsyncSession, candidate_id: UUID) -> Candidate | None:
        """Fetch a candidate with job, scorecards, and linked employee loaded."""
        result = await db.execute(
            select(Candidate)
            .where(Candidate.id == candidate_id)
            .options(
                selectinload(Candidate.job),
                selectinload(Candidate.scorecards),
                selectinload(Candidate.employee),
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def create_scorecard(
        db: AsyncSession, candidate: Candidate, payload: ScorecardCreateRequest
    ) -> InterviewScorecard:
        """Persist a new panel rubric scorecard and compute AI alignment flag."""
        flag = check_single_scorecard_flag(
            payload.technical_score,
            payload.communication_score,
            payload.culture_score,
            payload.feedback_text,
        )
        scorecard = InterviewScorecard(
            candidate_id=candidate.id,
            interviewer_name=payload.interviewer_name.strip(),
            round_name=payload.round_name.strip(),
            technical_score=payload.technical_score,
            communication_score=payload.communication_score,
            culture_score=payload.culture_score,
            feedback_text=payload.feedback_text.strip(),
            ai_flag=flag,
        )
        db.add(scorecard)
        if candidate.stage == CandidateStage.SCREENED.value:
            candidate.stage = CandidateStage.INTERVIEWING.value

        await db.commit()
        await db.refresh(scorecard)
        return scorecard

    @staticmethod
    async def extend_offer(
        db: AsyncSession, candidate: Candidate
    ) -> Candidate:
        """Move candidate into OFFERED stage."""
        candidate.stage = CandidateStage.OFFERED.value
        await db.commit()
        await db.refresh(candidate)
        return candidate

    @staticmethod
    async def accept_offer_and_create_employee(
        db: AsyncSession, candidate: Candidate, payload: AcceptOfferRequest
    ) -> AcceptOfferResponse:
        """Atomically mark candidate HIRED and create PREBOARDING Employee + tasks."""
        if candidate.employee is not None:
            existing_emp = candidate.employee
            return AcceptOfferResponse(
                candidate_id=candidate.id,
                candidate_stage=candidate.stage,
                employee_id=existing_emp.id,
                employee_code=existing_emp.employee_code,
                employee_name=existing_emp.name,
                lifecycle_stage=existing_emp.lifecycle_stage,
                created_tasks_count=0,
                day1_risk_score=existing_emp.day1_risk_score,
            )

        candidate.stage = CandidateStage.HIRED.value

        short_code = str(candidate.id).split("-")[0][:4].upper()
        emp_code = f"TF-{short_code}"
        work_email = candidate.email
        dup_email = await db.scalar(
            select(Employee).where(Employee.email == work_email)
        )
        if dup_email is not None:
            local, _, domain = work_email.partition("@")
            work_email = f"{local}.{short_code.lower()}@{domain or 'talentflow.io'}"

        days_until_start = (payload.start_date - date.today()).days
        initial_risk = 0.65 if (payload.is_remote and days_until_start <= 7) else 0.35
        initial_tier = "HIGH" if initial_risk >= 0.6 else "MEDIUM"

        employee = Employee(
            candidate_id=candidate.id,
            employee_code=emp_code,
            name=candidate.name,
            email=work_email,
            department=candidate.job.department if candidate.job else "Engineering",
            role_title=candidate.job.title if candidate.job else "Engineer",
            seniority=candidate.job.seniority if candidate.job else "Mid-Senior",
            is_remote=payload.is_remote,
            start_date=payload.start_date,
            exit_date=None,
            lifecycle_stage=LifecycleStage.PREBOARDING.value,
            day1_risk_score=initial_risk,
            day1_shap_reasons={
                "risk_tier": initial_tier,
                "top_factors": [
                    {
                        "feature": "days_until_start",
                        "impact": 0.28,
                        "detail": (
                            f"New hire starts in {days_until_start} day(s); "
                            "run Module 3 XGBoost+SHAP after provisioning kit."
                        ),
                    }
                ],
            },
            exit_risk_score=0.0,
            exit_risk_reasons={},
        )
        db.add(employee)
        await db.flush()

        default_tasks = [
            OnboardingTask(
                employee_id=employee.id,
                owner_team=TaskOwnerTeam.HR.value,
                title="Verify I-9, tax forms, and signed offer agreement",
                status=TaskStatus.PENDING.value,
                due_date=payload.start_date - timedelta(days=2),
                sla_breached=False,
            ),
            OnboardingTask(
                employee_id=employee.id,
                owner_team=TaskOwnerTeam.IT.value,
                title="Provision laptop, Okta SSO, VPN, and repository access",
                status=TaskStatus.PENDING.value,
                due_date=payload.start_date - timedelta(days=1),
                sla_breached=False,
            ),
            OnboardingTask(
                employee_id=employee.id,
                owner_team=TaskOwnerTeam.MANAGER.value,
                title="Assign onboarding buddy and 30-60-90 day ramp plan",
                status=TaskStatus.PENDING.value,
                due_date=payload.start_date,
                sla_breached=False,
            ),
        ]
        db.add_all(default_tasks)
        await db.commit()
        await db.refresh(employee)

        return AcceptOfferResponse(
            candidate_id=candidate.id,
            candidate_stage=candidate.stage,
            employee_id=employee.id,
            employee_code=employee.employee_code,
            employee_name=employee.name,
            lifecycle_stage=employee.lifecycle_stage,
            created_tasks_count=len(default_tasks),
            day1_risk_score=employee.day1_risk_score,
        )
