
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from auth import hash_password
from database import get_db
from decimal import Decimal
from models import (
 User,
    Submission,
    Assessment,
    AssessmentQuestion,
    SubmissionAnswer,
    EvaluationResult,
    ReviewerAssignment,
)
from security import require_role
from datetime import datetime, timezone

router = APIRouter(
    prefix="/api",
    tags=["Reviewer Assignments"],
)


class ReviewerAssignmentRequest(BaseModel):
    submission_id: int = Field(gt=0)
    reviewer_id: int = Field(gt=0)



class ReviewerCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=12)

    # ADMIN: Create a reviewer account dynamically.


class ReviewerEvaluationUpdateRequest(BaseModel):
    score: float | None = Field(default=None, ge=0)
    strengths: list[str] | None = None
    missing_concepts: list[str] | None = None
    feedback: str | None = None
    improvement_suggestion: str | None = None

# ADMIN: Assign a submission to a reviewer.
@router.post("/admin/reviewer-assignments")
def assign_submission(
    request: ReviewerAssignmentRequest,
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    # Verify that the submission exists.
    submission = db.get(Submission, request.submission_id)

    if submission is None:
        raise HTTPException(
            status_code=404,
            detail="Submission not found.",
        )

    if submission.status not in {"completed", "manual_review", "failed"}:
        raise HTTPException(
            status_code=409,
            detail=(
                "Only completed, failed, or manual-review submissions "
                "can be assigned."
            ),
        )

    # Verify that the selected user is actually a reviewer.
    reviewer = db.execute(
    select(User).where(
        User.id == request.reviewer_id,
        User.role == "reviewer",
        User.is_active.is_(True),
    )
       ).scalar_one_or_none()


    if reviewer is None:
        raise HTTPException(
            status_code=404,
            detail="Reviewer not found.",
        )

    # Prevent duplicate assignment.
    existing = db.execute(
        select(ReviewerAssignment).where(
            ReviewerAssignment.submission_id == request.submission_id
        )
    ).scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="This submission is already assigned.",
        )

    assignment = ReviewerAssignment(
        submission_id=submission.id,
        reviewer_id=reviewer.id,
        assigned_by=current_admin.id,
        status="assigned",
    )

    try:
        db.add(assignment)
        db.commit()
        db.refresh(assignment)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This submission already has an assignment.",
        )

    return {
        "status": "success",
        "message": "Submission assigned successfully.",
        "assignment": {
            "id": assignment.id,
            "submission_id": assignment.submission_id,
            "reviewer_id": assignment.reviewer_id,
            "assigned_by": assignment.assigned_by,
            "assignment_status": assignment.status,
        },
    }


# REVIEWER: Retrieve only the current reviewer's assignments.
@router.get("/reviewer/assignments/me")
def get_my_reviewer_assignments(
    current_reviewer: User = Depends(require_role("reviewer")),
    db: Session = Depends(get_db),
):
    records = db.execute(
        select(
            ReviewerAssignment,
            Submission,
            Assessment,
            User,
        )
        .join(
            Submission,
            ReviewerAssignment.submission_id == Submission.id,
        )
        .join(
            Assessment,
            Submission.assessment_id == Assessment.id,
        )
        .join(
            User,
            Submission.user_id == User.id,
        )
        .where(
            ReviewerAssignment.reviewer_id == current_reviewer.id
        )
        .order_by(ReviewerAssignment.assigned_at.desc())
    ).all()

    assignments = []

    for assignment, submission, assessment, student in records:
        assignments.append({
            "assignment_id": assignment.id,
            "submission_id": submission.id,
            "assessment_title": assessment.title,
            "student_name": student.full_name,
            "student_email": student.email,
            "submission_status": submission.status,
            "assignment_status": assignment.status,
            "total_score": (
                float(submission.total_score)
                if submission.total_score is not None
                else None
            ),
            "max_score": float(submission.max_score),
            "assigned_at": assignment.assigned_at.isoformat(),
        })

    return {
        "status": "success",
        "total_assignments": len(assignments),
        "assignments": assignments,
    }


@router.post("/admin/reviewers", status_code=201)
def create_reviewer(
    request: ReviewerCreateRequest,
    current_admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    email = request.email.strip().lower()

    if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        raise HTTPException(
            status_code=422,
            detail="Please provide a valid email address.",
        )

    existing_user = db.execute(
        select(User).where(User.email == email)
    ).scalar_one_or_none()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists.",
        )

    reviewer = User(
        full_name=request.full_name.strip(),
        email=email,
        password_hash=hash_password(request.password),
        role="reviewer",
    )

    try:
        db.add(reviewer)
        db.commit()
        db.refresh(reviewer)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists.",
        )

    return {
        "status": "success",
        "message": "Reviewer account created successfully.",
        "reviewer": {
            "id": reviewer.id,
            "full_name": reviewer.full_name,
            "email": reviewer.email,
            "role": reviewer.role,
        },
    }
