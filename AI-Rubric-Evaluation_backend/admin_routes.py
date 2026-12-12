from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from typing import Literal
from pydantic import BaseModel, Field
from decimal import Decimal
from database import get_db
import logging
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from models import (
    User,
    Assessment,
    AssessmentQuestion,
    Submission,
    ReviewerAssignment,
    EvaluationResult,
    SubmissionAnswer,
)
from security import require_role


router = APIRouter(
    prefix="/api/admin",
    tags=["Admin"],
)

logger = logging.getLogger(__name__)


def get_locked_active_admins(db: Session) -> list[User]:
    """Lock active administrator rows while protecting the final admin."""
    return db.scalars(
        select(User)
        .where(
            User.role == "admin",
            User.is_active.is_(True),
        )
        .order_by(User.id)
        .with_for_update()
    ).all()


def commit_admin_transaction(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        logger.exception("Admin transaction failed due to a data conflict.")
        raise HTTPException(
            status_code=409,
            detail="The requested change conflicts with existing data.",
        ) from None
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Admin database transaction failed.")
        raise HTTPException(
            status_code=500,
            detail="Unable to save admin changes. Please try again.",
        ) from None

class RoleUpdateRequest(BaseModel):
    role: Literal["student", "reviewer", "admin"]

class AssessmentCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    max_score: Decimal = Field(
        default=Decimal("50.00"),
        gt=0,
        le=100000
    )

class QuestionCreateRequest(BaseModel):
    question_text: str = Field(min_length=5, max_length=10000)
    rubric: str = Field(min_length=5, max_length=20000)
    max_marks: Decimal = Field(gt=0, le=100000)
    display_order: int = Field(ge=1)

class AssessmentUpdateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    max_score: Decimal = Field(gt=0, le=100000)

@router.get("/assessments/{assessment_id}/questions")
def list_assessment_questions(
    assessment_id: int,
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    assessment = db.get(Assessment, assessment_id)

    if assessment is None:
        raise HTTPException(
            status_code=404,
            detail="Assessment not found.",
        )

    questions = db.scalars(
        select(AssessmentQuestion)
        .where(AssessmentQuestion.assessment_id == assessment_id)
        .order_by(AssessmentQuestion.display_order)
    ).all()

    return {
        "status": "success",
        "assessment_id": assessment_id,
        "total": len(questions),
        "questions": [
            {
                "id": question.id,
                "question_text": question.question_text,
                "rubric": question.rubric,
                "max_marks": float(question.max_marks),
                "display_order": question.display_order,
            }
            for question in questions
        ],
    }



@router.put("/assessments/{assessment_id}/questions/{question_id}")
def update_assessment_question(
    assessment_id: int,
    question_id: int,
    request: QuestionCreateRequest,
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    question = db.scalar(
        select(AssessmentQuestion).where(
            AssessmentQuestion.id == question_id,
            AssessmentQuestion.assessment_id == assessment_id,
        )
    )

    if question is None:
        raise HTTPException(status_code=404, detail="Question not found.")

    question_text = request.question_text.strip()
    rubric = request.rubric.strip()

    if not question_text or not rubric:
        raise HTTPException(
            status_code=422,
            detail="Question text and rubric cannot be empty.",
        )

    duplicate_order = db.scalar(
        select(AssessmentQuestion).where(
            AssessmentQuestion.assessment_id == assessment_id,
            AssessmentQuestion.display_order == request.display_order,
            AssessmentQuestion.id != question_id,
        )
    )

    if duplicate_order:
        raise HTTPException(
            status_code=409,
            detail="This question display order already exists.",
        )

    assessment = db.get(Assessment, assessment_id)

    current_total = db.scalar(
        select(func.coalesce(func.sum(AssessmentQuestion.max_marks), 0))
        .where(
            AssessmentQuestion.assessment_id == assessment_id,
            AssessmentQuestion.id != question_id,
        )
    )

    if current_total + request.max_marks > assessment.max_score:
        raise HTTPException(
            status_code=422,
            detail="Total question marks cannot exceed assessment maximum score.",
        )

    question.question_text = question_text
    question.rubric = rubric
    question.max_marks = request.max_marks
    question.display_order = request.display_order

    commit_admin_transaction(db)
    db.refresh(question)

    return {
        "status": "success",
        "message": "Question updated successfully.",
        "question_id": question.id,
    }


@router.delete("/assessments/{assessment_id}/questions/{question_id}")
def delete_assessment_question(
    assessment_id: int,
    question_id: int,
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    question = db.scalar(
        select(AssessmentQuestion).where(
            AssessmentQuestion.id == question_id,
            AssessmentQuestion.assessment_id == assessment_id,
        )
    )

    if question is None:
        raise HTTPException(status_code=404, detail="Question not found.")

    # Prevent deleting a question already used by student submissions.
    # existing_answer = db.scalar(
    #     select(Submission.id)
    #     .join(
    #         Submission.answers.property.mapper.class_,
    #         Submission.id == SubmissionAnswer.submission_id,
    #     )
    #     .where(SubmissionAnswer.question_id == question_id)
    #     .limit(1)
    # )
    existing_answer = db.scalar(
    select(SubmissionAnswer.id)
    .where(SubmissionAnswer.question_id == question_id)
    .limit(1)
)

    if existing_answer:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete a question that has student submissions.",
        )

    db.delete(question)
    commit_admin_transaction(db)

    return {
        "status": "success",
        "message": "Question deleted successfully.",
    }

def get_count(db: Session, model, *conditions):
    statement = select(func.count()).select_from(model)

    if conditions:
        statement = statement.where(*conditions)

    return db.scalar(statement) or 0


@router.get("/dashboard")
def get_admin_dashboard(
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    # User statistics
    total_students = get_count(
        db, User, User.role == "student"
    )

    total_reviewers = get_count(
        db, User, User.role == "reviewer"
    )

    total_admins = get_count(
        db, User, User.role == "admin"
    )

    total_users = get_count(db, User)

    # Assessment and submission statistics
    total_assessments = get_count(db, Assessment)

    active_assessments = get_count(
        db, Assessment, Assessment.is_active.is_(True)
    )

    total_submissions = get_count(db, Submission)

    # Reviewer workflow statistics
    pending_reviews = get_count(
        db,
        ReviewerAssignment,
        ReviewerAssignment.status.in_(["assigned", "in_review"]),
    )

    completed_reviews = get_count(
        db,
        ReviewerAssignment,
        ReviewerAssignment.status == "completed",
    )

    # AI evaluation statistics
    total_evaluations = get_count(db, EvaluationResult)

    approved_evaluations = get_count(
        db,
        EvaluationResult,
        EvaluationResult.is_approved.is_(True),
    )

    return {
        "status": "success",
        "admin": {
            "id": current_admin.id,
            "full_name": current_admin.full_name,
            "email": current_admin.email,
            "role": current_admin.role,
        },
        "statistics": {
            "users": {
                "total": total_users,
                "students": total_students,
                "reviewers": total_reviewers,
                "admins": total_admins,
            },
            "assessments": {
                "total": total_assessments,
                "active": active_assessments,
            },
            "submissions": {
                "total": total_submissions,
            },
            "reviews": {
                "pending": pending_reviews,
                "completed": completed_reviews,
            },
            "evaluations": {
                "total": total_evaluations,
                "approved": approved_evaluations,
            },
        },
    }


@router.post("/assessments", status_code=201)
def create_assessment(
    request: AssessmentCreateRequest,
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    title = request.title.strip()

    if not title:
        raise HTTPException(
            status_code=422,
            detail="Assessment title cannot be empty.",
        )

    assessment = Assessment(
        title=title,
        description=request.description,
        max_score=request.max_score,
        is_active=True,
    )

    db.add(assessment)
    commit_admin_transaction(db)
    db.refresh(assessment)

    return {
        "status": "success",
        "message": "Assessment created successfully.",
        "assessment": {
            "id": assessment.id,
            "title": assessment.title,
            "description": assessment.description,
            "max_score": float(assessment.max_score),
            "is_active": assessment.is_active,
            "created_at": assessment.created_at,
        },
    }


@router.get("/review-queue/unassigned")
def list_unassigned_submissions(
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    records = db.execute(
        select(Submission, Assessment, User)
        .join(
            Assessment,
            Submission.assessment_id == Assessment.id,
        )
        .join(
            User,
            Submission.user_id == User.id,
        )
        .outerjoin(
            ReviewerAssignment,
            ReviewerAssignment.submission_id == Submission.id,
        )
        .where(
            Submission.status.in_(
                ["completed", "manual_review", "failed"]
            ),
            ReviewerAssignment.id.is_(None),
            User.is_active.is_(True),
        )
        .order_by(Submission.submitted_at.desc())
    ).all()

    submissions = []

    for submission, assessment, student in records:
        submissions.append({
            "submission_id": submission.id,
            "assessment_id": assessment.id,
            "assessment_title": assessment.title,
            "student_name": student.full_name,
            "student_email": student.email,
            "submission_status": submission.status,
            "total_score": (
                float(submission.total_score)
                if submission.total_score is not None
                else None
            ),
            "max_score": (
                float(submission.max_score)
                if submission.max_score is not None
                else float(assessment.max_score)
            ),
            "submitted_at": submission.submitted_at,
        })

    return {
        "status": "success",
        "total": len(submissions),
        "submissions": submissions,
    }


@router.get("/users")
def list_admin_users(
    search: str | None = Query(default=None, max_length=255),
    role: str | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    allowed_roles = {"student", "reviewer", "admin"}

    if role and role not in allowed_roles:
        raise HTTPException(
            status_code=400,
            detail="Invalid role filter.",
        )

    conditions = []

    if role:
        conditions.append(User.role == role)

    if search:
        search_term = f"%{search.strip()}%"
        conditions.append(
            or_(
                User.full_name.ilike(search_term),
                User.email.ilike(search_term),
            )
        )

    statement = select(User)

    count_statement = select(func.count()).select_from(User)

    if conditions:
        statement = statement.where(*conditions)
        count_statement = count_statement.where(*conditions)

    total = db.scalar(count_statement) or 0

    users = db.scalars(
        statement
        .order_by(User.created_at.desc())
        .offset(skip)
        .limit(limit)
    ).all()

    return {
        "status": "success",
        "total": total,
        "skip": skip,
        "limit": limit,
        "users": [
            {
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
                "role": user.role,
                "created_at": user.created_at,
            }
            for user in users
        ],
    }


@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: int,
    request: RoleUpdateRequest,
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    # Find the target user
    target_user = db.get(User, user_id)

    if not target_user:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    # Prevent an administrator from changing their own role
    if target_user.id == current_admin.id:
        raise HTTPException(
            status_code=400,
            detail="You cannot change your own role.",
        )

    old_role = target_user.role
    new_role = request.role

    # Preserve at least one active administrator.
    if (
        old_role == "admin"
        and new_role != "admin"
        and target_user.is_active
    ):
        active_admins = get_locked_active_admins(db)

        if len(active_admins) <= 1:
            raise HTTPException(
                status_code=409,
                detail="Cannot remove the last active administrator.",
            )

    target_user.role = new_role

    commit_admin_transaction(db)
    db.refresh(target_user)

    return {
        "status": "success",
        "message": "User role updated successfully.",
        "user": {
            "id": target_user.id,
            "full_name": target_user.full_name,
            "email": target_user.email,
            "previous_role": old_role,
            "new_role": target_user.role,
        },
    }


@router.patch("/users/{user_id}/status")
def update_user_status(
    user_id: int,
    is_active: bool,
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    target_user = db.get(User, user_id)

    if not target_user:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    # Prevent an administrator from deactivating their own account
    if target_user.id == current_admin.id and not is_active:
        raise HTTPException(
            status_code=400,
            detail="You cannot deactivate your own account.",
        )

    # Preserve at least one active administrator.
    if (
        target_user.role == "admin"
        and target_user.is_active
        and not is_active
    ):
        active_admins = get_locked_active_admins(db)

        if len(active_admins) <= 1:
            raise HTTPException(
                status_code=409,
                detail="Cannot deactivate the last active administrator.",
            )

    target_user.is_active = is_active

    commit_admin_transaction(db)
    db.refresh(target_user)

    return {
        "status": "success",
        "message": (
            "Account activated successfully."
            if is_active
            else "Account deactivated successfully."
        ),
        "user": {
            "id": target_user.id,
            "full_name": target_user.full_name,
            "email": target_user.email,
            "role": target_user.role,
            "is_active": target_user.is_active,
        },
    }


@router.get("/assessments")
def list_assessments(
    search: str | None = Query(default=None, max_length=200),
    is_active: bool | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    query = select(Assessment)

    if search:
        search_term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Assessment.title.ilike(search_term),
                Assessment.description.ilike(search_term),
            )
        )

    if is_active is not None:
        query = query.where(Assessment.is_active == is_active)

    total = db.scalar(
        select(func.count()).select_from(query.subquery())
    )

    assessments = db.scalars(
        query
        .order_by(Assessment.created_at.desc())
        .offset(skip)
        .limit(limit)
    ).all()

    return {
        "status": "success",
        "total": total,
        "skip": skip,
        "limit": limit,
        "assessments": [
            {
                "id": assessment.id,
                "title": assessment.title,
                "description": assessment.description,
                "max_score": float(assessment.max_score),
                "is_active": assessment.is_active,
                "created_at": assessment.created_at,
            }
            for assessment in assessments
        ],
    }


@router.post("/assessments/{assessment_id}/questions", status_code=201)
def create_assessment_question(
    assessment_id: int,
    request: QuestionCreateRequest,
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    assessment = db.get(Assessment, assessment_id)

    if assessment is None:
        raise HTTPException(
            status_code=404,
            detail="Assessment not found.",
        )

    question_text = request.question_text.strip()
    rubric = request.rubric.strip()

    if not question_text or not rubric:
        raise HTTPException(
            status_code=422,
            detail="Question text and rubric cannot be empty.",
        )

    existing_order = db.scalar(
        select(AssessmentQuestion).where(
            AssessmentQuestion.assessment_id == assessment_id,
            AssessmentQuestion.display_order == request.display_order,
        )
    )

    if existing_order:
        raise HTTPException(
            status_code=409,
            detail="This question display order already exists.",
        )

    current_marks = db.scalar(
        select(func.coalesce(func.sum(AssessmentQuestion.max_marks), 0))
        .where(AssessmentQuestion.assessment_id == assessment_id)
    )

    if current_marks + request.max_marks > assessment.max_score:
        raise HTTPException(
            status_code=422,
            detail="Total question marks cannot exceed the assessment maximum score.",
        )

    question = AssessmentQuestion(
        assessment_id=assessment_id,
        question_text=question_text,
        rubric=rubric,
        max_marks=request.max_marks,
        display_order=request.display_order,
    )

    db.add(question)
    commit_admin_transaction(db)
    db.refresh(question)

    return {
        "status": "success",
        "message": "Assessment question created successfully.",
        "question": {
            "id": question.id,
            "assessment_id": question.assessment_id,
            "question_text": question.question_text,
            "rubric": question.rubric,
            "max_marks": float(question.max_marks),
            "display_order": question.display_order,
        },
    }


@router.put("/assessments/{assessment_id}")
def update_assessment(
    assessment_id: int,
    request: AssessmentUpdateRequest,
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    assessment = db.get(Assessment, assessment_id)

    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found.")

    title = request.title.strip()

    if not title:
        raise HTTPException(
            status_code=422,
            detail="Assessment title cannot be empty.",
        )

    total_question_marks = db.scalar(
        select(func.coalesce(func.sum(AssessmentQuestion.max_marks), 0))
        .where(AssessmentQuestion.assessment_id == assessment_id)
    )

    if total_question_marks > request.max_score:
        raise HTTPException(
            status_code=422,
            detail="Assessment maximum score cannot be lower than its total question marks.",
        )

    assessment.title = title
    assessment.description = request.description
    assessment.max_score = request.max_score

    commit_admin_transaction(db)
    db.refresh(assessment)

    return {
        "status": "success",
        "message": "Assessment updated successfully.",
        "assessment_id": assessment.id,
        "title": assessment.title,
        "max_score": float(assessment.max_score),
    }


@router.patch("/assessments/{assessment_id}/status")
def update_assessment_status(
    assessment_id: int,
    is_active: bool,
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    assessment = db.get(Assessment, assessment_id)

    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found.")

    assessment.is_active = is_active

    commit_admin_transaction(db)
    db.refresh(assessment)

    return {
        "status": "success",
        "message": "Assessment status updated successfully.",
        "assessment_id": assessment.id,
        "is_active": assessment.is_active,
    }
