
from fastapi import APIRouter, Depends
from sqlalchemy import select, func, case
from sqlalchemy.orm import Session

from database import get_db
from models import (
    User,
    Assessment,
    Submission,
    ReviewerAssignment,
)
from security import require_role


router = APIRouter(
    prefix="/api/admin/analytics",
    tags=["Admin Analytics"],
)


@router.get("/summary")
def get_analytics_summary(
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    # 1. User statistics
    user_rows = db.execute(
        select(User.role, func.count(User.id))
        .where(User.is_active.is_(True))
        .group_by(User.role)
    ).all()

    users_by_role = {
        role: count for role, count in user_rows
    }

    total_users = sum(users_by_role.values())

    # 2. Assessment statistics
    total_assessments = db.scalar(
        select(func.count(Assessment.id))
    ) or 0

    active_assessments = db.scalar(
        select(func.count(Assessment.id))
        .where(Assessment.is_active.is_(True))
    ) or 0

    # 3. Submission statistics
    submission_rows = db.execute(
        select(
            Submission.status,
            func.count(Submission.id),
        ).group_by(Submission.status)
    ).all()

    submissions_by_status = {
        status: count for status, count in submission_rows
    }

    total_submissions = sum(submissions_by_status.values())

    completed_submissions = submissions_by_status.get(
        "completed", 0
    )

    pending_submissions = total_submissions - completed_submissions

    # 4. Average completed submission percentage
    average_score = db.scalar(
        select(
            func.avg(
                Submission.total_score * 100.0
                / Submission.max_score
            )
        ).where(
            Submission.status == "completed",
            Submission.total_score.is_not(None),
            Submission.max_score > 0,
        )
    )

    # 5. Assessment-wise performance
    assessment_rows = db.execute(
        select(
            Assessment.id,
            Assessment.title,
            Assessment.is_active,
            func.count(Submission.id),
            func.avg(
                case(
                    (
                        (Submission.status == "completed")
                        & (Submission.max_score > 0)
                        & Submission.total_score.is_not(None),
                        Submission.total_score * 100.0
                        / Submission.max_score,
                    ),
                    else_=None,
                )
            ),
        )
        .outerjoin(
            Submission,
            Submission.assessment_id == Assessment.id,
        )
        .group_by(
            Assessment.id,
            Assessment.title,
            Assessment.is_active,
        )
        .order_by(Assessment.id.desc())
    ).all()

    assessment_performance = [
        {
            "assessment_id": assessment_id,
            "assessment_title": title,
            "is_active": is_active,
            "total_submissions": submission_count,
            "average_score_percentage": (
                round(float(avg_score), 2)
                if avg_score is not None
                else None
            ),
        }
        for (
            assessment_id,
            title,
            is_active,
            submission_count,
            avg_score,
        ) in assessment_rows
    ]

    # 6. Reviewer workload
    reviewer_rows = db.execute(
        select(
            User.id,
            User.full_name,
            User.email,
            func.count(ReviewerAssignment.id),
            func.sum(
                case(
                    (
                        ReviewerAssignment.status == "completed",
                        1,
                    ),
                    else_=0,
                )
            ),
        )
        .outerjoin(
            ReviewerAssignment,
            ReviewerAssignment.reviewer_id == User.id,
        )
        .where(
            User.role == "reviewer",
            User.is_active.is_(True),
        )
        .group_by(
            User.id,
            User.full_name,
            User.email,
        )
        .order_by(User.full_name)
    ).all()

    reviewer_workload = [
        {
            "reviewer_id": reviewer_id,
            "reviewer_name": name,
            "reviewer_email": email,
            "total_assignments": total_assignments,
            "completed_assignments": completed_assignments or 0,
            "pending_assignments": (
                total_assignments - (completed_assignments or 0)
            ),
        }
        for (
            reviewer_id,
            name,
            email,
            total_assignments,
            completed_assignments,
        ) in reviewer_rows
    ]

    return {
        "status": "success",
        "overview": {
            "total_users": total_users,
            "total_students": users_by_role.get("student", 0),
            "total_reviewers": users_by_role.get("reviewer", 0),
            "total_assessments": total_assessments,
            "active_assessments": active_assessments,
            "total_submissions": total_submissions,
            "completed_submissions": completed_submissions,
            "pending_submissions": pending_submissions,
            "average_score_percentage": (
                round(float(average_score), 2)
                if average_score is not None
                else None
            ),
        },
        "users_by_role": users_by_role,
        "submissions_by_status": submissions_by_status,
        "assessment_performance": assessment_performance,
        "reviewer_workload": reviewer_workload,
    }