# REVIEWER: View details of a submission assigned to the current reviewer.
@router.get("/reviewer/submissions/{submission_id}")
def get_reviewer_submission_details(
    submission_id: int,
    current_reviewer: User = Depends(require_role("reviewer")),
    db: Session = Depends(get_db),
):
    # 1. Verify that this submission is assigned to this reviewer.
    assignment = db.execute(
        select(ReviewerAssignment).where(
            ReviewerAssignment.submission_id == submission_id,
            ReviewerAssignment.reviewer_id == current_reviewer.id,
        )
    ).scalar_one_or_none()

    if assignment is None:
        raise HTTPException(
            status_code=404,
            detail="Assigned submission not found.",
        )

    # 2. Retrieve submission, assessment and student details.
    record = db.execute(
        select(Submission, Assessment, User)
        .join(
            Assessment,
            Submission.assessment_id == Assessment.id,
        )
        .join(
            User,
            Submission.user_id == User.id,
        )
        .where(Submission.id == submission_id)
    ).one_or_none()

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Submission not found.",
        )

    submission, assessment, student = record

    # 3. Retrieve answers, questions and AI evaluation results.
    answer_records = db.execute(
        select(
            SubmissionAnswer,
            AssessmentQuestion,
            EvaluationResult,
        )
        .join(
            AssessmentQuestion,
            SubmissionAnswer.question_id == AssessmentQuestion.id,
        )
        .outerjoin(
            EvaluationResult,
            EvaluationResult.answer_id == SubmissionAnswer.id,
        )
        .where(
            SubmissionAnswer.submission_id == submission_id
        )
        .order_by(AssessmentQuestion.display_order)
    ).all()

    answers = []

    for answer, question, evaluation in answer_records:
        answers.append({
            "answer_id": answer.id,
            "question_id": question.id,
            "question_text": question.question_text,
            "rubric": question.rubric,
            "answer_text": answer.answer_text,
            "max_score": float(question.max_marks),

            "ai_evaluation": (
                {
                    "evaluation_id": evaluation.id,
                    "score": float(evaluation.score),
                    "max_score": float(evaluation.max_score),
                    "strengths": evaluation.strengths,
                    "missing_concepts": evaluation.missing_concepts,
                    "feedback": evaluation.feedback,
                    "improvement_suggestion": (
                        evaluation.improvement_suggestion
                    ),
                    "verification": evaluation.verification,
                    "evaluation_status": evaluation.evaluation_status,
                    "is_approved": evaluation.is_approved,
                    "reviewed_by": evaluation.reviewed_by,
                    "reviewed_at": (
                        evaluation.reviewed_at.isoformat()
                        if evaluation.reviewed_at
                        else None
                    ),
                }
                if evaluation is not None
                else None
            ),
        })

    # 4. Return the complete review information.
    return {
        "status": "success",
        "assignment": {
            "assignment_id": assignment.id,
            "assignment_status": assignment.status,
            "assigned_at": assignment.assigned_at.isoformat(),
        },
        "submission": {
            "submission_id": submission.id,
            "status": submission.status,
            "total_score": (
                float(submission.total_score)
                if submission.total_score is not None
                else None
            ),
            "max_score": float(submission.max_score),
            "submitted_at": (
                submission.submitted_at.isoformat()
                if submission.submitted_at
                else None
            ),
        },
        "student": {
            "id": student.id,
            "full_name": student.full_name,
            "email": student.email,
        },
        "assessment": {
            "id": assessment.id,
            "title": assessment.title,
            "description": assessment.description,
            "max_score": float(assessment.max_score),
        },
        "answers": answers,
        "total_questions": len(answers),
    }
# REVIEWER: Correct an AI evaluation for an assigned submission.
@router.put(
    "/reviewer/submissions/{submission_id}/answers/{answer_id}/evaluation"
)

