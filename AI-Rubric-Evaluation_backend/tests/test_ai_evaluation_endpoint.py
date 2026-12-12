from fastapi.testclient import TestClient

import main
from security import get_current_user


def test_ai_evaluate_exposes_manual_review_status(monkeypatch):
    monkeypatch.setitem(
        main.app.dependency_overrides,
        get_current_user,
        lambda: object()
    )

    monkeypatch.setattr(
        main,
        "evaluate_answer",
        lambda **kwargs: {
            "score": None,
            "evaluation_status": "manual_review_required",
            "rubric_validation": {"status": "invalid"},
            "scoring_validation": {"valid": False},
            "criterion_scores": []
        }
    )

    response = TestClient(main.app).post(
        "/api/ai-evaluate",
        json={
            "question": "Explain FIFO.",
            "student_answer": "FIFO means First In, First Out.",
            "rubric": "- Definition: 10 marks.",
            "max_score": 10
        }
    )

    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "success"
    assert payload["evaluation_status"] == "manual_review_required"
    assert payload["evaluation"]["score"] is None
