
import { useCallback, useEffect, useState } from "react";
import "./ReviewQueue.css";

import {
  getMyReviewerAssignments,
  getReviewerSubmission,
  updateReviewerEvaluation,
  approveReviewerSubmission,
} from "../services/reviewerService";

function ReviewQueue({ user }) {
  const [assignments, setAssignments] = useState([]);
  const [selectedSubmission, setSelectedSubmission] = useState(null);
  const [loading, setLoading] = useState(true);
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [savingAnswerId, setSavingAnswerId] = useState(null);
  const [approving, setApproving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [editedAnswers, setEditedAnswers] = useState({});

  const isReviewer = user?.role?.toLowerCase() === "reviewer";

  const loadAssignments = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const response = await getMyReviewerAssignments();
      setAssignments(response.assignments || []);
    } catch (err) {
      setError(err.message || "Unable to load reviewer assignments.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (isReviewer) {
      loadAssignments();
    } else {
      setLoading(false);
    }
  }, [isReviewer, loadAssignments]);

  async function openSubmission(submissionId) {
    setDetailsLoading(true);
    setError("");
    setMessage("");
    setSelectedSubmission(null);
    setEditedAnswers({});

    try {
      const response = await getReviewerSubmission(submissionId);
      setSelectedSubmission(response);

      const initialEdits = {};

      (response.answers || []).forEach((answer) => {
        const evaluation = answer.ai_evaluation || {};

        initialEdits[answer.answer_id] = {
          score: evaluation.score ?? "",
          strengths: (evaluation.strengths || []).join("\n"),
          missing_concepts: (evaluation.missing_concepts || []).join("\n"),
          feedback: evaluation.feedback || "",
          improvement_suggestion: evaluation.improvement_suggestion || "",
        };
      });

      setEditedAnswers(initialEdits);
    } catch (err) {
      setError(err.message || "Unable to load submission details.");
    } finally {
      setDetailsLoading(false);
    }
  }

  function updateField(answerId, field, value) {
    setEditedAnswers((previous) => ({
      ...previous,
      [answerId]: {
        ...previous[answerId],
        [field]: value,
      },
    }));
  }

  async function saveAnswer(answer) {
    const values = editedAnswers[answer.answer_id];
    const maxScore = Number(
      answer.ai_evaluation?.max_score ?? answer.max_score ?? 0
    );
    const rawScore = values?.score;
    const score = Number(rawScore);

    if (
      rawScore === "" ||
      (typeof rawScore === "string" && rawScore.trim() === "") ||
      rawScore === null ||
      rawScore === undefined ||
      !Number.isFinite(maxScore) ||
      maxScore <= 0 ||
      !Number.isFinite(score) ||
      score < 0 ||
      score > maxScore
    ) {
      setError(`Enter a score between 0 and ${maxScore}.`);
      return;
    }

    setSavingAnswerId(answer.answer_id);
    setError("");
    setMessage("");

    try {
      const saveResult = await updateReviewerEvaluation(
        selectedSubmission.submission.submission_id,
        answer.answer_id,
        {
          score,
          strengths: values.strengths
            .split("\n")
            .map((item) => item.trim())
            .filter(Boolean),
          missing_concepts: values.missing_concepts
            .split("\n")
            .map((item) => item.trim())
            .filter(Boolean),
          feedback: values.feedback,
          improvement_suggestion: values.improvement_suggestion,
        }
      );

      const refreshed = await getReviewerSubmission(
        selectedSubmission.submission.submission_id
      );

      setSelectedSubmission(refreshed);
      setMessage(saveResult?.message || "Evaluation saved successfully.");
    } catch (err) {
      setError(err.message || "Unable to save evaluation.");
    } finally {
      setSavingAnswerId(null);
    }
  }

  async function approveSubmission() {
    if (!selectedSubmission) return;

    const submissionId = selectedSubmission.submission.submission_id;

    setApproving(true);
    setError("");
    setMessage("");

    try {
      await approveReviewerSubmission(submissionId);
      setMessage("Submission approved successfully.");
      setSelectedSubmission(null);
      setEditedAnswers({});
      await loadAssignments();
    } catch (err) {
      setError(err.message || "Unable to approve submission.");
    } finally {
      setApproving(false);
    }
  }

  if (!isReviewer) {
    return (
      <main className="review-queue-page">
        <section className="review-panel">
          <h1>Review Queue</h1>
          <p>
            The reviewer workspace is available to reviewer accounts.
            Admin assignment management will be implemented separately.
          </p>
        </section>
      </main>
    );
  }

  return (
    <main className="review-queue-page">
      <header className="review-page-heading">
        <div>
          <span className="review-eyebrow">REVIEW WORKSPACE</span>
          <h1>Review Queue</h1>
          <p>Inspect AI evaluations, update marks and approve submissions.</p>
        </div>

        <button
          type="button"
          className="review-secondary-button"
          onClick={loadAssignments}
          disabled={loading}
        >
          Refresh
        </button>
      </header>

      {error && (
        <div className="review-alert review-alert-error" role="alert">
          {error}
        </div>
      )}

      {message && (
        <div className="review-alert review-alert-success" role="status">
          {message}
        </div>
      )}

      <section className="review-panel">
        <div className="review-panel-heading">
          <div>
            <h2>Your Assignments</h2>
            <p>Submissions assigned to your reviewer account.</p>
          </div>

          <span className="review-count">{assignments.length}</span>
        </div>

        {loading ? (
          <p className="review-muted">Loading assignments...</p>
        ) : assignments.length === 0 ? (
          <div className="review-empty">
            <h3>No assignments yet</h3>
            <p>New submissions assigned to you will appear here.</p>
          </div>
        ) : (
          <div className="review-assignment-list">
            {assignments.map((assignment) => (
              <article
                className="review-assignment-card"
                key={assignment.assignment_id}
              >
                <div className="review-assignment-info">
                  <h3>{assignment.assessment_title}</h3>
                  <p>{assignment.student_name}</p>
                  <span>{assignment.student_email}</span>

                  <div className="review-assignment-meta">
                    <span>
                      Submission #{assignment.submission_id}
                    </span>
                    <span>
                      {assignment.total_score ?? "Not scored"} /{" "}
                      {assignment.max_score}
                    </span>
                    <span
                      className={`review-status ${
                        assignment.assignment_status === "completed"
                          ? "review-status-completed"
                          : ""
                      }`}
                    >
                      {assignment.assignment_status}
                    </span>
                  </div>
                </div>

                <button
                  type="button"
                  className="review-primary-button"
                  onClick={() =>
                    openSubmission(assignment.submission_id)
                  }
                >
                  {assignment.assignment_status === "completed"
                    ? "View Review"
                    : "Open Review"}
                </button>
              </article>
            ))}
          </div>
        )}
      </section>

      {detailsLoading && (
        <section className="review-panel">
          <p className="review-muted">Loading submission details...</p>
        </section>
      )}

      {selectedSubmission && (
        <section className="review-panel review-details-panel">
          <div className="review-panel-heading">
            <div>
              <span className="review-eyebrow">SUBMISSION DETAILS</span>
              <h2>{selectedSubmission.assessment?.title}</h2>
              <p>
                Student: {selectedSubmission.student?.full_name}
              </p>
            </div>

            <button
              type="button"
              className="review-secondary-button"
              onClick={() => setSelectedSubmission(null)}
            >
              Close
            </button>
          </div>

          <div className="review-submission-summary">
            <span>
              Submission #{selectedSubmission.submission?.submission_id}
            </span>
            <span>
              Maximum score: {selectedSubmission.submission?.max_score}
            </span>
            <span>
              Questions: {selectedSubmission.total_questions}
            </span>
          </div>

          {(selectedSubmission.answers || []).map((answer, index) => {
            const evaluation = answer.ai_evaluation || {};
            const values = editedAnswers[answer.answer_id] || {};
            const alreadyApproved = Boolean(evaluation.is_approved);

            return (
              <article
                className="review-answer-card"
                key={answer.answer_id}
              >
                <div className="review-question-heading">
                  <h3>Question {index + 1}</h3>
                  <span>
                    {evaluation.verification?.method === "human_review"
                      ? "Human Review Score: "
                      : "AI Score: "}
                    {evaluation.score ?? "Pending"} /{" "}
                    {evaluation.max_score ?? answer.max_score ?? 0}
                  </span>
                </div>

                <p className="review-question-text">
                  {answer.question_text}
                </p>

                <div className="review-answer-content">
                  <strong>Student Answer</strong>
                  <p>{answer.answer_text}</p>
                </div>

                <div className="review-answer-content">
                  <strong>Evaluation Rubric</strong>
                  <p>{answer.rubric}</p>
                </div>

                <div className="review-ai-feedback">
                  <strong>
                    {evaluation.verification?.method === "human_review"
                      ? "Human Reviewer Feedback"
                      : "AI Feedback"}
                  </strong>
                  <p>
                    {evaluation.feedback ||
                      (evaluation.verification?.method === "human_review"
                        ? "No human feedback entered yet."
                        : evaluation.score == null
                          ? "AI evaluation unavailable. Review the student's answer against the rubric."
                          : "No feedback available.")}
                  </p>
                </div>

                {alreadyApproved ? (
                  <p className="review-approved-note">
                    This evaluation has already been approved.
                  </p>
                ) : (
                  <div className="review-edit-form">
                    <label>
                      Reviewer Score (maximum: {evaluation.max_score ?? answer.max_score ?? 0})
                      <input
                        type="number"
                        min="0"
                        max={evaluation.max_score ?? answer.max_score ?? 0}
                        step="0.5"
                        value={values.score ?? ""}
                        onChange={(event) =>
                          updateField(
                            answer.answer_id,
                            "score",
                            event.target.value
                          )
                        }
                      />
                    </label>

                    <label>
                      Strengths (one item per line)
                      <textarea
                        rows="3"
                        value={values.strengths ?? ""}
                        onChange={(event) =>
                          updateField(
                            answer.answer_id,
                            "strengths",
                            event.target.value
                          )
                        }
                      />
                    </label>

                    <label>
                      Missing Concepts (one item per line)
                      <textarea
                        rows="3"
                        value={values.missing_concepts ?? ""}
                        onChange={(event) =>
                          updateField(
                            answer.answer_id,
                            "missing_concepts",
                            event.target.value
                          )
                        }
                      />
                    </label>

                    <label>
                      Reviewer Feedback
                      <textarea
                        rows="4"
                        value={values.feedback ?? ""}
                        onChange={(event) =>
                          updateField(
                            answer.answer_id,
                            "feedback",
                            event.target.value
                          )
                        }
                      />
                    </label>

                    <label>
                      Improvement Suggestion
                      <textarea
                        rows="3"
                        value={values.improvement_suggestion ?? ""}
                        onChange={(event) =>
                          updateField(
                            answer.answer_id,
                            "improvement_suggestion",
                            event.target.value
                          )
                        }
                      />
                    </label>

                    <button
                      type="button"
                      className="review-primary-button"
                      disabled={savingAnswerId === answer.answer_id}
                      onClick={() => saveAnswer(answer)}
                    >
                      {savingAnswerId === answer.answer_id
                        ? "Saving..."
                        : "Save Evaluation"}
                    </button>
                  </div>
                )}
              </article>
            );
          })}

          {selectedSubmission.assignment?.assignment_status !==
            "completed" && (
            <div className="review-approve-section">
              <p>
                Save your changes for each answer before approving the
                complete submission.
              </p>

              <button
                type="button"
                className="review-approve-button"
                disabled={
                  approving ||
                  (selectedSubmission.answers || []).some(
                    (answer) => !answer.ai_evaluation
                  )
                }
                onClick={approveSubmission}
              >
                {approving ? "Approving..." : "Approve Submission"}
              </button>
            </div>
          )}
        </section>
      )}
    </main>
  );
}

export default ReviewQueue;