def update_reviewer_evaluation(
    submission_id: int,
    answer_id: int,
    request: ReviewerEvaluationUpdateRequest,
    current_reviewer: User = Depends(require_role("reviewer")),
    db: Session = Depends(get_db),
):
    # 1. Confirm that this submission belongs to this reviewer.
    assignment = db.execute(
        select(ReviewerAssignment).where(
            ReviewerAssignment.submission_id == submission_id,
            ReviewerAssignment.reviewer_id == current_reviewer.id,
        )
    ).scalar_one_or_none()

    if assignment is None:
        raise HTTPException(
            status_code=404,
            detail="Assigned submission not found.",
        )

    if assignment.status == "completed":
        raise HTTPException(
            status_code=409,
            detail="This review has already been completed.",
        )

    # 2. Retrieve the answer and its actual assessment question.
    answer_record = db.execute(
        select(SubmissionAnswer, AssessmentQuestion)
        .join(
            AssessmentQuestion,
            SubmissionAnswer.question_id == AssessmentQuestion.id,
        )
        .where(
            SubmissionAnswer.id == answer_id,
            SubmissionAnswer.submission_id == submission_id,
        )
    ).one_or_none()

    if answer_record is None:
        raise HTTPException(
            status_code=404,
            detail="Answer not found in this submission.",
        )

    answer, question = answer_record

    # 3. Look for an existing AI or human evaluation.
    evaluation = db.execute(
        select(EvaluationResult).where(
            EvaluationResult.answer_id == answer.id
        )
    ).scalar_one_or_none()

    # 4. Extract only fields explicitly supplied by the reviewer.
    updates = request.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=422,
            detail="Provide at least one field to update.",
        )

    # A missing evaluation must receive an explicit human-entered score.
    if evaluation is None and (
        "score" not in updates or updates["score"] is None
    ):
        raise HTTPException(
            status_code=422,
            detail="A score is required to create a manual evaluation.",
        )

    if evaluation is not None and evaluation.is_approved:
        raise HTTPException(
            status_code=409,
            detail="An approved evaluation cannot be edited.",
        )

    # 5. Validate score against the actual question maximum.
    maximum_score = (
        Decimal(str(question.max_marks))
        if evaluation is None
        else Decimal(str(evaluation.max_score))
    )

    new_score = None

    if "score" in updates:
        if updates["score"] is None:
            raise HTTPException(
                status_code=422,
                detail="Score cannot be null.",
            )

        try:
            new_score = Decimal(str(updates["score"]))
        except (ValueError, TypeError, ArithmeticError):
            raise HTTPException(
                status_code=422,
                detail="Score must be a valid number.",
            )

        if (
            not new_score.is_finite()
            or new_score < Decimal("0")
            or new_score > maximum_score
        ):
            raise HTTPException(
                status_code=422,
                detail="Score must be between zero and the question maximum score.",
            )

    # 6. Validate feedback arrays before changing the database record.
    for field in ("strengths", "missing_concepts"):
        if field in updates and updates[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"{field} cannot be null.",
            )

    # 7. Create a clearly identified human evaluation when AI evaluation
    #    is missing. No AI score or AI verification is fabricated.
    if evaluation is None:
        evaluation = EvaluationResult(
            answer_id=answer.id,
            score=new_score,
            max_score=maximum_score,
            strengths=updates.get("strengths", []),
            missing_concepts=updates.get("missing_concepts", []),
            feedback=updates.get("feedback"),
            improvement_suggestion=updates.get("improvement_suggestion"),
            verification={
                "method": "human_review",
                "ai_evaluation_failed": True,
                "note": (
                    "Score and feedback were entered by the assigned "
                    "human reviewer because AI evaluation was unavailable."
                ),
            },
            evaluation_status="manual_review_required",
            is_approved=False,
        )
        db.add(evaluation)

    else:
        # Update only the fields explicitly supplied by the reviewer.
        if new_score is not None:
            evaluation.score = new_score

        for field in (
            "strengths",
            "missing_concepts",
            "feedback",
            "improvement_suggestion",
        ):
            if field in updates:
                setattr(evaluation, field, updates[field])

        # Preserve original AI verification while recording human changes.
        original_verification = evaluation.verification

        if (
            isinstance(original_verification, dict)
            and original_verification.get("method") == "human_review"
        ):
            updated_verification = dict(original_verification)
        else:
            updated_verification = {
                "method": "human_review",
                "original_ai_verification": original_verification,
            }

        updated_verification["human_modified"] = True

        evaluation.verification = updated_verification
        evaluation.evaluation_status = "manual_review_required"

    # 8. Save the evaluation.
    try:
        db.commit()
        db.refresh(evaluation)

    except Exception:
        db.rollback()
        raise

    return {
        "status": "success",
        "message": (
            "Manual evaluation created successfully. "
            "Submission approval is still required."
            if evaluation.evaluation_status == "manual_review_required"
            else "Evaluation updated successfully."
        ),
        "evaluation": {
            "evaluation_id": evaluation.id,
            "answer_id": evaluation.answer_id,
            "score": float(evaluation.score),
            "max_score": float(evaluation.max_score),
            "strengths": evaluation.strengths,
            "missing_concepts": evaluation.missing_concepts,
            "feedback": evaluation.feedback,
            "improvement_suggestion": evaluation.improvement_suggestion,
            "evaluation_status": evaluation.evaluation_status,
            "is_approved": evaluation.is_approved,
        },
    }


