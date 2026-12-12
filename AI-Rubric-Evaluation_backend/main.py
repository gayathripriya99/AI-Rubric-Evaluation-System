
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
import os
from dotenv import load_dotenv
import logging
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from analytics_routes import router as analytics_router
from reviewer_routes import router as reviewer_router
from database import get_db
from models import User
from auth import hash_password, verify_password, create_access_token
from security import get_current_user, require_role
from admin_routes import router as admin_router

from submission_routes import router as submission_router

from rag.rag_pipeline import retrieve_relevant_context
from rag.evaluator import evaluate_answer
from rag.multi_agent import evaluation_graph
import time
from threading import Lock


logger = logging.getLogger(__name__)
load_dotenv()

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
IS_PRODUCTION = APP_ENV == "production"
# -------------------------
# CORS CONFIGURATION
# -------------------------

DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:5175",
]

cors_origins_env = os.getenv("CORS_ORIGINS", "").strip()

if IS_PRODUCTION and not cors_origins_env:
    raise RuntimeError(
        "CORS_ORIGINS must be configured when APP_ENV=production."
    )

CORS_ORIGINS = (
    [
        origin.strip().rstrip("/")
        for origin in cors_origins_env.split(",")
        if origin.strip()
    ]
    if cors_origins_env
    else DEFAULT_CORS_ORIGINS
)

if not CORS_ORIGINS:
    raise RuntimeError(
        "At least one valid CORS origin must be configured."
    )

if any("*" in origin for origin in CORS_ORIGINS):
    raise RuntimeError(
        "Wildcard CORS origins are not allowed."
    )

# -------------------------
# LOGIN RATE LIMITING
# -------------------------

LOGIN_RATE_LIMIT = 5
LOGIN_RATE_WINDOW_SECONDS = 15 * 60

_login_attempts = {}
_login_attempts_lock = Lock()


def check_login_rate_limit(client_ip: str):
    now = time.monotonic()

    with _login_attempts_lock:
        attempts = _login_attempts.get(client_ip, [])

        # Keep only failed attempts within the 15-minute window.
        attempts = [
            attempt
            for attempt in attempts
            if now - attempt < LOGIN_RATE_WINDOW_SECONDS
        ]

        _login_attempts[client_ip] = attempts

        if len(attempts) >= LOGIN_RATE_LIMIT:
            raise HTTPException(
                status_code=429,
                detail="Too many failed login attempts. Please try again later."
            )


def record_failed_login(client_ip: str):
    now = time.monotonic()

    with _login_attempts_lock:
        attempts = _login_attempts.get(client_ip, [])
        attempts.append(now)
        _login_attempts[client_ip] = attempts


def clear_login_attempts(client_ip: str):
    with _login_attempts_lock:
        _login_attempts.pop(client_ip, None)
app = FastAPI(
    title="Automatic Rubric Evaluation API",
    description="Backend API for evaluating student answers",
    version="1.0.0",
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)

app.include_router(submission_router)
app.include_router(reviewer_router)
app.include_router(admin_router)
app.include_router(analytics_router)
# CORS configuration

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)




# -------------------------
# REQUEST MODELS
# -------------------------

class RegistrationRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: str = Field(
        min_length=5,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.strip().lower()


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.strip().lower()


class EvaluationRequest(BaseModel):
    answers: dict[int, str] = Field(
        description="Question IDs mapped to submitted answers"
    )


class RetrievalRequest(BaseModel):
    query: str = Field(
        min_length=3,
        description="Question or answer to search in the knowledge base"
    )
    top_k: int = Field(default=3, ge=1, le=10)


class AIEvaluationRequest(BaseModel):
    question: str = Field(min_length=3)
    student_answer: str = Field(min_length=1)
    rubric: str = Field(min_length=3)
    max_score: float = Field(default=10, gt=0, le=100)


class MultiAgentEvaluationRequest(BaseModel):
    question: str = Field(min_length=3)
    student_answer: str = Field(min_length=1)
    rubric: str = Field(min_length=3)
    max_score: float = Field(default=10, gt=0, le=100)


# -------------------------
# GENERAL ENDPOINTS
# -------------------------

@app.get("/")
def home():
    return {"message": "Rubric Evaluation API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}

@app.get("/api/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "status": "success",
        "user": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "role": current_user.role
        }
    }


# @app.get("/api/admin/dashboard")
# def admin_dashboard(
#     current_user: User = Depends(require_role("admin"))
# ):
#     return {
#         "status": "success",
#         "message": "Admin authorization successful.",
#         "admin": {
#             "id": current_user.id,
#             "full_name": current_user.full_name,
#             "email": current_user.email,
#             "role": current_user.role
#         }
#     }

# -------------------------
# STUDENT REGISTRATION
# -------------------------

@app.post("/api/register", status_code=201)
def register_student(
    request: RegistrationRequest,
    db: Session = Depends(get_db)
):
    existing_user = db.execute(
        select(User).where(User.email == request.email)
    ).scalar_one_or_none()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    new_user = User(
        full_name=request.full_name,
        email=request.email,
        password_hash=hash_password(request.password),
        role="student"
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    access_token = create_access_token(
        user_id=new_user.id,
        role=new_user.role
    )

    return {
        "status": "success",
        "message": "Registration successful.",
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": new_user.id,
            "full_name": new_user.full_name,
            "email": new_user.email,
            "role": new_user.role
        }
    }


# -------------------------
# STUDENT LOGIN
# -------------------------

# -------------------------
# STUDENT LOGIN
# -------------------------

@app.post("/api/login")
def login_student(
    request: LoginRequest,
    http_request: Request,
    db: Session = Depends(get_db)
):
    client_ip = (
        http_request.client.host
        if http_request.client
        else "unknown"
    )

    check_login_rate_limit(client_ip)

    user = db.execute(
        select(User).where(User.email == request.email)
    ).scalar_one_or_none()

    if not user or not verify_password(
        request.password,
        user.password_hash
    ):
        record_failed_login(client_ip)

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Your account is deactivated. Contact the administrator."
        )

    clear_login_attempts(client_ip)

    access_token = create_access_token(
        user_id=user.id,
        role=user.role
    )

    return {
        "status": "success",
        "message": "Login successful.",
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role
        }
    }


# -------------------------
# ANSWER RECEIVING ENDPOINT
# -------------------------

@app.post("/api/evaluate")
def evaluate(request: EvaluationRequest,
    current_user: User = Depends(get_current_user)):
    valid_answers = {
        str(question_id): answer.strip()
        for question_id, answer in request.answers.items()
        if answer and answer.strip()
    }

    if not valid_answers:
        return {
            "status": "error",
            "message": "Please submit at least one answer."
        }

    return {
        "status": "success",
        "message": "Answers received successfully.",
        "total_answers": len(valid_answers),
        "answers": valid_answers
    }


# -------------------------
# KNOWLEDGE RETRIEVAL
# -------------------------

@app.post("/api/retrieve")
def retrieve_knowledge(request: RetrievalRequest,
    current_user: User = Depends(get_current_user)):
    try:
        results = retrieve_relevant_context(
            query=request.query,
            k=request.top_k
        )

        return {
            "status": "success",
            "query": request.query,
            "total_results": len(results),
            "retrieved_context": results
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        logger.exception("Knowledge retrieval failed")
        raise HTTPException(
            status_code=500,
            detail="Knowledge retrieval is temporarily unavailable."
        )
# -------------------------
# SINGLE-AGENT AI EVALUATION
# -------------------------

@app.post("/api/ai-evaluate")
def ai_evaluate(request: AIEvaluationRequest,
    current_user: User = Depends(get_current_user)):
    try:
        report = evaluate_answer(
            question=request.question,
            student_answer=request.student_answer,
            rubric=request.rubric,
            max_score=request.max_score
        )

        return {
            "status": "success",
            "evaluation_status": report.get(
                "evaluation_status",
                "evaluation_completed"
            ),
            "evaluation": report
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        logger.exception("AI evaluation failed")
        raise HTTPException(
            status_code=500,
            detail="AI evaluation is temporarily unavailable."
        )

# -------------------------
# MULTI-AGENT AI EVALUATION
# -------------------------

@app.post("/api/multi-agent-evaluate")
def multi_agent_evaluate(request: MultiAgentEvaluationRequest,current_user: User = Depends(get_current_user)):
    try:
        result = evaluation_graph.invoke({
            "question": request.question,
            "student_answer": request.student_answer,
            "rubric": request.rubric,
            "max_score": request.max_score
        })

        return {
            "status": "success",
            "evaluation_status": result.get("status"),
            "evaluation": result.get("evaluation"),
            "verification": result.get("verification")
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        logger.exception("Multi-agent evaluation failed")
        raise HTTPException(
            status_code=500,
            detail="Multi-agent evaluation is temporarily unavailable."
        )
