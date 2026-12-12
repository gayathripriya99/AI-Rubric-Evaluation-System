import pytest
from pydantic import ValidationError

from submission_routes import SubmissionRequest


def test_valid_submission_request():
    request = SubmissionRequest(
        assessment_id=1,
        answers={1: "My answer"}
    )

    assert request.assessment_id == 1
    assert request.answers[1] == "My answer"


@pytest.mark.parametrize("assessment_id", [0, -1])
def test_invalid_assessment_id_is_rejected(assessment_id):
    with pytest.raises(ValidationError):
        SubmissionRequest(
            assessment_id=assessment_id,
            answers={1: "My answer"}
        )


def test_missing_answers_is_rejected():
    with pytest.raises(ValidationError):
        SubmissionRequest(assessment_id=1)


def test_answers_must_be_a_dictionary():
    with pytest.raises(ValidationError):
        SubmissionRequest(
            assessment_id=1,
            answers="invalid"
        )