# REVIEWER: Approve all evaluations for an assigned submission.

# REVIEWER: Approve all evaluations for an assigned submission.
@router.post("/reviewer/submissions/{submission_id}/approve")
def approve_reviewer_submission(
    submission_id: int,
    current_reviewer: User = Depends(require_role("reviewer")),
    db: Session = Depends(get_db),
):
    # 1. Verify reviewer ownership.
    assignment = db.execute(
        select(ReviewerAssignment).where(
            ReviewerAssignment.submission_id == submission_id,
            ReviewerAssignment.reviewer_id == current_reviewer.id,
        )
    ).scalar_one_or_none()

    if assignment is None:
        raise HTTPException(
            status_code=404,
            detail="Assigned submission not found.",
        )

    if assignment.status == "completed":
        raise HTTPException(
            status_code=409,
            detail="This submission has already been approved.",
        )

    # 2. Retrieve the submission.
    submission = db.get(Submission, submission_id)

    if submission is None:
        raise HTTPException(
            status_code=404,
            detail="Submission not found.",
        )

    # 3. Retrieve every answer, its question, and its evaluation.
    records = db.execute(
        select(
            SubmissionAnswer,
            AssessmentQuestion,
            EvaluationResult,
        )
        .join(
            AssessmentQuestion,
            AssessmentQuestion.id == SubmissionAnswer.question_id,
        )
        .outerjoin(
            EvaluationResult,
            EvaluationResult.answer_id == SubmissionAnswer.id,
        )
        .where(
            SubmissionAnswer.submission_id == submission_id,
            AssessmentQuestion.assessment_id == submission.assessment_id,
        )
    ).all()

    if not records:
        raise HTTPException(
            status_code=409,
            detail="This submission has no valid answers to approve.",
        )

    # 4. Require an evaluation for every answer.
    missing_answers = [
        answer.id
        for answer, question, evaluation in records
        if evaluation is None
    ]

    if missing_answers:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Some answers have not been evaluated.",
                "missing_answer_ids": missing_answers,
            },
        )

    # 5. Validate all scores before changing approval fields.
    total_score = Decimal("0.00")

    for answer, question, evaluation in records:
        question_max = Decimal(str(question.max_marks))
        evaluation_max = Decimal(str(evaluation.max_score))
        score = Decimal(str(evaluation.score))

        # Evaluation maximum must match the actual question maximum.
        if evaluation_max != question_max:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Evaluation maximum does not match question "
                    f"maximum for answer {answer.id}."
                ),
            )

        # Reject negative or excessive scores.
        if score < Decimal("0") or score > question_max:
            raise HTTPException(
                status_code=409,
                detail=f"Invalid score for answer {answer.id}.",
            )

        total_score += score

    # 6. Validate the overall submission maximum.
    if submission.max_score is None:
        raise HTTPException(
            status_code=409,
            detail="Submission maximum score is missing.",
        )

    submission_max = Decimal(str(submission.max_score))

    if total_score > submission_max:
        raise HTTPException(
            status_code=409,
            detail="Total score exceeds the submission maximum.",
        )

    # 7. Record reviewer approval and audit information.
    approval_time = datetime.now(timezone.utc)

    try:
        for answer, question, evaluation in records:
            evaluation.is_approved = True
            evaluation.reviewed_by = current_reviewer.id
            evaluation.reviewed_at = approval_time

            if evaluation.evaluation_status != "verified":
                evaluation.evaluation_status = "human_reviewed"

        submission.total_score = total_score
        submission.status = "completed"
        submission.completed_at = approval_time
        assignment.status = "completed"

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "status": "success",
        "message": "Submission approved successfully.",
        "approval": {
            "submission_id": submission.id,
            "reviewer_id": current_reviewer.id,
            "assignment_status": assignment.status,
            "approved_answers": len(records),
            "total_score": float(total_score),
            "max_score": float(submission_max),
            "approved_at": approval_time.isoformat(),
        },
    }
