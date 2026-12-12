
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import "./AssessmentPortal.css";
import {
  getAvailableAssessments,
  getAssessmentQuestions,
  submitAssessment,
} from "../services/evaluationService";

function AssessmentPortal({ onEvaluationComplete }) {
  const navigate = useNavigate();

  const [assessments, setAssessments] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [assessment, setAssessment] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [loadingAssessments, setLoadingAssessments] = useState(true);
  const [loadingQuestions, setLoadingQuestions] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [confirmed, setConfirmed] = useState(false);

  // Load active assessments from the backend.
  useEffect(() => {
    let cancelled = false;

    async function loadAssessments() {
      try {
        setLoadingAssessments(true);
        setError("");

        const response = await getAvailableAssessments();

        if (cancelled) return;

        const available = response.assessments || [];
        setAssessments(available);

        if (available.length > 0) {
          setSelectedId(String(available[0].id));
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Unable to load assessments.");
        }
      } finally {
        if (!cancelled) {
          setLoadingAssessments(false);
        }
      }
    }

    loadAssessments();

    return () => {
      cancelled = true;
    };
  }, []);

  // Load questions whenever the selected assessment changes.
  useEffect(() => {
    if (!selectedId) {
      setAssessment(null);
      setQuestions([]);
      setAnswers({});
      return;
    }

    let cancelled = false;

    async function loadQuestions() {
      try {
        setLoadingQuestions(true);
        setError("");
        setAssessment(null);
        setQuestions([]);
        setAnswers({});
        setConfirmed(false);

        const response = await getAssessmentQuestions(selectedId);

        if (cancelled) return;

        const loadedQuestions = response.questions || [];

        setAssessment(response.assessment);
        setQuestions(loadedQuestions);

        const initialAnswers = {};
        loadedQuestions.forEach((question) => {
          initialAnswers[question.id] = "";
        });

        setAnswers(initialAnswers);
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Unable to load assessment questions.");
        }
      } finally {
        if (!cancelled) {
          setLoadingQuestions(false);
        }
      }
    }

    loadQuestions();

    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  const answeredCount = useMemo(
    () =>
      Object.values(answers).filter(
        (answer) => answer.trim().length > 0
      ).length,
    [answers]
  );

  const updateAnswer = (questionId, value) => {
    setAnswers((previous) => ({
      ...previous,
      [questionId]: value,
    }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (!assessment || questions.length === 0) {
      setError("Please select an assessment with available questions.");
      return;
    }

    if (answeredCount !== questions.length) {
      setError("Please answer every question before submitting.");
      return;
    }

    if (!confirmed) {
      setError("Please confirm your answers before submitting.");
      return;
    }

    setSubmitting(true);
    setError("");

    try {
      const response = await submitAssessment(
        assessment.id,
        answers
      );

      if (onEvaluationComplete) {
        onEvaluationComplete({
          status: response.status,
          submission_id: response.submission_id,
          evaluation_status: response.evaluation_status,
          total_score: response.total_score,
          max_score: response.max_score,
          total_questions: response.total_questions,
          completed_questions: response.completed_questions,
          submitted_at: response.submitted_at,
          question_results: response.question_results || [],
        });
      }

      navigate("/dashboard");
    } catch (err) {
      setError(
        err.message || "Unable to submit your assessment."
      );
    } finally {
      setSubmitting(false);
    }
  };

  if (loadingAssessments) {
    return (
      <div className="exam-page">
        <section className="evaluation-waiting">
          <h2>Loading available assessments...</h2>
          <p>Please wait while we retrieve your assessments.</p>
        </section>
      </div>
    );
  }

  return (
    <div className="exam-page">
      <section className="exam-intro">
        <div>
          <span className="exam-eyebrow">STUDENT ASSESSMENT</span>
          <h1>Available Assessments</h1>
          <p>
            Select an active assessment, answer its questions,
            and submit your responses for evaluation.
          </p>
        </div>
      </section>

      {error && (
        <div className="exam-error" role="alert">
          {error}
        </div>
      )}

      {assessments.length === 0 ? (
        <section className="exam-submit-card">
          <h2>No active assessments available</h2>
          <p>
            There are currently no active assessments assigned for
            completion. Please check again later.
          </p>
        </section>
      ) : (
        <>
          <section className="exam-information">
            <div>
              <strong>{assessments.length}</strong>
              <span>Available Assessments</span>
            </div>

            <div>
              <strong>{questions.length}</strong>
              <span>Questions</span>
            </div>

            <div>
              <strong>
                {answeredCount}/{questions.length}
              </strong>
              <span>Questions Answered</span>
            </div>
          </section>
<section className="exam-question-card assessment-selection">
  <div className="assessment-selection-heading">
    <h2>Select Your Assessment</h2>
    <p>
      Choose an assessment below to begin your evaluation.
    </p>
  </div>

  <div
    className="assessment-card-grid"
    role="group"
    aria-label="Available assessments"
  >
    {assessments.map((item) => {
      const isSelected = selectedId === String(item.id);

      return (
        <button
          key={item.id}
          type="button"
          className={`assessment-option ${
            isSelected ? "selected" : ""
          }`}
          aria-pressed={isSelected}
          onClick={() => setSelectedId(String(item.id))}
          disabled={submitting || loadingQuestions}
        >
          <div className="assessment-option-top">
            <span className="assessment-option-icon" aria-hidden="true">
              📋
            </span>

            {isSelected && (
              <span
                className="assessment-selected-indicator"
                aria-label="Selected"
              >
                ✓
              </span>
            )}
          </div>

          <span className="assessment-option-title">
            {item.title}
          </span>

          <span className="assessment-option-description">
            {item.description ||
              "Select this assessment to view its questions and begin."}
          </span>

          <span className="assessment-option-footer">
            <span>
              {isSelected ? "Currently selected" : "Select assessment"}
            </span>
            <span aria-hidden="true">→</span>
          </span>
        </button>
      );
    })}
  </div>

  {assessment && (
    <div className="selected-assessment-details">
      <h2>{assessment.title}</h2>

      <p className="question-text">
        {assessment.description ||
          "Complete all questions in this assessment."}
      </p>

      <div className="exam-total">
        <strong>{assessment.max_score}</strong>
        <span>Total Marks</span>
      </div>
    </div>
  )}
</section>
          {loadingQuestions ? (
            <section className="evaluation-waiting">
              <h2>Loading questions...</h2>
              <p>Retrieving questions from the database.</p>
            </section>
          ) : questions.length === 0 ? (
            <section className="exam-submit-card">
              <h2>No questions available</h2>
              <p>
                This assessment does not currently contain any
                questions. Please contact the administrator.
              </p>
            </section>
          ) : (
            <>
              <div className="exam-progress">
                <div
                  className="exam-progress-fill"
                  style={{
                    width: `${
                      (answeredCount / questions.length) * 100
                    }%`,
                  }}
                />
              </div>

              <form onSubmit={handleSubmit}>
                {questions.map((item, index) => (
                  <section
                    className="exam-question-card"
                    key={item.id}
                  >
                    <div className="question-topline">
                      <span>
                        QUESTION {String(index + 1).padStart(2, "0")}
                      </span>

                      <span>{item.max_marks} Marks</span>
                    </div>

                    <h2>Question {index + 1}</h2>

                    <p className="question-text">
                      {item.question_text}
                    </p>

                    <label htmlFor={`answer-${item.id}`}>
                      Your Answer
                    </label>

                    <textarea
                      id={`answer-${item.id}`}
                      value={answers[item.id] || ""}
                      onChange={(event) =>
                        updateAnswer(item.id, event.target.value)
                      }
                      placeholder="Write your answer here..."
                      rows={6}
                      required
                      minLength={10}
                      disabled={submitting}
                    />

                    <div className="answer-footer">
                      <span>
                        {(answers[item.id] || "").trim().length} characters
                      </span>

                      <span>
                        {(answers[item.id] || "").trim()
                          ? "Answered"
                          : "Not answered"}
                      </span>
                    </div>
                  </section>
                ))}

                <section className="exam-submit-card">
                  <label className="exam-confirm">
                    <input
                      type="checkbox"
                      checked={confirmed}
                      onChange={(event) =>
                        setConfirmed(event.target.checked)
                      }
                      disabled={submitting}
                    />

                    I confirm that I have reviewed my answers and am
                    ready to submit.
                  </label>

                  {error && (
                    <div className="exam-error" role="alert">
                      {error}
                    </div>
                  )}

                  <button
                    className="exam-submit-button"
                    type="submit"
                    disabled={
                      submitting ||
                      loadingQuestions ||
                      answeredCount !== questions.length ||
                      !confirmed
                    }
                  >
                    {submitting
                      ? "Submitting and Evaluating..."
                      : "Submit Assessment"}
                  </button>

                  <p>
                    All answers will be submitted together for
                    evaluation using the backend evaluation workflow.
                  </p>
                </section>
              </form>
            </>
          )}
        </>
      )}
    </div>
  );
}

export default AssessmentPortal;
